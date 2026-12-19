# Bind Your Momentz

Private REST backend for one party theatre. Python 3.10+, FastAPI, Uvicorn, Pydantic 2, SQLAlchemy 2, Psycopg 3, Alembic and PostgreSQL. Tested locally with PostgreSQL 18. Only staff use this API.

## Security boundary

**Anyone who knows a registered number can impersonate that user, including the primary administrator.** Login checks registration and active status only. Session tokens do not establish ownership of a phone. Keep this service, administrative endpoints and docs on a restricted private network with TLS. Stronger authentication is required before unrestricted internet exposure. CORS only affects browsers. Restrict host binding and firewall access before starting. Use trusted proxy configuration for real client IPs and suppress access logs containing query strings at every proxy.

Login allows 20 attempts per client IP per rolling minute in each process. Restarting clears counters. Run one process for a single counter. Random bearer tokens expire after ACCESS_TOKEN_EXPIRE_MINUTES, with only keyed digests in PostgreSQL. Changing SECRET_KEY invalidates all tokens. Logout revokes the submitted token. Staff status, number or role edits revoke that account's sessions. Do not put phone numbers or financial information in notes or names visible to workers.

## Local setup in PowerShell

Install Python and PostgreSQL with the command-line tools on PATH. Start the PostgreSQL service. Run from the project directory. Use a new database role and an empty application database. Supply the PostgreSQL administrator password when prompted and choose a new database password for bym.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
createuser -h localhost -U postgres -P bym
createdb -h localhost -U postgres -O bym bind_your_momentz
Copy-Item .env.example .env
python -c "import secrets; print(secrets.token_urlsafe(48))"
notepad .env
```

Set DATABASE_URL to postgresql+psycopg://bym:URL_ENCODED_PASSWORD@localhost:5432/bind_your_momentz using the chosen password, percent-encoded. Set SECRET_KEY to the generated value (minimum 32 characters). Set INITIAL_ADMIN_NAME and INITIAL_ADMIN_PHONE to the actual owner's details. Keep .env private. Use APP_HOST=127.0.0.1 for local-only access. The example 0.0.0.0 listens on all interfaces. CORS_ORIGINS accepts comma-separated browser origins. Currency and timezone are fixed to INR and Asia/Kolkata.

```powershell
python -m alembic upgrade head
python -m scripts.seed
python -m app.main
```

The seed can run repeatedly for the same owner. It refuses conflicting accounts. The owner remains an active ADMIN. Use `python -m alembic current` to inspect the revision. Back up before migrations. Downgrading to base removes application data.

Open [Swagger UI](http://127.0.0.1:8000/docs), [ReDoc](http://127.0.0.1:8000/redoc) or [OpenAPI JSON](http://127.0.0.1:8000/openapi.json). Check GET /api/v1/health. A failed database check returns 503.

## Permissions and endpoints

All paths below use /api/v1. Static routes come before IDs.

| Operations | ADMIN | MANAGER | WORKER |
|---|---|---|---|
| POST auth/login, auth/logout | Yes | Yes | Yes |
| GET and POST users, GET and PATCH users/{id}, PATCH users/{id}/status | Yes | No | No |
| GET pricing | Yes | Yes | No |
| PUT pricing | Yes | No | No |
| GET and POST offers, GET offers/available?event_date=YYYY-MM-DD, GET and PATCH offers/{id}, PATCH offers/{id}/status | Yes | Yes | No |
| GET events/today and events/upcoming | Full | Full | Limited |
| GET events, events/schedule?date=YYYY-MM-DD and events/{id} | Yes | Yes | No |
| POST events, events/calculate-price and events/check-availability | Yes | Yes | No |
| PATCH events/{id}, events/{id}/cancel and events/{id}/complete | Yes | Yes | No |

Login and health are public within the deployment network. POST auth/login with `{"phone_number":"9876543210"}` using a registered number. Indian +91, 91 and trunk 0 prefixes normalize to ten digits. Use data.role to select the dashboard. Paste data.access_token in Swagger Authorize. First set PUT pricing with `{"hourly_price":"549.00"}`. No default price is assumed. A missing setting returns 404.

GET users filters by role and is_active. GET events supports event_date, from_date, to_date, status, event_type, customer_name and customer_phone_number. Date ranges use inclusive start dates. A single calendar day includes events crossing into that day. Lists of users and events use page=1 and page_size=20 (maximum 100). Upcoming means booked events starting now or later. Workers see booked events only, with timing, reference, event ID, status, type, customer name and notes. Use the full event list for history.

## Booking examples

POST events with a future local date, time in HH:MM and a decimal number of hours representing whole minutes. Omit discount fields for standard pricing.

```json
{
  "customer_name": "Rahul",
  "customer_phone_number": "9876543210",
  "event_type": "BIRTHDAY",
  "event_date": "2030-12-25",
  "start_time": "16:00",
  "number_of_hours": "2",
  "discount_type": "STUDENT",
  "student_offer_enabled": true,
  "student_discount_percentage": "10",
  "notes": "Blue balloons"
}
```

At ₹549 per hour the base is ₹1,098. The 10% reduction is ₹109.80 and the final price is ₹988.20. Enter a percentage for every student booking, including zero.

POST offers with `{"offer_name":"Christmas","offer_purpose":"Festival","discount_percentage":"15","valid_from":"2030-12-24","valid_until":"2030-12-26"}`. Use the returned ID in POST events.

```json
{
  "customer_name": "Suresh",
  "customer_phone_number": "9876543211",
  "event_type": "ANNIVERSARY",
  "event_date": "2030-12-25",
  "start_time": "18:00",
  "number_of_hours": "3",
  "discount_type": "PROMOTIONAL",
  "promotional_offer_id": 1
}
```

The 15% reduction on ₹1,647 is ₹247.05, leaving ₹1,399.95. Base and discount each round half up to paise using Decimal. POST events/calculate-price takes event_date, number_of_hours and discount fields only. POST events/check-availability takes event_date, start_time and number_of_hours. Neither operation reserves a slot. Creation repeats validation and calculation.

An overlap exists when the existing start precedes the requested end and the existing end follows the requested start. PostgreSQL enforces half-open timestamptz ranges with GiST even during concurrent writes. Adjacent bookings are allowed. Cancellation frees the slot. The reference suffix uses a global sequence with possible gaps. A reschedule keeps the original reference. BOOKED may become CANCELLED or, once ended, COMPLETED. Both states are terminal. PATCH uses the agreed hourly rate and retained offer snapshot. A changed start rechecks offer eligibility. To remove a discount send `{"discount_type":"NONE"}`. To switch discounts send the new type and required fields together.

## React Native

Use a reachable private HTTPS base URL ending in /api/v1. On Android emulator, 10.0.2.2 points to the host for local development. Store tokens in platform secure storage. Keep monetary values as decimal strings.

```javascript
async function request(base, path, method, token, body) {
  const response = await fetch(base + path, {
    method,
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: "Bearer " + token } : {})
    },
    body: body === undefined ? undefined : JSON.stringify(body)
  })
  const result = await response.json()
  if (!response.ok) throw Object.assign(new Error(result.message), {
    status: response.status, code: result.error_code, details: result.details
  })
  return result
}
```

Read data and pagination from successful responses. Clear expired sessions on 401, handle 403 as denied access, refresh the schedule on EVENT_TIME_CONFLICT (409), show field errors for 422 and pause on 429. POST auth/logout and erase the local token on sign-out.

## Tests

Run from the activated environment. Use an empty, disposable PostgreSQL database ending in _test. The suite applies migrations, seeds synthetic data and downgrades the test database to base. Never point it at business data.

```powershell
python -m pytest tests/test_prices.py -q
createdb -h localhost -U postgres -O bym bym_test
$env:TEST_DATABASE_URL='postgresql+psycopg://bym:URL_ENCODED_PASSWORD@localhost:5432/bym_test'
python -m pytest -q
```

Replace the password component as above. Without TEST_DATABASE_URL the integration tests skip. The race test synchronizes two requests immediately after both overlap reads and checks one commit and one 409.

## Project layout

- app/main.py configures FastAPI, CORS and request logging.
- app/core, enums and utils hold configuration, errors, roles, security and validation.
- app/database and models define sessions and relational mappings. Sessions reference users. Pricing, offers and events reference staff. Events also retain optional offer references.
- app/schemas and dependencies enforce input, output and access contracts.
- app/routers, services and repositories handle HTTP, business rules and database operations respectively.
- alembic/versions contains versioned PostgreSQL DDL. scripts/seed.py initializes the owner. tests contains Pytest checks.

