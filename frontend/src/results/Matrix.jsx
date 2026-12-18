import { Card, Swatch } from "./parts.jsx";
import { HEAT, MIN_ANSWERS, PROBLEMS, hasProblem, percent, share, show } from "./stats.js";
import { tipProps } from "./Tooltip.jsx";

function heatStyle(pct) {
  if (pct === null) return undefined;
  const level = Math.min(HEAT.length - 1, Math.floor(pct / 10));
  return { background: HEAT[level], color: level >= 5 ? "#fff" : undefined };
}

/* Таблица-теплокарта: строки — вагоны или маршруты, столбцы — проблемы. */
export default function Matrix({ title, note, first, groups, sort, onSort, onPick, t, ui }) {
  const columns = [
    { id: "count", short: t.count, value: (r) => r.items.length },
    { id: "any", short: t.anyColumn, value: (r) => r.any.pct },
    ...PROBLEMS.map((p) => ({ id: p.id, short: p.short[ui], value: (r) => r.shares[p.id].pct })),
  ];
  const sorted = columns.find((c) => c.id === sort) || columns[1];
  const few = (r) => r.items.length < MIN_ANSWERS;
  const rows = groups.map(({ name, key, items }) => {
    const bad = items.filter(hasProblem).length;
    return {
      name, key, items,
      any: { bad, total: items.length, pct: percent(bad, items.length) },
      shares: Object.fromEntries(PROBLEMS.map((p) => [p.id, share(items, p)])),
    };
  }).sort((a, b) => few(a) - few(b) || (sorted.value(b) ?? -1) - (sorted.value(a) ?? -1) || b.items.length - a.items.length);

  return (
    <Card title={title} note={note}>
      <div className="table-scroll">
        <table>
          <thead>
            <tr>
              <th>{first}</th>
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
                <td>{r.items.length}</td>
                {/* общий столбец без заливки: он всегда самый большой и забивал бы остальные */}
                <td className="total" {...tipProps(`${r.name}: ${t.anyLabel}\n${t.of(r.any.bad, r.any.total)}`)}>{show(r.any.pct)}</td>
                {PROBLEMS.map((p) => {
                  const cell = r.shares[p.id];
                  return (
                    <td key={p.id} style={heatStyle(cell.pct)} {...tipProps(`${r.name}: ${p.label[ui].toLowerCase()}\n${t.of(cell.bad, cell.total)}`)}>
                      {show(cell.pct)}
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="scale">0% {HEAT.map((color) => <Swatch key={color} color={color} />)}{t.scale(MIN_ANSWERS)}</div>
    </Card>
  );
}
