from apscheduler.schedulers.asyncio import AsyncIOScheduler
from aiogram import Bot, Dispatcher, types, F
from aiogram.client import bot
from aiogram.filters.command import Command
from aiogram.types import ReplyKeyboardMarkup, KeyboardButton, FSInputFile, InlineKeyboardMarkup, InlineKeyboardButton
from datetime import datetime, timedelta
from apscheduler.triggers.cron import CronTrigger
from app.settings import settings
from app.db_handle import get_user_credentials, get_user_id, get_receive_schedule, register_user, delete_user, notify_user, is_user_registered, set_user_theme, get_homework_notify, set_homework_notify
from app.parserdata import generate_weekly_schedule, generate_day_schedule, get_current_group_id,process_homework_data,create_homework_image,get_user_homework, create_homework_image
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
            [KeyboardButton(text="Сегодня"),KeyboardButton(text="Завтра")],
            [KeyboardButton(text="На неделю"),KeyboardButton(text="На следующую неделю")],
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
async def toggle_schedule_notify(message: types.Message):
    user_id = message.from_user.id
    current_state = get_receive_schedule(user_id)
    new_state = not current_state
    notify_user(user_id, new_state)

    status_text = "🔔 Уведления включены" if new_state else "🔕 Уведления выключены"
    await message.answer(status_text)


@dp.message(F.text == "Уведомления о ДЗ")
async def toggle_homework_notify(message: types.Message):
    user_id = message.from_user.id
    current_state = get_homework_notify(user_id)
    new_state = not current_state
    set_homework_notify(user_id, new_state)

    status_text = "📘 Уведомления о ДЗ включены ✅" if new_state else "📘 Уведомления о ДЗ выключены ❌у"
    await message.answer(status_text)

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

"""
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
"""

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
                [KeyboardButton(text="Уведомление"), KeyboardButton(text="Уведомления о ДЗ")],
                [KeyboardButton(text="Темы"),KeyboardButton(text="Удалить аккаунт")],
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


from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton

@dp.message(F.text == "Удалить аккаунт")
async def delete_account(message: types.Message):
    user_id = message.from_user.id
    user.set_user_id(user_id)
    if not is_user_registered(user_id):
        await message.answer("У вас нет зарегистрированного аккаунта.")
        return

    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="✅ Да, удалить", callback_data="confirm_delete_yes"),
            InlineKeyboardButton(text="❌ Нет, отмена", callback_data="confirm_delete_no")
        ]
    ])

    await message.answer("Вы уверены, что хотите удалить аккаунт?", reply_markup=keyboard)

@dp.callback_query(lambda c: c.data in ["confirm_delete_yes", "confirm_delete_no"])
async def confirm_delete_account(callback_query: types.CallbackQuery):
    user_id = callback_query.from_user.id

    if callback_query.data == "confirm_delete_yes":
        if is_user_registered(user_id):
            delete_user(user_id)
            user.set_user_id(None)
            settings.update_credentials(None, None)
            await callback_query.message.edit_text("✅ Ваш аккаунт был удалён.")
            await cmd_start(callback_query.message)
        else:
            await callback_query.message.edit_text("⚠️ Аккаунт не найден.")
    else:
        await callback_query.message.edit_text("Удаление отменено.")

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

async def send_overdue_homework(bot, user_id, login, password):
    homework_list = await get_user_homework(user_id)
    if not homework_list:
        return

    today = datetime.today().date()
    overdue = [
        hw for hw in homework_list
        if hw.get("completion_time")
        and datetime.strptime(hw["completion_time"], "%Y-%m-%d").date() < today
    ]

    if not overdue:
        return

    output_dir = "./SelectSchedule/"
    os.makedirs(output_dir, exist_ok=True)
    output_file = os.path.join(output_dir, f"overdue_{user_id}.png")
    create_homework_image(overdue, output_file, user_id=user_id)

    if os.path.exists(output_file):
        try:
            image = FSInputFile(output_file)
            await bot.send_photo(
                chat_id=user_id,
                photo=image,
                caption="⚠️ У вас есть просроченные домашние задания!"
            )
            os.remove(output_file)
        except Exception as e:
            print(f"Ошибка при отправке {user_id}: {e}")


@dp.message(F.text == "Уведомления о ДЗ тест")
async def test_homework_notify(message: types.Message):
    """Тест уведомления с генерацией изображения ДЗ."""
    user_id = message.from_user.id
    user.set_user_id(user_id)

    login, password = get_log_pass()
    settings.update_credentials(login, password)

    # Получаем список домашних заданий
    homework_data = await get_user_homework(user_id)
    if not homework_data:
        await message.answer("📭 Нет доступных ДЗ.")
        return

    # Генерируем картинку с ближайшими дедлайнами
    output_dir = "./SelectSchedule/"
    os.makedirs(output_dir, exist_ok=True)
    output_file = os.path.join(output_dir, f"homework_{user_id}.png")

    try:
        # days_before=3 → покажет ДЗ, дедлайн которых через ≤3 дня
        image_path = create_homework_image(homework_data, output_file, days_before=3, limit=4, user_id=user_id)
        if not image_path or not os.path.exists(image_path):
            await message.answer("⚠️ Не удалось сгенерировать изображение ДЗ.")
            return
        await message.answer("📝 Домашние задания с ближайшими дедлайнами:")
        image = FSInputFile(image_path)
        await message.answer_photo(photo=image)

        os.remove(image_path)

    except Exception as e:
        print(f"Ошибка при генерации картинки ДЗ: {e}")
        await message.answer("⚠️ Ошибка при генерации изображения.")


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
async def schedule_homework_notifications():
    scheduler = AsyncIOScheduler()
    scheduler.add_job(send_overdue_homework_to_users, trigger=CronTrigger(hour=19, minute=0))
    scheduler.start()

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

async def send_overdue_homework_to_users():
    user_ids = get_user_id()# Получаем список пользователей

    for user_id in user_ids:
        if not get_receive_schedule(user_id):
            continue
        user.set_user_id(user_id)
        login, password = get_log_pass()
        settings.update_credentials(login, password)
        await send_overdue_homework(bot, user_id, login, password)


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
    generate_weekly_schedule(user_id)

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

@dp.message(F.text == "На следующую неделю")
async def whole_week(message: types.Message):
    if await check_cooldown(message, "На следующую неделю"):
        return
    user_id = message.from_user.id
    user.set_user_id(user_id)
    login, password = get_log_pass()
    settings.update_credentials(login, password)
    generate_weekly_schedule(str(user_id), next_week=True)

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
    await schedule_homework_notifications()
    await schedule_daily_message()
    await dp.start_polling(bot)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, stream=sys.stdout)
    loop = asyncio.get_event_loop()
    loop.run_until_complete(startup(dp))
