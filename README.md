# BiteTime

Restaurant ordering and kitchen workflow API. Customers check into a table, browse the menu and place orders; waiters send them to the kitchen; chefs prepare them; waiters serve them.

Built with Django REST Framework, starting from my DRF skeleton.

## Getting started

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows
pip install -r requirements/dev.txt
cp .env.example .env            # then edit .env (SECRET_KEY, DATABASE_URL)
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

API docs: http://127.0.0.1:8000/api/docs/

## Project layout

```
.
├── config/          settings and main URLs
├── apps/
│   ├── core/        health check, error handler, base model
│   └── users/       users, login, profile
├── services/        file storage
├── common/          code shared between apps
└── requirements/
```

## Tests and lint

```bash
pytest
ruff check .
ruff format .
```
