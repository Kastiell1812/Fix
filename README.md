# TaskPay

TaskPay is a Polish/English rewards site. Users complete social-media tasks, upload screenshot proof, earn points (1 point = 1 PLN), and request BLIK payouts. Users can create paid tasks with points or BLIK. Staff roles include tester, influencer, admin, and owner.

The production site is **https://task-pay.eu** (also **https://www.task-pay.eu**).

## Architecture

| Layer | Hosting | Notes |
| --- | --- | --- |
| Frontend | home.pl shared hosting | Static Create React App build |
| Backend | Render free tier (or similar) | FastAPI, listens on `$PORT` |
| Database | MongoDB Atlas M0 | `mongodb+srv://...` via `MONGO_URL` |

Authentication is standalone email + password. The API accepts an HTTP-only session cookie and `Authorization: Bearer <session_token>`. Login and register return `session_token` so phones stay signed in when the browser blocks cross-site cookies. The old Emergent Google OAuth endpoints are removed because they only worked inside Emergent.

## Local development

### Backend

```bash
cd backend
cp .env.example .env
# For local MongoDB you can use:
# MONGO_URL=mongodb://localhost:27017
# COOKIE_SECURE=false
# COOKIE_SAMESITE=lax
# ALLOW_SEED=true
pip install -r requirements.txt
uvicorn server:app --reload --host 0.0.0.0 --port 8000
```

Health check: [http://localhost:8000/health](http://localhost:8000/health)

### Frontend

```bash
cd frontend
cp .env.example .env
# REACT_APP_BACKEND_URL=http://localhost:8000
yarn install
yarn start
```

## Deploy the backend on Render

1. Create a MongoDB Atlas M0 cluster, a database user, and allow network access from anywhere (`0.0.0.0/0`) so Render can connect.
2. Copy the Atlas URI (`mongodb+srv://...`).
3. In Render, create a Blueprint from this repo (it reads `render.yaml`) or a Python Web Service:
   - Root directory: `backend`
   - Build command: `pip install -r requirements.txt`
   - Start command: `uvicorn server:app --host 0.0.0.0 --port $PORT`
   - Health check path: `/health`
4. Set environment variables:

```
MONGO_URL=mongodb+srv://USER:PASSWORD@CLUSTER.mongodb.net/?retryWrites=true&w=majority
DB_NAME=taskpay
CORS_ORIGINS=https://task-pay.eu,https://www.task-pay.eu
COOKIE_SECURE=true
COOKIE_SAMESITE=none
ADMIN_EMAIL=your-admin@email
ADMIN_PASSWORD=choose-a-strong-password
ALLOW_SEED=false
```

5. After the first deploy, open `https://YOUR-SERVICE.onrender.com/health` and confirm `{"status":"ok"}`.
6. Log in on the site with `ADMIN_EMAIL` / `ADMIN_PASSWORD`. Change the password after launch if you used a temporary one.

Render free services sleep after idle time. The first request after sleep can take about a minute.

Screenshots are stored in MongoDB so they survive Render restarts. Atlas M0 has a 512 MB storage limit.

## Deploy the frontend on home.pl

1. Point `task-pay.eu` and `www.task-pay.eu` at the home.pl hosting account and enable SSL.
2. Build the static files with the live backend URL:

```bash
cd frontend
echo "REACT_APP_BACKEND_URL=https://YOUR-SERVICE.onrender.com" > .env.production.local
yarn install
yarn build
```

3. Upload **the contents** of `frontend/build/` to the domain document root (`public_html` or the folder assigned to `task-pay.eu`). Include the hidden `.htaccess` file.
4. `.htaccess` does three things:
   - redirects HTTP to HTTPS
   - redirects `www.task-pay.eu` to `https://task-pay.eu`
   - sends React Router paths such as `/dashboard` to `index.html`

`REACT_APP_BACKEND_URL` is baked in at build time. Rebuild and re-upload after changing the backend URL.

## Environment variables

See `backend/.env.example` and `frontend/.env.example`. Never commit real `.env` files or Atlas passwords.

## What you still need to fill in

- MongoDB Atlas `MONGO_URL` and `DB_NAME`
- Render service URL, then rebuild the frontend with that URL
- `ADMIN_EMAIL` and `ADMIN_PASSWORD`
- Confirm `CORS_ORIGINS=https://task-pay.eu,https://www.task-pay.eu`
