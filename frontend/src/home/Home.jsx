import { useState } from "react";
import logo from "../assets/logo-ktz.png";
import LangSwitch from "../LangSwitch.jsx";
import { UI_LANGS, useUiLang } from "../uiLang.js";
import { TEXT } from "./text.js";

const KTZ_SITE = "https://railways.kz";

/* Главная: что за анкета и как её открыть (QR, код с таблички, проводник), ссылка на сайт КТЖ.
   Сюда попадают по адресу без кода и с кодом, которого нет (notFound). */
export default function Home({ notFound = "" }) {
  const [ui, setUi] = useUiLang();
  const t = TEXT[ui];
  const [value, setValue] = useState(notFound.toUpperCase());
  const [error, setError] = useState(notFound ? "unknown" : ""); // ключ текста: переводится вместе с языком
  const [busy, setBusy] = useState(false);
  document.title = t.page;

  async function open(event) {
    event.preventDefault();
    const code = value.trim().toUpperCase();
    if (!/^[A-Z0-9]{4}$/.test(code)) return setError("format");
    setBusy(true);
    try {
      const info = await (await fetch("/opros/api/survey?code=" + encodeURIComponent(code))).json();
      if (info.car) return location.assign("/" + info.car);
      setError("unknown");
    } catch {
      setError("offline");
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="wrap">
      <section className="card welcome home">
        <LangSwitch langs={UI_LANGS} value={ui} onChange={setUi} />
        <img className="logo" src={logo} alt="Қазақстан темір жолы" />
        <h1>{t.title}</h1>
        <p>{t.intro}</p>

        <div className="plate" aria-hidden="true">
          <span className="qr" />
          <span>
            <small>{t.plate}</small>
            <b>ktz-opros.com/<i>J22P</i></b>
          </span>
        </div>

        <form className="code" onSubmit={open} noValidate>
          <label htmlFor="code">{t.label}</label>
          <div className="row">
            <input id="code" type="text" inputMode="text" autoComplete="off" autoCapitalize="characters"
                   spellCheck={false} maxLength={4} placeholder="J22P" value={value}
                   onChange={(e) => { setValue(e.target.value.toUpperCase()); setError(""); }} />
            <button type="submit" className="primary" disabled={busy}>{t.go}</button>
          </div>
          <p className="error" role="alert">{error && t[error]}</p>
        </form>

        <ol className="how">
          <li>{t.howQr}</li>
          <li>{t.howCode}</li>
          <li>{t.howConductor}</li>
        </ol>

        <a className="site" href={KTZ_SITE} target="_blank" rel="noopener">{t.site} — railways.kz</a>
      </section>
      <footer>© 2026 АО «НК «ҚТЖ»</footer>
    </main>
  );
}
