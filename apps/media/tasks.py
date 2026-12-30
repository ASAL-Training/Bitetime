import logging

from huey import crontab
from huey.contrib.djhuey import db_periodic_task

from .services import delete_expired_upload_links

logger = logging.getLogger("bitetime.media")


@db_periodic_task(crontab(hour="0", minute="0"))  # midnight UTC
def delete_expired_links_at_midnight():
    logger.info("upload_links_deleted", extra={"data": {"count": delete_expired_upload_links()}})
