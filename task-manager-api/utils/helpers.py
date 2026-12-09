from datetime import UTC, datetime


def utc_now():
    """Existing SQLite timestamps represent UTC without an offset."""
    return datetime.now(UTC).replace(tzinfo=None)


def percentage(part, total):
    return round(100 * part / total, 2) if total else 0
