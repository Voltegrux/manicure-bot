import hashlib
import hmac
import json
from urllib.parse import parse_qsl

from app.config import settings


def validate_telegram_init_data(init_data: str) -> dict | None:
    """Validates Telegram WebApp initData and returns user dict if admin."""
    if not init_data:
        return None

    pairs = dict(parse_qsl(init_data, keep_blank_values=True))
    received_hash = pairs.pop("hash", None)
    if not received_hash:
        return None

    data_check_string = "\n".join(f"{k}={v}" for k, v in sorted(pairs.items()))
    secret_key = hmac.new(b"WebAppData", settings.BOT_TOKEN.encode(), hashlib.sha256).digest()
    computed_hash = hmac.new(secret_key, data_check_string.encode(), hashlib.sha256).hexdigest()

    if not hmac.compare_digest(computed_hash, received_hash):
        return None

    try:
        user = json.loads(pairs.get("user", "{}"))
    except (json.JSONDecodeError, KeyError):
        return None

    if user.get("id") not in settings.admin_ids:
        return None

    return user
