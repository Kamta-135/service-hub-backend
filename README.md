# Service.Hub — Backend

FastAPI service implementing:
1. **Auth** — phone + OTP login/registration, JWT access + refresh tokens, role-based authorization.
2. **Service-request lifecycle** — customer submits a request, a provider accepts it, both sides track status through to completion. Every write is now tied to the authenticated user, not a client-supplied ID.

## Run it

```bash
python -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

API docs (interactive): http://127.0.0.1:8000/docs

## Auth flow

No passwords — phone + OTP only, matching the target users (first-time
smartphone users who may not want to remember a password).

| Method | Path                | Purpose                                                    |
|--------|---------------------|-------------------------------------------------------------|
| POST   | `/auth/otp/request` | Send an OTP to a phone number (rate-limited: 3 per 10 min)  |
| POST   | `/auth/otp/verify`  | Verify the OTP → creates the user on first login (role fixed then) → returns access + refresh tokens |
| POST   | `/auth/refresh`     | Exchange a valid refresh token for a new access + refresh pair |
| GET    | `/auth/me`          | Current user, from the `Authorization: Bearer <token>` header |

**Security choices, and why:**
- OTPs are never stored in plaintext — `code_hash` is an HMAC-SHA256 of
  `phone:code`, so a DB leak doesn't expose usable codes, and a code for
  one number can't be replayed against another.
- OTP checks use `hmac.compare_digest` (constant-time) to avoid timing
  attacks on the comparison.
- OTPs expire in 5 minutes and lock out after 5 wrong attempts.
- OTP *requests* are rate-limited (3 per phone per 10 minutes) so the
  endpoint can't be used to spam someone's phone or brute-force by
  requesting fresh codes. This limiter is in-memory — fine for one
  process; move it to Redis (`INCR`+`EXPIRE`) once you run multiple
  workers/instances, or the limit won't be shared across them.
- Access tokens are short-lived (30 min); refresh tokens last 30 days.
  `SECRET_KEY` **must** be overridden via env var in any real deployment
  — the default is a local-dev-only placeholder.
- In dev (`ENV` unset or not `"production"`), `/auth/otp/request` echoes
  the code back as `dev_otp` in the response so you can test without an
  SMS provider. This is automatically omitted once `ENV=production`.
  Wiring a real SMS provider (MSG91, Twilio, etc.) is the one thing
  still stubbed — see the `TODO` in `app/services/auth_service.py`.

**Example (curl):**
```bash
curl -X POST localhost:8000/auth/otp/request -d '{"phone":"+919876500001"}' -H "Content-Type: application/json"
# -> {"message":"OTP sent","expires_in_seconds":300,"dev_otp":"482913"}

curl -X POST localhost:8000/auth/otp/verify -H "Content-Type: application/json" \
  -d '{"phone":"+919876500001","code":"482913","role":"customer","name":"Kamta"}'
# -> {"access_token":"...","refresh_token":"...","user":{...}}
```

## Data model

**User** — `phone` (unique), `name`, `role` (`customer` | `provider`).

**ServiceRequest** — one customer-reported job.
- `status` moves through a strict state machine (`app/models.py:ALLOWED_TRANSITIONS`):

  ```
  request_sent → provider_reviewing → accepted → on_the_way → service_started → completed
                                    ↘ cancelled (from any non-terminal state) ↙
  ```
  Any jump that skips a step, or moves from a terminal state, is rejected
  with `409 Conflict` naming the allowed next steps.

**StatusEvent** — append-only audit trail; every status change is recorded
with a timestamp and optional note, so `GET /requests/{id}` returns the
full timeline for the tracking screen.

## Request endpoints (now auth-protected)

| Method | Path                    | Who                          | Purpose |
|--------|-------------------------|-------------------------------|---------|
| POST   | `/requests`              | customer only                 | Submit a new request (identity from token) |
| GET    | `/requests`               | any authenticated user        | List/filter by `customer_id`, `provider_id`, `status` |
| GET    | `/requests/{id}`           | any authenticated user        | Full detail + status timeline |
| POST   | `/requests/{id}/accept`    | provider only                 | Assigns them, → `accepted` |
| POST   | `/requests/{id}/reject`    | provider only                 | Declines → reopens (`request_sent`) for others |
| PATCH  | `/requests/{id}/status`     | role- and ownership-checked   | See below |

`PATCH .../status` enforces *who* can make each move, not just *whether*
the move is legal:
- `on_the_way`, `service_started`, `completed` — only the **assigned
  provider** for that request (`403` otherwise).
- `cancelled` — only the **owning customer** or the **assigned provider**
  (`403` otherwise).
- Any other transition — `409` with the allowed next steps.

Concurrency guard: if two providers try to accept the same request, the
second gets `409 Conflict`.

## Testing

```bash
python tests/test_request_flow.py
```

Spins up the real app on a local port and drives it over actual HTTP,
verifying: OTP request/verify, wrong-OTP rejection, `/auth/me`, unauthenticated
requests get `401`, role-gating on request creation and status updates,
the full lifecycle happy path, and the status timeline. All passing as of
this build.

## Production notes

- **Database**: local dev uses a SQLite file (zero config). For Turso, set
  `DATABASE_URL` to your Turso connection string and add
  `sqlalchemy-libsql` + `libsql-client` (commented in `requirements.txt`) —
  nothing else changes.
- **CORS**: `app/main.py` currently allows `*` for easy local testing. Lock
  this to your real frontend origin(s) before deploying.
- **SECRET_KEY**: set a real, long, random value via env var before
  deploying — never use the default.
- **SMS provider**: OTPs are only logged server-side / echoed in dev right
  now. Plug in MSG91/Twilio/etc. in `app/services/auth_service.py` before
  going live.
- **Rate limiter**: in-memory, per-process. Move to Redis before running
  more than one worker/instance.
