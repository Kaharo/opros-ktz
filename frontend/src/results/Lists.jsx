/* Вкладки «Ответы» и «Комментарии». */
import { useState } from "react";
import { Card } from "./parts.jsx";
import { OVERALL_COLORS, dayText, percent, question, questions } from "./stats.js";
import { tipProps } from "./Tooltip.jsx";

export function Answers({ items, survey, t, ui }) {
  const choices = questions(survey).filter((q) => (q.type === "radio" || q.type === "checkbox") && q.key !== "route");
  return (
    <div className="grid-2">
      {choices.map((q) => {
        const answered = items.filter((i) => i.answers[q.key] !== undefined);
        const options = q.options.map((o, i) => [i, o[ui]]);
        if (q.other) options.push([-1, t.other]);
        return (
          <Card key={q.key} title={q.title[ui]} note={t.answered(answered.length) + (q.type === "checkbox" ? t.multi : "")}>
            {options.map(([value, name]) => {
              const count = answered.filter((i) => [i.answers[q.key]].flat().includes(value)).length;
              const pct = percent(count, answered.length) ?? 0;
              return (
                <div key={value} className="hbar" {...tipProps(`${name}\n${t.of(count, answered.length)}`)}>
                  <span>{name}</span>
                  <span className="track"><i style={{ width: pct + "%" }} /></span>
                  <b>{pct}%</b>
                </div>
              );
            })}
          </Card>
        );
      })}
    </div>
  );
}

/* Темы комментариев — по ключевым словам на трёх языках (начало слова, регистр не важен).
   Комментарий может относиться к нескольким темам. */
const W = "(?<![\\p{L}])"; // начало слова
const topic = (...stems) => new RegExp(stems.map((x) => W + x).join("|"), "iu");
export const TOPICS = [
  { id: "wifi", match: topic("wi-?fi", "вай-?фай", "вайфа", "интернет", "сеть", "желі", "связ", "байланыс", "internet") },
  { id: "temp", match: topic("жар", "душн", "холод", "мерз", "замерз", "прохлад", "температур", "кондиц", "отоплен", "печк",
                             "ыстық", "ыссы", "суық", "салқын", "тоң", "hot", "cold", "heat", "warm", "air ?con") },
  { id: "toilet", match: topic("туалет", "дәретхан", "унитаз", "вод", "кипят", "умывал", "раковин", "кран", "су(?![\\p{L}])", "сусыз",
                               "қайнаған", "toilet", "water", "sink") },
  { id: "space", match: topic("тесн", "тесно", "узк", "мало мест", "места мало", "багаж", "полк", "тар(?![\\p{L}])", "тарлық", "орын жоқ",
                               "cramped", "space", "luggage", "narrow") },
  { id: "thanks", match: topic("спасиб", "благодар", "рахмет", "алғыс", "молод", "thank", "great job") },
];

export function Comments({ items, survey, t, ui, carName }) {
  const [only, setOnly] = useState("");
  const all = questions(survey);
  const overall = question(survey, "overall").options;
  const routes = question(survey, "route").options;
  const quotes = [];
  for (const item of items) {
    for (const q of all) {
      const text = q.type === "text" ? item.answers[q.key] : item.answers[q.key + "_other"];
      if (text) quotes.push({ key: `${item.id}-${q.key}`, item, text, about: q.type === "text" ? "" : q.title[ui] });
    }
  }
  const counts = Object.fromEntries(TOPICS.map((x) => [x.id, quotes.filter((q) => x.match.test(q.text)).length]));
  const chosen = TOPICS.find((x) => x.id === only);
  const shown = chosen ? quotes.filter((q) => chosen.match.test(q.text)) : quotes;
  return (
    <Card title={t.comments} note={shown.length > 200 ? t.lastShown(200, shown.length) : t.total(shown.length)}>
      <div className="topics" role="group" aria-label={t.topicLabel}>
        <button type="button" aria-pressed={!only} onClick={() => setOnly("")}>{t.topicAll} · {quotes.length}</button>
        {TOPICS.map((x) => (
          <button key={x.id} type="button" aria-pressed={only === x.id} onClick={() => setOnly(x.id)}>
            {t.topics[x.id]} · {counts[x.id]}
          </button>
        ))}
      </div>
      <div className="feed">
        {shown.slice(0, 200).map(({ key, item, text, about }) => (
          <article key={key} className="quote">
            <p>{text}</p>
            <small>
              <span className="chip" style={{ "--dot": OVERALL_COLORS[item.answers.overall] }}>
                {overall[item.answers.overall]?.[ui] ?? t.noRating}
              </span>
              <span>{t.carChip(item.car && carName(item.car))}</span>
              <span>{routes[item.answers.route]?.[ui] ?? "—"}</span>
              <span>{t.trip(dayText(item.answers.date))}</span>
              {about && <span>{t.about(about)}</span>}
            </small>
          </article>
        ))}
      </div>
    </Card>
  );
}
