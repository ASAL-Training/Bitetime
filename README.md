# BiteTime

Restaurant ordering and kitchen workflow API, built with Django REST Framework and PostgreSQL.

Customers browse the menu and place an order for their table. Waiters send orders to the kitchen, chefs cook them, and waiters serve them.

This is phase 1: users and roles, menu, orders, the order status flow, ready time estimates and logging.

## Getting started

You need Python 3.10+ and a running PostgreSQL server.

1. Install the packages:

   ```bash
   python -m venv .venv
   .venv\Scripts\activate          # Windows
   source .venv/bin/activate       # macOS / Linux
   pip install -r requirements/dev.txt
   ```

2. Create an empty PostgreSQL database called `bitetime` (in pgAdmin, or with `createdb -U postgres bitetime`).

3. Copy `.env.example` to `.env` and fill in:

   | Setting | Value |
   |---|---|
   | `SECRET_KEY` | any long random text |
   | `DATABASE_URL` | `postgres://USER:PASSWORD@localhost:5432/bitetime` |
   | `SEED_STAFF_PASSWORD` | a password for the sample waiter and chef |

4. Create the tables, add sample data and start the server:

   ```bash
   python manage.py migrate
   python manage.py seed_data          # 10 dishes, plus the accounts "waiter" and "chef"
   python manage.py createsuperuser    # optional, for /admin/
   python manage.py runserver
   ```

Then open the API docs at http://127.0.0.1:8000/api/docs/

Optional settings: `TOKEN_TTL_HOURS` (how long a login lasts, default 24) and `TABLE_COUNT` (default 20).

## Roles

| Role | Can do | How to get an account |
|---|---|---|
| Customer | Place orders, see their own orders | `POST /auth/register/` |
| Waiter | See the queue, queue and serve orders, upload dish photos | Created in `/admin/` |
| Chef | See the queue, start cooking and mark ready, upload dish photos and their own avatar | Created in `/admin/` |

Log in with `POST /auth/login/` and send the token with every request: `Authorization: Token <token>`.

## Endpoints

All paths start with `/api/v1`.

| Method and path | Who | What |
|---|---|---|
| `POST /auth/register/` | anyone | Create a customer account |
| `POST /auth/login/` | anyone | Get a token |
| `POST /auth/logout/` | logged in | Delete the token |
| `POST /auth/change-password/` | logged in | Change the password, get a new token |
| `GET /auth/me/` | logged in | Your account and role |
| `GET`, `PATCH /auth/profile/` | logged in | Your profile |
| `PUT`, `DELETE /auth/profile/avatar/` | chef | Your avatar |
| `GET /menu/`, `GET /menu/{id}/` | anyone | Dishes. Filters: `?is_available=true`, `?exclude_allergens=gluten,nuts` |
| `PUT`, `DELETE /menu/{id}/thumbnail/` | waiter, chef | Dish photo |
| `POST /orders/` | customer | Place an order |
| `GET /orders/` | logged in | Customers: their own orders. Staff: the orders not served yet |
| `GET /orders/{id}/` | logged in | One order. Customers can only open their own |
| `PATCH /orders/{id}/queue/` | waiter | PLACED → QUEUED |
| `PATCH /orders/{id}/start-prep/` | chef | QUEUED → IN_PREP |
| `PATCH /orders/{id}/mark-ready/` | chef | IN_PREP → READY |
| `PATCH /orders/{id}/serve/` | waiter | READY → SERVED |
| `GET /health/` | anyone | Health check |

Dishes are added and edited in `/admin/`.

## How orders work

```
PLACED ──waiter──> QUEUED ──chef──> IN_PREP ──chef──> READY ──waiter──> SERVED
```

- An order moves one step at a time. Skipping a step or going back is refused.
- A table can have one active order. It is free again when the order is served.
- The price of each dish is saved with the order, so later menu changes don't affect it.
- If one dish is unavailable, the whole order is refused.
- Each dish can have `special_instructions`, such as "no onions". `notes` is for the whole order.

When the chef starts cooking, the order gets an `estimated_ready_at`:

```
now + longest prep time among its dishes + kitchen backlog
```

The backlog is the time until the kitchen finishes the orders it is cooking now. Queued orders are not counted.

All times are in UTC.

## Errors

Every error has the same shape:

```json
{
  "error": {
    "code": "table_occupied",
    "message": "This table already has an active order.",
    "details": {"table_number": 5}
  }
}
```

| Status | Code | Meaning |
|---|---|---|
| 400 | `validation_error` | Wrong input; `details` lists the fields |
| 401 | `not_authenticated`, `authentication_failed` | No token, or an invalid or expired one |
| 403 | `permission_denied` | Your role can't do this |
| 404 | `not_found` | It doesn't exist, or it isn't yours |
| 409 | `table_occupied` | The table already has an active order |
| 409 | `item_unavailable` | A dish can't be ordered right now |
| 409 | `invalid_transition` | The order isn't in the right status for this step |

## Logs

Logs go to the console as JSON, one object per line:

- `bitetime.requests`: every request with the user, path, status code and duration
- `bitetime.orders`: `order_placed` and `order_status_changed`, with who did it

Request bodies, query strings and tokens are not logged.

## Project layout

```
.
├── config/          settings (base, dev, prod) and main URLs
├── apps/
│   ├── core/        error handler, logging, health check, seed command
│   ├── users/       accounts, roles, login, permissions
│   ├── menu/        dishes
│   └── orders/      orders; the business rules are in services.py
├── services/        file storage (local folder or S3)
├── common/          file helpers
└── requirements/
```

## Tests and lint

```bash
pytest
ruff check .
ruff format .
```

The tests create their own temporary database, so your data is not touched.
