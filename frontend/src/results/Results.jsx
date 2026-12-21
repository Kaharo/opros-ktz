import { useEffect, useLayoutEffect, useState } from "react";
import logo from "../assets/logo-ktz.png";
import LangSwitch from "../LangSwitch.jsx";
import { UI_LANGS, useUiLang } from "../uiLang.js";
import { Answers, Comments } from "./Lists.jsx";
import Mail from "./Mail.jsx";
import Matrix from "./Matrix.jsx";
import Overview from "./Overview.jsx";
import { MIN_ANSWERS, groupBy, groupOf, metrics, question, shiftDay } from "./stats.js";
import { TEXT } from "./text.js";
import Tooltip, { hideTip } from "./Tooltip.jsx";
import "./results.css";

// вкладка «Рассылка» (mail) готова, но скрыта, пока почта не подключена: вернуть — добавить "mail" в список
const TABS = ["overview", "cars", "routes", "answers", "comments"];
const PERIODS = ["all", "1", "7", "30"];
const GROUPS = ["", "kupe", "platz"]; // все вагоны / купе (со штабным) / плацкарт
const NO_FILTERS = { from: "", to: "", route: "", car: "", group: "" };
// PDF: все разделы подряд, каждый с новой страницы
const REPORT = ["overview", "cars", "routes", "answers", "comments"];

const matches = (item, { from, to, route, car, group }, carInfo) =>
  (!group || groupOf(carInfo, item.car) === group) &&
  (!car || (item.car || "-") === car) &&
  (!route || String(item.answers.route) === route) &&
  (!from || item.answers.date >= from) &&
  (!to || item.answers.date <= to);

export default function Results() {
  const [ui, setUi] = useUiLang();
  const [data, setData] = useState(null);
  const [failed, setFailed] = useState(false);
  const [tab, setTab] = useState(() => (TABS.includes(location.hash.slice(1)) ? location.hash.slice(1) : "overview"));
  const [period, setPeriod] = useState("all");
  const [filters, setFilters] = useState(NO_FILTERS); // период считается по дате поездки
  const [sort, setSort] = useState("confirmed");
  const [pdfMenu, setPdfMenu] = useState(false);
  const [report, setReport] = useState(null); // { comments: bool } — идёт печать всего отчёта
  const t = TEXT[ui];

  // весь отчёт отрисован — открыть печать; после неё вернуть обычный вид
  useLayoutEffect(() => {
    if (!report) return;
    const done = () => setReport(null);
    window.addEventListener("afterprint", done, { once: true });
    const timer = setTimeout(() => window.print(), 400); // графикам нужно время узнать свою ширину
    return () => { clearTimeout(timer); window.removeEventListener("afterprint", done); };
  }, [report]);

  const load = async () => {
    try {
      const response = await fetch("/api/results");
      if (response.status === 401) return location.assign("/login"); // вход истёк
      if (!response.ok) throw new Error(response.status);
      setData({ ...(await response.json()), loadedAt: new Date() });
      setFailed(false);
    } catch {
      setFailed(true);
    }
  };
  useEffect(() => { load(); }, []);
  useEffect(() => { document.title = t.page; }, [t]);

  const logout = async () => {
    await fetch("/logout", { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" });
    location.assign("/login");
  };
  const open = (next) => {
    hideTip();
    setTab(next);
    history.replaceState(null, "", "#" + next);
    window.scrollTo(0, 0);
  };
  const choosePeriod = (next) => {
    if (!data) return;
    const days = Number(next);
    setPeriod(next);
    setFilters((f) => ({ ...f, from: days ? shiftDay(data.today, 1 - days) : "", to: days ? data.today : "" }));
  };
  const filter = (name, value) => {
    if (name === "from" || name === "to") setPeriod("custom");
    setFilters((f) => ({ ...f, [name]: value }));
  };

  const header = (
    <header>
      <div className="wrap bar-top">
        <img className="logo" src={logo} alt="Қазақстан темір жолы" />
        <strong className="product">{t.product}</strong>
        <LangSwitch langs={UI_LANGS} value={ui} onChange={setUi} />
        <span className="user">Admin</span>
        <button type="button" id="logout" onClick={logout}>{t.logout}</button>
      </div>
    </header>
  );

  if (!data) {
    return (
      <>
        {header}
        <main className="wrap"><p className={failed ? "error" : ""}>{failed ? t.loadFailed : t.loading}</p></main>
      </>
    );
  }

  const { survey } = data;
  const routes = question(survey, "route").options;
  const items = data.items.filter((i) => matches(i, filters, data.carInfo));

  /* Тот же по длине период перед выбранным — для сравнения. */
  let before = null;
  const days = Number(period);
  if (days) {
    const range = { ...filters, from: shiftDay(data.today, 1 - 2 * days), to: shiftDay(data.today, -days) };
    const older = data.items.filter((i) => matches(i, range, data.carInfo));
    if (older.length >= MIN_ANSWERS) before = metrics(older);
  }

  const query = new URLSearchParams([...Object.entries(filters).filter(([, v]) => v), ["ui", ui]]);
  // у новых вагонов — инвентарный номер и тип: «18876 · H5NK»
  const carName = (code) => {
    const info = data.carInfo?.[code];
    return info?.number ? `${info.number} · ${code}` : code;
  };
  const carOption = (code) => {
    const info = data.carInfo?.[code];
    if (!info?.number) return code;
    return info.type ? `${info.number} · ${t.carTypes[info.type] ?? info.type} · ${code}` : `${info.number} · ${code}`;
  };
  const common = { items, survey, t, ui, carName };
  const groupLabel = (g) => (g ? t.groups[g] : "—");
  const moved = items.filter((i) => i.orig).length; // ответы, отнесённые к фактической поездке

  const view = (which) => {
    if (which === "mail") return <Mail t={t} />;
    if (!items.length) return <section className="card empty">{data.items.length ? t.emptyFiltered : t.emptyAll}</section>;
    if (which === "cars") {
      const groups = [...groupBy(items, (i) => i.car || "-")]
        .map(([key, list]) => ({ key, name: key === "-" ? t.noCode : carName(key), items: list, group: groupOf(data.carInfo, key) }));
      return (
        <Matrix title={t.carsTitle} note={t.carsNote(groups.filter((g) => g.key !== "-").length, data.cars.length)}
                first={t.car} groups={groups} sort={sort} onSort={setSort} t={t} ui={ui} groupLabel={groupLabel}
                onPick={(key) => { filter("car", key); open("overview"); }} />
      );
    }
    if (which === "routes") {
      const groups = [...groupBy(items, (i) => String(i.answers.route))]
        .map(([key, list]) => ({ key, name: routes[key]?.[ui] ?? "—", items: list }));
      return (
        <Matrix title={t.routesTitle} note={t.routesNote + (moved ? " " + t.tripsMoved(moved) : "")} first={t.route}
                groups={groups} sort={sort} onSort={setSort}
                t={t} ui={ui} onPick={(key) => { filter("route", key); open("overview"); }} />
      );
    }
    if (which === "answers") return <Answers {...common} />;
    if (which === "comments") return <Comments {...common} />;
    return <Overview {...common} before={before} filters={filters} period={period} openCars={(id) => { setSort(id); open("cars"); }} />;
  };
  // что выбрано в фильтрах — для шапки PDF
  const filterLine = [
    filters.from || filters.to ? t.periodText(filters.from, filters.to) : t.periods.all,
    filters.group ? t.groups[filters.group] : t.allCars,
    filters.route ? routes[filters.route]?.[ui] : t.allRoutes,
    filters.car ? (filters.car === "-" ? t.noCode : carName(filters.car)) : "",
  ].filter(Boolean).join(" · ");
  const printReport = (comments) => { setPdfMenu(false); hideTip(); setReport({ comments }); };

  return (
    <>
      {header}
      <main className="wrap">
        {data.demo && <p className="demo">{t.demo}</p>}
        <nav className="tabs" role="tablist" aria-label={t.sections}>
          {TABS.map((id) => (
            <button key={id} type="button" role="tab" aria-selected={id === tab} onClick={() => open(id)}>{t.tabs[id]}</button>
          ))}
        </nav>
        <div className="title-row">
          <div>
            <h2>{report ? t.reportTitle : t.tabs[tab]}</h2>
            <p className="print-only">{t.product} · {t.printed(new Date().toLocaleString(t.locale))}</p>
            <p className="subtitle">
              {t.subtitle(t.forms(items.length), data.loadedAt.toLocaleTimeString(t.locale, { hour: "2-digit", minute: "2-digit" }))}
            </p>
          </div>
          <div className="actions">
            <button type="button" onClick={load}>{t.refresh}</button>
            {/* PDF — весь отчёт через печать браузера: «Сохранить как PDF» */}
            {tab !== "mail" && (
              <span className="pdf">
                <button type="button" aria-expanded={pdfMenu} onClick={() => setPdfMenu((v) => !v)}>{t.pdf}</button>
                {pdfMenu && (
                  <span className="pdf-menu" role="menu">
                    <button type="button" role="menuitem" onClick={() => printReport(true)}>{t.pdfWith}</button>
                    <button type="button" role="menuitem" onClick={() => printReport(false)}>{t.pdfWithout}</button>
                    <small>{t.pdfNote}</small>
                  </span>
                )}
              </span>
            )}
            {tab !== "mail" && <a className="button primary" href={"/results.csv?" + query}>{t.csv}</a>}
          </div>
        </div>
        {failed && <p className="error">{t.loadFailed}</p>}
        {tab !== "mail" && <section className="filters" aria-label={t.filters}>
          <div className="periods" role="group" aria-label={t.periodLabel}>
            {PERIODS.map((id) => (
              <button key={id} type="button" aria-pressed={id === period} onClick={() => choosePeriod(id)}>{t.periods[id]}</button>
            ))}
          </div>
          <label>{t.from}<input type="date" value={filters.from} onChange={(e) => filter("from", e.target.value)} /></label>
          <label>{t.to}<input type="date" value={filters.to} onChange={(e) => filter("to", e.target.value)} /></label>
          <div className="periods groups" role="group" aria-label={t.groupLabel}>
            {GROUPS.map((id) => (
              <button key={id || "all"} type="button" aria-pressed={id === filters.group} onClick={() => filter("group", id)}>
                {id ? t.groups[id] : t.allCars}
              </button>
            ))}
          </div>
          <label>{t.route}
            <select value={filters.route} onChange={(e) => filter("route", e.target.value)}>
              <option value="">{t.allRoutes}</option>
              {routes.map((o, i) => <option key={i} value={i}>{o[ui]}</option>)}
            </select>
          </label>
          <label>{t.car}
            <select value={filters.car} onChange={(e) => filter("car", e.target.value)}>
              <option value="">{t.allCars}</option>
              {data.cars.map((c) => <option key={c} value={c}>{carOption(c)}</option>)}
              <option value="-">{t.noCode}</option>
            </select>
          </label>
        </section>}
        {report ? (
          <div className="report">
            <p className="report-filters">{filterLine}</p>
            {REPORT.filter((id) => id !== "comments" || report.comments).map((id) => (
              <section key={id} className="report-part">
                <h2>{t.tabs[id]}</h2>
                {view(id)}
              </section>
            ))}
          </div>
        ) : view(tab)}
      </main>
      <Tooltip />
    </>
  );
}
