import json
import logging
from datetime import datetime, timezone
from typing import Any

from app.config import settings


logger = logging.getLogger("msgraph_rnd")


def configure_logging() -> None:
    if logger.handlers:
        return
    logger.setLevel(logging.INFO)
    logger.addHandler(logging.StreamHandler())


def log_event(event: str, **fields: Any) -> None:
    settings.event_log_path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "event": event,
        "logged_at": datetime.now(timezone.utc).isoformat(),
        **fields,
    }
    serialized_payload = json.dumps(payload, default=str, sort_keys=True)
    logger.info(serialized_payload)
    with settings.event_log_path.open("a", encoding="utf-8") as event_log:
        event_log.write(f"{serialized_payload}\n")
