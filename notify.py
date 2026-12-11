import os
import sys
import requests

BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN")
CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID")
API = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"

def send(text):
    if not BOT_TOKEN or not CHAT_ID:
        raise RuntimeError("Missing TELEGRAM_BOT_TOKEN or TELEGRAM_CHAT_ID GitHub Actions secrets")
    response = requests.post(
        API,
        json={"chat_id": CHAT_ID, "text": text, "disable_web_page_preview": True},
        timeout=20
    )
    response.raise_for_status()
    data = response.json()
    if not data.get("ok"):
        raise RuntimeError(f"Telegram API error: {data}")

mode = sys.argv[1] if len(sys.argv) > 1 else "error"

if mode == "health":
    import json
    from datetime import datetime, timezone
    with open("schedule.json", encoding="utf-8") as file:
        schedule = json.load(file)
    runs_response = requests.get(
        "https://api.github.com/repos/Igant/bas25-schedule/actions/workflows/update.yml/runs?per_page=1",
        headers={"Accept": "application/vnd.github+json"},
        timeout=20
    )
    runs_response.raise_for_status()
    runs = runs_response.json().get("workflow_runs", [])
    if not runs:
        raise RuntimeError("No timetable update workflow runs found")
    latest = runs[0]
    checked = datetime.now(timezone.utc).strftime("%d.%m.%Y %H:%M UTC")
    if latest.get("status") == "completed" and latest.get("conclusion") == "success":
        status = "🟢 Основной мониторинг расписания: работает (последний запуск успешен)."
    elif latest.get("status") in ("queued", "in_progress", "pending"):
        status = "🟡 Основной мониторинг расписания сейчас выполняется."
    else:
        status = "🔴 В последнем запуске основного мониторинга ошибка: " + str(latest.get("conclusion") or latest.get("status"))
    send("\n".join([
        "Проверка БАС-25",
        status,
        "GitHub Actions и файл расписания доступны.",
        f"Последнее расписание: {schedule.get('schedule_for', 'дата не указана')}",
        f"Проверено: {checked}",
        latest.get("html_url", "")
    ]))
elif mode == "test":
    send("🧪 Тест уведомлений БАС-25 прошёл! Бот подключён и может присылать обновления расписания и ошибки.")
elif mode == "success":
    import json
    with open("schedule.json", encoding="utf-8") as file:
        schedule = json.load(file)
    lines = [
        "✅ Расписание БАС-25 обновилось!",
        f"📅 На дату: {schedule.get('schedule_for', 'не указана')}",
        ""
    ]
    for lesson in schedule.get("lessons", []):
        lines.append(
            f"{lesson.get('pair', '?')} пара — {lesson.get('subject', 'Предмет не распознан')}\n"
            f"🏫 {lesson.get('room', 'Аудитория не указана')}\n"
            f"👨‍🏫 {lesson.get('teacher', 'Преподаватель не указан')}"
        )
    lines.extend(["", f"Источник: {schedule.get('post_url', '')}"])
    send("\n".join(lines))
else:
    send(
        "⚠️ Ошибка при обновлении расписания БАС-25.\n"
        "Старое расписание сохранено. GitHub Actions автоматически повторит проверку.\n"
        "Подробности: https://github.com/Igant/bas25-schedule/actions"
    )
