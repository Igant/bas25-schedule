// Scriptable BAS-25. Set DATA_URL after enabling GitHub Pages.
const DATA_URL = "https://YOUR-USERNAME.github.io/bas25-schedule/schedule.json";
const w = new ListWidget();
const white = Color.white(), gray = new Color("#A1A1AA"), purple = new Color("#A78BFA");
w.backgroundColor = new Color("#15151B");
w.setPadding(12,14,12,14);
try {
  const req = new Request(DATA_URL); req.timeoutInterval = 20;
  const data = await req.loadJSON();
  const head = w.addStack();
  const title = head.addText("БАС-25"); title.font = Font.boldSystemFont(16); title.textColor = white;
  head.addSpacer();
  const tag = head.addText("СЕГОДНЯ"); tag.font = Font.boldSystemFont(8); tag.textColor = purple;
  w.addSpacer(6);
  const state = w.addText(data.lessons?.length ? "Расписание загружено" : "Получены данные OCR; разбор таблицы ещё настраивается");
  state.font = Font.systemFont(9); state.textColor = gray; state.lineLimit = 3;
  for (const lesson of (data.lessons || []).slice(0,5)) {
    w.addSpacer(5);
    const line = w.addText(`${lesson.name || lesson.subject || "Пара"}  ${lesson.room || ""}`);
    line.font = Font.semiboldSystemFont(9); line.textColor = white; line.lineLimit = 1;
  }
  w.addSpacer();
  const stamp = w.addText("Проверено: " + (data.checked_at || "ожидание"));
  stamp.font = Font.systemFont(7); stamp.textColor = gray;
} catch(e) {
  const t = w.addText("Нет данных. Проверьте URL GitHub Pages.");
  t.font = Font.systemFont(10); t.textColor = white;
}
w.refreshAfterDate = new Date(Date.now()+30*60*1000);
if (config.runsInWidget) Script.setWidget(w); else await w.presentMedium();
Script.complete();
