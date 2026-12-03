# Staff authentication rollout

This branch adds the first staff-authentication implementation. It is not enabled for use until the API image is rebuilt, the JWT secret is configured, and the refresh-session migration is applied.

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
        handle.write("\\nJWT_SECRET_KEY=" + secrets.token_urlsafe(48) + "\\n")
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

## One-time database migration

The migration creates only `refresh_sessions`; it does not alter or delete existing user, store, currency, OAuth, or audit data.

Before applying it, create and verify a fresh PostgreSQL backup using the established backup procedure. Then, after the new image is built and the API container is running the new code:

```bash
cd /docker_apps/salla-manager || exit 1
docker compose exec -T api python -m alembic current
docker compose exec -T api python -m alembic upgrade head
docker compose exec -T api python -m alembic current
docker compose exec -T api python -m alembic check
```

Expected current revision: `9b8c2d41a7f0`. Do not run the migration if the reported starting revision is not the expected Phase 2 head `f6367e9b5608`; stop and inspect the migration history first.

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

Do not deploy this branch until these checks pass. Rate limiting, password reset/change flows, session/device management UI, and full RBAC-protected business endpoints remain follow-up work.
