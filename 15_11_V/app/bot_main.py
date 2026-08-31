DEFAULT_SCHEDULE_LOGIN = ""
DEFAULT_SCHEDULE_PASSWORD = ""
PUBLIC_SCHEDULE_COMMANDS = {
    "Сегодня", "Завтра", "На неделю", "На следующую неделю",
    "Назад", "Расписание","start","/start","/start@time_table_test_bot","start@time_table_test_bot"
}

from apscheduler.schedulers.asyncio import AsyncIOScheduler

from aiogram import Bot, Dispatcher, types, F
from aiogram.enums import ChatType
from aiogram.client import bot
from aiogram.filters.command import Command
from aiogram.types import ReplyKeyboardMarkup, KeyboardButton, FSInputFile, CallbackQuery, Message, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.utils.keyboard import InlineKeyboardBuilder, ReplyKeyboardBuilder

from datetime import datetime, timedelta

from apscheduler.triggers.cron import CronTrigger

from app.settings import settings

from db.repositories.user_settings import (get_receive_schedule,notify_user,get_homework_notify,
                                   set_homework_notify,set_user_theme)
from db.repositories.users import (create_user,
                                   get_user_credentials,
                                   get_telegram_id,
                                   delete_user,
                                   is_user_registered,)

from db.services.backup_service import create_backup

from app.parserdata import (generate_weekly_schedule,
                            generate_day_schedule,
                            process_homework_data,
                            create_homework_image,
                            get_user_homework,
                            create_homework_image)

import os, asyncio, sys, time, glob, psycopg2

from concurrent.futures import ProcessPoolExecutor

from typing import Optional, Tuple

from db.repositories.users import get_user_by_telegram_id
from db.repositories.user_settings import update_notifications
from db.repositories.users import is_user_exists

from app.logger import logger

bot_token = getattr(settings, "TOKEN", None) or os.getenv("TOKEN") or os.getenv("BOT_TOKEN")
if not bot_token:
    logger.warning("BOT_TOKEN not found — бот будет работать в ограниченном режиме")
    bot = None
    dp = Dispatcher()
else:
    bot = Bot(token=bot_token)
    dp = Dispatcher()

registration_data = {}
COOLDOWN_DURATION = 1
button_cooldowns = {}
scheduler = AsyncIOScheduler()
image_executor = ProcessPoolExecutor(max_workers=1)

async def run_blocking_in_process(func, *args, **kwargs):
    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(image_executor, lambda: func(*args, **kwargs))


def get_credentials_for_schedule(user_id: int):
    try:
        if user_id is None:
            return DEFAULT_SCHEDULE_LOGIN, DEFAULT_SCHEDULE_PASSWORD

        if is_user_registered(user_id):
            creds = get_user_credentials(user_id)
            if creds and creds[0] and creds[1]:
                return creds  # (login, password)
        # fallback to default
        return DEFAULT_SCHEDULE_LOGIN, DEFAULT_SCHEDULE_PASSWORD
    except Exception as e:
        logger.exception("get_credentials_for_schedule error: %s", e)
        return DEFAULT_SCHEDULE_LOGIN, DEFAULT_SCHEDULE_PASSWORD


async def start_registration(chat_target, user_id):
    registration_data[user_id] = {"step": "login"}
    if hasattr(chat_target, "chat"):
        target = chat_target.chat.id
    else:
        target = chat_target
    await bot.send_message(chat_id=target, text="Вы не зарегистрированы. Пожалуйста, введите ваш логин для регистрации:")

def get_log_pass(user_id: int):
    if not is_user_exists(user_id):
        return None, None
    usertg = get_user_by_telegram_id(user_id)
    if not usertg:
        return None, None
    return usertg["login"], usertg["password"]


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



def get_reply_keyboard(is_registered: bool):
    builder = ReplyKeyboardBuilder()
    if not is_registered:
        builder.button(text="Расписание")
        builder.button(text="Зарегистрироваться")
    else:
        builder.button(text="Расписание")
        builder.button(text="Профиль")
    builder.adjust(1)
    return builder.as_markup(resize_keyboard=True)

def get_inline_keyboard(is_registered: bool):
    builder = InlineKeyboardBuilder()
    if not is_registered:
        builder.button(text="📅 Расписание", callback_data="menu_schedule")
        builder.button(text="📝 Зарегистрироваться", callback_data="register")
    else:
        builder.button(text="📅 Расписание", callback_data="menu_schedule")
    builder.adjust(1)
    return builder.as_markup()


@dp.callback_query(F.data == "menu_schedule")
async def inline_schedule_menu(callback: types.CallbackQuery):
    await callback.answer()
    await callback.message.edit_text("Выберите опцию расписания:", reply_markup=get_schedule_inline_menu())

def get_schedule_inline_menu():
    builder = InlineKeyboardBuilder()
    builder.button(text="📅 Сегодня", callback_data="schedule_today")
    builder.button(text="📅 Завтра", callback_data="schedule_tomorrow")
    builder.button(text="📅 На неделю", callback_data="schedule_week")
    builder.button(text="📅 На след. неделю", callback_data="schedule_next_week")
    builder.button(text="◀️ Назад", callback_data="menu_back")
    builder.adjust(2, 2, 1)
    return builder.as_markup()
#=====ТЕКСТОВЫЕ КОМАНДЫ=====
@dp.message(F.text == "Сегодня")
async def today_image(message: types.Message):
    await generate_schedule_response(message, "today", message.from_user.id)

@dp.message(F.text == "Завтра")
async def tomorrow_image(message: types.Message):
    await generate_schedule_response(message, "tomorrow", message.from_user.id)

@dp.message(F.text == "На неделю")
async def week_image(message: types.Message):
    await generate_schedule_response(message, "week", message.from_user.id)

@dp.message(F.text == "На следующую неделю")
async def next_week_image(message: types.Message):
    await generate_schedule_response(message, "next_week", message.from_user.id)
#=====INLINE-КНОПКИ=====
@dp.callback_query(F.data == "schedule_today")
async def today_callback(callback: types.CallbackQuery):
    await generate_schedule_response(callback, "today", callback.from_user.id)

@dp.callback_query(F.data == "schedule_tomorrow")
async def tomorrow_callback(callback: types.CallbackQuery):
    await generate_schedule_response(callback, "tomorrow", callback.from_user.id)

@dp.callback_query(F.data == "schedule_week")
async def week_callback(callback: types.CallbackQuery):
    await generate_schedule_response(callback, "week", callback.from_user.id)

@dp.callback_query(F.data == "schedule_next_week")
async def next_week_callback(callback: types.CallbackQuery):
    await generate_schedule_response(callback, "next_week", callback.from_user.id)
@dp.callback_query(F.data == "menu_schedule")
async def inline_schedule_menu(callback: types.CallbackQuery):
    await callback.answer()
    await callback.message.edit_text(
        "Выберите опцию расписания:",
        reply_markup=get_schedule_inline_menu()
    )

@dp.callback_query(F.data == "menu_back")
async def inline_go_back(callback: types.CallbackQuery):
    await callback.answer()
    user_id = callback.from_user.id
    registered = is_user_registered(user_id)
    await callback.message.edit_text(
        "Выберите опцию:" + (
            "\n\n⚠️ Внимание: Вы не зарегистрированы. Некоторые функции могут быть недоступны." if not registered else ""),
        reply_markup=get_inline_keyboard(registered)
    )

async def generate_schedule_response(update: types.Message or types.CallbackQuery,period_type: str, telegram_id: int):
    if isinstance(update, types.CallbackQuery):
        try:
            await update.message.edit_reply_markup(reply_markup=None)
        except:
            pass
        message = update.message
        is_callback = True
    else:
        message = update
        is_callback = False

    # Проверка cooldown (если нужно для всех типов)
    if await check_cooldown(message, period_type.capitalize()):
        if is_callback:
            await update.answer()
        return

    # Проверка контекста пользователя
    _, chat_type, registered = await get_user_context(message)
    message_text = getattr(message, "text", "") or ""

    if chat_type == "private" and not registered and message_text not in PUBLIC_SCHEDULE_COMMANDS:
        await start_registration(message, telegram_id)
        if is_callback:
            await update.answer()
        return

    if period_type == "today":
        date = datetime.now().strftime('%Y-%m-%d')
        image_path = generate_day_schedule(date, telegram_id=telegram_id)
    elif period_type == "tomorrow":
        tomorrow = (datetime.now() + timedelta(days=1)).strftime('%Y-%m-%d')
        image_path = generate_day_schedule(tomorrow, telegram_id=telegram_id)
    elif period_type == "week":
        image_path = os.path.join(os.getcwd(), "images", f"weekly_schedule_{telegram_id}.png")
        generate_weekly_schedule(telegram_id)
    elif period_type == "next_week":
        image_path = os.path.join(os.getcwd(), "images", f"weekly_schedule_{telegram_id}.png")
        generate_weekly_schedule(telegram_id, next_week=True)
    else:
        await message.answer("Неизвестный тип расписания")
        if is_callback:
            await update.answer()
        return

    # Отправка результата
    if image_path and os.path.exists(image_path):
        image = FSInputFile(image_path)
        await message.answer_photo(photo=image)
        if is_callback:
            await message.answer(reply_markup=get_schedule_inline_menu(), text="Выберите опцию расписания:")
        json_path = image_path.rsplit('.', 1)[0] + '.json'
        if os.path.exists(json_path):
            os.remove(image_path)
            os.remove(json_path)
    else:
        await message.answer(text="Извините, не удалось сгенерировать расписание.")

    # Для callback обязательно вызываем answer()
    if is_callback:
        await update.answer()

@dp.message(Command("start"))
async def cmd_start(message: types.Message):
    user_id, chat_type, registered = await get_user_context(message)

    message_text = getattr(message, "text", "") or ""
    if chat_type == "private" and not registered and message_text not in PUBLIC_SCHEDULE_COMMANDS:
        await start_registration(message, user_id)
        return

    if message.chat.type in [ChatType.PRIVATE]:
        keyboard = get_reply_keyboard(is_user_registered(user_id))
        keyboard_type = "reply"
    else:
        keyboard = get_inline_keyboard(is_user_registered(user_id))
        keyboard_type = "inline"
    if not is_user_registered(user_id):
        warning = "⚠️ Внимание: Вы не зарегистрированы. Некоторые функции могут быть недоступны.\n\n"
    else:
        warning = ""
    await message.answer(
        f"{warning}Выберите опцию:",
        reply_markup=keyboard
    )

@dp.message(F.text == "Назад")
async def go_back(message: types.Message):
    user_id = message.from_user.id
    await cmd_start(message)

@dp.message(F.text == "Расписание")
async def schedule_menu(message: types.Message):
    user_id = message.from_user.id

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
        [InlineKeyboardButton(text="Тема 1 (дефолт)", callback_data="theme_0")],
        [InlineKeyboardButton(text="Тема 2 (фиолетовая)", callback_data="theme_1")],
        [InlineKeyboardButton(text="Тема 3 (лаймовая)", callback_data="theme_2")],
        [InlineKeyboardButton(text="Тема 4 (синея)", callback_data="theme_3")]
    ])
    await message.answer("Выберите тему оформления:", reply_markup=keyboard)

@dp.message(F.text == "Уведомление")
async def notify_menu(message: types.Message):
    user_id = message.from_user.id
    receive_schedule = get_receive_schedule(user_id)
    if receive_schedule:
        button_text = "Выключить уведомления"
        new_state = False
    else:
        button_text = "Включить уведомления"
        new_state = True

    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text=button_text, callback_data=f"toggle_{new_state}")]]
    )
    await message.answer("Выберите опцию для уведомлений:", reply_markup=keyboard)

@dp.message(F.text == "Уведомления о ДЗ")
async def notify_homework_menu(message: types.Message):
    user_id = message.from_user.id
    current = get_homework_notify(user_id)
    if current:
        btn = "Выключить уведомления о ДЗ"
        new_state = False
    else:
        btn = "Включить уведомления о ДЗ"
        new_state = True

    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text=btn, callback_data=f"toggle_hw_{new_state}")]]
    )
    await message.answer("Настройка уведомлений о ДЗ:", reply_markup=keyboard)

@dp.callback_query(lambda c: c.data.startswith("toggle_hw_"))
async def toggle_homework_notifications(callback_query: types.CallbackQuery):
    user_id, chat_type, registered = await get_user_context(callback_query)
    new_state_str = callback_query.data.rsplit("_", 1)[-1]
    new_state = new_state_str == "True"
    if chat_type != "private":
        if not registered:
            await callback_query.answer(
                "Регистрация и управление настройками доступны только в личных сообщениях. Нажмите, чтобы перейти в ЛС.",
                show_alert=True
            )
            kb = InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="Перейти в ЛС для регистрации", url=f"https://t.me/{BOT_USERNAME}?start=register")]
            ])
            if callback_query.message:
                try:
                    await callback_query.message.reply(f"{callback_query.from_user.first_name}, проверьте ЛС бота для регистрации.", reply_markup=kb)
                except Exception as n:
                    logger.exception(f"[bot_main]Не удалось отправить reply с deep-link в группу: {n}")
            return
        ok = False
        try:
            ok = set_homework_notify(user_id, new_state)
        except Exception as n:
            logger.exception(f"[bot_main]Ошибка set_homework_notify{n}")

        # уведомляем пользователя в личке
        try:
            await bot.send_message(chat_id=user_id, text=f"Уведомления о ДЗ {'включены' if new_state else 'выключены'}")
        except Exception:
            logger.exception("Не удалось отправить подтверждение в ЛС.")
        # краткий ответ в виде alert, чтобы не мусорить чат
        try:
            await callback_query.answer("Я отправил подтверждение в личные сообщения.", show_alert=True)
        except Exception:
            pass
        try:
            if callback_query.message:
                await bot.delete_message(chat_id=callback_query.message.chat.id, message_id=callback_query.message.message_id)
        except Exception:
            pass

        return
    # ------------------------
    # private chat — обычный путь
    # ------------------------
    try:
        ok = set_homework_notify(user_id, new_state)
    except Exception:
        logger.exception("Ошибка set_homework_notify")

    # Ответ пользователю в private
    try:
        await callback_query.answer(f"Уведомления о ДЗ {'включены' if new_state else 'выключены'}")
    except Exception:
        pass
    # Попытка удалить сообщение с кнопками (обычно это сообщение в private)
    try:
        if callback_query.message:
            await bot.delete_message(chat_id=callback_query.message.chat.id, message_id=callback_query.message.message_id)
    except Exception:
        pass
    try:
        if not is_user_registered(user_id):
            warning = "⚠️ Внимание: Вы не зарегистрированы.\n\n"
            keyboard = ReplyKeyboardMarkup(
                keyboard=[[KeyboardButton(text="Зарегистрироваться")]],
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
    except Exception:
        logger.exception("Не удалось отправить меню после toggle_hw_")

@dp.callback_query(lambda c: c.data.startswith("theme_"))
async def change_theme(callback_query: types.callback_query):
    user_id = callback_query.from_user.id
    theme_id = int(callback_query.data.split("_")[1])

    # Сохраняем тему в БД
    set_user_theme(user_id, theme_id)

    await callback_query.answer(f"Тема №{theme_id} установлена")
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

@dp.message(F.text == "Профиль")
async def profile_menu(message: types.Message):
    user_id = message.from_user.id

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

BOT_USERNAME = "Top_Time_Table_Bot"



async def get_user_context(obj) -> Tuple[int, Optional[str], bool]:
    if isinstance(obj, CallbackQuery):
        user = obj.from_user
        msg = obj.message
        chat_type = msg.chat.type if msg else None
    elif isinstance(obj, Message):
        user = obj.from_user
        msg = obj
        chat_type = msg.chat.type
    else:
        raise ValueError("obj must be Message or CallbackQuery")

    user_id = user.id
    registered = is_user_registered(user_id)
    return user_id, chat_type, registered

@dp.message(F.text == "Зарегистрироваться")
async def start_register(message: types.Message):
    if message.chat.type != "private":
        # в группе: напомним, и предложим ссылку
        bot_username = BOT_USERNAME
        kb = InlineKeyboardMarkup(
            inline_keyboard=[
                [InlineKeyboardButton(text="Перейти в ЛС для регистрации", url=f"https://t.me/{bot_username}?start=register")]
            ]
        )
        # можно отправить короткое сообщение в чат
        await message.reply(f"{message.from_user.mention()}, регистрация доступна только в личных сообщениях. Откройте ЛС с ботом и нажмите кнопку.", reply_markup=kb)
        return
    else:
        user_id = message.from_user.id

        if not is_user_registered(user_id):
            await message.answer("Пожалуйста, введите ваш логин:")
            registration_data[user_id] = {"step": "login"}
        else:
            await message.answer("Вы уже зарегистрированы.")



@dp.message(F.text == "Удалить аккаунт")
async def delete_account(message: types.Message):
    user_id = message.from_user.id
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
            await callback_query.message.edit_text("✅ Ваш аккаунт был удалён.")
            await cmd_start(callback_query.message)
        else:
            await callback_query.message.edit_text("⚠️ Аккаунт не найден.")
    else:
        await callback_query.message.edit_text("Удаление отменено.")

async def send_schedule(bot: Bot, telegram_id: int):
    today = (datetime.now()).strftime('%Y-%m-%d')

    image_path = generate_day_schedule(today, telegram_id=telegram_id)
    if image_path and os.path.exists(image_path):
        image = FSInputFile(image_path)
        await bot.send_photo(chat_id=telegram_id, photo=image, disable_notification=True)
        json_path = image_path.rsplit('.', 1)[0] + '.json'
        if os.path.exists(json_path):
            os.remove(image_path)
            os.remove(json_path)
    else:
        await bot.send_message(chat_id=telegram_id, text="Извините, не удалось сгенерировать расписание.", disable_notification=True)

async def send_overdue_homework(bot, user_id):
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
    await run_blocking_in_process(create_homework_image, overdue, output_file, user_id=user_id)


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
            logger.error(f"Ошибка при отправке {user_id}: {e}")


@dp.message(F.text == "Уведомления о ДЗ тест")
async def test_homework_notify(message: types.Message):
    user_id = message.from_user.id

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
        image_path = await run_blocking_in_process(create_homework_image, homework_data, output_file, days_before=3, limit=4, user_id=user_id)
        if not image_path or not os.path.exists(image_path):
            await message.answer("⚠️ Не удалось сгенерировать изображение ДЗ.")
            return
        await message.answer("📝 Домашние задания с ближайшими дедлайнами:")
        image = FSInputFile(image_path)
        await message.answer_photo(photo=image)

        os.remove(image_path)

    except Exception as e:
        logger.error(f"Ошибка при генерации картинки ДЗ: {e}")
        await message.answer("⚠️ Ошибка при генерации изображения.")

async def send_schedule_to_users():
    if bot is None:
        logger.warning("Skipping send_schedule_to_users — bot not created (no token).")
        return
    today = datetime.now()
    if today.weekday() >= 5:  # 5 = Saturday, 6 = Sunday
        return
    telegram_ids = get_telegram_id()  # Получаем список пользователей
    for telegram_id in telegram_ids:
        await send_schedule(bot, telegram_id)

async def send_overdue_homework_to_users():
    logger.info("=== HOMEWORK JOB START ===")

    user_ids = get_telegram_id()

    logger.info("Users found: %s", user_ids)

    for user_id in user_ids:
        logger.info("Processing user %s", user_id)

        if not get_receive_schedule(user_id):
            logger.info("Notifications disabled for %s", user_id)
            continue

        logger.info("Notifications enabled for %s", user_id)

        await send_overdue_homework(bot, user_id)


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
        logger.error(e)


@dp.message()
async def process_registration(message: types.Message):
    user_id = message.from_user.id
    if is_user_exists(user_id):
        await message.answer("Вы уже зарегистрированы")
        return

    if user_id not in registration_data:
        registration_data[user_id] = {"step": "login"}
        await message.answer("Введите ваш логин:")
        return

    step = registration_data[user_id]["step"]

    if step == "login":
        registration_data[user_id]["login"] = message.text
        registration_data[user_id]["step"] = "password"
        await message.answer("Теперь введите ваш пароль:")

    elif step == "password":
        login = registration_data[user_id]["login"]
        password = message.text
        create_user(user_id, login, password)
        await message.answer("Вы успешно зарегистрированы!")
        del registration_data[user_id]
        await cmd_start(message)

        logger.info(f"Пользователь {user_id} создан")
        logger.debug(f"Логин: {login}")


def schedule_jobs():
    try:
        # всегда replace_existing=True чтобы не дублировать джобы
        scheduler.add_job(send_overdue_homework_to_users,
                          CronTrigger(hour=settings.NOTIFY_HW_HOUR, minute=settings.NOTIFY_HW_MINUTE),
                          id="homework_notify",
                          replace_existing=True)

        scheduler.add_job(send_schedule_to_users,
                          CronTrigger(day_of_week='mon-fri', hour=settings.NOTIFY_HOUR, minute=settings.NOTIFY_MINUTE),
                          id="daily_message",
                          replace_existing=True)

        scheduler.add_job(
            create_backup,
            CronTrigger(hour=3, minute=0),
            id="db_backup",
            replace_existing=True)

        if not scheduler.running:
            scheduler.start()
            logger.info("Jobs: %s", scheduler.get_jobs())
    except Exception as e:
        logger.exception("schedule_jobs error: %s", e)

async def startup():
    logger.info("Запуск: ensure_tables_exist -> schedule_jobs -> polling (если есть токен)")
    schedule_jobs()
    if bot is None:
        logger.warning("Bot token отсутствует — пропускаем dp.start_polling (бот в ограниченном режиме).")
        while True:
            await asyncio.sleep(3600)
    else:
        await dp.start_polling(bot)
@dp.callback_query(lambda c: c.data.startswith("toggle_"))
async def toggle_notifications(callback_query: types.CallbackQuery):
    telegram_id = callback_query.from_user.id

    new_receive_schedule = callback_query.data.split("_")[1] == "True"

    user = get_user_by_telegram_id(telegram_id)

    if user:
        update_notifications(user["id"], new_receive_schedule)

    await callback_query.answer(
        f"Уведомления {'включены' if new_receive_schedule else 'выключены'}"
    )

    await bot.delete_message(
        chat_id=telegram_id,
        message_id=callback_query.message.message_id
    )

    if not is_user_exists(telegram_id):
        warning = "⚠️ Внимание: Вы не зарегистрированы. Некоторые функции могут быть недоступны.\n\n"
        keyboard = ReplyKeyboardMarkup(
            keyboard=[[KeyboardButton(text="Зарегистрироваться")]],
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

    await bot.send_message(
        chat_id=telegram_id,
        text=f"{warning}Настройки уведомлений изменены, выберите опцию:",
        reply_markup=keyboard
    )

if __name__ == "__main__":

    try:
        asyncio.run(startup())
    except (KeyboardInterrupt, SystemExit):
        logger.info("Shutting down")
    finally:
        try:
            if scheduler.running:
                scheduler.shutdown(wait=False)
        except Exception:
            pass
    image_executor.shutdown(wait=False)



