import { Card, Swatch } from "./parts.jsx";
import { CONFIRM, HEAT, MIN_ANSWERS, PROBLEMS, confirmed, hasProblem, percent, share, show } from "./stats.js";
import { tipProps } from "./Tooltip.jsx";

function heatStyle(pct) {
  if (pct === null) return undefined;
  const level = Math.min(HEAT.length - 1, Math.floor(pct / 10));
  return { background: HEAT[level], color: level >= 5 ? "#fff" : undefined };
}

/* Таблица-теплокарта: строки — вагоны или маршруты, столбцы — проблемы.
   Рамкой — подтверждённая проблема (не меньше 2 пассажиров и 30% ответивших).
   Строки, где меньше 5 анкет, серые целиком и стоят в конце: долям по ним верить рано. */
export default function Matrix({ title, note, first, groups, sort, onSort, onPick, t, ui, groupLabel }) {
  const columns = [
    { id: "count", short: t.count, value: (r) => r.items.length },
    { id: "confirmed", short: t.confirmedColumn, value: (r) => r.confirmed },
    { id: "any", short: t.anyColumn, value: (r) => r.any.pct },
    ...PROBLEMS.map((p) => ({ id: p.id, short: p.short[ui], value: (r) => r.shares[p.id].pct })),
  ];
  const sorted = columns.find((c) => c.id === sort) || columns[1];
  const few = (r) => r.items.length < MIN_ANSWERS;
  const rows = groups.map(({ name, key, items, group }) => {
    const bad = items.filter(hasProblem).length;
    const shares = Object.fromEntries(PROBLEMS.map((p) => [p.id, share(items, p)]));
    return {
      name, key, items, group,
      any: { bad, total: items.length, pct: percent(bad, items.length) },
      shares,
      confirmed: items.length < MIN_ANSWERS ? 0 : PROBLEMS.filter((p) => confirmed(shares[p.id])).length,
    };
  }).sort((a, b) => few(a) - few(b) || (sorted.value(b) ?? -1) - (sorted.value(a) ?? -1)
    || b.any.bad - a.any.bad || b.items.length - a.items.length);

  return (
    <Card title={title} note={note}>
      <div className="table-scroll">
        <table className="matrix">
          <thead>
            <tr>
              <th>{first}</th>
              {groupLabel && <th>{t.groupColumn}</th>}
              {columns.map((c) => (
                <th key={c.id} aria-sort={c.id === sorted.id ? "descending" : undefined}>
                  <button type="button" onClick={() => onSort(c.id)}>{c.short}</button>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.key} className={few(r) ? "few" : ""}>
                <td><button type="button" title={t.openOverview} onClick={() => onPick(r.key)}>{r.name}</button></td>
                {groupLabel && <td className="group">{groupLabel(r.group)}</td>}
                <td>{r.items.length}</td>
                <td className="total" {...tipProps(t.confirmedTip(CONFIRM.people, CONFIRM.pct, MIN_ANSWERS))}>{few(r) ? "—" : r.confirmed}</td>
                {/* общий столбец без заливки: он всегда самый большой и забивал бы остальные */}
                <td className="total" {...tipProps(`${r.name}: ${t.anyLabel}\n${t.of(r.any.bad, r.any.total)}`)}>{show(r.any.pct)}</td>
                {PROBLEMS.map((p) => {
                  const cell = r.shares[p.id];
                  const sure = !few(r) && confirmed(cell);
                  return (
                    <td key={p.id} className={sure ? "confirmed" : undefined} style={few(r) ? undefined : heatStyle(cell.pct)}
                        {...tipProps(`${r.name}: ${p.label[ui].toLowerCase()}\n${t.of(cell.bad, cell.total)}${sure ? "\n" + t.confirmedMark : ""}`)}>
                      {show(cell.pct)}
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="scale">
        0% {HEAT.map((color) => <Swatch key={color} color={color} />)}{t.scale(MIN_ANSWERS)}
        <span className="confirmed-key">{t.confirmedKey(CONFIRM.people, CONFIRM.pct)}</span>
      </div>
    </Card>
  );
}
