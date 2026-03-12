# Coin Flipper Pro Max XTreme

Simple full-stack coin flip app:

- Frontend: TypeScript React + Vite
- Backend: Python FastAPI

## Quick Start

### 1) Install dependencies

From the project root:

```bash
npm install
npm --prefix frontend install
pip install -r requirements.txt
```

### 2) Run everything (recommended)

From the project root:

```bash
npm run dev
```

This starts:

- FastAPI backend on http://127.0.0.1:8000
- Vite frontend on http://localhost:5173

## Project Map

### Root

- package.json: Orchestrates full-stack development commands (runs backend + frontend together).
- .gitignore: Ignores dependencies, build output, local DB files, and local environment artifacts.
- requirements.txt: Python dependencies for the backend.

### Backend

- backend/main.py: FastAPI app entrypoint. CORS setup, startup DB initialization, and API routes (including /api/flip).
- backend/database.py: SQLite connection helpers and database/table creation.
- backend/User_Services.py: User-related DB service functions (signup/login helpers in progress).
- backend/Auth_Services.py: Auth service scaffolding (currently minimal).
- backend/Game_Services.py: Game/stat service scaffolding.
- backend/models.py: Reserved for data models (currently empty).

### Frontend

- frontend/package.json: Frontend dependencies and scripts.
- frontend/vite.config.ts: Vite config with dev proxy (/api -> backend).
- frontend/src/main.tsx: React app bootstrap.
- frontend/src/App.tsx: App routes.
- frontend/src/pages/CoinFlipper.tsx: Coin flip UI, calls backend /api/flip, and displays Heads/Tails images.
- frontend/src/pages/Login.tsx: Login page UI and login API request.
- frontend/src/pages/SignUp.tsx: Signup page UI and signup API request.
- frontend/src/assets/: Static images used by the UI.
