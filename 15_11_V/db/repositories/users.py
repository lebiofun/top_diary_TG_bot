from app.settings import settings
from app.crypto_utils import encrypt, decrypt
import psycopg2


def get_connection():
    return psycopg2.connect(
        host=settings.DB_HOST,
        database=settings.DB_NAME,
        user=settings.DB_USER,
        password=settings.DB_PASSWORD
    )


def create_user(telegram_id: int, login: str, password: str):
    with get_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute("INSERT INTO users (telegramid, login, password) VALUES (%s, %s, %s) RETURNING id",(telegram_id, encrypt(login), encrypt(password)))
            user_id = cursor.fetchone()[0]
            cursor.execute("INSERT INTO user_settings (user_id) VALUES (%s) ON CONFLICT DO NOTHING",(user_id,))
            conn.commit()
            return user_id


def get_user_by_telegram_id(telegram_id: int):
    with get_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute("SELECT id, login, password FROM users WHERE telegramid = %s", (telegram_id,))
            result = cursor.fetchone()

            if not result:
                return None

            user_id, login, password = result
            return {
                "id": user_id,
                "telegram_id": telegram_id,
                "login": decrypt(login),
                "password": decrypt(password)
            }


def get_user_id_by_telegram_id(telegram_id: int) -> int | None:
    user = get_user_by_telegram_id(telegram_id)
    return user["id"] if user else None


def is_user_exists(telegram_id: int) -> bool:
    with get_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute(
                "SELECT 1 FROM users WHERE telegramid = %s",
                (telegram_id,)
            )
            return cursor.fetchone() is not None


def delete_user(telegram_id: int):
    with get_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute(
                "DELETE FROM users WHERE telegramid = %s",
                (telegram_id,)
            )
            conn.commit()


def is_user_registered(telegram_id):
    user_id = get_user_id_by_telegram_id(telegram_id)
    with get_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute("SELECT 1 FROM users WHERE id = %s", (user_id,))
            return cursor.fetchone() is not None

def register_user(telegram_id, login, password):
    temp = False
    with get_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute(
                "INSERT INTO users (user_id, login, password, notification) VALUES (%s, %s, %s, %s)",
                (telegram_id, encrypt(login), encrypt(password), temp)
            )
            conn.commit()




def get_telegram_id():
    with get_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute("SELECT u.telegramid FROM users u JOIN user_settings s ON u.id = s.user_id WHERE s.notification = true")
            rows = cursor.fetchall()
            return [row[0] for row in rows]

def login_password(telegram_id):
    user_id = get_user_id_by_telegram_id(telegram_id)
    try:
        with get_connection() as conn:
            with conn.cursor() as cursor:
                query = "SELECT login, password FROM users WHERE user_id = %s"
                cursor.execute(query, (user_id,))
                result = cursor.fetchone()
        if result:
            return result
        else:
            return None, None
    except (Exception, psycopg2.Error) as error:
        print(f"Error while connecting to PostgreSQL: {error}")
        return None, None

def get_user_credentials(telegram_id):
    user_id = get_user_id_by_telegram_id(telegram_id)
    with get_connection() as conn:
        with conn.cursor() as cursor:
            cursor.execute("SELECT login, password FROM users WHERE user_id = %s", (user_id,))
            result = cursor.fetchone()
            if result:
                encrypted_login, encrypted_password = result
                login = decrypt(encrypted_login)
                password = decrypt(encrypted_password)
                return login, password
            return None, None