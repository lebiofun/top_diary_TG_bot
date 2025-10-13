import psycopg2
from app.settings import settings
from cryptography.fernet import Fernet
import os

SECRET_KEY = os.getenv("SECRET_KEY")
fernet = Fernet(SECRET_KEY.encode())


themes = {
    1: {
        "background": (0, 0, 64),# темно-синий фон
        "text": (255, 255, 255),# белый текст
        "outline": (0, 64, 128),# контур
        "header_fill": (0, 64, 128)# цвет хэдера
    },
    2: {# темно-серый фон фиолетовый контур
        "background": (32, 32, 32),
        "text": (255, 255, 255),
        "outline": (128, 0, 255),
        "header_fill": (128, 0, 255)
    },
    3: {# темно-серый фон лаймовый контур
        "background": (32, 32, 32),
        "text": (255, 255, 255),
        "outline": (50, 205, 50),
        "header_fill": (50, 205, 50)
    },
    4: {# дефолтная тема
        "background": (245, 245, 245),
        "text": (0, 0, 0),
        "outline": (0, 128, 192),
        "header_fill": (0, 128, 192)
    }
}

def set_user_theme(telegram_id, theme_id: int):
    with get_db_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute("""
                UPDATE schedule_bot_users
                SET theme = %s
                WHERE telegramid = %s
            """, (theme_id, telegram_id))
            conn.commit()

def get_user_theme(telegram_id) -> int:
    with get_db_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute("SELECT theme FROM schedule_bot_users WHERE telegramid = %s", (telegram_id,))
            result = cursor.fetchone()
            if result and result[0]:
                return result[0]
            return 4  # по умолчанию


def get_db_connection():
    return psycopg2.connect(
        host=settings.DB_HOST,
        database=settings.DB_NAME,
        user=settings.DB_USER,
        password=settings.DB_PASSWORD
    )

def login_password(telegram_id):
    try:
        with get_db_connection() as conn:
            with conn.cursor() as cursor:
                query = "SELECT login, password FROM schedule_bot_users WHERE telegramid = %s"
                cursor.execute(query, (telegram_id,))
                result = cursor.fetchone()
        if result:
            return result
        else:
            return None, None
    except (Exception, psycopg2.Error) as error:
        print(f"Error while connecting to PostgreSQL: {error}")
        return None, None


def get_user_credentials(telegram_id):
    with get_db_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute("SELECT login, password FROM schedule_bot_users WHERE telegramid = %s", (telegram_id,))
            result = cursor.fetchone()
            if result:
                encrypted_login, encrypted_password = result
                login = fernet.decrypt(encrypted_login.encode()).decode()
                password = fernet.decrypt(encrypted_password.encode()).decode()
                return login, password
            return None, None



def is_user_registered(telegram_id):
    with get_db_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute("SELECT 1 FROM schedule_bot_users WHERE telegramid = %s", (telegram_id,))
            return cursor.fetchone() is not None

def register_user(telegram_id, login, password):
    temp = False
    with get_db_connection() as conn:
        with conn.cursor() as cursor:
            encrypted_login = fernet.encrypt(login.encode()).decode()
            encrypted_password = fernet.encrypt(password.encode()).decode()
            cursor.execute(
                "INSERT INTO schedule_bot_users (telegramid, login, password, notification) VALUES (%s, %s, %s, %s)",
                (telegram_id, encrypted_login, encrypted_password, temp)
            )
            conn.commit()


def delete_user(telegram_id):
    with get_db_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute("DELETE FROM schedule_bot_users WHERE telegramid = %s", (telegram_id,))
            conn.commit()

def get_user_id():
    with get_db_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute("SELECT telegramid FROM schedule_bot_users WHERE notification = true")
            rows = cursor.fetchall()
            userids = [row[0]for row in rows]
            return userids

def notify_user(telegram_id, receive_schedule: bool):
    with get_db_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute("""
                UPDATE schedule_bot_users
                SET notification = %s
                WHERE telegramid = %s
            """, (receive_schedule, telegram_id))
        conn.commit()


def get_receive_schedule(telegram_id):
    with get_db_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute("SELECT notification FROM schedule_bot_users WHERE telegramid = %s", (telegram_id,))
            result = cursor.fetchone()
            if result:
                return result[0]
            else:
                False

def get_homework_notify(telegram_id):
    with get_db_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute("SELECT homework_notify FROM schedule_bot_users WHERE telegramid = %s", (telegram_id,))
            result = cursor.fetchone()
            return result[0] if result else False


def set_homework_notify(telegram_id, value: bool):
    with get_db_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute("""
                UPDATE schedule_bot_users
                SET homework_notify = %s
                WHERE telegramid = %s
            """, (value, telegram_id))
            conn.commit()
