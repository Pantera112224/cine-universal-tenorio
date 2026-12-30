"""Hora del cine. El servidor puede estar en otro país, así que se fija aquí."""
import os
from datetime import datetime
from zoneinfo import ZoneInfo


def now():
    return datetime.now(ZoneInfo(os.environ.get("APP_TIMEZONE") or "America/Guayaquil")).replace(tzinfo=None)


def today():
    return now().date()
