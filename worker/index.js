const REPO = "Igant/bas25-schedule";
const SCHEDULE_URL = "https://igant.github.io/bas25-schedule/schedule.json";
const CHECK_BUTTON = "🔄 Проверить";
const REPLY_KEYBOARD = {
  keyboard: [[{ text: CHECK_BUTTON }]],
  resize_keyboard: true,
  is_persistent: true,
  input_field_placeholder: "Нажми «Проверить» или введи /check"
};

async function telegram(env, method, body) {
  const response = await fetch(`https://api.telegram.org/bot${env.BOT_TOKEN}/${method}`, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify(body)
  });
  const data = await response.json();
  if (!response.ok || !data.ok) {
    throw new Error(data.description || `Telegram API ${response.status}`);
  }
  return data.result;
}

async function github(env, path) {
  const headers = {
    "Accept": "application/vnd.github+json",
    "User-Agent": "bas25-telegram-webhook"
  };
  if (env.GITHUB_TOKEN) headers.Authorization = `Bearer ${env.GITHUB_TOKEN}`;
  const response = await fetch(`https://api.github.com/repos/${REPO}/${path}`, {
    headers
  });
  if (!response.ok) throw new Error(`GitHub API ${response.status}`);
  return response.json();
}

function esc(value) {
  return String(value ?? "—").replaceAll("&", "&amp;").replaceAll("<", "&lt;").replaceAll(">", "&gt;");
}

function moscowTime(iso) {
  if (!iso) return "время неизвестно";
  return new Intl.DateTimeFormat("ru-RU", {
    timeZone: "Europe/Moscow",
    day: "2-digit", month: "2-digit", year: "numeric",
    hour: "2-digit", minute: "2-digit"
  }).format(new Date(iso)) + " МСК";
}

async function makeReport(env) {
  const [workflow, runs, scheduleResponse, commits] = await Promise.all([
    github(env, "actions/workflows/update.yml"),
    github(env, "actions/workflows/update.yml/runs?per_page=1"),
    fetch(SCHEDULE_URL),
    github(env, "commits?path=schedule.json&per_page=1")
  ]);

  if (!scheduleResponse.ok) throw new Error("Не удалось загрузить schedule.json");
  const schedule = await scheduleResponse.json();
  const latest = runs.workflow_runs?.[0];
  let commitStatus = "🟡 статус не найден";
  let monitor = "🔴 запусков пока нет";

  if (latest) {
    const busy = ["queued", "in_progress", "pending"].includes(latest.status);
    const success = latest.status === "completed" && latest.conclusion === "success";
    monitor = busy ? "🟡 проверка выполняется" : success ? "🟢 последний запуск успешен" : "🔴 есть ошибка";
    const jobs = await github(env, `actions/runs/${latest.id}/jobs?per_page=20`);
    for (const job of jobs.jobs || []) {
      const step = (job.steps || []).find(item => item.name === "Commit schedule data");
      if (!step) continue;
      if (step.conclusion === "success") commitStatus = "🟢 работает";
      else if (step.conclusion === "skipped" && success) commitStatus = "🟢 без изменений";
      else if (["failure", "cancelled", "timed_out", "action_required"].includes(step.conclusion)) commitStatus = "🔴 ошибка";
      else if (!step.conclusion && busy) commitStatus = "🟡 выполняется";
      break;
    }
  }

  const actionsOn = workflow.state === "active";
  const lastCommit = commits[0]?.commit;
  const updated = moscowTime(lastCommit?.committer?.date || lastCommit?.author?.date);
  const overall = actionsOn && latest && (latest.conclusion === "success" || ["queued", "in_progress", "pending"].includes(latest.status)) && !commitStatus.includes("🔴")
    ? "🟢 <b>СИСТЕМА РАБОТАЕТ</b>"
    : "🔴 <b>НУЖНО ВНИМАНИЕ</b>";

  return [
    "╭━━━━━━━━━━━━━━━━━━━━╮",
    "     🛠 <b>БАС-25 | МОНИТОРИНГ</b>",
    "╰━━━━━━━━━━━━━━━━━━━━╯",
    "",
    overall,
    `⚙️ GitHub Actions: ${actionsOn ? "🟢 включены" : "🔴 выключены"}`,
    `📡 Проверка расписания: ${esc(monitor)}`,
    `💾 Запись коммита: ${esc(commitStatus)}`,
    "",
    `📅 Расписание на: <b>${esc(schedule.schedule_for || "дата не указана")}</b>`,
    `🕒 Последнее обновление: <b>${esc(updated)}</b>`,
    `🔍 Проверено: ${esc(moscowTime(new Date().toISOString()))}`,
    "",
    '<a href="https://github.com/Igant/bas25-schedule/actions">Открыть GitHub Actions</a>'
  ].join("\n");
}

async function sendWelcome(env, chatId) {
  await telegram(env, "sendMessage", {
    chat_id: chatId,
    text: "БАС-25 — мониторинг расписания. Нажми кнопку «🔄 Проверить» под строкой ввода или используй /check.",
    reply_markup: REPLY_KEYBOARD
  });
}

async function sendReport(env, chatId) {
  let text;
  try {
    text = await makeReport(env);
  } catch (error) {
    text = `⚠️ <b>Не удалось получить статус.</b>\n${esc(error.message)}\n\nПопробуй ещё раз чуть позже.`;
  }
  await telegram(env, "sendMessage", {
    chat_id: chatId,
    text,
    parse_mode: "HTML",
    disable_web_page_preview: true,
    reply_markup: REPLY_KEYBOARD
  });
}

async function setup(env, request) {
  const url = new URL(request.url);
  if (!env.SETUP_KEY || url.searchParams.get("key") !== env.SETUP_KEY) {
    return new Response("Unauthorized", { status: 401 });
  }
  if (!env.BOT_TOKEN || !env.WEBHOOK_SECRET) {
    return new Response("Missing BOT_TOKEN or WEBHOOK_SECRET secret", { status: 500 });
  }

  const webhookUrl = `${url.origin}/telegram`;
  await telegram(env, "setWebhook", {
    url: webhookUrl,
    secret_token: env.WEBHOOK_SECRET,
    allowed_updates: ["message"],
    drop_pending_updates: false
  });
  await telegram(env, "setMyCommands", {
    commands: [
      { command: "check", description: "Проверить состояние расписания" },
      { command: "start", description: "Открыть меню бота" }
    ]
  });
  return new Response("Webhook подключён. Можно открыть бота в Telegram и отправить /start.", {
    headers: { "content-type": "text/plain; charset=utf-8" }
  });
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);

    if (request.method === "GET" && url.pathname === "/") {
      return new Response("BAS-25 Telegram webhook is online.");
    }
    if (request.method === "GET" && url.pathname === "/setup") {
      try {
        return await setup(env, request);
      } catch (error) {
        return new Response(`Setup failed: ${error.message}`, { status: 500 });
      }
    }
    if (request.method !== "POST" || url.pathname !== "/telegram") {
      return new Response("Not found", { status: 404 });
    }

    if (!env.WEBHOOK_SECRET ||
        request.headers.get("X-Telegram-Bot-Api-Secret-Token") !== env.WEBHOOK_SECRET) {
      return new Response("Forbidden", { status: 403 });
    }

    try {
      const update = await request.json();
      const message = update.message;
      if (!message?.chat || message.chat.type !== "private") {
        return new Response("OK");
      }

      const raw = (message.text || "").trim();
      const command = raw.split(/\s+/)[0].split("@")[0].toLowerCase();
      if (command === "/start") {
        await sendWelcome(env, message.chat.id);
      } else if (command === "/check" || raw === CHECK_BUTTON) {
        await sendReport(env, message.chat.id);
      }
      return new Response("OK");
    } catch (error) {
      // Return 200 to avoid an endless Telegram retry loop for malformed updates.
      return new Response(`Handled with error: ${error.message}`);
    }
  }
};
