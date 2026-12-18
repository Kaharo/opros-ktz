import { useLayoutEffect, useRef, useState } from "react";
import { dayText, show } from "./stats.js";
import { hideTip, tipProps } from "./Tooltip.jsx";

const HEIGHT = 230;
const PAD = { left: 34, right: 44, top: 14, bottom: 22 };

/* Верх шкалы, который делится на четыре ровных шага. */
const niceMax = (v) => {
  const step = [1, 2, 5, 10, 15, 20, 25, 50, 100, 250, 500, 1000, 2500].find((s) => s * 4 >= v) || Math.ceil(v / 4);
  return step * 4;
};

/* График рисуется в пикселях, поэтому нужна настоящая ширина карточки. */
function Sized({ children }) {
  const ref = useRef(null);
  const [width, setWidth] = useState(0);
  useLayoutEffect(() => {
    const node = ref.current;
    const update = () => setWidth(node.clientWidth);
    update();
    const observer = new ResizeObserver(update);
    observer.observe(node);
    return () => observer.disconnect();
  }, []);
  return <div ref={ref}>{width > 0 && children(width)}</div>;
}

function Frame({ width, max, unit, days, x, children }) {
  const y = (v) => PAD.top + (HEIGHT - PAD.top - PAD.bottom) * (1 - v / max);
  const every = Math.ceil(days.length / 7);
  return (
    <svg className="chart" viewBox={`0 0 ${width} ${HEIGHT}`} height={HEIGHT}>
      {[0, 1, 2, 3, 4].map((i) => {
        const value = (max * i) / 4;
        return (
          <g key={i}>
            <line className={i ? "grid" : "axis"} x1={PAD.left} x2={width - PAD.right} y1={y(value)} y2={y(value)} />
            <text x={PAD.left - 6} y={y(value) + 4} textAnchor="end">{value + unit}</text>
          </g>
        );
      })}
      {days.map((day, i) => ((days.length - 1 - i) % every ? null : (
        <text key={day} x={x(i)} y={HEIGHT - 4} textAnchor="middle">{dayText(day).slice(0, 5)}</text>
      )))}
      {children(y)}
    </svg>
  );
}

function TrendSvg({ width, days, series }) {
  const [hover, setHover] = useState(null);
  const max = Math.min(100, niceMax(Math.max(10, ...series.flatMap((s) => s.values.map((v) => v ?? 0)))));
  const step = (width - PAD.left - PAD.right) / Math.max(1, days.length - 1);
  const x = (i) => (days.length === 1 ? (width - PAD.right + PAD.left) / 2 : PAD.left + i * step);

  return (
    <Frame width={width} max={max} unit="%" days={days} x={x}>
      {(y) => {
        const lines = series.map((s) => {
          let path = "", pen = "M", last = -1;
          s.values.forEach((v, i) => {
            if (v === null) { pen = "M"; return; }
            path += `${pen}${x(i)},${y(v)} `;
            pen = "L";
            last = i;
          });
          return { ...s, path, last };
        });
        // подписи на концах не должны налезать друг на друга
        const ends = lines.filter((s) => s.last >= 0)
          .map((s) => ({ key: s.color, x: x(s.last) + 8, y: y(s.values[s.last]) + 4, value: s.values[s.last] }))
          .sort((a, b) => a.y - b.y);
        ends.forEach((end, i) => { if (i) end.y = Math.max(end.y, ends[i - 1].y + 13); });
        return (
          <>
            {lines.map((s) => (
              <g key={s.color}>
                <path d={s.path} fill="none" stroke={`var(${s.color})`} strokeWidth="2" strokeLinejoin="round" strokeLinecap="round" />
                {s.last >= 0 && <circle cx={x(s.last)} cy={y(s.values[s.last])} r="4" fill={`var(${s.color})`} stroke="#fff" strokeWidth="2" />}
              </g>
            ))}
            {ends.map((end) => <text key={end.key} className="value-label" x={end.x} y={end.y}>{end.value}%</text>)}
            {hover !== null && <line className="crosshair" x1={x(hover)} x2={x(hover)} y1={PAD.top} y2={HEIGHT - PAD.bottom} />}
            {days.map((day, i) => {
              const tip = tipProps([dayText(day), ...series.map((s) => `${s.label}: ${show(s.values[i])}`)].join("\n"));
              return (
                <rect key={day} x={x(i) - step / 2} y={PAD.top} width={step} height={HEIGHT - PAD.top - PAD.bottom} fill="transparent"
                      {...tip}
                      onPointerEnter={() => setHover(i)}
                      onPointerLeave={() => { setHover(null); hideTip(); }}
                      onFocus={(e) => { setHover(i); tip.onFocus(e); }}
                      onBlur={() => { setHover(null); hideTip(); }} />
              );
            })}
          </>
        );
      }}
    </Frame>
  );
}

function ColumnSvg({ width, days, values, label }) {
  const max = niceMax(Math.max(...values));
  const band = (width - PAD.left - PAD.right) / days.length;
  const bar = Math.max(2, Math.min(24, band - 2));
  const x = (i) => PAD.left + band * i + band / 2;
  const top = values.indexOf(Math.max(...values));
  return (
    <Frame width={width} max={max} unit="" days={days} x={x}>
      {(y) => values.map((v, i) => {
        const h = y(0) - y(v), r = Math.min(4, h, bar / 2), left = x(i) - bar / 2;
        return (
          <g key={days[i]}>
            {v > 0 && <path fill="var(--primary)" d={`M${left},${y(0)} v${-(h - r)} q0,${-r} ${r},${-r} h${bar - 2 * r} q${r},0 ${r},${r} v${h - r} z`} />}
            {(i === top || (i === values.length - 1 && i - top > 2)) && (
              <text className="value-label" x={x(i)} y={y(v) - 5} textAnchor="middle">{v}</text>
            )}
            <rect x={PAD.left + band * i} y={PAD.top} width={band} height={y(0) - PAD.top} fill="transparent"
                  {...tipProps(`${dayText(days[i])}\n${label(v)}`)} />
          </g>
        );
      })}
    </Frame>
  );
}

/* Доли проблем по дням: линии, общая вертикаль под курсором, подписи на концах. */
export const TrendChart = (props) => <Sized>{(width) => <TrendSvg width={width} {...props} />}</Sized>;
/* Сколько анкет относится к каждому дню: столбики. */
export const ColumnChart = (props) => <Sized>{(width) => <ColumnSvg width={width} {...props} />}</Sized>;
