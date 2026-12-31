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

## Email notifications for new tasks

Registered users can opt in from **Profile → Powiadomienia e-mail o nowych zadaniach**. Existing accounts stay opted **out** until they turn the toggle on, because the site never collected this consent before. New accounts are also opted out by default.

Admins can send a Polish email about a task with **Powiadom użytkowników**. The optional setting **Automatycznie powiadamiaj o nowych zadaniach** is off by default. Every message includes a one-click unsubscribe link that works without logging in.

The backend sends mail through [Brevo](https://www.brevo.com/) (free plan: about 300 emails per day). The provider is isolated in `backend/mailer.py`, so it can be swapped later.

### Brevo and Render setup

1. Create a free account at [https://www.brevo.com](https://www.brevo.com).
2. Verify a sender address (Brevo → Senders). Use an address you control, for example `noreply@task-pay.eu`.
3. Create an API key: [https://app.brevo.com/settings/keys/api](https://app.brevo.com/settings/keys/api). Copy the key once; Brevo will not show it again.
4. In Render, open the `taskpay-api` service → **Environment** and set:

```
MAIL_PROVIDER=brevo
BREVO_API_KEY=your-brevo-api-key
MAIL_FROM_EMAIL=noreply@task-pay.eu
MAIL_FROM_NAME=TaskPay
MAIL_DAILY_LIMIT=300
SITE_URL=https://task-pay.eu
PUBLIC_API_URL=https://taskpay-api-c351.onrender.com
UNSUBSCRIBE_SECRET=choose-a-long-random-string
```

5. Redeploy the backend after saving the variables.
6. Rebuild and re-upload the frontend so the profile toggle, admin button, and `/unsubscribe` page are live.

If `BREVO_API_KEY` or `MAIL_FROM_EMAIL` is missing, creating tasks still works. The notify button returns a clear admin error instead of crashing the API.

`MAIL_DAILY_LIMIT` should stay at or below the Brevo plan limit. The backend sends in batches, stops when the daily limit is hit, and reports how many messages were sent, failed, or skipped.

## Telegram admin notifications

The backend can send private Telegram messages to the site owner when:

- a new user registers
- a user submits a task completion
- a user requests a BLIK payout
- a user creates a task
- a user writes to support

Set these on the Render `taskpay-api` service:

```
TELEGRAM_BOT_TOKEN=your-bot-token
TELEGRAM_ADMIN_CHAT_ID=8730244443
```

`TELEGRAM_ADMIN_CHAT_ID` is optional and defaults to `8730244443`. If `TELEGRAM_BOT_TOKEN` is missing, the API keeps working and skips Telegram.

Messages are short Ukrainian text with the event details only. They contain no links, URLs, or link previews.

The same bot is used by other automations through a webhook. This backend only calls `sendMessage`. It never sets or deletes a webhook, never polls `getUpdates`, and never sends inline buttons.

## What you still need to fill in

- MongoDB Atlas `MONGO_URL` and `DB_NAME`
- Render service URL, then rebuild the frontend with that URL
- `ADMIN_EMAIL` and `ADMIN_PASSWORD`
- Confirm `CORS_ORIGINS=https://task-pay.eu,https://www.task-pay.eu`
- Brevo `BREVO_API_KEY`, `MAIL_FROM_EMAIL`, and `MAIL_FROM_NAME` if you want task emails
- `TELEGRAM_BOT_TOKEN` if you want admin alerts in Telegram
