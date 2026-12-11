# RestaurantOS (backend core)

## Windows PowerShell (from the RestaurantOS folder)
    py -m venv .venv
    .\.venv\Scripts\python -m pip install -r backend\requirements.txt
    $env:JWT_SECRET = [guid]::NewGuid().ToString() + [guid]::NewGuid().ToString()
    .\.venv\Scripts\python -m pytest tests
    .\.venv\Scripts\python -m uvicorn app.main:app --app-dir backend --reload

API docs: http://127.0.0.1:8000/docs

## Done
Owner registration, login, staff roles, tables, public booking requests, status lookup,
manual approve/reject/cancel/complete/no-show, tenant isolation, overlap prevention.

## Not done
Frontend, customer accounts, super admin, refresh tokens, logout, password reset, email verification,
rate limiting, restaurant settings, rescheduling, walk-ins, table editing/combining, calendar,
customers, reports, notifications, subscriptions, payments, Alembic,  PWA.
Concurrency is tested on SQLite only, not PostgreSQL.

## Web app (added; needs Node.js 20+)
Keep the API running, then in a second PowerShell window:

    cd frontend
    npm install
    npm run dev

Open http://localhost:5173 (restaurant sign-in at /staff). This replaces "Frontend" under Not done;
the customer, admin and report screens are still missing.

## Channels and hosting (not yet tested against real providers)
Host without containers, on a server with Python and Node.js, behind HTTPS. Set the variables from
.env.example as environment variables (DATABASE_URL too, if using PostgreSQL), then run:

    cd frontend; npm install; npm run build; cd ..
    pip install -r backend/requirements.txt
    uvicorn app.serve:app --app-dir backend --host 0.0.0.0 --port 8000
Set these callback URLs (PUBLIC_URL first):
- WhatsApp, Messenger, Instagram (Meta developer app): /api/hooks/meta
- SMS (Africa's Talking): /api/hooks/sms/WEBHOOK_SECRET
- Voice (Africa's Talking): /api/hooks/voice/WEBHOOK_SECRET

Limits: one restaurant per deployment for channels; voice is a keypad menu, not spoken conversation;
no hand-over to staff in chat, missed-call call-back, or WhatsApp message templates (so updates sent
more than 24 hours after the customer's last message will not arrive); no rate limiting.

## Admin page
Before starting the API: `$env:ADMIN_KEY = [guid]::NewGuid().ToString(); $env:ADMIN_KEY` (note the printed key), then open /admin.
"Paid until" is a record you type in; it does not take payments or suspend anyone automatically.
