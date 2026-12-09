"""Store-scoped Salla coupon and special-offer management APIs."""
from typing import Any
from uuid import UUID
from fastapi import APIRouter, Body, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.api.v1.endpoints.auth import get_current_user
from app.core.database import get_db
from app.models import Store, StoreConnection, User
from app.services.authorization import require_store_permission
from app.services.salla_client import salla_api_request
from app.services.salla_scopes import has_salla_scope

router = APIRouter(prefix="/stores/{store_id}/marketing", tags=["marketing"])

def _request(db: Session, user: User, store_id: UUID, *, resource: str, method: str,
             path: str, payload: dict[str, Any] | None = None,
             params: dict[str, Any] | None = None) -> Any:
    permission = "marketing.manage" if method in {"POST", "PUT", "DELETE"} else "marketing.read"
    require_store_permission(db, user=user, store_id=store_id, permission_key=permission)
    store = db.get(Store, store_id)
    if store is None or not store.is_active:
        raise HTTPException(status_code=404, detail="Store not found")
    connection = db.scalar(select(StoreConnection).where(
        StoreConnection.store_id == store_id, StoreConnection.provider == "salla"))
    if connection is None or connection.status != "connected":
        raise HTTPException(status_code=409, detail="Connect this store to Salla before managing marketing")
    scope = {
        ("coupons", "GET"): "marketing.read", ("coupons", "POST"): "marketing.read_write",
        ("coupons", "PUT"): "marketing.read_write", ("coupons", "DELETE"): "marketing.read_write",
        ("specialoffers", "GET"): "specialoffers.read", ("specialoffers", "POST"): "specialoffers.read_write",
        ("specialoffers", "PUT"): "specialoffers.read_write", ("specialoffers", "DELETE"): "specialoffers.read_write",
    }[(resource, method)]
    if not has_salla_scope(connection.granted_scopes, scope):
        raise HTTPException(status_code=409, detail=f"Missing Salla OAuth scope: {scope}. Reauthorize the store with marketing permissions.")
    return salla_api_request(db, connection_id=connection.id, method=method, path=path,
                             params=params, json_body=payload)

@router.get("/coupons")
def list_coupons(store_id: UUID, keyword: str | None = Query(None, max_length=100),
                 page: int = Query(1, ge=1), user: User = Depends(get_current_user),
                 db: Session = Depends(get_db)) -> Any:
    params = {"page": page}
    if keyword: params["keyword"] = keyword
    return _request(db, user, store_id, resource="coupons", method="GET", path="coupons", params=params)

@router.get("/coupons/{coupon_id}")
def coupon_details(store_id: UUID, coupon_id: int, user: User = Depends(get_current_user),
                   db: Session = Depends(get_db)) -> Any:
    return _request(db, user, store_id, resource="coupons", method="GET",
                    path=f"coupons/{coupon_id}")


@router.post("/coupons")
def create_coupon(store_id: UUID, payload: dict[str, Any] = Body(...),
                  user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> Any:
    return _request(db, user, store_id, resource="coupons", method="POST", path="coupons", payload=payload)

@router.put("/coupons/{coupon_id}")
def update_coupon(store_id: UUID, coupon_id: int, payload: dict[str, Any] = Body(...),
                  user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> Any:
    return _request(db, user, store_id, resource="coupons", method="PUT", path=f"coupons/{coupon_id}", payload=payload)

@router.delete("/coupons/{coupon_id}")
def delete_coupon(store_id: UUID, coupon_id: int, user: User = Depends(get_current_user),
                  db: Session = Depends(get_db)) -> Any:
    return _request(db, user, store_id, resource="coupons", method="DELETE", path=f"coupons/{coupon_id}")

@router.get("/coupons/statistics/{coupon_id}")
def coupon_statistics(store_id: UUID, coupon_id: int, user: User = Depends(get_current_user),
                      db: Session = Depends(get_db)) -> Any:
    return _request(db, user, store_id, resource="coupons", method="GET", path=f"coupons/statistics/{coupon_id}")

@router.get("/special-offers")
def list_special_offers(store_id: UUID, page: int = Query(1, ge=1),
                        user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> Any:
    return _request(db, user, store_id, resource="specialoffers", method="GET",
                    path="specialoffers", params={"page": page})

@router.get("/special-offers/{offer_id}")
def special_offer_details(store_id: UUID, offer_id: int, user: User = Depends(get_current_user),
                          db: Session = Depends(get_db)) -> Any:
    return _request(db, user, store_id, resource="specialoffers", method="GET",
                    path=f"specialoffers/{offer_id}")


@router.post("/special-offers")
def create_special_offer(store_id: UUID, payload: dict[str, Any] = Body(...),
                         user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> Any:
    return _request(db, user, store_id, resource="specialoffers", method="POST",
                    path="specialoffers", payload=payload)

@router.put("/special-offers/{offer_id}")
def update_special_offer(store_id: UUID, offer_id: int, payload: dict[str, Any] = Body(...),
                         user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> Any:
    return _request(db, user, store_id, resource="specialoffers", method="PUT",
                    path=f"specialoffers/{offer_id}", payload=payload)

@router.put("/special-offers/{offer_id}/status")
def update_special_offer_status(store_id: UUID, offer_id: int, payload: dict[str, Any] = Body(...),
                                 user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> Any:
    return _request(db, user, store_id, resource="specialoffers", method="PUT",
                    path=f"specialoffers/{offer_id}/status", payload=payload)

@router.delete("/special-offers/{offer_id}")
def delete_special_offer(store_id: UUID, offer_id: int, user: User = Depends(get_current_user),
                         db: Session = Depends(get_db)) -> Any:
    return _request(db, user, store_id, resource="specialoffers", method="DELETE",
                    path=f"specialoffers/{offer_id}")
