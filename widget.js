// Scriptable BAS-25 — Large timetable widget
const DATA_URL = "https://igant.github.io/bas25-schedule/schedule.json";

const w = new ListWidget();
const white = Color.white();
const gray = new Color("#A1A1AA");
const purple = new Color("#A78BFA");
const panel = new Color("#22232C");

w.backgroundColor = new Color("#15151B");
w.setPadding(16, 16, 14, 16);

try {
  // Always request a fresh copy of the published timetable
  const req = new Request(DATA_URL + "?v=" + Date.now());
  req.timeoutInterval = 20;
  const data = await req.loadJSON();

  // Header
  const header = w.addStack();
  header.centerAlignContent();

  const title = header.addText("БАС-25");
  title.font = Font.boldSystemFont(19);
  title.textColor = white;

  header.addSpacer();

  const day = data.schedule_for
    ? new Date(data.schedule_for + "T12:00:00").toLocaleDateString("ru-RU", {
        weekday: "long",
        day: "numeric",
        month: "long"
      })
    : "сегодня";

  const dateText = header.addText(day);
  dateText.font = Font.mediumSystemFont(10);
  dateText.textColor = purple;

  w.addSpacer(5);

  const label = w.addText("РАСПИСАНИЕ ЗАНЯТИЙ");
  label.font = Font.boldSystemFont(9);
  label.textColor = gray;

  w.addSpacer(9);

  // Bell schedule (Moscow time): 90-minute lessons with configured breaks.
  const bellSlots = [
    { type: "lesson", pair: 1, start: 9 * 60, end: 10 * 60 + 30 },
    { type: "break", after: 1, start: 10 * 60 + 30, end: 10 * 60 + 40, duration: 10 },
    { type: "lesson", pair: 2, start: 10 * 60 + 40, end: 12 * 60 + 10 },
    { type: "break", after: 2, start: 12 * 60 + 10, end: 13 * 60, duration: 50 },
    { type: "lesson", pair: 3, start: 13 * 60, end: 14 * 60 + 30 },
    { type: "break", after: 3, start: 14 * 60 + 30, end: 14 * 60 + 50, duration: 20 },
    { type: "lesson", pair: 4, start: 14 * 60 + 50, end: 16 * 60 + 20 },
    { type: "break", after: 4, start: 16 * 60 + 20, end: 16 * 60 + 30, duration: 10 },
    { type: "lesson", pair: 5, start: 16 * 60 + 30, end: 18 * 60 }
  ];

  const clockParts = new Intl.DateTimeFormat("en-GB", {
    timeZone: "Europe/Moscow",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
    hourCycle: "h23"
  }).formatToParts(new Date());
  const clock = {};
  for (const part of clockParts) {
    if (part.type !== "literal") clock[part.type] = Number(part.value);
  }
  const nowSeconds = clock.hour * 3600 + clock.minute * 60 + clock.second;
  const nowMinutes = nowSeconds / 60;

  // Local notifications: reminder 5 minutes before each lesson.
  // Notifications are scheduled when Scriptable runs this script.
  try {
    const dateKey = data.schedule_for || new Intl.DateTimeFormat("en-CA", {
      timeZone: "Europe/Moscow",
      year: "numeric", month: "2-digit", day: "2-digit"
    }).format(new Date());

    const pending = await Notification.allPending();
    for (const slot of bellSlots.filter(item => item.type === "lesson")) {
      const notifyAt = slot.start - 5;
      const identifier = "bas25-" + dateKey + "-pair-" + slot.pair;
      const alreadyExists = pending.some(item => item.identifier === identifier);
      if (!alreadyExists && nowMinutes < notifyAt) {
        const lesson = (data.lessons || []).find(item => Number(item.pair) === slot.pair);
        const n = new Notification();
        n.identifier = identifier;
        n.title = "БАС-25 · скоро пара";
        n.body = (lesson ? (lesson.subject || lesson.name || (slot.pair + " пара")) : (slot.pair + " пара"))
          + " начнётся через 5 минут";
        n.sound = "default";
        n.setTriggerDate(new Date(Date.now() + (notifyAt - nowMinutes) * 60 * 1000));
        await n.schedule();
      }
    }
  } catch (notificationError) {
    // Notifications may be unavailable until permission is granted in Scriptable.
  }
  const formatClock = totalMinutes => {
    const h = Math.floor(totalMinutes / 60);
    const m = totalMinutes % 60;
    return String(h).padStart(2, "0") + ":" + String(m).padStart(2, "0");
  };
  const formatCountdown = seconds => {
    const safe = Math.max(0, seconds);
    const h = Math.floor(safe / 3600);
    const m = Math.floor((safe % 3600) / 60);
    const s = safe % 60;
    return [h, m, s].map(value => String(value).padStart(2, "0")).join(":");
  };

  const allLessons = data.lessons || [];
  const lessonForPair = pair => allLessons.find(item => Number(item.pair) === pair);
  const scheduledPairs = allLessons.map(item => Number(item.pair)).filter(pair => Number.isFinite(pair) && pair >= 1 && pair <= 5);
  const lastScheduledPair = scheduledPairs.length ? Math.max(...scheduledPairs) : null;
  const lastScheduledSlot = lastScheduledPair === null
    ? null
    : bellSlots.find(slot => slot.type === "lesson" && slot.pair === lastScheduledPair);
  const homeTime = lastScheduledSlot ? lastScheduledSlot.end : null;
  const isHomeTime = homeTime !== null && nowMinutes >= homeTime;
  const currentSlot = isHomeTime ? null : bellSlots.find(slot => nowMinutes >= slot.start && nowMinutes < slot.end);
  const timer = w.addStack();
  timer.layoutVertically();
  timer.backgroundColor = new Color("#211B2C");
  timer.cornerRadius = 13;
  timer.setPadding(10, 12, 10, 12);

  const timerHeader = timer.addStack();
  timerHeader.centerAlignContent();
  let timerTitle = "";
  let timerSubtitle = "";
  let countdownSeconds = 0;

  if (currentSlot) {
    countdownSeconds = currentSlot.end * 60 - nowSeconds;
    if (currentSlot.type === "lesson") {
      const currentLesson = lessonForPair(currentSlot.pair);
      const nextBreak = bellSlots.find(slot => slot.type === "break" && slot.after === currentSlot.pair);
      timerTitle = "ДО КОНЦА " + currentSlot.pair + " ПАРЫ";
      timerSubtitle = (currentLesson ? (currentLesson.subject || currentLesson.name || "Занятие") : "Занятие")
        + (nextBreak ? "  ·  затем перемена " + nextBreak.duration + " мин" : "");
    } else {
      const nextPair = currentSlot.after + 1;
      const nextLesson = lessonForPair(nextPair);
      timerTitle = "ПЕРЕМЕНА";
      timerSubtitle = "До " + nextPair + " пары"
        + (nextLesson ? "  ·  " + (nextLesson.subject || nextLesson.name || "Занятие") : "");
    }
  } else if (nowMinutes < bellSlots[0].start) {
    countdownSeconds = bellSlots[0].start * 60 - nowSeconds;
    timerTitle = "ДО НАЧАЛА ПЕРВОЙ ПАРЫ";
    const firstLesson = lessonForPair(1);
    timerSubtitle = firstLesson ? (firstLesson.subject || firstLesson.name || "Занятие") : "Начало в 09:00";
  } else if (isHomeTime) {
    timerTitle = "СЛЕДУЮЩЕЕ СОБЫТИЕ";
    timerSubtitle = "Домой · пары на сегодня закончились";
  } else {
    timerTitle = "ЗАНЯТИЯ ЗАКОНЧИЛИСЬ";
    timerSubtitle = "Расписание на сегодня завершено";
  }

  const timerLabel = timerHeader.addText(timerTitle);
  timerLabel.font = Font.boldSystemFont(9);
  timerLabel.textColor = purple;
  timerHeader.addSpacer();

  const moscowNow = timerHeader.addText(
    String(clock.hour).padStart(2, "0") + ":" + String(clock.minute).padStart(2, "0") + " МСК"
  );
  moscowNow.font = Font.mediumSystemFont(8);
  moscowNow.textColor = gray;

  timer.addSpacer(4);
  const countdown = timer.addText(currentSlot || nowMinutes < bellSlots[0].start ? formatCountdown(countdownSeconds) : "—");
  countdown.font = Font.boldSystemFont(27);
  countdown.textColor = white;
  countdown.centerAlignText();

  timer.addSpacer(2);
  const timerInfo = timer.addText(timerSubtitle);
  timerInfo.font = Font.mediumSystemFont(9);
  timerInfo.textColor = gray;
  timerInfo.lineLimit = 2;

  // Live progress bar for the current lesson or break.
  if (currentSlot) {
    const progress = Math.max(0, Math.min(1,
      (nowMinutes - currentSlot.start) / (currentSlot.end - currentSlot.start)
    ));
    timer.addSpacer(7);
    const progressTrack = timer.addStack();
    progressTrack.size = new Size(0, 5);
    progressTrack.backgroundColor = new Color("#494052");
    progressTrack.cornerRadius = 3;
    const progressFill = progressTrack.addStack();
    progressFill.size = new Size(Math.max(2, Math.floor(250 * progress)), 5);
    progressFill.backgroundColor = purple;
    progressFill.cornerRadius = 3;
    progressTrack.addSpacer();
    const progressCaption = timer.addText(Math.round(progress * 100) + "% прошло");
    progressCaption.font = Font.systemFont(7);
    progressCaption.textColor = gray;
  }

  w.addSpacer(9);
  const recognizable = lesson => {
    const subject = String(lesson.subject || lesson.name || "").replace(/[^А-Яа-яA-Za-z]/g, "");
    return subject.length >= 4;
  };
  const validLessons = allLessons.filter(recognizable);
  const lessons = validLessons.length >= Math.min(3, allLessons.length)
    ? validLessons.slice(0, 5)
    : [];

  if (lessons.length) {
    for (const lesson of lessons) {
      const row = w.addStack();
      row.backgroundColor = panel;
      row.cornerRadius = 10;
      row.setPadding(8, 9, 8, 9);
      row.centerAlignContent();

      const number = row.addStack();
      number.size = new Size(34, 34);
      number.backgroundColor = new Color("#343044");
      number.cornerRadius = 8;
      number.centerAlignContent();

      const numberText = number.addText(String(lesson.pair).padStart(2, "0"));
      numberText.font = Font.boldSystemFont(12);
      numberText.textColor = purple;
      numberText.centerAlignText();

      row.addSpacer(10);

      const info = row.addStack();
      info.layoutVertically();
      info.centerAlignContent();

      const subject = info.addText(lesson.subject || lesson.name || "Пара");
      subject.font = Font.semiboldSystemFont(13);
      subject.textColor = white;
      subject.lineLimit = 1;

      const rowSlot = bellSlots.find(slot =>
        slot.type === "lesson" && slot.pair === Number(lesson.pair)
      );
      if (rowSlot) {
        let stateLabel = "СКОРО";
        let stateColor = purple;
        if (nowMinutes >= rowSlot.start && nowMinutes < rowSlot.end) {
          stateLabel = "СЕЙЧАС";
          stateColor = new Color("#86D6AE");
          row.backgroundColor = new Color("#29352F");
          number.backgroundColor = new Color("#29443A");
        } else if (nowMinutes >= rowSlot.end) {
          stateLabel = "ЗАВЕРШЕНО";
          stateColor = gray;
        }
        const state = info.addText(stateLabel);
        state.font = Font.boldSystemFont(7);
        state.textColor = stateColor;
      }

      const pairSlot = bellSlots.find(slot => slot.type === "lesson" && slot.pair === Number(lesson.pair));
      if (pairSlot) {
        const timeText = info.addText(formatClock(pairSlot.start) + "–" + formatClock(pairSlot.end));
        timeText.font = Font.systemFont(8);
        timeText.textColor = purple;
        timeText.lineLimit = 1;
      }

      const details = [lesson.room, lesson.teacher].filter(Boolean).join("  ·  ");
      if (details) {
        const sub = info.addText(details);
        sub.font = Font.systemFont(9);
        sub.textColor = gray;
        sub.lineLimit = 1;
      }

      w.addSpacer(7);
    }
  } else {
    const empty = w.addText("Не удалось распознать расписание");
    empty.font = Font.mediumSystemFont(12);
    empty.textColor = gray;
  }

  if (lessons.length) {
    const totalPairs = lessons.length;
    const completedPairs = lessons.filter(lesson => {
      const slot = bellSlots.find(item =>
        item.type === "lesson" && item.pair === Number(lesson.pair)
      );
      return slot && nowMinutes >= slot.end;
    }).length;
    const currentPair = lessons.find(lesson => {
      const slot = bellSlots.find(item =>
        item.type === "lesson" && item.pair === Number(lesson.pair)
      );
      return slot && nowMinutes >= slot.start && nowMinutes < slot.end;
    });

    const stats = w.addStack();
    stats.backgroundColor = new Color("#20232B");
    stats.cornerRadius = 9;
    stats.setPadding(7, 9, 7, 9);
    stats.centerAlignContent();

    const statsText = stats.addText(
      "ЗА ДЕНЬ  ·  " + completedPairs + " / " + totalPairs + " пар завершено"
    );
    statsText.font = Font.mediumSystemFont(9);
    statsText.textColor = gray;
    stats.addSpacer();

    const statsRight = stats.addText(
      currentPair ? "В ПРОЦЕССЕ" : (completedPairs === totalPairs ? "ГОТОВО" : "ВПЕРЕДИ")
    );
    statsRight.font = Font.boldSystemFont(8);
    statsRight.textColor = currentPair ? new Color("#86D6AE") : purple;
    w.addSpacer(7);
  }

  if (lessons.length && lastScheduledSlot) {
    const homeRow = w.addStack();
    homeRow.backgroundColor = new Color("#202B27");
    homeRow.cornerRadius = 10;
    homeRow.setPadding(8, 9, 8, 9);
    homeRow.centerAlignContent();

    const homeIcon = homeRow.addStack();
    homeIcon.size = new Size(34, 34);
    homeIcon.backgroundColor = new Color("#29443A");
    homeIcon.cornerRadius = 8;
    homeIcon.centerAlignContent();

    const homeIconText = homeIcon.addText("⌂");
    homeIconText.font = Font.boldSystemFont(18);
    homeIconText.textColor = new Color("#86D6AE");
    homeIconText.centerAlignText();

    homeRow.addSpacer(10);
    const homeInfo = homeRow.addStack();
    homeInfo.layoutVertically();
    const homeTitle = homeInfo.addText("Домой");
    homeTitle.font = Font.semiboldSystemFont(13);
    homeTitle.textColor = white;
    const homeSub = homeInfo.addText("После последней пары · с " + formatClock(lastScheduledSlot.end));
    homeSub.font = Font.systemFont(8);
    homeSub.textColor = new Color("#86D6AE");
    homeSub.lineLimit = 1;
    w.addSpacer(7);
  }

  w.addSpacer();

  const footer = w.addStack();
  const stamp = footer.addText("Обновлено: " + (data.checked_at || "ожидание"));
  stamp.font = Font.systemFont(8);
  stamp.textColor = gray;

  footer.addSpacer();

  const status = footer.addText(data.status === "lessons_ready" ? "АКТУАЛЬНО" : "ОБРАБОТКА");
  status.font = Font.boldSystemFont(8);
  status.textColor = data.status === "lessons_ready" ? purple : gray;

} catch (e) {
  const error = w.addText("Не удалось загрузить расписание. Проверь интернет и GitHub Pages.");
  error.font = Font.systemFont(11);
  error.textColor = white;
}

// iOS controls widget refresh frequency; request a refresh about once per minute.
w.refreshAfterDate = new Date(Date.now() + 60 * 1000);

if (config.runsInWidget) {
  Script.setWidget(w);
} else {
  await w.presentLarge();
}

Script.complete();
