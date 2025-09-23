import os
class Settings:
    TOKEN = os.getenv('TOKEN', 'yourtoken')
    DB_HOST = os.getenv('DB_HOST', 'yourhost')
    DB_NAME = os.getenv('DB_NAME', 'yourname')
    DB_USER = os.getenv('DB_USER', 'yourusert')
    DB_PASSWORD = os.getenv('DB_PASSWORD', 'yourpassword')
    LOGIN = None
    PASSWORD = None
    # настройка уведомления
    # ставь на -2ч меньше чем надо
    NOTIFY_HOUR = 5
    NOTIFY_MINUTE = 0


    def update_credentials(self, login, password):
        self.LOGIN = login
        self.PASSWORD = password
settings = Settings()
api_url = 'https://msapi.top-academy.ru/api/v2/schedule/operations/get-by-date'
