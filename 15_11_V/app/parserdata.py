import requests
import xml.etree.ElementTree as ET
import json
import os
from PIL import Image, ImageDraw, ImageFont
from datetime import datetime, timedelta
from app.settings import settings
from app.db_handle import get_user_theme,themes

auto_date = False
api_url = 'https://msapi.top-academy.ru/api/v2/schedule/operations/get-by-date'


def get_token():
    api_url = 'https://msapi.top-academy.ru/api/v2/schedule/operations/get-by-date'
    payload = {"application_key": "6a56a5df2667e65aab73ce76d1dd737f7d1faef9c52e8b8c55ac75f565d8e8a6",
               'username': settings.LOGIN, 'password': settings.PASSWORD}
    headers = {
        'accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7',
        'cookie': '_ym_uid=1720006288284803679; _ym_d=1720006288; _gid=GA1.2.1008567752.1725814415; AMP_MKTG_374706fa2b=JTdCJTdE; AMP_374706fa2b=JTdCJTIyZGV2aWNlSWQlMjIlM0ElMjI1ZDQ0YzViNS02YjJjLTQ2Y2QtOTllZi1jZWI1ZWFjZThjMjAlMjIlMkMlMjJ1c2VySWQlMjIlM0ElMjIxMTZfX1pyYXpoX2JsNTglMjIlMkMlMjJzZXNzaW9uSWQlMjIlM0ExNzI2NTE2ODQ1OTQ1JTJDJTIyb3B0T3V0JTIyJTNBZmFsc2UlN0Q=; _ym_isad=1; cf_chl_rc_ni=1; cf_clearance=_.YQUdI.JMlakXCm7H6VCauwSF5ijAudr9I8_MZz42o-1726600218-1.2.1.1-7AuVjd88KfK.Fo0W1em4zdcl849gZ5hNB8l.mI86Xj8YyyBfJnh0Xnc.xQZ5uWtfdeoEwtZZiHppcEQkfZfgiPgXHXJkAOLokcgTVWoDpb42Wrce7vUGSp.gqTLyOF21SbQp7odgCh._h666yq8OelaXi3pjhk5_3dDNtMTIjqphiSPFdQzqZrhw0jHNDw9H_Va5MZMZBdTyhWay3Eku_jVEW0XLylViqefdmoKh9IFUWwXLfrBgjS.5.XXXp_if6bbguODBXgBywIK_jyEDljGCagu8P46H.8QRecVo6gMpYos1_e0weI6Ug08e7y.80QPgV_s19SfcX.TYklYsQP3ztXnXG0XcfM.iDynRoF66JQd0om2Gj6Q4l3559wfXRE1nD0pJ6VzkCm3a.6Lt6REIFr8wQKiguJFvXL85enQ; _ga_4T527SXN5B=GS1.1.1726600205.76.1.1726600219.0.0.0; _ga=GA1.1.1836892063.1720006286',
        'Referer': 'https://journal.top-academy.ru/ru/main/schedule/page/index',
    }
    refresh_token_url = "https://msapi.top-academy.ru/api/v2/auth/login"
    response = requests.post(refresh_token_url, data=payload, headers={'referer': 'https://journal.top-academy.ru/'})
    if response.ok:
        token = response.json().get("access_token")
        return token
    else:
        print("Ошибка получения токена:", response.status_code)
        return None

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
    api_url = 'https://msapi.top-academy.ru/api/v2/schedule/operations/get-by-date'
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
    api_response = session.get(api_url, headers=headers, params=params)
    print("Ответ API:", api_response.text)

    if api_response.ok:
        try:
            schedule_json = parse_schedule(api_response.content)
            return schedule_json
        except ET.ParseError:
            print("Ошибка разбора XML:", api_response.text)
            return None
    else:
        print("Ошибка при получении данных:", api_response.status_code)
        return None

def rounded_rectangle(draw, xy, corner_radius, fill=None, outline=None, outline_width=3):
    draw.rounded_rectangle(xy, radius=corner_radius, fill=fill, outline=outline, width=outline_width)

def get_weekday(date_str):
    date_obj = datetime.strptime(date_str, "%Y-%m-%d")
    days_of_week = ['Понедельник', 'Вторник', 'Среда', 'Четверг', 'Пятница', 'Суббота', 'Воскресенье']
    return days_of_week[date_obj.weekday()]

def wrap_text(draw, text, position, max_width, font, fill=(0, 0, 0)):
    lines = []
    words = text.split()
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
        theme_id = get_user_theme(user_id)
    else:
        theme_id = 4
    theme = themes[theme_id]

    background_color = theme['background']
    text_color = theme['text']
    outline_color = theme['outline']
    header_fill_color = theme['header_fill']
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
    font_path = os.path.join(BASE_DIR, "fonts", "ARIAL.TTF")

    if schedule_data:
        date = schedule_data[0]['date']
        weekday = get_weekday(date)
        width, height = 1080, 350 * len(schedule_data)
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
              font=header_font, fill=(text_color), anchor="mm")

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

            wrap_text(draw, subject, (start_x + 20, block_y1 + 20),
                      block_width - 40, subject_font, fill=(text_color))
            draw.text((start_x + 25, block_y1 + 190), time_range,
                      font=time_font, fill=(80, 80, 80))
            draw.text((start_x + 25, block_y1 + 240), teacher,
                      font=teacher_font, fill=(120, 120, 120))

    image.save(output_file)



def generate_day_schedule(input_date, user_id=None):
    token = get_token()
    if not token:
        print("Не удалось получить токен")
        return

    day_schedule = fetch_schedule(token, input_date)
    if not day_schedule:
        print(f"Не удалось получить расписание для {input_date}")
        return

    directory = './SelectSchedule/'
    file_name_base = f"schedule_{input_date}"
    file_name_json = f"{file_name_base}.json"
    file_name_image = f"{file_name_base}.png"

    save_to_json(day_schedule, file_name_json, directory)
    output_image_path = os.path.join(directory, file_name_image)
    create_schedule_image(day_schedule, output_image_path, user_id=user_id)

    print(f"JSON и изображение для пользователя {user_id} на дату {input_date} сохранены в папку {directory}")

    return output_image_path

def create_for_week_schedule_image(schedule_data, image, day_name):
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
        fill=(0, 128, 192),
        outline=(0, 64, 128),
        outline_width=4
    )
    draw.text((width // 2, header_start_y + header_height // 2),
              day_name, font=header_font, fill=(255, 255, 255), anchor="mm")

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
            fill=(245, 245, 245),
            outline=(0, 128, 192),
            outline_width=4
        )
        draw.text((width // 2, start_y + block_height // 2),
                  "На этот день пар нет", font=subject_font,
                  fill=(128, 128, 128), anchor="mm")
    else:
        for idx, lesson in enumerate(schedule_data):
            block_y1 = start_y + idx * (block_height + gap)
            block_y2 = block_y1 + block_height
            rounded_rectangle(
                draw,
                [(start_x, block_y1), (start_x + block_width, block_y2)],
                corner_radius=20,
                fill=(245, 245, 245),
                outline=(0, 128, 192),
                outline_width=4
            )

            subject = lesson.get("subject", "Нет пары")
            teacher = lesson.get("teacher", "")
            time_range = f"{lesson.get('started_at')} - {lesson.get('finished_at')}"

            wrap_text(draw, subject, (start_x + 20, block_y1 + 20),
                      block_width - 40, subject_font, fill=(0, 0, 0))
            draw.text((start_x + 25, block_y1 + 200), time_range,
                      font=time_font, fill=(80, 80, 80))
            draw.text((start_x + 25, block_y1 + 245), teacher,
                      font=teacher_font, fill=(120, 120, 120))

def get_week_schedule(token):
    today = datetime.today()
    start_of_week = today - timedelta(days=today.weekday())
    days_of_week = {0: "1", 1: "2", 2: "3", 3: "4", 4: "5", 5: "6"}
    week_schedule = {}

    for day_offset in range(6):
        day_date = (start_of_week + timedelta(days=day_offset)).strftime('%Y-%m-%d')
        day_name = days_of_week[day_offset]
        file_name = f"schedule_{day_name}.json"

        day_schedule = fetch_schedule(token, day_date)
        week_schedule[day_name] = day_schedule if day_schedule else []

        save_to_json(week_schedule[day_name], file_name)
        print(f"Расписание для {day_name} сохранено в ./schedule/{file_name}")

    return week_schedule
def load_schedule_from_json(file_path):
    with open(file_path, 'r', encoding='utf-8') as file:
        return json.load(file)
def generate_weekly_schedule(telegram_id, schedule_folder='./images/', schedule_directory='./SelectSchedule/'):
    token = get_token()
    get_week_schedule(token)
    if not os.path.exists(schedule_directory):
        print(f"Папка расписания '{schedule_directory}' не найдена. Попробуйте создать её вручную.")
        os.makedirs(schedule_directory)
        return

    if not os.path.exists(schedule_folder):
        os.makedirs(schedule_folder)

    today = datetime.today()
    base_date = today - timedelta(days=today.weekday())

    day_width = 1080 // 3 * 2
    day_height = 1500

    days_of_week = ['Понедельник', 'Вторник', 'Среда', 'Четверг', 'Пятница']

    weekly_image = Image.new('RGB', (day_width * len(days_of_week), day_height), color=(255, 255, 255))

    for i, day_name in enumerate(days_of_week):
        current_date = base_date + timedelta(days=i)
        current_date_str = current_date.strftime("%Y-%m-%d")

        json_file_path = os.path.join(schedule_directory, f'schedule_{i + 1}.json')
        if os.path.exists(json_file_path):
            daily_schedule_data = load_schedule_from_json(json_file_path)
        else:
            print(f"Файл {json_file_path} не найден. Используется пустое расписание для {current_date_str}")
            daily_schedule_data = []

        daily_image = Image.new('RGB', (day_width, day_height), color=(245, 245, 245))
        create_for_week_schedule_image(daily_schedule_data, daily_image, day_name)
        weekly_image.paste(daily_image, (i * day_width, 0))

        day_output_file = os.path.join(schedule_folder, f'schedule_{telegram_id}_{current_date_str}.png')
        daily_image.save(day_output_file)
        print(f"Файл изображения {day_output_file} успешно создан.")

    output_file = os.path.join(schedule_folder, f'weekly_schedule_{telegram_id}.png')
    weekly_image.save(output_file)
    print(f"Общее изображение расписания на неделю сохранено в {output_file}.")



