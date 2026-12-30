# BiteTime

Restaurant ordering and kitchen workflow API, built with Django REST Framework and PostgreSQL.

Customers browse the menu and place an order for their table. Waiters send orders to the kitchen, chefs cook them, and waiters serve them.

A background worker marks orders ready on time, emails the customers and cleans up at midnight.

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
   python manage.py create_huey_tables # tables for the background jobs
   python manage.py seed_data          # 10 dishes, plus the accounts "waiter" and "chef"
   python manage.py createsuperuser    # optional, for /admin/
   python manage.py runserver
   ```

5. Start the worker in a second terminal (with the virtual environment active):

   ```bash
   python manage.py run_huey
   ```

Then open the API docs at http://127.0.0.1:8000/api/docs/

Optional settings are explained in `.env.example`.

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
| `GET /orders/` | logged in | Customers: their own orders (`?archived=true` for old ones). Staff: the orders not served yet |
| `GET /orders/{id}/` | logged in | One order. Customers can only open their own |
| `PATCH /orders/{id}/queue/` | waiter | PLACED → QUEUED |
| `PATCH /orders/{id}/start-prep/` | chef | QUEUED → IN_PREP |
| `PATCH /orders/{id}/mark-ready/` | chef | IN_PREP → READY |
| `PATCH /orders/{id}/serve/` | waiter | READY → SERVED |
| `POST /media/presigned-url/` | waiter, chef | Link to upload a large video or PDF |
| `GET /health/` | anyone | Health check |

Dishes are added and edited in `/admin/`.

## How orders work

```
PLACED ──waiter──> QUEUED ──chef──> IN_PREP ──timer or chef──> READY ──waiter──> SERVED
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

## Background jobs

The jobs run in a separate process, `python manage.py run_huey`, using [Huey](https://huey.readthedocs.io/). It keeps its waiting jobs in the same PostgreSQL database, so there is nothing else to install.

| When | Job |
|---|---|
| Every 30 seconds | Orders whose `estimated_ready_at` has passed become READY |
| An order becomes IN_PREP or READY | Email the customer. If it fails, try 3 more times, a minute apart |
| Midnight (UTC) | Archive served orders, delete expired upload links |

If the worker is not running, the API still works: chefs can mark orders ready by hand, and the emails wait until the worker starts. A midnight that is missed is made up for the next night.

In development, emails are printed in the worker's terminal. To really send them, set `EMAIL_URL` in `.env`.

Why Huey: Celery does not support Windows officially and needs Redis. Django-Q2's worker does not run on Windows.

## Kitchen capacity

```bash
python manage.py calculate_kitchen_capacity
python manage.py calculate_kitchen_capacity --limit 90
```

It looks at the QUEUED and IN_PREP orders and shows:

- how many orders are waiting, cooking and late, and the kitchen backlog
- the average prep delay: how long orders wait before the chef starts
- the minutes of work per station (prep minutes × quantity). Above the limit (default 60) a station is OVERLOADED

Each dish has a station, set in `/admin/`.

## File uploads

| Files | Where they go |
|---|---|
| Dish photos and avatars (up to 2 MB) | Through Django, to the local `media/` folder or S3 (`USE_S3`) |
| Videos (MP4, WebM, up to 500 MB) and PDFs (up to 50 MB) | Straight to a private S3 bucket, with a temporary link |

To upload a large file:

1. Staff call `POST /api/v1/media/presigned-url/` with the type and the exact size in bytes: `{"content_type": "video/mp4", "size": 1048576}`
2. The answer has a `url` and `headers`. Send the file with `PUT` to that `url`, with those `headers`. The link works for 15 minutes.

Any S3-compatible storage works (Amazon S3, MinIO, Supabase). Create a private bucket, then fill in `LARGE_FILES_BUCKET_NAME` and the `AWS_` values in `.env`. The storage may have a lower size limit of its own. To upload from a web page, also allow that page's address in the bucket's CORS settings.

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
| 503 | `storage_not_configured` | The bucket for large files is not set up |

## Logs

Logs go to the console as JSON, one object per line:

- `bitetime.requests`: every request with the user, path, status code and duration
- `bitetime.orders`: `order_placed`, `order_status_changed` (with who did it, or `timer`), `order_email_sent`, `orders_archived`
- `bitetime.media`: `upload_link_created`, `upload_links_deleted`

Request bodies, query strings, tokens, email addresses and upload links are not logged.

## Project layout

```
.
├── config/          settings (base, dev, prod) and main URLs
├── apps/
│   ├── core/        error handler, logging, health check, seed command
│   ├── users/       accounts, roles, login, permissions
│   ├── menu/        dishes
│   ├── orders/      orders; the business rules are in services.py, timed jobs in tasks.py
│   └── media/       upload links for large files
├── services/        file storage (local folder or S3), upload links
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
