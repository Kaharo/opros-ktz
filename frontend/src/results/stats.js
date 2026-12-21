/* Что считаем проблемой: номера вариантов ответа (с нуля).
   base — от каких ответов берётся доля: «не пользовался» и «не могу оценить» не в счёт. */
export const PROBLEMS = [
  { id: "cold", q: "temp", bad: [0, 1], base: [0, 1, 2, 3], label: { kk: "Суық немесе салқын", ru: "Холодно или прохладно", en: "Cold or cool" }, short: { kk: "Суық", ru: "Холод", en: "Cold" } },
  { id: "hot", q: "temp", bad: [3], base: [0, 1, 2, 3], label: { kk: "Ыстық", ru: "Жарко", en: "Too hot" }, short: { kk: "Ыстық", ru: "Жара", en: "Heat" } },
  { id: "toilet", q: "toilet", bad: [1, 2], base: [0, 1, 2], label: { kk: "Дәретхана: үзілістер болды немесе істемеді", ru: "Туалет: перебои или не работал", en: "Toilet faulty or not working" }, short: { kk: "Дәретхана", ru: "Туалет", en: "Toilet" } },
  { id: "water", q: "sink", bad: [1, 2], base: [0, 1, 2], label: { kk: "Қол жуғышта су үзілістері", ru: "Перебои с водой в умывальнике", en: "No water at the washbasin" }, short: { kk: "Су", ru: "Вода", en: "Water" } },
  { id: "boiled", q: "boiled", bad: [1, 2], base: [0, 1, 2], label: { kk: "Қайнаған су үзілістері", ru: "Перебои с кипятком", en: "No boiling water" }, short: { kk: "Қайнаған су", ru: "Кипяток", en: "Hot water" } },
  { id: "dirty", q: "clean", bad: [1, 2], base: [0, 1, 2], label: { kk: "Вагон лас", ru: "Грязно в вагоне", en: "Dirty car" }, short: { kk: "Лас", ru: "Грязь", en: "Dirt" } },
  { id: "noise", q: "noise", bad: [2], base: [0, 1, 2], label: { kk: "Қатты шу мен діріл", ru: "Сильный шум и вибрация", en: "Strong noise and vibration" }, short: { kk: "Шу", ru: "Шум", en: "Noise" } },
  { id: "bed", q: "bed", bad: [0, 1], base: [0, 1, 2, 3, 4], label: { kk: "Ұйықтайтын орын ыңғайсыз", ru: "Неудобное спальное место", en: "Uncomfortable berth" }, short: { kk: "Орын", ru: "Место", en: "Berth" } },
  { id: "equip", q: "equip", bad: [1], base: [0, 1], label: { kk: "Ақаулы жабдық", ru: "Неисправное оборудование", en: "Faulty equipment" }, short: { kk: "Жабдық", ru: "Техника", en: "Equipment" } },
  { id: "conductor", q: "conductor", bad: [0, 1], base: [0, 1, 2, 3, 4], label: { kk: "Жолсерікке төмен баға", ru: "Низкая оценка проводника", en: "Low attendant rating" }, short: { kk: "Жолсерік", ru: "Проводник", en: "Attendant" } },
];
// линии динамики — три самые частые проблемы за выбранный период, цвета по месту
export const TREND_COLORS = ["--series-1", "--series-2", "--series-3"];
export const OVERALL_COLORS = ["var(--good)", "var(--warning)", "var(--critical)"];
export const HEAT = ["#f2f9fc", "#d9eff7", "#b4dfef", "#86cbe5", "#4fb4d7", "#0f7fa9", "#0a5a7d"];
export const MIN_ANSWERS = 5; // меньше — доли по вагону ничего не говорят
// подтверждённая проблема: сообщили не меньше 2 пассажиров и не меньше 30% ответивших
export const CONFIRM = { people: 2, pct: 30 };
export const confirmed = (cell) => cell.bad >= CONFIRM.people && cell.pct >= CONFIRM.pct;
export const MIN_DAY = 10; // день с меньшим числом анкет на графике динамики не показываем
// группа вагона: штабной относится к купе
export const groupOf = (carInfo, code) => carInfo?.[code]?.group ?? null;

export const percent = (part, total) => (total ? Math.round((100 * part) / total) : null);
export const show = (value) => (value === null ? "—" : value + "%");
export const dayText = (iso) => iso.split("-").reverse().join(".");
export const shiftDay = (iso, days) => new Date(Date.parse(iso) + days * 864e5).toISOString().slice(0, 10);
export const questions = (survey) => survey.sections.flatMap((s) => s.questions);
export const question = (survey, key) => questions(survey).find((q) => q.key === key);

export function groupBy(items, key) {
  const groups = new Map();
  for (const item of items) {
    const k = key(item);
    if (!groups.has(k)) groups.set(k, []);
    groups.get(k).push(item);
  }
  return groups;
}

export function share(items, problem) {
  let bad = 0, total = 0;
  for (const item of items) {
    const value = item.answers[problem.q];
    if (!problem.base.includes(value)) continue;
    total++;
    if (problem.bad.includes(value)) bad++;
  }
  return { bad, total, pct: percent(bad, total) };
}

export const hasProblem = (item) => PROBLEMS.some((p) => p.bad.includes(item.answers[p.q]));

export function metrics(items) {
  const rated = items.filter((i) => i.answers.overall !== undefined);
  const marks = items.map((i) => i.answers.conductor).filter((v) => v >= 0 && v <= 4);
  return {
    count: items.length,
    any: percent(items.filter(hasProblem).length, items.length),
    good: percent(rated.filter((i) => i.answers.overall === 0).length, rated.length),
    conductor: marks.length ? marks.reduce((sum, v) => sum + v + 1, 0) / marks.length : null,
  };
}

/* Дни от первой до последней даты поездки в выборке, включая пустые. */
export function daysOf(items, from, to) {
  const dates = items.map((i) => i.answers.date).filter(Boolean).sort();
  if (!dates.length) return [];
  const first = from || dates[0];
  const last = to || dates[dates.length - 1];
  const days = [];
  for (let day = first; day <= last && days.length < 366; day = shiftDay(day, 1)) days.push(day);
  return days;
}
