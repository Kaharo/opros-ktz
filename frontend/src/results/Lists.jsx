/* Вкладки «Ответы» и «Комментарии». */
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

export function Comments({ items, survey, t, ui, carName }) {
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
  return (
    <Card title={t.comments} note={quotes.length > 200 ? t.lastShown(200, quotes.length) : t.total(quotes.length)}>
      <div className="feed">
        {quotes.slice(0, 200).map(({ key, item, text, about }) => (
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
