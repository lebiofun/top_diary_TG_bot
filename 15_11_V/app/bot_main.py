from apscheduler.schedulers.asyncio import AsyncIOScheduler
from aiogram import Bot, Dispatcher, types, F
from aiogram.client import bot
from aiogram.filters.command import Command
from aiogram.types import ReplyKeyboardMarkup, KeyboardButton, FSInputFile, InlineKeyboardMarkup, InlineKeyboardButton
from datetime import datetime, timedelta
from apscheduler.triggers.cron import CronTrigger
from app.settings import settings
from app.db_handle import get_user_credentials, get_user_id, get_receive_schedule, register_user, delete_user, notify_user, is_user_registered, set_user_theme
from app.parserdata import generate_weekly_schedule, generate_day_schedule
import os, asyncio, logging, sys, time, glob


bot_token = settings.TOKEN
bot = Bot(token=bot_token)
dp = Dispatcher()
registration_data = {}
COOLDOWN_DURATION = 5
button_cooldowns = {}


class User:
    def __init__(self):
        self._user_id = None
    def set_user_id(self, user_id):
        self._user_id = user_id
    def get_user_id(self):
        return self._user_id
user = User()


def get_log_pass():
    __tg_id = user.get_user_id()
    if __tg_id is None or not is_user_registered(__tg_id):
        return None, None
    log, pasw = get_user_credentials(__tg_id)
    return log, pasw


def is_button_on_cooldown(user_id: int, button_text: str) -> bool:
    key = (user_id, button_text)
    if key in button_cooldowns:
        last_press_time = button_cooldowns[key]
        if datetime.now() - last_press_time < timedelta(seconds=COOLDOWN_DURATION):
            return True
    return False


def update_button_cooldown(user_id: int, button_text: str):
    key = (user_id, button_text)
    button_cooldowns[key] = datetime.now()

async def check_cooldown(message: types.Message, button_text: str) -> bool:
    user_id = message.from_user.id
    if is_button_on_cooldown(user_id, button_text):
        await message.answer(f"⚠️ Пожалуйста, подождите {COOLDOWN_DURATION} сек перед повторным нажатием этой кнопки.")
        return True
    update_button_cooldown(user_id, button_text)
    return False


@dp.message(Command("start"))
async def cmd_start(message: types.Message):
    user_id = message.from_user.id
    user.set_user_id(user_id)
    login, password = get_log_pass()
    settings.update_credentials(login, password)
    if not is_user_registered(user_id):
        warning = "⚠️ Внимание: Вы не зарегистрированы. Некоторые функции могут быть недоступны.\n\n"
        keyboard = ReplyKeyboardMarkup(
            keyboard=[
                [KeyboardButton(text="Зарегистрироваться")]
            ],resize_keyboard=True
        )
    else:
        warning = ""
        keyboard = ReplyKeyboardMarkup(
            keyboard=[
            [KeyboardButton(text="Расписание")],
            [KeyboardButton(text="Профиль")]
        ],resize_keyboard=True)
    await message.answer(f"{warning}Выберите опцию:", reply_markup=keyboard)


@dp.message(F.text == "Назад")
async def go_back(message: types.Message):
    user_id = message.from_user.id
    user.set_user_id(user_id)
    login, password = get_log_pass()
    settings.update_credentials(login, password)

    await cmd_start(message)


@dp.message(F.text == "Расписание")
async def schedule_menu(message: types.Message):
    user_id = message.from_user.id
    user.set_user_id(user_id)
    login, password = get_log_pass()
    settings.update_credentials(login, password)

    keyboard = ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="Сегодня")],
            [KeyboardButton(text="Завтра")],
          [KeyboardButton(text="На неделю")],
            [KeyboardButton(text="Назад")]
        ],
        resize_keyboard=True
    )
    await message.answer("Выберите опцию расписания:", reply_markup=keyboard)

@dp.message(F.text == "Темы")
async def theme_menu(message: types.Message):
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Тема 1 (синяя)", callback_data="theme_1")],
        [InlineKeyboardButton(text="Тема 2 (фиолетовая)", callback_data="theme_2")],
        [InlineKeyboardButton(text="Тема 3 (лаймовая)", callback_data="theme_3")],
        [InlineKeyboardButton(text="Тема 4 (дефолт)", callback_data="theme_4")]
    ])
    await message.answer("Выберите тему оформления:", reply_markup=keyboard)

@dp.message(F.text == "Уведомление")
async def notify_menu(message: types.Message):
    user_id = message.from_user.id
    user.set_user_id(user_id)
    login, password = get_log_pass()
    settings.update_credentials(login, password)
    receive_schedule = get_receive_schedule(user_id)
    if receive_schedule:
        button_text = "Выключить уведомления"
        new_receive_schedule = False
    else:
        button_text = "Включить уведомления"
        new_receive_schedule = True
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text=button_text, callback_data=f"toggle_{new_receive_schedule}")]])
    await message.answer("Выберите опцию для уведомлений:", reply_markup=keyboard)

@dp.callback_query(lambda c: c.data.startswith("theme_"))
async def change_theme(callback_query: types.callback_query):
    user_id = callback_query.from_user.id
    theme_id = int(callback_query.data.split("_")[1])

    # Сохраняем тему в БД
    set_user_theme(user_id, theme_id)

    await callback_query.answer(f"Тема №{theme_id} установлена")
    time.sleep(0.5)
    await bot.delete_message(chat_id=user_id, message_id=callback_query.message.message_id)

    # Клавиатура как у toggle_notifications
    if not is_user_registered(user_id):
        warning = "⚠️ Вы не зарегистрированы. Некоторые функции могут быть недоступны.\n\n"
        keyboard = ReplyKeyboardMarkup(
            keyboard=[
                [KeyboardButton(text="Зарегистрироваться")]
            ],
            resize_keyboard=True
        )
    else:
        warning = ""
        keyboard = ReplyKeyboardMarkup(
            keyboard=[
                [KeyboardButton(text="Расписание")],
                [KeyboardButton(text="Профиль")]
            ],
            resize_keyboard=True
        )
    await bot.send_message(chat_id=user_id, text=f"{warning}Тема успешно изменена, выберите опцию:", reply_markup=keyboard)


@dp.callback_query(lambda c: c.data.startswith("toggle_"))
async def toggle_notifications(callback_query: types.CallbackQuery):
    user_id = callback_query.from_user.id
    new_receive_schedule = callback_query.data.split("_")[1] == "True"
    notify_user(user_id, new_receive_schedule)
    await callback_query.answer(f"Уведомления {'включены' if new_receive_schedule else 'выключены'}")
    time.sleep(0.5)
    await bot.delete_message(chat_id=user_id, message_id=callback_query.message.message_id)
    if not is_user_registered(user_id):
        warning = "⚠️ Внимание: Вы не зарегистрированы. Некоторые функции могут быть недоступны.\n\n"
        keyboard = ReplyKeyboardMarkup(
            keyboard=[
                [KeyboardButton(text="Зарегистрироваться")]
            ],
            resize_keyboard=True
        )
    else:
        warning = ""
        keyboard = ReplyKeyboardMarkup(
            keyboard=[
                [KeyboardButton(text="Расписание")],
                [KeyboardButton(text="Профиль")]
            ],
            resize_keyboard=True
        )
    await bot.send_message(chat_id=user_id, text=f"{warning}Настройки уведомлений изменены, выберите опцию:", reply_markup=keyboard)


@dp.message(F.text == "Профиль")
async def profile_menu(message: types.Message):
    user_id = message.from_user.id
    user.set_user_id(user_id)
    login, password = get_log_pass()
    settings.update_credentials(login, password)

    if not is_user_registered(user_id):
        keyboard = ReplyKeyboardMarkup(
            keyboard=[
                [KeyboardButton(text="Зарегистрироваться")],
                [KeyboardButton(text="Назад")]
            ],
            resize_keyboard=True
        )
        await message.answer("Вы не зарегистрированы. Хотите зарегистрироваться?", reply_markup=keyboard)
    else:
        keyboard = ReplyKeyboardMarkup(
            keyboard=[
                [KeyboardButton(text="Уведомление")],
                [KeyboardButton(text="Удалить аккаунт")],
                [KeyboardButton(text="Темы")],
                [KeyboardButton(text="Назад")]
            ],
            resize_keyboard=True
        )
        await message.answer("Выберите действие с профилем:", reply_markup=keyboard)


@dp.message(F.text == "Зарегистрироваться")
async def register_user_handler(message: types.Message):
    user_id = message.from_user.id
    user.set_user_id(user_id)
    login, password = get_log_pass()
    settings.update_credentials(login, password)

    if not is_user_registered(user_id):
        await message.answer("Пожалуйста, введите ваш логин:")
        registration_data[user_id] = {"step": "login"}
    else:
        await message.answer("Вы уже зарегистрированы.")


@dp.message(F.text == "Удалить аккаунт")
async def delete_account(message: types.Message):
    user_id = message.from_user.id
    user.set_user_id(user_id)
    login, password = get_log_pass()
    settings.update_credentials(login, password)

    if is_user_registered(user_id):
        delete_user(user_id)
        await message.answer("Ваш аккаунт удален.")
        user.set_user_id(None)
        settings.update_credentials(None, None)
    else:
        await message.answer("У вас нет зарегистрированного аккаунта.")
    await cmd_start(message)


async def send_schedule(bot: Bot, user_id: int):
    today = (datetime.now()).strftime('%Y-%m-%d')
    login, password = get_log_pass()
    settings.update_credentials(login, password)

    image_path = generate_day_schedule(today)
    if image_path and os.path.exists(image_path):
        image = FSInputFile(image_path)
        await bot.send_photo(chat_id=user_id, photo=image, disable_notification=True)
        json_path = image_path.rsplit('.', 1)[0] + '.json'
        if os.path.exists(json_path):
            os.remove(image_path)
            os.remove(json_path)
    else:
        await bot.send_message(chat_id=user_id, text="Извините, не удалось сгенерировать расписание.", disable_notification=True)


@dp.message(F.text == "Сегодня")
async def today_image(message: types.Message):
    if await check_cooldown(message, "Сегодня"):
        return

    user_id = message.from_user.id
    user.set_user_id(user_id)
    login, password = get_log_pass()
    settings.update_credentials(login, password)

    today = datetime.now().strftime('%Y-%m-%d')
    image_path = generate_day_schedule(today, user_id=user_id)

    if image_path and os.path.exists(image_path):
        image = FSInputFile(image_path)
        await message.answer_photo(photo=image)

        json_path = image_path.rsplit('.', 1)[0] + '.json'
        if os.path.exists(json_path):
            os.remove(image_path)
            os.remove(json_path)
    else:
        await message.answer("Извините, не удалось сгенерировать расписание.")

# Планировщик для ежедневной отправки расписания
async def schedule_daily_message():
    scheduler = AsyncIOScheduler()
    scheduler.add_job(send_schedule_to_users,trigger=CronTrigger(day_of_week='mon-fri', hour=settings.NOTIFY_HOUR, minute=settings.NOTIFY_MINUTE))
    scheduler.start()

async def send_schedule_to_users():

    today = datetime.now()
    if today.weekday() >= 5:  # 5 = Saturday, 6 = Sunday
        return
    user_ids = get_user_id()  # Получаем список пользователей
    for user_id in user_ids:
        user.set_user_id(user_id)
        await send_schedule(bot, user_id)
# Запуск планировщика в фоне


@dp.message(F.text == "Завтра")
async def tomorrow_image(message: types.Message):

    if await check_cooldown(message, "Завтра"):
        return
    user_id = message.from_user.id
    user.set_user_id(user_id)
    login, password = get_log_pass()
    settings.update_credentials(login, password)

    tomorrow = (datetime.now() + timedelta(days=1)).strftime('%Y-%m-%d')
    image_path = generate_day_schedule(tomorrow, user_id=user_id)
    if image_path and os.path.exists(image_path):
        image = FSInputFile(image_path)
        await message.answer_photo(photo=image)
        json_path = image_path.rsplit('.', 1)[0] + '.json'
        if os.path.exists(json_path):
            os.remove(image_path)
            os.remove(json_path)
    else:
        await message.answer("Извините, не удалось сгенерировать расписание.")

def cleanup_files(current_dir, user_id):
    try:
        images_dir = os.path.join(current_dir, "images")
        for png_file in glob.glob(os.path.join(images_dir, "*.png")):
            if os.path.exists(png_file):
                os.remove(png_file)
        select_schedule_dir = os.path.join(current_dir, "SelectSchedule")
        for json_file in glob.glob(os.path.join(select_schedule_dir, "*.json")):
            if os.path.exists(json_file):
                os.remove(json_file)
        for i in range(1, 7):
            json_file = os.path.join(current_dir, f"schedule_{i}.json")
            if os.path.exists(json_file):
                os.remove(json_file)
        today = datetime.now()
        for i in range(7):
            date = today - timedelta(days=i)
            date_str = date.strftime("%Y-%m-%d")
            image_pattern = os.path.join(images_dir, f"schedule_{user_id}_{date_str}.png")
            for file in glob.glob(image_pattern):
                if os.path.exists(file):
                    os.remove(file)
    except Exception as e:
        print(e)


@dp.message(F.text == "На неделю")
async def whole_week(message: types.Message):
    if await check_cooldown(message, "На неделю"):
        return
    user_id = message.from_user.id
    user.set_user_id(user_id)
    login, password = get_log_pass()
    settings.update_credentials(login, password)
    generate_weekly_schedule(str(user_id))

    current_dir = os.getcwd()
    image_path = os.path.join(current_dir, "images", f"weekly_schedule_{user_id}.png")

    try:
        if os.path.exists(image_path):
            image = FSInputFile(image_path)
            await message.answer_photo(photo=image)
        else:
            await message.answer("Ошибка отправки фото")
    except Exception as e:
        await message.answer(f"Ошибка отправки фото")
    finally:
        cleanup_files(current_dir, user_id)



@dp.message()
async def process_registration(message: types.Message):
    user_id = message.from_user.id
    user.set_user_id(user_id)
    login, password = get_log_pass()
    settings.update_credentials(login, password)

    if user_id in registration_data:
        step = registration_data[user_id]["step"]
        if step == "login":
            registration_data[user_id]["login"] = message.text
            registration_data[user_id]["step"] = "password"
            await message.answer("Теперь введите ваш пароль:")
        elif step == "password":
            password = message.text
            register_user(user_id, registration_data[user_id]["login"], password)
            await message.answer("Вы успешно зарегистрированы!")
            del registration_data[user_id]
            await cmd_start(message)
async def startup(dp: Dispatcher):
    await schedule_daily_message()
    await dp.start_polling(bot)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, stream=sys.stdout)
    loop = asyncio.get_event_loop()
    loop.run_until_complete(startup(dp))
