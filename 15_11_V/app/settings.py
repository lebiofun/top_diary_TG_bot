import os

themes = {
    0: {# дефолтная тема
        "background": (245, 245, 245),
        "text": (0, 0, 0),
        "outline": (0, 128, 192),
        "header_fill": (0, 128, 192),
        "header_text_color": (255, 255, 255)
    },
    1: {# темно-серый фон фиолетовый контур
        "background": (32, 32, 32),
        "text": (255, 255, 255),
        "outline": (128, 0, 255),
        "header_fill": (128, 0, 255),
        "header_text_color": (40, 40, 40)
    },
    2: {# темно-серый фон лаймовый контур
        "background": (32, 32, 32),
        "text": (255, 255, 255),
        "outline": (50, 205, 50),
        "header_fill": (50, 205, 50),
        "header_text_color": (40, 40, 40)
    },
    3: {
        "background": (0, 0, 64),# темно-синий фон
        "text": (255, 255, 255),# белый текст
        "outline": (0, 64, 128),# контур
        "header_fill": (0, 64, 128),# цвет хэдера
        "header_text_color": (255, 255, 255)
    }
}

class Settings:
    TOKEN = os.getenv('TOKEN')
    DB_HOST = os.getenv('DB_HOST')
    DB_NAME = os.getenv('DB_NAME')
    DB_USER = os.getenv('DB_USER')
    DB_PASSWORD = os.getenv('DB_PASSWORD')
    LOGIN = None
    PASSWORD = None
    # ????????? ???????????
    # ????? ?? -2? ?????? ??? ????
    NOTIFY_HOUR = 5
    NOTIFY_MINUTE = 0
    NOTIFY_HW_HOUR = 15
    NOTIFY_HW_MINUTE = 0
    api_url = 'https://msapi.top-academy.ru/api/v2/schedule/operations/get-by-date' # ? API ??????????


settings = Settings()
