import { useEffect, useState } from "react";
import logo from "../assets/logo-ktz.png";
import Home from "../home/Home.jsx";
import LangSwitch from "../LangSwitch.jsx";
import { LANGS, TEXT } from "./text.js";

const DRAFT = "opros-draft";
// код вагона: /J22P или /opros/J22P
const code = location.pathname.replace(/^\/opros(\/|$)/i, "/").split("/")[1] || "";
const empty = { lang: null, step: 0, answers: {}, code };

const dayText = (iso) => iso.split("-").reverse().join(".");
const wait = (ms) => new Promise((done) => setTimeout(done, ms));
// код отправки: сервер принимает одну анкету с ним один раз, повтор после обрыва связи не создаёт дубль
const newId = () => (crypto.randomUUID ? crypto.randomUUID() : Date.now().toString(36) + "-" + Math.random().toString(36).slice(2));

/* Запрос с повторами для слабой связи в поезде: каждая попытка ограничена по времени,
   между попытками пауза растёт. Ответ 4xx не повторяем — он не изменится. */
async function request(url, options = {}, tries = 4) {
  let last;
  for (let attempt = 0; attempt < tries; attempt++) {
    if (attempt) await wait(1500 * 2 ** (attempt - 1));
    const abort = new AbortController();
    const timer = setTimeout(() => abort.abort(), 20000);
    try {
      const response = await fetch(url, { ...options, signal: abort.signal });
      if (response.ok || (response.status < 500 && response.status !== 408 && response.status !== 429)) return response;
      last = new Error(response.status);
    } catch (error) {
      last = new TypeError(error.message); // нет связи или истекло время
    } finally {
      clearTimeout(timer);
    }
  }
  throw last;
}
const visible = (q, answers) => !q.showIf || q.showIf.in.includes(answers[q.showIf.key]);

function loadDraft() {
  try {
    const draft = JSON.parse(localStorage.getItem(DRAFT));
    // черновик другого вагона не подставляем
    if (draft && draft.code.toUpperCase() === code.toUpperCase()) return draft;
  } catch { /* черновика нет */ }
  return empty;
}

function Question({ q, lang, answers, info, error, onChange }) {
  const t = TEXT[lang];
  const value = answers[q.key];
  const multi = q.type === "checkbox";
  let control;

  if (q.type === "radio" || multi) {
    const list = q.options.map((o, i) => [i, o[lang]]);
    if (q.other) list.push([-1, t.other]);
    const chosen = (v) => (multi ? (value || []).includes(v) : value === v);
    const pick = (v, on) => {
      if (!multi) return onChange(q.key, v);
      const set = new Set(value || []);
      on ? set.add(v) : set.delete(v);
      onChange(q.key, [...set]);
    };
    control = (
      <>
        {list.map(([v, name]) => (
          <label className="option" key={v}>
            <input type={q.type} name={q.key} checked={chosen(v)} onChange={(e) => pick(v, e.target.checked)} />
            <span>{name}</span>
          </label>
        ))}
        {q.other && chosen(-1) && (
          <input type="text" className="other" maxLength={300} placeholder={t.other} aria-label={t.other}
                 value={answers[q.key + "_other"] || ""} onChange={(e) => onChange(q.key + "_other", e.target.value)} />
        )}
      </>
    );
  } else {
    const props = { value: value || "", "aria-label": q.title[lang], onChange: (e) => onChange(q.key, e.target.value) };
    if (q.type === "text") control = <textarea rows={4} maxLength={2000} {...props} />;
    else if (q.type === "date") control = <input type="date" min={info.minDate} max={info.today} {...props} />;
    else control = <input type="text" inputMode="numeric" maxLength={3} {...props} />;
  }

  return (
    <fieldset className="q" data-key={q.key}>
      <legend>{q.title[lang]}{q.required ? " *" : ""}</legend>
      {q.hint[lang] && <p className="hint">{q.hint[lang]}</p>}
      {control}
      <p className="error" role="alert">{error}</p>
    </fieldset>
  );
}

export default function Form() {
  const [info, setInfo] = useState(null);
  const [offline, setOffline] = useState(false);
  const [state, setState] = useState(loadDraft);
  const [showErrors, setShowErrors] = useState(false);
  const [jump, setJump] = useState(null); // к какому вопросу прокрутить
  const [busy, setBusy] = useState(false);
  const [fail, setFail] = useState("");
  const [sent, setSent] = useState(false);
  const { lang, step, answers } = state;
  const t = TEXT[lang || "ru"];

  useEffect(() => {
    request("/opros/api/survey?code=" + encodeURIComponent(code), {}, 3)
      .then((response) => response.json())
      .then(setInfo)
      .catch(() => setOffline(true));
  }, []);

  useEffect(() => {
    if (sent) return;
    try {
      localStorage.setItem(DRAFT, JSON.stringify(state));
    } catch { /* приватный режим */ }
  }, [state, sent]);

  useEffect(() => {
    document.documentElement.lang = lang || "ru";
    document.title = t.page;
  }, [lang, t]);

  useEffect(() => { window.scrollTo(0, 0); }, [step, lang === null, sent]);
  useEffect(() => {
    if (jump) document.querySelector(`[data-key="${jump.key}"]`)?.scrollIntoView({ behavior: "smooth", block: "center" });
  }, [jump]);

  if (offline) return <main className="wrap"><p>Байланыс жоқ, бетті жаңартыңыз. · Нет связи, обновите страницу. · No connection, refresh the page.</p></main>;
  if (!info) return null;
  const { survey, car, today, minDate } = info;
  // такого вагона нет — главная с подсказкой
  if (!car) return <Home notFound={code} />;
  const setLang = (value) => setState((s) => ({ ...s, lang: value }));

  if (sent) {
    return (
      <main className="wrap">
        <section className="card welcome">
          <div className="check">✓</div>
          <h1 className="done">{survey.thanks[lang]}</h1>
        </section>
      </main>
    );
  }

  if (!lang) {
    return (
      <main className="wrap">
        <section className="card welcome">
          <img className="logo" src={logo} alt="Қазақстан темір жолы" />
          {LANGS.map(([id]) => (
            <div key={id} lang={id}>
              <h1>{survey.title[id]}</h1>
              <p>{survey.intro[id]}</p>
            </div>
          ))}
          <div className="choose">
            {LANGS.map(([id, name]) => <button key={id} type="button" className="primary" onClick={() => setLang(id)}>{name}</button>)}
          </div>
        </section>
        <footer>© 2026 АО «НК «ҚТЖ»</footer>
      </main>
    );
  }

  /* Что не так с ответом на вопрос; пустая строка — всё в порядке. */
  const errorFor = (q) => {
    if (!visible(q, answers)) return "";
    const value = answers[q.key];
    if (value === undefined || value === "" || (Array.isArray(value) && !value.length)) return q.required ? t.required : "";
    if (q.type === "number" && !/^[1-9][0-9]{0,2}$/.test(value)) return t.seat;
    if (q.type === "date" && (value < minDate || value > today)) {
      return t.date.replace("{min}", dayText(minDate)).replace("{max}", dayText(today));
    }
    return "";
  };

  const total = survey.sections.length;
  const section = survey.sections[step];
  const last = step === total - 1;

  const change = (key, value) => setState((s) => ({ ...s, answers: { ...s.answers, [key]: value } }));
  const go = (next) => {
    setState((s) => ({ ...s, step: next }));
    setShowErrors(false);
    setFail("");
  };
  const complain = (index) => {
    setShowErrors(true);
    setJump({ key: survey.sections[index].questions.find(errorFor).key });
  };

  const send = async () => {
    setBusy(true);
    setFail("");
    const sid = state.sid || newId();
    if (!state.sid) setState((s) => ({ ...s, sid })); // попадёт в черновик: повтор позже — с тем же кодом
    try {
      const response = await request("/opros/api/answers", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ car: state.code, lang, answers, sid }),
      });
      if (!response.ok) throw new Error(response.status);
      localStorage.removeItem(DRAFT);
      setSent(true);
    } catch (e) {
      setFail(e instanceof TypeError ? "offline" : "failed");
    }
    setBusy(false);
  };

  const submit = (event) => {
    event.preventDefault();
    if (section.questions.some(errorFor)) return complain(step);
    if (!last) return go(step + 1);
    // черновик мог пролежать долго: ошибка в прошлом разделе — возвращаем к ней
    const wrong = survey.sections.findIndex((s) => s.questions.some(errorFor));
    if (wrong === -1) return send();
    go(wrong);
    complain(wrong);
  };

  return (
    <>
      <header>
        <div className="wrap">
          <img className="logo" src={logo} alt="Қазақстан темір жолы" />
          <LangSwitch langs={LANGS.map(([id, , short]) => [id, short])} value={lang} onChange={setLang} />
        </div>
      </header>
      <main className="wrap">
        <p className="step">{t.step} {step + 1} / {total}{car ? ` · ${t.car}: ${car}` : ""}</p>
        <progress max={total} value={step + 1} />
        <h2>{section.title[lang]}</h2>
        <form noValidate onSubmit={submit}>
          {section.questions.filter((q) => visible(q, answers)).map((q) => (
            <Question key={q.key} q={q} lang={lang} answers={answers} info={info}
                      error={showErrors ? errorFor(q) : ""} onChange={change} />
          ))}
          <p className="error" role="alert">{fail && t[fail]}</p>
          <div className="nav">
            <button type="button" onClick={() => (step ? go(step - 1) : setLang(null))}>{t.back}</button>
            <button type="submit" className="primary" disabled={busy}>{last ? (busy ? t.sending : t.send) : t.next}</button>
          </div>
        </form>
      </main>
    </>
  );
}
