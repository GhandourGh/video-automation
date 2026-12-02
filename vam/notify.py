"""Alerts. Always logged; also POSTed to VAM_NOTIFY_URL when set (e.g. an ntfy.sh topic)."""
from __future__ import annotations

import logging
import os

import requests

log = logging.getLogger("vam")


def notify(message: str) -> None:
    log.warning("ALERT: %s", message)
    url = os.environ.get("VAM_NOTIFY_URL", "").strip()
    if not url:
        return
    try:
        requests.post(url, data=message.encode("utf-8"), timeout=10)
    except requests.RequestException as exc:  # alerts must never crash the pipeline
        log.error("notify failed: %s", exc)
