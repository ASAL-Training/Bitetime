"""
Audit log: one line for every request.

Only the path is logged, never the body, the headers or the query string,
so passwords and tokens can't end up in the logs.
"""

import logging
import time

logger = logging.getLogger("bitetime.requests")


class RequestLogMiddleware:
    """Must be first in MIDDLEWARE, so it times everything and sees the final status code."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.path == "/favicon.ico":
            return self.get_response(request)  # browsers ask for this all the time: just noise

        start = time.perf_counter()
        response = self.get_response(request)
        duration_ms = round((time.perf_counter() - start) * 1000, 1)

        # DRF puts the user of the token on the request. It is missing if another
        # middleware answered before the login check (e.g. a CORS preflight).
        user = getattr(request, "user", None)
        logged_in = user is not None and user.is_authenticated

        logger.log(
            self.level_for(response.status_code),
            "request",
            extra={
                "data": {
                    "method": request.method,
                    "path": request.path,
                    "status": response.status_code,
                    "duration_ms": duration_ms,
                    "user_id": user.pk if logged_in else None,
                    "username": user.get_username() if logged_in else None,
                }
            },
        )
        return response

    @staticmethod
    def level_for(status_code):
        if status_code >= 500:
            return logging.ERROR
        if status_code >= 400:
            return logging.WARNING
        return logging.INFO
