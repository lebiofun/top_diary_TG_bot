from __future__ import annotations
import os
from PIL import Image, ImageDraw, ImageFont
from datetime import datetime, timedelta
from app.settings import settings, themes

auto_date = False
import re
import json
import requests
import xml.etree.ElementTree as ET
import asyncio
import aiohttp
from app.logger import logger
from db.repositories.users import get_user_by_telegram_id, get_user_credentials
from db.repositories.user_settings import get_settings, get_user_theme
from db.services.auth_service import refresh_token




async def get_current_group_id(session, token, telegram_id: int):
    url = "https://msapi.top-academy.ru/api/v2/settings/user-info"
    headers = {
        "accept": "application/xml",
        "authorization": f"Bearer {token}",
        "Referer": "https://journal.top-academy.ru/ru/main/schedule/page/index",
        "User-Agent": "Mozilla/5.0"
    }

    response = session.get(url, headers=headers)
    logger.info("status user-info: %s", response.status_code)

    if response.status_code == 401:
        logger.error("Токен истёк, пробуем обновить...")
        token = refresh_token(telegram_id)
        if not token:
            logger.warning("Не удалось обновить токен")
            return None
        headers["authorization"] = f"Bearer {token}"
        response = session.get(url, headers=headers)

    if not response.ok:
        logger.error("Ошибка получения user-info: %s %s", response.status_code, response.text[:300])
        return None

    try:
        root = ET.fromstring(response.text)
        group_id_element = root.find("current_group_id")
        if group_id_element is not None:
            group_id = group_id_element.text
            logger.debug("current_group_id = %s", group_id)
            return group_id
        else:
            logger.warning("Тег current_group_id не найден")
            return None
    except ET.ParseError as e:
        logger.error("Ошибка парсинга XML: %s", e)
        return None

def clean_xml_text(xml_text: str) -> str:
    xml_text = re.sub(r'[\x00-\x08\x0B-\x0C\x0E-\x1F]', '', xml_text)
    xml_text = re.sub(r'&(?!amp;|lt;|gt;|quot;|apos;)', '&amp;', xml_text)
    return xml_text

async def fetch_page(session, token, group_id, page, status=3, hw_type=0):
    url = f"https://msapi.top-academy.ru/api/v2/homework/operations/list?page={page}&status={status}&type={hw_type}&group_id={group_id}"
    headers = {
        'accept': 'application/xml',
        'authorization': f'Bearer {token}',
        'Referer': 'https://journal.top-academy.ru/ru/main/schedule/page/index',
        'User-Agent': 'Mozilla/5.0'
    }

    async with session.get(url, headers=headers) as response:
        text = await response.text()
        if response.status != 200:
            logger.error(f"страница {page} -> ошибка {response.status}")
            return []
        if not text.strip().startswith('<?xml'):
            logger.warning(f"страница {page} -> не XML (возможно Cloudflare)")
            return []
        try:
            cleaned = clean_xml_text(text)
            root = ET.fromstring(cleaned)
            items = root.findall("item")
            hw_list = [{child.tag: (child.text or "").strip() for child in item} for item in items]
            logger.info(f"страница {page}: {len(hw_list)} элементов")
            return hw_list
        except ET.ParseError as e:
            logger.warning(f"страница {page}: ошибка XML {e}")
            return []


async def fetch_all_homework(token, group_id, max_pages=20):
    async with aiohttp.ClientSession() as session:
        tasks = [asyncio.create_task(fetch_page(session, token, group_id, page))
                 for page in range(1, max_pages + 1)]
        results = await asyncio.gather(*tasks)
        all_hw = [hw for sublist in results for hw in sublist]
        logger.debug(f"\nВсего собрано: {len(all_hw)} ДЗ")
        return all_hw

def process_homework_data(homework_list):
    seen_ids = set()
    unique = []
    for hw in homework_list:
        hw_id = hw.get("id")
        if hw_id and hw_id not in seen_ids:
            seen_ids.add(hw_id)
            unique.append(hw)

    def parse_date(hw):
        try:
            return datetime.strptime(hw.get("completion_time", ""), "%Y-%m-%d")
        except Exception:
            return datetime.max

    sorted_hw = sorted(unique, key=parse_date)
    logger.debug(f"После очистки осталось: {len(sorted_hw)} ДЗ")
    return sorted_hw

async def get_user_homework(telegram_id: int, max_pages=10):
    session = requests.Session()
    token = refresh_token(telegram_id)
    if not token:
        logger.error("Не удалось получить токен")
        return []

    group_id = await get_current_group_id(session, token, telegram_id)
    if not group_id:
        logger.error("Не удалось получить group_id")
        return []

    all_hw = await fetch_all_homework(token, group_id, max_pages=max_pages)
    clean_hw = process_homework_data(all_hw)
    return clean_hw

def save_to_json(data, file_name, directory='./SelectSchedule/'):
    if not os.path.exists(directory):
        os.makedirs(directory)

    file_path = os.path.join(directory, file_name)
    with open(file_path, 'w', encoding='utf-8') as json_file:
        json.dump(data, json_file, ensure_ascii=False, indent=4)

def parse_schedule(api_response_content):
    root = ET.fromstring(api_response_content)
    schedule = []
    for item in root.findall('item'):
        lesson_info = {
            "date": item.find('date').text,
            "lesson": item.find('lesson').text,
            "started_at": item.find('started_at').text,
            "finished_at": item.find('finished_at').text,
            "teacher": item.find('teacher_name').text,
            "subject": item.find('subject_name').text
        }
        schedule.append(lesson_info)
    return schedule

def fetch_schedule(token, date):
    session = requests.Session()
    payload = {"application_key": "6a56a5df2667e65aab73ce76d1dd737f7d1faef9c52e8b8c55ac75f565d8e8a6",
               'username': settings.LOGIN, 'password': settings.PASSWORD}
    headers = {
        'accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7',
        'cookie': '_ym_uid=1720006288284803679; _ym_d=1720006288; _gid=GA1.2.1008567752.1725814415; AMP_MKTG_374706fa2b=JTdCJTdE; AMP_374706fa2b=JTdCJTIyZGV2aWNlSWQlMjIlM0ElMjI1ZDQ0YzViNS02YjJjLTQ2Y2QtOTllZi1jZWI1ZWFjZThjMjAlMjIlMkMlMjJ1c2VySWQlMjIlM0ElMjIxMTZfX1pyYXpoX2JsNTglMjIlMkMlMjJzZXNzaW9uSWQlMjIlM0ExNzI2NTE2ODQ1OTQ1JTJDJTIyb3B0T3V0JTIyJTNBZmFsc2UlN0Q=; _ym_isad=1; cf_chl_rc_ni=1; cf_clearance=_.YQUdI.JMlakXCm7H6VCauwSF5ijAudr9I8_MZz42o-1726600218-1.2.1.1-7AuVjd88KfK.Fo0W1em4zdcl849gZ5hNB8l.mI86Xj8YyyBfJnh0Xnc.xQZ5uWtfdeoEwtZZiHppcEQkfZfgiPgXHXJkAOLokcgTVWoDpb42Wrce7vUGSp.gqTLyOF21SbQp7odgCh._h666yq8OelaXi3pjhk5_3dDNtMTIjqphiSPFdQzqZrhw0jHNDw9H_Va5MZMZBdTyhWay3Eku_jVEW0XLylViqefdmoKh9IFUWwXLfrBgjS.5.XXXp_if6bbguODBXgBywIK_jyEDljGCagu8P46H.8QRecVo6gMpYos1_e0weI6Ug08e7y.80QPgV_s19SfcX.TYklYsQP3ztXnXG0XcfM.iDynRoF66JQd0om2Gj6Q4l3559wfXRE1nD0pJ6VzkCm3a.6Lt6REIFr8wQKiguJFvXL85enQ; _ga_4T527SXN5B=GS1.1.1726600205.76.1.1726600219.0.0.0; _ga=GA1.1.1836892063.1720006286',
        'Referer': 'https://journal.top-academy.ru/ru/main/schedule/page/index',
    }
    refresh_token_url = "https://msapi.top-academy.ru/api/v2/auth/login"
    headers['authorization'] = f'Bearer {token}'
    params = {'date_filter': date}
    api_response = session.get(settings.api_url, headers=headers, params=params)
    logger.debug("Ответ API: %s", api_response.text)

    if api_response.ok:
        try:
            schedule_json = parse_schedule(api_response.content)
            return schedule_json
        except ET.ParseError:
            logger.error("Ошибка разбора XML:", api_response.text)
            return None
    else:
        logger.error("Ошибка при получении данных:", api_response.status_code)
        return None

def create_homework_image(homework_data,output_file,days_before=0,limit=4,user_id=None):
    if user_id:
        user = get_user_by_telegram_id(user_id)

        if user:
            settings_data = get_settings(user["id"])
            theme_id = settings_data[2] if settings_data else 0
        else:
            theme_id = 0
    else:
        theme_id = 0

    theme = themes[theme_id]

    background_color = theme['background']
    text_color = theme['text']
    outline_color = theme['outline']
    header_fill_color = theme['header_fill']
    header_text_color = theme['header_text_color']


    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
    font_path = os.path.join(BASE_DIR, "fonts", "ARIALI.TTF")

    # --- фильтрация по дате ---
    today = datetime.now().date()
    filtered = []
    for hw in homework_data:
        completion_str = hw.get("completion_time")
        try:
            completion_date = datetime.strptime(completion_str, "%Y-%m-%d").date()
        except Exception:
            continue  # пропускаем, если дата некорректная

        delta = (completion_date - today).days
        # берём только если дедлайн в будущем и в пределах days_before
        if 0 <= delta <= days_before:
            filtered.append(hw)

    # ограничиваем
    filtered = filtered[:limit]
    for hw in homework_data:
        logger.debug(hw.get("completion_time"))
    for hw in filtered:
        logger.info(hw.get("completion_time"), hw.get("fio_teach"))

    if not filtered:
        logger.warning("Нет ДЗ подходящих под условия фильтрации.")
        return None

    # --- размеры ---
    width, height = 1080, 200+ (310* len(filtered))

    image = Image.new('RGB', (width, height), color=background_color)
    draw = ImageDraw.Draw(image)

    # --- шрифты ---
    header_font = ImageFont.truetype(font_path, 45)
    field_font = ImageFont.truetype(font_path, 30)
    comment_font = ImageFont.truetype(font_path, 26)

    # --- шапка ---
    header_height = 80
    header_width = width // 1.1
    header_start_x = (width - header_width) // 2
    header_start_y = 15

    rounded_rectangle(draw, [(header_start_x, header_start_y),
                             (header_start_x + header_width, header_start_y + header_height)],
                      corner_radius=20, fill=(header_fill_color),
                      outline=(outline_color), outline_width=4)

    draw.text((width // 2, header_start_y + header_height // 2),
              "Скоро истекает ДЗ", font=header_font,
              fill=(header_text_color), anchor="mm")

    block_width = width // 1.1
    block_height = 300
    gap = 20
    start_x = (width - block_width) // 2
    start_y = header_start_y + header_height + gap

    for idx, hw in enumerate(filtered):
        block_y1 = start_y + idx * (block_height + gap)
        block_y2 = block_y1 + block_height
        logger.debug("блок сгенерирован")
        rounded_rectangle(draw, [(start_x, block_y1),
                                 (start_x + block_width, block_y2)],
                          corner_radius=20, fill=(background_color),
                          outline=(outline_color), outline_width=4)

        fio_teach = hw.get("fio_teach", "")
        theme_hw = hw.get("theme", "")
        comment_hw = hw.get("comment", "")
        name_spec = hw.get("name_spec", "")
        completion_time = hw.get("completion_time", "")

        draw.text((start_x + 25, block_y1 + 20),
                  f"Преподаватель: {fio_teach}", font=field_font, fill=text_color)
        draw.text((start_x + 25, block_y1 + 60),
                  f"Дисциплина: {name_spec}", font=field_font, fill=text_color)
        draw.text((start_x + 25, block_y1 + 100),
                  f"Тема: {theme_hw}", font=field_font, fill=text_color)
        draw.text((start_x + 25, block_y1 + 140),
                  f"Срок: {completion_time}", font=field_font, fill=text_color)

        wrap_text(draw, comment_hw, (start_x + 25, block_y1 + 190),
                  block_width - 40, comment_font, fill=text_color)

    image.save(output_file)
    logger.debug(f"Картинка сохранена: {output_file}", today)
    return output_file

def rounded_rectangle(draw, xy, corner_radius, fill=None, outline=None, outline_width=3):
    draw.rounded_rectangle(xy, radius=corner_radius, fill=fill, outline=outline, width=outline_width)

def get_weekday(date_str):
    date_obj = datetime.strptime(date_str, "%Y-%m-%d")
    days_of_week = ['Понедельник', 'Вторник', 'Среда', 'Четверг', 'Пятница', 'Суббота', 'Воскресенье']
    return days_of_week[date_obj.weekday()]

def wrap_text(draw, text, position, max_width, font, fill=(0, 0, 0)):
    lines = []
    words = (text[:100] + "..." if len(text) > 100 else text).split()
    current_line = ""
    for word in words:
        test_line = f"{current_line} {word}".strip()
        text_bbox = draw.textbbox((0, 0), test_line, font=font)
        width = text_bbox[2] - text_bbox[0]
        if width <= max_width:
            current_line = test_line
        else:
            lines.append(current_line)
            current_line = word
    if current_line:
        lines.append(current_line)

    y_offset = 0
    for line in lines:
        draw.text((position[0], position[1] + y_offset), line, font=font, fill=fill)
        line_height = font.getbbox(line)[3] - font.getbbox(line)[1]
        y_offset += line_height + 15

def create_schedule_image(schedule_data, output_file, user_id=None):
    if user_id:
        user = get_user_by_telegram_id(user_id)

        if user:
            settings_data = get_settings(user["id"])
            theme_id = settings_data[2] if settings_data else 0
        else:
            theme_id = 0
    else:
        theme_id = 0

    theme = themes[theme_id]

    background_color = theme['background']
    text_color = theme['text']
    outline_color = theme['outline']
    header_fill_color = theme['header_fill']
    header_text_color = theme['header_text_color']
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
    font_path = os.path.join(BASE_DIR, "fonts", "ARIAL.TTF")

    if schedule_data:
        date = schedule_data[0]['date']
        weekday = get_weekday(date)
        width, height = 1080, 350 * len(schedule_data) + 80
    else:
        date = None
        weekday = ""
        width, height = 1000, 500

    image = Image.new('RGB', (width, height), color=background_color)
    draw = ImageDraw.Draw(image)

    header_font = ImageFont.truetype(font_path, 45)
    time_font = ImageFont.truetype(font_path, 35)
    subject_font = ImageFont.truetype(font_path, 40)
    teacher_font = ImageFont.truetype(font_path, 30)

    header_height = 80
    header_width = width // 1.1
    header_start_x = (width - header_width) // 2
    header_start_y = 15
    rounded_rectangle(draw, [(header_start_x, header_start_y),
                             (header_start_x + header_width, header_start_y + header_height)],
                      corner_radius=20, fill=(header_fill_color),
                      outline=(outline_color), outline_width=4)
    draw.text((width // 2, header_start_y + header_height // 2), weekday,
              font=header_font, fill=(header_text_color), anchor="mm")

    block_width = width // 1.1
    block_height = 300
    gap = 20
    start_x = (width - block_width) // 2
    start_y = header_start_y + header_height + gap

    if not schedule_data:
        rounded_rectangle(draw, [(start_x, start_y),
                                 (start_x + block_width, start_y + block_height)],
                          corner_radius=20, fill=(background_color),
                          outline=(outline_color), outline_width=4)
        draw.text((width // 2, start_y + block_height // 2),
                  "На этот день пар нет", font=subject_font,
                  fill=(text_color), anchor="mm")
    else:
        for idx, lesson in enumerate(schedule_data):
            block_y1 = start_y + idx * (block_height + gap)
            block_y2 = block_y1 + block_height
            rounded_rectangle(draw, [(start_x, block_y1),
                                     (start_x + block_width, block_y2)],
                              corner_radius=20, fill=(background_color),
                              outline=(outline_color), outline_width=4)

            subject = lesson.get("subject", "Нет пары")
            teacher = lesson.get("teacher", "")
            time_range = f"{lesson.get('started_at')} - {lesson.get('finished_at')}"

            wrap_text(draw, subject, (start_x + 25, block_y1 + 20),
                      block_width - 40, subject_font, fill=(text_color))
            draw.text((start_x + 25, block_y1 + 205), time_range,
                      font=time_font, fill=(80, 80, 80))
            draw.text((start_x + 25, block_y1 + 245), teacher,
                      font=teacher_font, fill=(120, 120, 120))

    image.save(output_file)


def clean_schedule_data(schedule_data: list) -> list:
    cleaned_data = []

    for lesson in schedule_data:
        teacher = lesson.get("teacher", "")
        subject = lesson.get("subject", "")

        if "Преподаватель практика3" in teacher and "Преддипломная практика" in subject:
            continue

        cleaned_data.append(lesson)

    return cleaned_data

def generate_day_schedule(input_date, telegram_id: int):
    token = refresh_token(telegram_id)
    if not token:
        logger.error("Не удалось получить токен")
        return

    raw_day_schedule = fetch_schedule(token, input_date)
    if not raw_day_schedule:
        logger.warning(f"Не удалось получить расписание для {input_date}")
        return

    day_schedule = clean_schedule_data(raw_day_schedule)

    directory = './SelectSchedule/'
    file_name_base = f"schedule_{input_date}"
    file_name_json = f"{file_name_base}.json"
    file_name_image = f"{file_name_base}.png"

    save_to_json(day_schedule, file_name_json, directory)
    output_image_path = os.path.join(directory, file_name_image)
    create_schedule_image(day_schedule, output_image_path, user_id=telegram_id)

    logger.debug(f"JSON и изображение для пользователя {telegram_id} на дату {input_date} сохранены в папку {directory}")

    return output_image_path

def create_for_week_schedule_image(schedule_data, image, day_name, user_id=None,next_week=False):
    if user_id:
        user = get_user_by_telegram_id(user_id)

        if user:
            settings_data = get_settings(user["id"])
            theme_id = settings_data[2] if settings_data else 3
        else:
            theme_id = 3
    else:
        theme_id = 3

    theme = themes[theme_id]

    background_color = theme['background']
    text_color = theme['text']
    outline_color = theme['outline']
    header_fill_color = theme['header_fill']
    header_text_color = theme['header_text_color']
    logger.debug("тема пользователя : %s, тема: %s", user_id, theme_id)
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
    font_path = os.path.join(BASE_DIR, "fonts", "ARIAL.TTF")
    draw = ImageDraw.Draw(image)
    width, height = image.size

    header_font = ImageFont.truetype(font_path, 45)
    time_font = ImageFont.truetype(font_path, 35)
    subject_font = ImageFont.truetype(font_path, 40)
    teacher_font = ImageFont.truetype(font_path, 30)

    header_height = 80
    header_width = width // 1.025
    header_start_x = (width - header_width) // 2
    header_start_y = 20

    rounded_rectangle(
        draw,
        [(header_start_x, header_start_y),
         (header_start_x + header_width, header_start_y + header_height)],
        corner_radius=20,
        fill=(outline_color),
        outline=(outline_color),
        outline_width=4
    )
    if next_week:
        draw.text((width // 2, header_start_y + header_height // 2),
                  day_name + " (след. неделя)", font=header_font, fill=(header_text_color), anchor="mm")
    else:
        draw.text((width // 2, header_start_y + header_height // 2),
                  day_name, font=header_font, fill=(header_text_color), anchor="mm")

    block_width = width // 1.025
    block_height = 300
    gap = 20
    start_x = (width - block_width) // 2
    start_y = header_start_y + header_height + gap

    if not schedule_data:
        rounded_rectangle(
            draw,
            [(start_x, start_y), (start_x + block_width, start_y + block_height)],
            corner_radius=20,
            fill=(background_color),
            outline=(outline_color),
            outline_width=4
        )
        draw.text((width // 2, start_y + block_height // 2),
                  "На этот день пар нет", font=subject_font,
                  fill=(text_color), anchor="mm")
    else:
        for idx, lesson in enumerate(schedule_data):
            block_y1 = start_y + idx * (block_height + gap)
            block_y2 = block_y1 + block_height
            rounded_rectangle(
                draw,
                [(start_x, block_y1), (start_x + block_width, block_y2)],
                corner_radius=20,
                fill=(background_color),
                outline=(outline_color),
                outline_width=4
            )

            subject = lesson.get("subject", "Нет пары")
            teacher = lesson.get("teacher", "")
            time_range = f"{lesson.get('started_at')} - {lesson.get('finished_at')}"

            wrap_text(draw, subject, (start_x + 25, block_y1 + 20),
                      block_width - 40, subject_font, fill=(text_color))
            draw.text((start_x + 25, block_y1 + 205), time_range,
                      font=time_font, fill=(80, 80, 80))
            draw.text((start_x + 25, block_y1 + 245), teacher,
                      font=teacher_font, fill=(120, 120, 120))

def get_week_schedule(token, next_week=False):
    today = datetime.today()
    start_of_week = today - timedelta(days=today.weekday())
    if next_week:
        start_of_week += timedelta(days=7)
        logger.info("Загружается расписание следующей недели")
    else:
        logger.info("Загружается расписание текущей недели")
    days_of_week = {0: "1", 1: "2", 2: "3", 3: "4", 4: "5", 5: "6"}
    week_schedule = {}
    for day_offset in range(6):

        day_date = (start_of_week + timedelta(days=day_offset)).strftime('%Y-%m-%d')

        day_name = days_of_week[day_offset]
        file_name = f"schedule_{day_name}.json"

        day_schedule = fetch_schedule(token, day_date)
        week_schedule[day_name] = day_schedule if day_schedule else []

        save_to_json(week_schedule[day_name], file_name)
        logger.debug(f"Расписание для {day_name} сохранено в ./schedule/{file_name}")

    return week_schedule
def load_schedule_from_json(file_path):
    with open(file_path, 'r', encoding='utf-8') as file:
        return json.load(file)
def generate_weekly_schedule(telegram_id, schedule_folder='./images/', schedule_directory='./SelectSchedule/',next_week=False):
    if telegram_id:
        user = get_user_by_telegram_id(telegram_id)

        if user:
            settings_data = get_settings(user["id"])
            theme_id = settings_data[2] if settings_data else 4
        else:
            theme_id = 4
    else:
        theme_id = 4

    theme = themes[theme_id]

    background_color = theme['background']

    token = refresh_token(telegram_id)
    get_week_schedule(token,next_week)
    if not os.path.exists(schedule_directory):
        logger.debug(f"Папка расписания '{schedule_directory}' не найдена. Попробуйте создать её вручную.")
        os.makedirs(schedule_directory)
        return

    if not os.path.exists(schedule_folder):
        os.makedirs(schedule_folder)

    days_of_week = ['Понедельник', 'Вторник', 'Среда', 'Четверг', 'Пятница']

    weekly_schedules_data = []
    max_lessons = 0

    for i in range(len(days_of_week)):
        json_file_path = os.path.join(schedule_directory, f'schedule_{i + 1}.json')
        if os.path.exists(json_file_path):
            raw_data = load_schedule_from_json(json_file_path)
            daily_schedule_data = clean_schedule_data(raw_data)
        else:
            logger.warning(f"Файл {json_file_path} не найден. Используется пустое расписание")
            daily_schedule_data = []

        weekly_schedules_data.append(daily_schedule_data)

        if len(daily_schedule_data) > max_lessons:
            max_lessons = len(daily_schedule_data)

    lessons_count_for_height = max(1, max_lessons)
    day_width = 1080 // 3 * 2
    day_height = 120 + (lessons_count_for_height * 320) + 20

    weekly_image = Image.new('RGB', (day_width * len(days_of_week), day_height), color=background_color)

    for i, day_name in enumerate(days_of_week):
        daily_schedule_data = weekly_schedules_data[i]
        daily_image = Image.new('RGB', (day_width, day_height), color=background_color)
        create_for_week_schedule_image(daily_schedule_data, daily_image, day_name, telegram_id, next_week)
        weekly_image.paste(daily_image, (i * day_width, 0))

    output_file = os.path.join(schedule_folder, f'weekly_schedule_{telegram_id}.png')
    weekly_image.save(output_file)
    logger.debug(f"Общее изображение расписания на неделю сохранено в {output_file}.")



