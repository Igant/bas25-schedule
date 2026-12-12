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

  const allLessons = data.lessons || [];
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

w.refreshAfterDate = new Date(Date.now() + 30 * 60 * 1000);

if (config.runsInWidget) {
  Script.setWidget(w);
} else {
  await w.presentLarge();
}

Script.complete();
