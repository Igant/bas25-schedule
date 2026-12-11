# Подключение мгновенного Telegram-бота БАС-25

Бот переведён с опроса Telegram раз в 5 минут на webhook через Cloudflare Workers.

## Что уже подготовлено в репозитории

- `worker/index.js` — обработчик Telegram webhook, команд `/start`, `/check` и кнопки «🔄 Проверить».
- `wrangler.toml` — конфигурация Cloudflare Worker.
- `.github/workflows/bot-poll.yml` — старый polling отключён, чтобы он не конфликтовал с webhook.

## Однократная настройка Cloudflare

1. Войди в Cloudflare и открой **Workers & Pages**.
2. Создай Worker через подключение к GitHub и выбери репозиторий `Igant/bas25-schedule`.
3. В качестве корневой папки оставь корень репозитория. Cloudflare должен увидеть `wrangler.toml` и файл `worker/index.js`. Если попросит команду деплоя, укажи `npx wrangler deploy`.
4. После первого успешного деплоя открой настройки Worker → **Settings → Variables and Secrets** и добавь три переменные именно как **Secret**:
   - `BOT_TOKEN` — токен этого Telegram-бота из BotFather. Используй тот же токен, что хранится в GitHub Secret `TELEGRAM_BOT_TOKEN`.
   - `WEBHOOK_SECRET` — придумай длинную случайную строку (не менее 32 символов).
   - `SETUP_KEY` — ещё одну отдельную длинную случайную строку.
5. Сохрани секреты. Если Cloudflare попросит, запусти новый Deploy.
6. Открой адрес Worker вида `https://ИМЯ-ТВОЕГО-WORKER.workers.dev/setup?key=ТВОЙ_SETUP_KEY`, подставив свой адрес и значение `SETUP_KEY`. Страница должна ответить, что webhook подключён.
7. Открой [@bas25_schedule_alert_bot](https://t.me/bas25_schedule_alert_bot) и отправь `/start`. Затем проверь команду `/check` и кнопку «🔄 Проверить».

## Важно

- Не отправляй токен, `WEBHOOK_SECRET` или `SETUP_KEY` в чат и не добавляй их в файлы репозитория.
- Существующий GitHub Secret `TELEGRAM_CHAT_ID` оставь: он нужен другим уведомлениям из GitHub Actions.
- Для webhook в Cloudflare используется секрет `BOT_TOKEN`; GitHub Secrets автоматически в Cloudflare не копируются.
- После настройки Telegram будет отправлять команды Worker напрямую. Обычная задержка — секунды, но абсолютную мгновенность интернет не гарантирует.
