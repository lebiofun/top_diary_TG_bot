from db.repositories.users import get_user_by_telegram_id
from datetime import datetime, timedelta
from app.logger import logger
import requests

API_URL = "https://msapi.top-academy.ru/api/v2/auth/login"
APP_KEY = "6a56a5df2667e65aab73ce76d1dd737f7d1faef9c52e8b8c55ac75f565d8e8a6"
_token_cache = {}

def get_token(telegram_id: int) -> str | None:
    cached = _token_cache.get(telegram_id)

    if cached:
        if cached["expires_at"] > datetime.utcnow():
            logger.debug(f"[auth_service] Используем кеш токена для {telegram_id}")
            return cached["token"]

    token = _request_new_token(telegram_id)

    if token:
        _token_cache[telegram_id] = {
            "token": token,
            "expires_at": datetime.utcnow() + timedelta(minutes=55)
        }

    return token
def _request_new_token(telegram_id: int) -> str | None:
    user = get_user_by_telegram_id(telegram_id)

    if not user:
        logger.error(f"[auth_service] Пользователь не найден: {telegram_id}")
        return None

    payload = {
        "application_key": APP_KEY,
        "username": user["login"],
        "password": user["password"]
    }

    try:
        response = requests.post(
            API_URL,
            data=payload,
            headers={'referer': 'https://journal.top-academy.ru/'}
        )

        if response.ok:
            logger.info(f"[auth_service] Новый токен получен для {telegram_id}")
            return response.json().get("access_token")

        logger.error(f"[auth_service] Ошибка токена: {response.status_code}")
        return None

    except Exception as e:
        logger.exception(f"[auth_service] Ошибка: {e}")
        return None



def refresh_token(telegram_id: int) -> str | None:
    _token_cache.pop(telegram_id, None)
    return _request_new_token(telegram_id)