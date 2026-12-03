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

Open http://localhost:3000. The default API URL is http://localhost:18088/api/v1; keep the same hostname (localhost) on both sides so the development refresh cookie remains same-site.

For another API host, set `NEXT_PUBLIC_API_BASE_URL` in `.env.local`. Never place API keys, OAuth secrets, or Salla tokens in frontend environment variables.

## Authentication design

- Staff login uses `POST /auth/login`.
- The refresh token remains in the backend's HttpOnly cookie.
- Access JWT is held only in React memory and is not written to localStorage/sessionStorage.
- A single-flight refresh request prevents parallel 401 responses from rotating the same refresh cookie concurrently.
- Every store-scoped page calls the protected backend API; frontend visibility is not an authorization boundary.

## API CORS

The FastAPI service defaults to local origins `http://localhost:3000` and `http://127.0.0.1:3000`. For a deployed dashboard on another origin, set `CORS_ORIGINS` in the API environment to a JSON array of exact origins, for example:

```dotenv
CORS_ORIGINS=["https://dashboard.example.com"]
```

Do not use a wildcard origin with credentialed cookies. Keep the dashboard and API on the same site when possible so the HttpOnly refresh cookie can be sent with credentialed requests.

## Current dashboard scope

Implemented: staff login/session refresh, protected responsive navigation, store portfolio and registration, product/inventory/order/customer tables with filtering and pagination, store sync queue and job status, staff creation/role/store assignment, custom role permission matrix, audit activity, store settings JSON editor, and store-scoped analytics with currency-separated order totals.

Analytics uses only persisted backend records and does not combine values across currencies. The sync action queues work; the dedicated Compose worker service must be running to process queued jobs.
