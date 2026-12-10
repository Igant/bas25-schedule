// Scriptable BAS-25 timetable widget
const DATA_URL = "https://igant.github.io/bas25-schedule/schedule.json";

const w = new ListWidget();
const white = Color.white();
const gray = new Color("#A1A1AA");
const purple = new Color("#A78BFA");

w.backgroundColor = new Color("#15151B");
w.setPadding(12, 14, 12, 14);

try {
  const req = new Request(DATA_URL + "?v=" + Date.now());
  req.timeoutInterval = 20;
  const data = await req.loadJSON();

  const head = w.addStack();
  const title = head.addText("БАС-25");
  title.font = Font.boldSystemFont(16);
  title.textColor = white;
  head.addSpacer();

  const day = data.schedule_for
    ? new Date(data.schedule_for + "T12:00:00").toLocaleDateString("ru-RU", {
        weekday: "short", day: "numeric", month: "short"
      })
    : "сегодня";
  const tag = head.addText(day.toUpperCase());
  tag.font = Font.boldSystemFont(8);
  tag.textColor = purple;

  w.addSpacer(6);

  if (data.lessons && data.lessons.length) {
    const state = w.addText("РАСПИСАНИЕ");
    state.font = Font.boldSystemFont(8);
    state.textColor = gray;

    for (const lesson of data.lessons.slice(0, 5)) {
      w.addSpacer(4);
      const subject = w.addText(`${lesson.pair}. ${lesson.subject || lesson.name || "Пара"}`);
      subject.font = Font.semiboldSystemFont(10);
      subject.textColor = white;
      subject.lineLimit = 1;

      const details = [lesson.room, lesson.teacher].filter(Boolean).join(" · ");
      if (details) {
        const sub = w.addText(details);
        sub.font = Font.systemFont(7);
        sub.textColor = gray;
        sub.lineLimit = 1;
      }
    }
  } else {
    const state = w.addText("Расписание ещё распознаётся");
    state.font = Font.systemFont(10);
    state.textColor = gray;
  }

  w.addSpacer();
  const stamp = w.addText("Обновлено: " + (data.checked_at || "ожидание"));
  stamp.font = Font.systemFont(7);
  stamp.textColor = gray;
} catch (e) {
  const t = w.addText("Нет данных. Проверьте подключение к GitHub Pages.");
  t.font = Font.systemFont(10);
  t.textColor = white;
}

w.refreshAfterDate = new Date(Date.now() + 30 * 60 * 1000);
if (config.runsInWidget) Script.setWidget(w);
else await w.presentMedium();
Script.complete();
