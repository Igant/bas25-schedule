import os
import sys
import requests

BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN")
CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID")
API = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
GITHUB_API = "https://api.github.com/repos/Igant/bas25-schedule"
HEADERS = {"Accept": "application/vnd.github+json"}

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

def github_get(path):
    response = requests.get(f"{GITHUB_API}/{path}", headers=HEADERS, timeout=20)
    response.raise_for_status()
    return response.json()

mode = sys.argv[1] if len(sys.argv) > 1 else "error"

if mode == "health":
    import json
    from datetime import datetime, timezone
    from zoneinfo import ZoneInfo

    with open("schedule.json", encoding="utf-8") as file:
        schedule = json.load(file)

    # Check that both GitHub Actions workflows are enabled.
    update_workflow = github_get("actions/workflows/update.yml")
    health_workflow = github_get("actions/workflows/healthcheck.yml")
    actions_on = (
        update_workflow.get("state") == "active"
        and health_workflow.get("state") == "active"
    )

    # Check the latest timetable scan.
    runs = github_get("actions/workflows/update.yml/runs?per_page=1").get("workflow_runs", [])
    if not runs:
        raise RuntimeError("No timetable update workflow runs found")
    latest = runs[0]
    run_ok = latest.get("status") == "completed" and latest.get("conclusion") == "success"
    run_busy = latest.get("status") in ("queued", "in_progress", "pending")

    # Check whether the last run's commit step succeeded.
    commit_ok = False
    commit_label = "не удалось проверить"
    jobs = github_get(f"actions/runs/{latest['id']}/jobs?per_page=20").get("jobs", [])
    for job in jobs:
        for step in job.get("steps", []):
            if step.get("name") == "Commit schedule data":
                if step.get("conclusion") == "success":
                    commit_ok = True
                    commit_label = "🟢 работает"
                elif step.get("conclusion") == "skipped":
                    # No data change is not a failure; the workflow still completed.
                    commit_ok = run_ok
                    commit_label = "🟢 работает (изменений не было)"
                elif step.get("conclusion") in ("failure", "cancelled", "timed_out", "action_required"):
                    commit_label = "🔴 ошибка"
                elif step.get("conclusion") is None and run_busy:
                    commit_label = "🟡 ожидает завершения обновления"
                else:
                    commit_label = "🟡 статус пока не определён"
                break

    # Read the actual latest commit timestamp for schedule.json.
    schedule_commit = github_get("commits?path=schedule.json&per_page=1")
    if schedule_commit:
        commit = schedule_commit[0]
        commit_data = commit.get("commit", {})
        commit_date = (commit_data.get("committer") or commit_data.get("author") or {}).get("date")
        commit_message = commit_data.get("message", "").splitlines()[0]
        if commit_date:
            dt = datetime.fromisoformat(commit_date.replace("Z", "+00:00")).astimezone(ZoneInfo("Europe/Moscow"))
            schedule_updated = dt.strftime("%d.%m.%Y в %H:%M МСК")
        else:
            schedule_updated = "время неизвестно"
    else:
        schedule_updated = "коммит не найден"
        commit_message = "нет данных"

    checked = datetime.now(timezone.utc).astimezone(ZoneInfo("Europe/Moscow")).strftime("%d.%m.%Y в %H:%M МСК")

    if run_ok:
        monitor_label = "🟢 работает — последний запуск успешен"
    elif run_busy:
        monitor_label = "🟡 сейчас выполняется"
    else:
        monitor_label = "🔴 ошибка — " + str(latest.get("conclusion") or latest.get("status"))

    actions_label = "🟢 включён" if actions_on else "🔴 выключен или недоступен"
    commit_status = commit_label
    if not commit_ok and commit_label == "не удалось проверить":
        commit_status = "🟡 статус шага не найден"

    send("\n".join([
        "╭━━━━━━━━━━━━━━━━━━╮",
        "     🛠 БАС-25 | СТАТУС СИСТЕМЫ",
        "╰━━━━━━━━━━━━━━━━━━╯",
        "",
        f"⚙️ GitHub Actions: {actions_label}",
        f"📡 Мониторинг расписания: {monitor_label}",
        f"💾 Запись коммита: {commit_status}",
        "",
        f"📅 Расписание на: {schedule.get('schedule_for', 'дата не указана')}",
        f"🕒 Последнее обновление файла: {schedule_updated}",
        f"🧾 Последний коммит: {commit_message}",
        "",
        f"🔍 Проверка выполнена: {checked}",
        f"🔗 Последний запуск: {latest.get('html_url', '')}"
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
