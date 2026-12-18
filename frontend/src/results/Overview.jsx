import { ColumnChart, TrendChart } from "./charts.jsx";
import { Card, Swatch } from "./parts.jsx";
import {
  OVERALL_COLORS, PROBLEMS, TREND, dayText, daysOf, groupBy, metrics, percent, question, share, show,
} from "./stats.js";
import { tipProps } from "./Tooltip.jsx";

function Kpi({ label, value, suffix, now, before, unit, higherIsBetter, t, ui, period }) {
  let delta = null;
  if (now !== null && before !== null && before !== undefined) {
    const diff = Math.round((now - before) * 10) / 10;
    const tone = diff && higherIsBetter !== undefined ? ((diff > 0) === higherIsBetter ? " better" : " worse") : "";
    const number = ui === "en" ? String(diff) : String(diff).replace(".", ",");
    delta = <div className={"delta" + tone}>{diff > 0 ? "▲ +" : diff < 0 ? "▼ " : ""}{number}{unit} {t.versus(period)}</div>;
  }
  return (
    <section className="card kpi">
      <div className="label">{label}</div>
      <div className="value">{value}{suffix && <small>{suffix}</small>}</div>
      {delta}
    </section>
  );
}

function Summary({ problems, t, ui }) {
  const worst = problems.filter((p) => p.bad).slice(0, 3);
  return (
    <Card>
      <p className="eyebrow">{t.summary}</p>
      <p className="lead">{worst.length ? t.complaints : t.noComplaints}</p>
      {worst.length > 0 && (
        <ol className="complaints">
          {worst.map((p) => <li key={p.id}>{p.label[ui]} — {p.pct}%</li>)}
        </ol>
      )}
    </Card>
  );
}

function OverallSplit({ items, survey, t, ui }) {
  const rated = items.filter((i) => i.answers.overall !== undefined);
  const parts = question(survey, "overall").options.map((o, v) => {
    const count = rated.filter((i) => i.answers.overall === v).length;
    return { name: o[ui], color: OVERALL_COLORS[v], count, pct: percent(count, rated.length) ?? 0, v };
  });
  return (
    <Card title={t.overall} note={t.rated(rated.length, items.length)}>
      <div className="split">
        {parts.filter((p) => p.count).map((p) => (
          <span key={p.v} style={{ flex: `${p.count} 0 0`, background: p.color, color: p.v === 1 ? "#17324d" : undefined }}
                {...tipProps(`${p.name}: ${p.count} (${p.pct}%)`)}>
            {p.pct >= 8 ? p.pct + "%" : ""}
          </span>
        ))}
      </div>
      <div className="legend">{parts.map((p) => <span key={p.v}><Swatch color={p.color} />{p.name} — {p.count}</span>)}</div>
    </Card>
  );
}

export default function Overview({ items, before, survey, filters, period, t, ui, openCars }) {
  const now = metrics(items);
  const problems = PROBLEMS.map((p) => ({ ...p, ...share(items, p) })).sort((a, b) => (b.pct ?? -1) - (a.pct ?? -1));
  const rating = now.conductor === null ? "—" : now.conductor.toFixed(1).replace(".", ui === "en" ? "." : ",");
  const kpi = { t, ui, period };

  const dates = daysOf(items, filters.from, filters.to);
  const byDay = groupBy(items, (i) => i.answers.date);
  const series = TREND.map(([id, color]) => {
    const problem = PROBLEMS.find((p) => p.id === id);
    return { label: problem.label[ui], color, values: dates.map((d) => share(byDay.get(d) || [], problem).pct) };
  });
  const counts = dates.map((d) => (byDay.get(d) || []).length);

  return (
    <div className="stack">
      <Summary problems={problems} t={t} ui={ui} />
      <div className="kpis">
        <Kpi {...kpi} label={t.kpiCount} value={now.count} now={now.count} before={before?.count} unit="" />
        <Kpi {...kpi} label={t.kpiAny} value={show(now.any)} now={now.any} before={before?.any} unit={t.points} higherIsBetter={false} />
        <Kpi {...kpi} label={t.kpiGood} value={show(now.good)} now={now.good} before={before?.good} unit={t.points} higherIsBetter />
        <Kpi {...kpi} label={t.kpiConductor} value={rating} suffix={t.outOf5} now={now.conductor} before={before?.conductor} unit="" higherIsBetter />
      </div>
      <div className="grid-2 even">
        <Card title={t.trend} note={t.trendNote}>
          <div className="legend">{series.map((s) => <span key={s.color}><Swatch color={`var(${s.color})`} />{s.label}</span>)}</div>
          {dates.length > 0 && <TrendChart days={dates} series={series} />}
          <details>
            <summary>{t.asTable}</summary>
            <div className="table-scroll">
              <table>
                <thead><tr><th>{t.date}</th><th>{t.count}</th>{series.map((s) => <th key={s.color}>{s.label}</th>)}</tr></thead>
                <tbody>
                  {dates.map((d, i) => (
                    <tr key={d}><td>{dayText(d)}</td><td>{counts[i]}</td>{series.map((s) => <td key={s.color}>{show(s.values[i])}</td>)}</tr>
                  ))}
                </tbody>
              </table>
            </div>
          </details>
        </Card>
        <Card title={t.problems} note={t.problemsNote}>
          {problems.map((p) => (
            <button key={p.id} type="button" className="hbar" {...tipProps(`${p.label[ui]}\n${t.of(p.bad, p.total)}`)} onClick={() => openCars(p.id)}>
              <span>{p.label[ui]}</span>
              <span className="track"><i style={{ width: (p.pct ?? 0) + "%" }} /></span>
              <b>{show(p.pct)}</b>
            </button>
          ))}
        </Card>
      </div>
      <div className="grid-2">
        <Card title={t.perDay} note={t.byDate}>
          {dates.length > 0 && <ColumnChart days={dates} values={counts} label={t.forms} />}
        </Card>
        <OverallSplit items={items} survey={survey} t={t} ui={ui} />
      </div>
    </div>
  );
}
