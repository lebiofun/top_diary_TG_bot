"""
def get_date_from_user():
    weekdays = ["понедельник", "вторник", "среда", "четверг", "пятница", "суббота", "воскресенье"]

    while True:
        user_input = input("Введите дату (формат MM-DD) или название дня недели (например, понедельник): ").strip().lower()

        try:
            if '-' in user_input:
                current_year = datetime.today().year
                date = datetime.strptime(f"{current_year}-{user_input}", "%Y-%m-%d").strftime('%Y-%m-%d')
                return date
            elif user_input in weekdays:
                today = datetime.today()
                target_day = weekdays.index(user_input)
                delta_days = (target_day - today.weekday()) % 7
                target_date = (today + timedelta(days=delta_days)).strftime('%Y-%m-%d')
                return target_date
            else:
                print("Неверный формат ввода. Попробуйте снова.")
        except ValueError:
            print("Ошибка формата даты. Попробуйте снова.")

def get_auto_date_schedule(token):
    today_date = datetime.today().strftime('%Y-%m-%d')
    day_name = get_weekday(today_date)
    schedule = fetch_schedule(token, today_date)
    if schedule:
        file_name = f"schedule_{today_date}.json"
        save_to_json(schedule, file_name)
        print(f"Расписание на {day_name} сохранено в {file_name}")
    else:
        print(f"Расписание на {day_name} не найдено.")
"""