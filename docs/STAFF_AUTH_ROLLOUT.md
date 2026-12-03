# Staff authentication rollout

The dev branch now contains staff authentication and RBAC, store management, store-scoped catalog/inventory/orders/customers, durable Salla synchronization, webhook-triggered sync jobs, audit logs, analytics, and the initial Next.js dashboard. It is not enabled for use until the API image is rebuilt, the JWT secret is configured, and the pending migration is applied.

## Security model

- Staff passwords are hashed with Argon2id through `pwdlib`.
- Access tokens are signed JWTs with a 15-minute default lifetime.
- Refresh tokens are random opaque values. Only SHA-256 hashes are stored in PostgreSQL.
- Refresh tokens rotate on every successful refresh. Reuse of a revoked token revokes the user's active refresh sessions.
- The refresh token is delivered in an HttpOnly cookie scoped to `/api/v1/auth`; it is not included in JSON.
- The API-key dependency remains dedicated to trusted service integrations such as n8n. It does not authenticate staff.
- No public registration endpoint is provided.
- `is_platform_admin` identifies Super Admin. Other users remain subject to store assignments and RBAC permissions.

## Required environment setting

Generate a dedicated JWT signing secret on the server. Do not reuse `API_KEY` or `OAUTH_ENCRYPTION_KEY`.

Run from the project directory. This command appends a key only if one is not already configured, does not print the secret, and restores restrictive file permissions:

```bash
cd /docker_apps/salla-manager || exit 1
python3 - <<'PY'
from pathlib import Path
import secrets

env_file = Path(".env")
if not env_file.is_file():
    raise SystemExit("Missing .env; refusing to create or replace it.")
lines = env_file.read_text().splitlines()
if any(line.partition("=")[0].strip() == "JWT_SECRET_KEY" for line in lines):
    print("JWT_SECRET_KEY already exists; leaving it unchanged.")
else:
    with env_file.open("a") as handle:
        handle.write("\nJWT_SECRET_KEY=" + secrets.token_urlsafe(48) + "\n")
    print("JWT_SECRET_KEY added; value was not displayed.")
env_file.chmod(0o600)
PY
```

Keep this key stable. Rotating it invalidates all existing access tokens. The refresh sessions remain stored, but users will need to log in again if access-token verification uses the new key.

Optional settings and defaults:

| Setting | Default |
|---|---:|
| `JWT_ISSUER` | `salla-manager` |
| `JWT_AUDIENCE` | `salla-manager-dashboard` |
| `ACCESS_TOKEN_MINUTES` | `15` |
| `REFRESH_TOKEN_DAYS` | `14` |
| `CORS_ORIGINS` | `http://localhost:3000`, `http://127.0.0.1:3000` |

## One-time database migration

The migration chain creates `refresh_sessions`, adds `created_at` to `audit_logs`, creates store-scoped products, variants, inventory, inventory movements, customers, orders, and order items, adds the idempotent `webhook_events` inbox, creates store-scoped `sync_jobs` and `sync_logs` tables, records per-store granted OAuth scopes, represents unlimited stock explicitly, and adds an idempotent Salla order-item key. It does not delete or reset existing user, store, currency, OAuth, or audit data.

Before applying it, create and verify a fresh PostgreSQL backup using the established backup procedure. Then, after the new image is built and the API container is running the new code:

```bash
cd /docker_apps/salla-manager || exit 1
docker compose exec -T api python -m alembic current
docker compose exec -T api python -m alembic upgrade head
docker compose exec -T api python -m alembic current
docker compose exec -T api python -m alembic check
```

Expected starting revision for this upgrade: `3e9a7c1d5b82`. Expected final revision after upgrade: `5d8c2a91f6b4`. If the starting revision differs, stop and inspect the migration history before applying anything. The upgrade is additive.

## Create the first Super Admin

After the migration and API image update:

```bash
docker compose exec api python -m app.cli create-super-admin \
  --email admin@example.com \
  --name "Platform Administrator"
```

The password is requested interactively and is never passed as a command-line argument. It must be at least 12 characters. The command refuses to create another platform Super Admin and uses a PostgreSQL transaction-level advisory lock to serialize concurrent bootstrap attempts.

## Staff API endpoints

| Method | Path | Purpose |
|---|---|---|
| POST | `/api/v1/auth/login` | Verify email/password; returns access JWT and sets refresh cookie |
| POST | `/api/v1/auth/refresh` | Rotate refresh cookie and issue a new access JWT |
| POST | `/api/v1/auth/logout` | Revoke current refresh session and clear cookie |
| GET | `/api/v1/auth/me` | Return the current staff account; requires Bearer access JWT |

The frontend must send cookies for refresh/logout requests (`credentials: "include"`) and must keep access tokens in memory rather than localStorage. The API is expected to be used over HTTPS in production.

## Validation checklist

- `python -m compileall -q app`
- Confirm OpenAPI lists all four staff auth routes.
- Confirm missing/invalid credentials return 401 and inactive accounts cannot log in.
- Confirm login sets an HttpOnly refresh cookie and never returns the refresh token in JSON.
- Confirm refresh rotates the token; the previous token cannot be reused.
- Confirm logout revokes the refresh session.
- Confirm n8n's existing API-key status and agent-ping endpoints still work.
- Confirm the migration head and `alembic check` are clean.
- Confirm Super Admin creation is one-time and does not grant platform-admin status to ordinary Admin role users.

Do not deploy this branch until these checks pass. Rate limiting, password reset/change flows, and session/device management UI remain follow-up security work.


## Store, team, and audit APIs

Staff and store-management routes require a Bearer access token. The Salla webhook endpoint uses HMAC signature verification, and existing service-to-service routes retain API-key authentication. Team administration uses team.read and team.manage permissions; Super Admin bypasses these checks. Store Managers must provide a store_id when listing staff, and the results are restricted to staff assigned to that store.

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/v1/team` | List staff (team.read) |
| POST | `/api/v1/team` | Create staff (team.manage) |
| PATCH | `/api/v1/team/{user_id}` | Update staff profile or active status |
| POST | `/api/v1/team/{user_id}/password` | Reset staff password and revoke refresh sessions |
| GET | `/api/v1/team/roles` | List roles |
| GET | `/api/v1/team/permissions` | List assignable permissions |
| POST | `/api/v1/team/roles` | Create a custom role |
| PATCH | `/api/v1/team/roles/{role_id}` | Update a role; built-in role names are protected |
| PUT | `/api/v1/team/{user_id}/roles` | Assign role |
| DELETE | `/api/v1/team/{user_id}/roles/{role_id}` | Revoke role |
| PUT | `/api/v1/team/{user_id}/stores` | Grant store access |
| DELETE | `/api/v1/team/{user_id}/stores/{store_id}` | Revoke store access |
| GET | `/api/v1/team/{user_id}/access` | Inspect role and store assignments |
| GET | `/api/v1/team/roles/{role_id}/permissions` | List role permissions |
| PUT | `/api/v1/team/roles/{role_id}/permissions` | Replace role permissions |
| GET | `/api/v1/stores` | List active stores visible to the caller |
| POST | `/api/v1/stores` | Create store (stores.manage; creator receives access) |
| GET | `/api/v1/stores/{store_id}` | Read assigned store |
| GET | `/api/v1/stores/{store_id}/connection` | Read safe Salla connection status and token expiry |
| PATCH | `/api/v1/stores/{store_id}` | Update store with stores.manage |
| GET | `/api/v1/stores/{store_id}/settings` | Read store settings |
| PUT | `/api/v1/stores/{store_id}/settings/{key}` | Upsert a setting with settings.manage |
| GET | `/api/v1/audit-logs` | Paginated audit events, restricted to assigned stores |
| GET | `/api/v1/stores/{store_id}/products` | Search products and variants |
| GET | `/api/v1/stores/{store_id}/inventory` | Read stock and available quantities |
| GET | `/api/v1/stores/{store_id}/inventory/movements` | Read stock movement history |
| GET | `/api/v1/stores/{store_id}/orders` | List orders |
| GET | `/api/v1/stores/{store_id}/orders/{order_id}` | Read order and item snapshots |
| GET | `/api/v1/stores/{store_id}/customers` | Search customers |
| POST | `/api/v1/webhooks/salla` | Verify Salla signature, process app lifecycle events, and queue store syncs |
| POST | `/api/v1/stores/{store_id}/sync-jobs` | Queue products, inventory, customers, orders, or full sync |
| GET | `/api/v1/stores/{store_id}/sync-jobs` | List sync jobs |
| GET | `/api/v1/stores/{store_id}/sync-jobs/{job_id}` | Read sync job and logs |
| GET | `/api/v1/webhooks/events` | Inspect sanitized webhook event statuses (team.manage) |
| GET | `/api/v1/analytics/summary` | Store-isolated operational metrics; currency totals remain separate |

Store-specific endpoints enforce both permission and store assignment in the backend. Unauthorized store IDs return 404 to avoid disclosing other stores. Store records are deactivated rather than hard-deleted so historical references remain intact.

## VPS validation after pulling dev

No CI workflow is used for this project. The maintainer pulls dev and runs validation on the VPS. Do not run these steps against production until the normal backup is created and verified. The VPS already reported revision `3e9a7c1d5b82`; for the new sync migration, that is the expected starting point.

~~~bash
cd /docker_apps/salla-manager || exit 1
git switch dev
git pull --ff-only origin dev
git status --short --branch
docker compose build api worker
~~~

After reviewing the build output, recreate only the API service:

~~~bash
docker compose up -d --no-deps api
docker compose ps api postgres
docker compose logs --tail=100 api
~~~

Run compile and migration-head checks inside the API container:

~~~bash
docker compose exec -T api python -m compileall -q app
docker compose exec -T api python -m alembic heads
docker compose exec -T api python -m alembic current
~~~

Run tests in the isolated test image (pytest is intentionally not installed in the production API image):

~~~bash
docker build -f backend/Dockerfile.test -t salla-manager-api-test backend
docker run --rm salla-manager-api-test
~~~

Before migration, verify the current revision is 3e9a7c1d5b82, make and validate a fresh PostgreSQL backup, then apply the additive migrations:

~~~bash
docker compose exec -T api python -m alembic upgrade head
docker compose exec -T api python -m alembic current
docker compose exec -T api python -m alembic check
~~~

Expected final revision: 5d8c2a91f6b4. Only after the migration succeeds, start the isolated sync worker:

~~~bash
docker compose up -d --no-deps worker
docker compose ps api postgres worker
docker compose logs --tail=100 worker
~~~

Stop if any command fails; do not reset the database or remove Docker volumes.

## Current implementation boundaries

- Production Salla Easy Mode authorization webhook, encrypted token persistence, and serialized refresh-token rotation are implemented. Custom Mode callbacks are intentionally not used.
- Durable sync jobs, retries, sync logs, and paginated Salla-to-local synchronization for products, inventory quantities, customers, and order summaries are implemented. The worker runs as a dedicated Compose service (`worker`) isolated from the public API and shares only the private database network.
- Rate limiting, password recovery/change, and session/device management remain follow-up security work.
- Do not expose encrypted OAuth credentials or raw access/refresh tokens through API response schemas or logs.
- Do not run GitHub Actions/CI; VPS pull-and-test is the agreed validation workflow.


## Catalog and sales data model

The additive data migration creates the following store-owned tables:

- products and product_variants, with Salla IDs unique within each store
- inventory and inventory_movements, with movement history retained
- customers, with Salla customer IDs unique within each store
- orders and order_items, preserving item name/SKU/price snapshots

Composite foreign keys enforce same-store ownership between products and variants, variants and inventory, customers and orders, orders and order items, and variants and order items/movements. The API currently exposes read endpoints for synchronized operational data. Mutations that must also be reflected back to Salla are intentionally deferred until the Salla API client and connection lifecycle are implemented.

The store operations APIs are read-only for catalog, inventory, orders, and customers. No local-only stock adjustment endpoint is exposed, because that could make the dashboard disagree with Salla.



## Salla OAuth Easy Mode setup

Production integrations must use Salla Easy Mode. Salla's current documentation states Custom Mode is for testing and Easy Mode is required for published apps. Easy Mode delivers the app.store.authorize event to the configured webhook, including the merchant ID, access token, refresh token, scope, and absolute Unix expiry timestamp.

Configure these variables in the VPS .env file (never commit values):

- SALLA_WEBHOOK_SECRET: the current webhook signing secret from the Salla Partners Portal
- SALLA_WEBHOOK_SECRET_PREVIOUS: optional previous secret during a planned signing-secret rotation; remove it after all senders use the new secret
- SALLA_CLIENT_ID: the Salla Partner App client ID, used for refresh-token grants
- SALLA_CLIENT_SECRET: the Salla Partner App client secret, used for refresh-token grants

Keep the existing OAUTH_ENCRYPTION_KEY configured. All Salla access and refresh tokens are encrypted with AES-256-GCM before storage. Refresh is serialized with a PostgreSQL row lock because Salla refresh tokens are single-use and reuse can revoke the token chain.

Configure the Salla Partner App:

1. Select Easy Mode OAuth.
2. Include `offline_access`, `products.read`, and `orders.read` scopes. `customers.read` is optional; customer-list sync is skipped with a warning when that scope is not granted.
3. Set the App webhook URL to https://salla.snapphoneksa.com/api/v1/webhooks/salla.
4. Set the webhook security strategy to Signature (not Token and never None).
5. Copy the current signing secret from the Partners Portal into SALLA_WEBHOOK_SECRET on the VPS.
6. Install the app on a demo store and verify that app.store.authorize is delivered.

The receiver requires X-Salla-Security-Strategy: Signature and validates X-Salla-Signature as HMAC-SHA256 over the exact raw request body using a timing-safe comparison. It rejects missing/invalid signatures, caps request bodies at 1 MiB, deduplicates by SHA-256 of the raw body, and never stores plaintext access/refresh tokens in the webhook event payload. The authorization event creates or updates the store and Salla connection, encrypts both tokens, and then fetches merchant profile details in a background task. app.uninstalled marks the connection disconnected and deletes stored credentials while preserving store and sales history.

The authorization event queues an initial full sync after credentials are saved. Supported order, product, low-stock, and customer webhooks enqueue the corresponding store-scoped sync job; duplicate active jobs are coalesced. Webhook payload storage is allowlisted to identifiers and safe control metadata, excluding tokens and customer contact/address data. The durable worker executes the queued sync jobs. The worker uses sequential pagination, commits page-by-page, retries transient failures, and stores only sanitized progress metadata in sync_logs. Order summaries are enriched through the dedicated `GET /orders/items?order_id=...` endpoint; item totals are stored only when Salla supplies an amount, and unit values are derived from that line total and its quantity. The Salla Merchant API client uses the encrypted, serialized token refresh service.



## Durable synchronization jobs

The latest migration adds `sync_jobs` and `sync_logs`. Jobs are store-scoped, deduplicated while queued/running, claimed with PostgreSQL row locks, and retried with bounded exponential backoff. Page progress is committed independently. Logs contain counts and safe error summaries only; OAuth tokens and raw Salla responses are never written to sync logs.

Queue a job with a staff Bearer token:

```http
POST /api/v1/stores/{store_id}/sync-jobs
Content-Type: application/json

{"job_type":"all"}
```

Supported job types: `products`, `inventory`, `customers`, `orders`, and `all`. The API checks the caller's store assignment and the relevant store-scoped read permissions. Read queue status and execution logs using GET on the same path or `/{job_id}`.

The worker is a dedicated Compose service with no published ports and no dependency on the n8n network. Build and start it without recreating other services:

```bash
docker compose build api worker
docker compose up -d --no-deps api
docker compose up -d --no-deps worker
docker compose logs --tail=100 worker
```

The worker uses PostgreSQL row locks to claim jobs. Keep it to one replica until throughput and monitoring have been validated. The API service itself does not execute background sync jobs.

Current synchronization behavior:
- Products and Salla SKU variants are upserted by store + Salla ID.
- Inventory is reconciled from `GET /products/quantities`; unlimited stock is represented explicitly and numeric stock changes create inventory movement records.
- Customers are upserted by store + Salla customer ID.
- Orders are upserted from `GET /orders`; customer links, status, currency, totals, dates, and safe item name/quantity previews are stored.
- Order line snapshots are fetched from the dedicated `GET /orders/items?order_id=...` endpoint; unit price is derived from the returned line total divided by quantity, and no missing monetary values are fabricated.
- Synchronization is one-way from Salla to the dashboard. No write operation to Salla is exposed.


## Dashboard frontend and credentialed CORS

The initial Next.js 16 / React 19 / TypeScript / Tailwind CSS v4 dashboard lives in `frontend/`. It uses the App Router and shadcn/ui-compatible primitives. Staff access JWTs stay in memory; refresh tokens are sent only in the backend's HttpOnly cookie and are never written to browser storage.

The FastAPI CORS allowlist defaults to `http://localhost:3000` and `http://127.0.0.1:3000`. For a deployed dashboard on another origin, add the exact dashboard origin to the API's VPS `.env` as a JSON array:

```dotenv
CORS_ORIGINS=["https://dashboard.example.com"]
```

Do not use `*` with credentialed requests. Keep the dashboard and API on the same site where possible so the SameSite=Lax refresh cookie can be sent. The frontend base URL is configured in `frontend/.env.local` using `NEXT_PUBLIC_API_BASE_URL`; it must include `/api/v1`. Never place API keys, OAuth secrets, or Salla tokens in frontend environment variables.

Local frontend setup:

```bash
cd /docker_apps/salla-manager/frontend
cp .env.example .env.local
npm install
npm run dev
```

The frontend has not been built or typechecked in this environment. Generate and commit `frontend/package-lock.json` after running `npm install`, then validate with `npm run typecheck` and `npm run build`. Do not deploy the frontend until these checks pass.
