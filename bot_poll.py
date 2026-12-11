import os
import json
import io
import requests
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
from PIL import Image, ImageDraw, ImageFont

TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
CHAT_ID = str(os.environ["TELEGRAM_CHAT_ID"])
TG = f"https://api.telegram.org/bot{TOKEN}"
GH = "https://api.github.com/repos/Igant/bas25-schedule"
MOSCOW = ZoneInfo("Europe/Moscow")
OFFSET_FILE = "telegram_offset.json"
CHECK_BUTTON = "🔄 Проверить"
REPLY_KEYBOARD = json.dumps({
    "keyboard": [[{"text": CHECK_BUTTON}]],
    "resize_keyboard": True,
    "is_persistent": True,
    "input_field_placeholder": "Нажми «Проверить» или введи /check",
}, ensure_ascii=False)
COMMANDS = json.dumps([
    {"command": "check", "description": "Проверить состояние расписания"},
    {"command": "start", "description": "Открыть меню бота"},
], ensure_ascii=False)

def gh(path):
    headers = {"Accept": "application/vnd.github+json"}
    if os.environ.get("GITHUB_TOKEN"):
        headers["Authorization"] = f"Bearer {os.environ['GITHUB_TOKEN']}"
    r = requests.get(f"{GH}/{path}", headers=headers, timeout=20)
    r.raise_for_status()
    return r.json()

def telegram(method, data=None, files=None):
    r = requests.post(f"{TG}/{method}", data=data, files=files, timeout=30)
    r.raise_for_status()
    result = r.json()
    if not result.get("ok"):
        raise RuntimeError(f"Telegram API error: {result}")
    return result

def font(size, bold=False):
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf",
    ]
    for path in candidates:
        if os.path.exists(path):
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()

def rounded(draw, box, radius, fill, outline=None, width=1):
    draw.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=width)

def make_card(report):
    w, h = 1200, 675
    im = Image.new("RGB", (w, h), "#10111b")
    d = ImageDraw.Draw(im)

    # Subtle purple glow and dark glass-like panels.
    for radius, color in [(330, "#21183d"), (240, "#19162d"), (150, "#151525")]:
        d.ellipse((w-360-radius, -180-radius, w-360+radius, -180+radius), fill=color)
    rounded(d, (42, 38, 1158, 637), 38, "#171827", "#37304f", 2)

    d.text((82, 72), "БАС-25", font=font(54, True), fill="#ffffff")
    d.text((84, 139), "SYSTEM MONITOR", font=font(22, True), fill="#a99bff")
    status = report["overall"]
    status_color = "#54d69a" if report["healthy"] else ("#f2c15c" if report["pending"] else "#ff6b79")
    rounded(d, (820, 78, 1112, 145), 24, "#25233a", status_color, 2)
    d.ellipse((846, 101, 866, 121), fill=status_color)
    d.text((884, 96), status, font=font(23, True), fill="#ffffff")

    cards = [
        ("GITHUB ACTIONS", report["actions"], report["actions_color"]),
        ("COMMIT ЗАПИСЬ", report["commit"], report["commit_color"]),
        ("ОБНОВЛЕНИЕ", report["monitor"], report["monitor_color"]),
    ]
    x_positions = [82, 445, 808]
    for (heading, value, color), x in zip(cards, x_positions):
        rounded(d, (x, 205, x+310, 340), 24, "#222337", "#34324d", 2)
        d.text((x+22, 228), heading, font=font(18, True), fill="#aaa8bd")
        d.text((x+22, 276), value, font=font(23, True), fill=color)

    rounded(d, (82, 374, 1118, 535), 24, "#202133", "#34324d", 2)
    d.text((110, 399), "РАСПИСАНИЕ НА", font=font(17, True), fill="#aaa8bd")
    d.text((110, 432), report["date"], font=font(29, True), fill="#ffffff")
    d.text((600, 399), "ПОСЛЕДНЕЕ ОБНОВЛЕНИЕ ФАЙЛА", font=font(17, True), fill="#aaa8bd")
    d.text((600, 432), report["updated"], font=font(25, True), fill="#ffffff")

    d.text((84, 572), "BAS-25  •  AUTOMATED SCHEDULE MONITORING", font=font(16, True), fill="#77758e")
    d.text((1115, 572), report["checked"], font=font(16), fill="#aaa8bd", anchor="ra")
    return im

def get_report():
    with open("schedule.json", encoding="utf-8") as f:
        schedule = json.load(f)

    update_flow = gh("actions/workflows/update.yml")
    poll_flow = gh("actions/workflows/bot-poll.yml")
    actions_on = update_flow.get("state") == "active" and poll_flow.get("state") == "active"

    runs = gh("actions/workflows/update.yml/runs?per_page=1").get("workflow_runs", [])
    latest = runs[0] if runs else {}
    run_status = latest.get("status", "unknown")
    run_ok = run_status == "completed" and latest.get("conclusion") == "success"
    run_pending = run_status in ("queued", "in_progress", "pending")

    commit_text = "СТАТУС НЕ НАЙДЕН"
    commit_color = "#f2c15c"
    if latest.get("id"):
        jobs = gh(f"actions/runs/{latest['id']}/jobs?per_page=20").get("jobs", [])
        for job in jobs:
            for step in job.get("steps", []):
                if step.get("name") == "Commit schedule data":
                    conclusion = step.get("conclusion")
                    if conclusion == "success":
                        commit_text, commit_color = "РАБОТАЕТ", "#54d69a"
                    elif conclusion == "skipped" and run_ok:
                        commit_text, commit_color = "БЕЗ ИЗМЕНЕНИЙ", "#54d69a"
                    elif conclusion in ("failure", "cancelled", "timed_out", "action_required"):
                        commit_text, commit_color = "ОШИБКА", "#ff6b79"
                    elif conclusion is None and run_pending:
                        commit_text, commit_color = "В ПРОЦЕССЕ", "#f2c15c"
                    break

    if run_ok:
        monitor_text, monitor_color = "ПОСЛЕДНИЙ ЗАПУСК OK", "#54d69a"
    elif run_pending:
        monitor_text, monitor_color = "ИДЁТ ПРОВЕРКА", "#f2c15c"
    else:
        monitor_text, monitor_color = "ЕСТЬ ОШИБКА", "#ff6b79"

    commits = gh("commits?path=schedule.json&per_page=1")
    if commits:
        data = commits[0].get("commit", {})
        raw_date = (data.get("committer") or data.get("author") or {}).get("date")
        if raw_date:
            dt = datetime.fromisoformat(raw_date.replace("Z", "+00:00")).astimezone(MOSCOW)
            updated = dt.strftime("%d.%m.%Y  %H:%M МСК")
        else:
            updated = "время неизвестно"
    else:
        updated = "коммит не найден"

    healthy = actions_on and (run_ok or run_pending) and commit_color != "#ff6b79"
    pending = run_pending
    overall = "ВСЁ РАБОТАЕТ" if healthy and not pending else ("ПРОВЕРКА ИДЁТ" if pending else "НУЖНО ВНИМАНИЕ")
    checked = datetime.now(timezone.utc).astimezone(MOSCOW).strftime("%H:%M МСК")
    return {
        "healthy": healthy, "pending": pending, "overall": overall,
        "actions": "ВКЛЮЧЕНЫ" if actions_on else "ВЫКЛЮЧЕНЫ",
        "actions_color": "#54d69a" if actions_on else "#ff6b79",
        "commit": commit_text, "commit_color": commit_color,
        "monitor": monitor_text, "monitor_color": monitor_color,
        "date": str(schedule.get("schedule_for", "дата не указана")),
        "updated": updated, "checked": checked,
    }

def setup_bot_menu():
    # Register slash commands so Telegram shows them after the user types "/".
    telegram("setMyCommands", {"commands": COMMANDS})

def send_welcome(chat_id):
    telegram("sendMessage", {
        "chat_id": chat_id,
        "text": "БАС-25 — мониторинг расписания\\n\\nНажми кнопку «🔄 Проверить» под строкой ввода или используй команду /check.",
        "reply_markup": REPLY_KEYBOARD,
    })

def send_report(chat_id):
    report = get_report()
    image = make_card(report)
    buf = io.BytesIO()
    image.save(buf, format="PNG")
    buf.seek(0)
    caption = (
        "🛠 БАС-25 — отчёт проверки\n"
        f"GitHub Actions: {report['actions']}\n"
        f"Запись коммита: {report['commit']}\n"
        f"Последнее обновление: {report['updated']}\n"
        f"Проверено: {report['checked']}"
    )
    telegram("sendPhoto", {"chat_id": chat_id, "caption": caption, "reply_markup": REPLY_KEYBOARD}, {"photo": ("bas25-status.png", buf, "image/png")})

def main():
    try:
        with open(OFFSET_FILE, encoding="utf-8") as f:
            offset = int(json.load(f).get("offset", 0))
    except FileNotFoundError:
        offset = 0

    # Switch Telegram from webhook delivery to GitHub Actions polling.
    # This removes the old Cloudflare webhook so getUpdates can receive messages.
    telegram("deleteWebhook", {"drop_pending_updates": False})
    setup_bot_menu()
    updates = telegram("getUpdates", {"offset": offset, "timeout": 0, "allowed_updates": json.dumps(["message"])})["result"]
    next_offset = offset
    for update in updates:
        next_offset = max(next_offset, int(update["update_id"]) + 1)
        message = update.get("message", {})
        chat = message.get("chat", {})
        text = (message.get("text") or "").strip()
        normalized = text.casefold()
        # Accept commands only in private chats. The configured CHAT_ID can
        # differ from the private chat ID, which previously caused /start to be ignored.
        if chat.get("type") != "private":
            continue

        command = normalized.split()[0].split("@")[0] if normalized else ""
        print(f"Received private command: {command or '[non-command]'}")
        if command == "/start":
            send_welcome(chat["id"])
        elif command == "/check" or normalized == CHECK_BUTTON.casefold():
            send_report(chat["id"])

    with open(OFFSET_FILE, "w", encoding="utf-8") as f:
        json.dump({"offset": next_offset}, f)

if __name__ == "__main__":
    main()
