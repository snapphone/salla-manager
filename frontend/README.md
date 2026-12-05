# Salla Manager Dashboard

The dashboard is a Next.js App Router application using TypeScript, Tailwind CSS v4, and shadcn/ui-compatible components.

## Local development

Requirements: Node.js 20.9+ (Node 22 LTS recommended) and npm.

```bash
cd frontend
cp .env.example .env.local
npm install
npm run dev
```

Open http://localhost:3000. For local development, set `NEXT_PUBLIC_API_BASE_URL` in `.env.local` to the API base URL reachable by the browser, for example `http://localhost:18088/api/v1`.

Never place API keys, OAuth secrets, or Salla tokens in frontend environment variables.

## Production with Docker Compose

The production image uses a multi-stage Docker build and Next.js standalone output. The frontend is published only on the VPS loopback interface at `127.0.0.1:3001`; Nginx should proxy dashboard routes to this port and `/api/v1/` to the FastAPI service at `127.0.0.1:18088`.

The public API base is compiled into the frontend image as `/api/v1`, keeping browser requests same-origin and allowing the backend HttpOnly refresh cookie to work without cross-origin configuration.

From the repository root:

```bash
docker compose build frontend
docker compose up -d --no-deps frontend
docker compose ps frontend
docker compose logs --tail=100 frontend
```

For subsequent frontend code changes, pull or update the `dev` branch and run:

```bash
docker compose up -d --build --no-deps frontend
```

This rebuilds and replaces only the frontend container. It does not recreate PostgreSQL, API, or worker containers. Do not use `docker compose down` as part of routine frontend deployment.

## Authentication design

- Staff login uses `POST /auth/login`.
- The refresh token remains in the backend's HttpOnly cookie.
- Access JWT is held only in React memory and is not written to localStorage/sessionStorage.
- A single-flight refresh request prevents parallel 401 responses from rotating the same refresh cookie concurrently.
- Every store-scoped page calls the protected backend API; frontend visibility is not an authorization boundary.

## API routing and security

Keep the dashboard and API on the same origin. Configure Nginx so `/api/v1/` proxies to FastAPI and all other dashboard paths proxy to `127.0.0.1:3001`. Do not expose the frontend or API host ports publicly; both Compose port bindings use loopback.

Never use wildcard CORS origins with credentialed cookies. Never put API keys, OAuth secrets, or Salla tokens in frontend environment variables.

## Current dashboard scope

Implemented: staff login/session refresh, protected responsive navigation, store portfolio and registration, product/inventory/order/customer tables with filtering and pagination, store sync queue and job status, staff creation/role/store assignment, custom role permission matrix, audit activity, store settings JSON editor, and store-scoped analytics with currency-separated order totals.

Analytics uses only persisted backend records and does not combine values across currencies. The sync action queues work; the dedicated Compose worker service must be running to process queued jobs.
