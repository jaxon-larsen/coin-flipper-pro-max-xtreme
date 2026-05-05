# Coin Flipper Pro Max XTreme

React + Vite frontend with a FastAPI backend for authenticated coin-flipping progression.

## Stack

- Frontend: React 19 + TypeScript + Vite
- Backend: FastAPI
- Database: Postgres via SQLAlchemy Core
- Hosting target: Vercel Hobby + Supabase Postgres Free

## Environment

Set these before running the backend:

```env
DATABASE_URL=postgresql+psycopg://...
SESSION_SECRET=replace-me
COOKIE_SECURE=false
APP_BASE_URL=http://localhost:5173
ALLOWED_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
```

Notes:

- `DATABASE_URL` is required.
- `COOKIE_SECURE` must be `true` in production.
- The backend creates its schema automatically on startup for a fresh database.

## Local Setup

Install dependencies:

```bash
npm install
npm --prefix frontend install
pip install -r requirements.txt
```

Run the app locally:

```bash
npm run dev
```

This starts:

- FastAPI backend on `http://127.0.0.1:8000`
- Vite frontend on `http://localhost:5173`

## Deployment

The repo is configured for Vercel:

- `api/index.py` exports the FastAPI app for Vercel Functions
- `vercel.json` builds `frontend/dist` and rewrites `/api/*` to the Python function
- Frontend API calls remain relative to `/api`

Recommended deployment flow:

1. Create a Postgres database.
2. Set `DATABASE_URL`, `SESSION_SECRET`, `APP_BASE_URL`, `ALLOWED_ORIGINS`, and `COOKIE_SECURE=true`.
3. Deploy the repo to Vercel.
4. Let the backend create the schema on first startup.

## Main API Routes

- `POST /api/signup`
- `POST /api/login`
- `POST /api/logout`
- `GET /api/player/stats`
- `POST /api/player/purchase`
- `POST /api/player/probability`
- `GET /api/shop-config`
- `GET /api/flip`
- `GET /api/health`
