import json
import logging
from datetime import datetime, timezone


class JsonFormatter(logging.Formatter):
    """
    One JSON object per line, easy to search and to load into log tools.

    Add your own fields with: logger.info("event_name", extra={"data": {"order_id": 1}})
    """

    def format(self, record):
        entry = {
            "time": datetime.fromtimestamp(record.created, tz=timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            **getattr(record, "data", {}),
        }
        if record.exc_info:
            entry["exception"] = self.formatException(record.exc_info)
        # default=str: write anything JSON doesn't know (dates, decimals) as text
        return json.dumps(entry, default=str, ensure_ascii=False)
