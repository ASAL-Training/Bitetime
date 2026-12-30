"""Database connection for Huey, the background job runner. Used by HUEY in settings."""

import psycopg


def new_connection():
    """
    Open a new connection to the project's own database.

    Huey keeps a connection open while it waits for jobs, so it can't share Django's.
    """
    from django.db import connection  # here, because settings are not ready at import time

    params = connection.get_connection_params()
    names = ("dbname", "user", "password", "host", "port", "sslmode")
    return psycopg.connect(**{name: params[name] for name in names if name in params})
