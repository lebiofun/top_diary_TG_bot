from .users import get_connection, get_user_id_by_telegram_id
import logging
logger = logging.getLogger(__name__)

# --- БАЗОВЫЕ (через user_id) ---

def get_settings(user_id: int):
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT notification, homework_notify, theme
                FROM user_settings
                WHERE user_id = %s
                """,
                (user_id,)
            )
            return cur.fetchone()


def update_theme(user_id: int, theme: int):
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "UPDATE user_settings SET theme = %s WHERE user_id = %s",
                (theme, user_id)
            )
            conn.commit()

def set_user_theme(telegram_id, theme_id: int):
    user_id = get_user_id_by_telegram_id(telegram_id)
    with get_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute("""
                UPDATE user_settings
                SET theme = %s
                WHERE user_id = %s
            """, (theme_id, user_id))
            conn.commit()

def get_user_theme(telegram_id) -> int:
    user_id = get_user_id_by_telegram_id(telegram_id)
    with get_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute("SELECT theme FROM user_settings WHERE user_id = %s", (user_id,))
            result = cursor.fetchone()
            return result[0] if result else 1  # по умолчанию

def update_notifications(user_id: int, value: bool):
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "UPDATE user_settings SET notification = %s WHERE user_id = %s",
                (value, user_id)
            )
            conn.commit()


def update_homework_notify(user_id: int, value: bool):
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "UPDATE user_settings SET homework_notify = %s WHERE user_id = %s",
                (value, user_id)
            )
            conn.commit()


# --- УДОБНЫЕ (через telegram_id) ---

def get_settings_by_telegram_id(telegram_id: int):
    user_id = get_user_id_by_telegram_id(telegram_id)
    if not user_id:
        return None
    return get_settings(user_id)


def set_theme_by_telegram_id(telegram_id: int, theme: int):
    user_id = get_user_id_by_telegram_id(telegram_id)
    if user_id:
        update_theme(user_id, theme)


def get_receive_schedule(telegram_id) -> bool:
    user_id = get_user_id_by_telegram_id(telegram_id)
    with get_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute("SELECT notification FROM user_settings WHERE user_id = %s", (user_id,))
            result = cursor.fetchone()
            return result[0] if result else False

def get_homework_notify(telegram_id) -> bool:
    user_id = get_user_id_by_telegram_id(telegram_id)
    with get_connection() as conn:
        logger.debug("-------------------------Старт изъятия данных о ДЗ-------------------------------")
        with conn.cursor() as cursor:
            cursor.execute("SELECT homework_notify FROM user_settings WHERE user_id = %s", (user_id,))
            result = cursor.fetchone()
            return result[0] if result else False

def set_homework_notify(telegram_id, value: bool) -> bool:
    user_id = get_user_id_by_telegram_id(telegram_id)
    logger.debug("DEBUG: set_homework_notify called with", telegram_id, value)
    with get_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute("UPDATE user_settings SET homework_notify = %s WHERE user_id = %s", (value, user_id))
            updated = cursor.rowcount
            conn.commit()
    logger.debug("DEBUG: set_homework_notify updated rows:", updated)
    return updated > 0

def notify_user(telegram_id, receive_schedule: bool):
    user_id = get_user_id_by_telegram_id(telegram_id)
    with get_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute("UPDATE user_settings SET notification = %s WHERE user_id = %s", (receive_schedule, user_id))
            conn.commit()
