# Coin Flipper Pro Max XTreme

Welcome to the next generation of coin flipping software. WARNING: Flipping physical coins will become dull after experiencing this.

- Frontend: React 19 + TypeScript + Vite
- Backend: FastAPI + SQLite

## Quick Start

### 1) Install dependencies

From the project root:

```bash
npm install
npm --prefix frontend install
pip install -r requirements.txt
```

### 2) Configure environment

Create `backend/.env` with the values your local setup needs.

Required:

```env
GMAIL_APP_PASSWORD=your_app_password
```

Optional:

```env
FRONTEND_BASE_URL=http://localhost:5173
COOKIE_SECURE=false
```

`GMAIL_APP_PASSWORD` is used for both login OTP emails and password reset emails.

### 3) Run everything

From the project root:

```bash
npm run dev
```

This starts:

- FastAPI backend on `http://127.0.0.1:8000`
- Vite frontend on `http://localhost:5173`

## Project Structure

### Root

- `package.json`: Runs frontend and backend together during development
- `requirements.txt`: Python backend dependencies
- `.gitignore`: Ignores local dependencies, database files, env files, and build output
- `README.md`: Project overview and setup

### Backend

- `backend/main.py`: FastAPI entrypoint, startup initialization, auth routes, player routes, shop routes, and flip route
- `backend/database.py`: SQLite connection helpers and schema/bootstrap functions
- `backend/User_Services.py`: User creation, lookup, login, and stats helpers
- `backend/Auth_Services.py`: Session management, lockouts, and password reset token helpers
- `backend/Game_Services.py`: Upgrade rules, progression building, purchases, and flip result application
- `backend/anticheatService.py`: Flip rate limiting based on coin count and animation speed
- `backend/FactorAuth.py`: Sends one-time login verification codes by email
- `backend/hash.py`: Native hashing/password-validation bindings used by the backend
- `backend/libhash/`: Native hashing library sources and compiled binaries
- `backend/libpass/`: Native input-cleaning and password-validation sources and compiled binaries
- `backend/test_user_services.py`: User service tests
- `backend/test_auth_services.py`: Auth service tests

### Frontend

- `frontend/src/main.tsx`: React bootstrap
- `frontend/src/App.tsx`: Application routes
- `frontend/src/pages/CoinFlipper.tsx`: Main game UI, guest progression, shop, slider, and flip flow
- `frontend/src/pages/Login.tsx`: Login and OTP verification UI
- `frontend/src/pages/SignUp.tsx`: Signup form and security-question collection
- `frontend/src/pages/ForgotPassword.tsx`: Password reset request page
- `frontend/src/pages/ResetPassword.tsx`: Password reset form and security-question challenge
- `frontend/src/services/gameApi.ts`: Shared frontend API helpers
- `frontend/src/styles/index.css`: Global styles
- `frontend/src/assets/`: Images and animations used by the UI
- `frontend/vite.config.ts`: Vite configuration and dev proxy behavior

## Main API Routes

- `POST /api/signup`: Create an account
- `POST /api/login`: Validate credentials and send OTP
- `POST /api/verify-otp`: Complete login and create a session
- `POST /api/logout`: Clear the current session
- `POST /api/forgot-password`: Start password reset by email
- `GET /api/reset-password/question`: Fetch the security question for a reset token
- `POST /api/reset-password`: Reset the password
- `GET /api/player/stats`: Fetch authenticated player progression
- `POST /api/player/purchase`: Buy a shop item
- `POST /api/player/probability`: Save the selected heads probability
- `GET /api/shop-config`: Fetch shop metadata
- `GET /api/flip`: Perform one or more coin flips

## Xtreme Security

This application uses several concrete security controls across authentication, session handling, recovery, and gameplay integrity.

### Authentication and Account Protection

- Password policy enforcement: passwords are validated by the backend before account creation or reset
- Failed-login lockout: accounts are locked after `5` failed password attempts for `10` minutes
- Email OTP: successful password login still requires a one-time email verification code before a session is created
- Fail-closed MFA behavior: if the OTP email cannot be sent, the login request is rejected instead of falling back to password-only access
- OTP expiration: login OTP codes expire after `120` seconds

### Sessions and Cookies

- Server-side sessions: authenticated access depends on session data stored in the backend, not on trusting the client
- `HttpOnly` session cookies: the browser stores the session token in a cookie that is not readable by frontend JavaScript
- Session expiration: sessions expire after `1` hour
- Logout invalidation: logging out clears the stored session token
- Password reset invalidation: resetting a password also clears any active session for that user
- Cookie security settings: the app uses `SameSite=Lax`, and `Secure` can be enabled with `COOKIE_SECURE=true` for HTTPS deployments

### Password Reset and Recovery

- Generic recovery messaging: forgot-password responses do not confirm whether an email address exists
- Email-only reset link delivery: reset links are sent by email and are not returned in the API response
- Reset token expiration: password reset tokens expire after `15` minutes
- Security-question verification: a valid reset token must be paired with the correct security-question answer before a password can be changed
- Unique security questions: signup requires exactly `3` non-empty, non-duplicate security questions

### Credential and Secret Handling

- Hashed passwords: account passwords are stored as hashes with per-password salt generation
- Salted security-answer storage: newer security-question answers are stored using salted password hashing instead of a simple deterministic hash
- Compatibility fallback: older stored security answers can still be verified, which helps existing data continue to work after the hardening update
- Input normalization: usernames and security answers are cleaned and normalized before storage or comparison

### Rate Limiting and Abuse Prevention

- Auth rate limiting: login, signup, forgot-password, OTP verification, and reset-password routes are rate-limited in memory
- Dual-bucket auth throttling: auth routes are limited both by client IP and by the submitted user identifier
- Current auth limits: `10` requests per IP and `5` requests per user identifier within a `60` second window
- Flip anti-abuse controls: coin-flip requests are checked against a server-side rate limit that scales with owned coins and animation speed
- Flip history tracking: the backend records flip usage and uses recent history to enforce per-minute limits

### Server Authority and Data Integrity

- Backend-enforced purchases: item costs, upgrade caps, owned-coin changes, and currency deductions are enforced on the server
- Backend-enforced probability bounds: the selected heads chance must stay within the slider range unlocked by the user's upgrades
- Upgrade cap enforcement: probability range and animation speed upgrades stop working once they are fully unlocked
- Server-side outcome generation: authenticated flip outcomes are generated on the backend, not accepted from the client
- Typed request validation: FastAPI and Pydantic validate incoming request shapes for auth, purchases, probability changes, and reset flows

### Security Design Principles Used

- Defense in depth: multiple checks protect each sensitive flow instead of relying on a single barrier
- Least exposure: secrets are kept out of browser-visible storage and out of reset API responses
- Fail secure defaults: auth flows reject unsafe fallback paths when required security steps fail
- Principle of server authority: game state, progression, and protected account actions are decided by backend logic rather than client input

## Notes

- The backend stores local development data in `backend/coin_flip_db.db`
- Guest progress is intentionally stored in browser local storage
- Some security-sensitive features depend on valid mail credentials in `backend/.env`
