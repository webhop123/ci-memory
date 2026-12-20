from datetime import datetime, timezone


def release_day(timestamp):
    instant = datetime.fromisoformat(timestamp)
    return instant.date().isoformat()
