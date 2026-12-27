"""Administrative account recovery and bootstrap commands; never expose public registration."""
import argparse
import getpass
import sys
import uuid

from sqlalchemy import select, text, update, func

from app.core.database import SessionLocal
from app.models import User
from app.models.refresh_session import RefreshSession
from app.services.passwords import hash_password
from app.services.rbac_seed import seed_default_rbac


def create_super_admin(email: str, full_name: str) -> int:
    normalized_email = email.strip().lower()
    normalized_name = full_name.strip()
    if not normalized_email or "@" not in normalized_email:
        print("A valid email address is required.", file=sys.stderr)
        return 2
    if not normalized_name or len(normalized_name) > 150:
        print("Name must contain between 1 and 150 characters.", file=sys.stderr)
        return 2

    password = getpass.getpass("Super Admin password (min 12 characters): ")
    confirmation = getpass.getpass("Confirm password: ")
    if password != confirmation:
        print("Passwords do not match.", file=sys.stderr)
        return 2
    try:
        password_hash = hash_password(password)
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 2

    with SessionLocal() as db:
        # Serialize bootstrap attempts so two simultaneous invocations cannot
        # both pass the "no platform admin" check.
        db.execute(text("SELECT pg_advisory_xact_lock(731904221)"))
        if db.scalar(select(User.id).where(User.is_platform_admin.is_(True))):
            print("A platform Super Admin already exists; refusing to create another.")
            return 1
        if db.scalar(select(User.id).where(User.email == normalized_email)):
            print("A user with this email already exists.", file=sys.stderr)
            return 1
        seed_default_rbac(db, commit=False)
        user = User(
            email=normalized_email,
            full_name=normalized_name,
            password_hash=password_hash,
            is_active=True,
            is_platform_admin=True,
        )
        db.add(user)
        db.commit()
        print(f"Super Admin created: {normalized_email}")
    return 0


def reset_super_admin(user_id: uuid.UUID, email: str) -> int:
    """Reset one existing platform admin and revoke that user's refresh sessions."""
    normalized_email = email.strip().lower()
    if not normalized_email or "@" not in normalized_email or len(normalized_email) > 320:
        print("A valid email address is required.", file=sys.stderr)
        return 2

    password = getpass.getpass("New Super Admin password (min 12 characters): ")
    confirmation = getpass.getpass("Confirm new password: ")
    if password != confirmation:
        print("Passwords do not match.", file=sys.stderr)
        return 2
    try:
        password_hash = hash_password(password)
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 2

    with SessionLocal() as db:
        # Serialize administrative recovery and lock the exact target account.
        db.execute(text("SELECT pg_advisory_xact_lock(731904221)"))
        user = db.scalar(
            select(User).where(
                User.id == user_id,
                User.is_platform_admin.is_(True),
            ).with_for_update()
        )
        if user is None:
            print("No platform Super Admin matches the supplied user ID.", file=sys.stderr)
            return 1
        if not user.is_active:
            print("The Super Admin account is inactive; refusing to change its status.", file=sys.stderr)
            return 1
        email_owner = db.scalar(
            select(User.id).where(
                User.email == normalized_email,
                User.id != user_id,
            )
        )
        if email_owner is not None:
            print("That email address is already assigned to another user.", file=sys.stderr)
            return 1

        user.email = normalized_email
        user.password_hash = password_hash
        revoked = db.execute(
            update(RefreshSession)
            .where(
                RefreshSession.user_id == user_id,
                RefreshSession.revoked_at.is_(None),
            )
            .values(revoked_at=func.now())
        )
        db.commit()
        print(f"Super Admin credentials updated for {normalized_email}.")
        print(f"Active refresh sessions revoked: {revoked.rowcount or 0}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    subparsers = parser.add_subparsers(dest="command", required=True)
    bootstrap = subparsers.add_parser("create-super-admin")
    bootstrap.add_argument("--email", required=True)
    bootstrap.add_argument("--name", required=True)
    recovery = subparsers.add_parser("reset-super-admin")
    recovery.add_argument("--user-id", required=True, type=uuid.UUID)
    args = parser.parse_args()
    if args.command == "create-super-admin":
        return create_super_admin(args.email, args.name)
    if args.command == "reset-super-admin":
        email = input("New Super Admin login email: ").strip()
        return reset_super_admin(args.user_id, email)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
