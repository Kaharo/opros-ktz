import { useEffect, useState } from "react";
import logo from "../assets/logo-ktz.png";
import LangSwitch from "../LangSwitch.jsx";
import { UI_LANGS, useUiLang } from "../uiLang.js";
import "./login.css";

const TEXT = {
  kk: {
    page: "Жолаушы үні — кіру", app: "Жолаушы үні", title: "Кіру", login: "Логин", password: "Құпиясөз",
    show: "Құпиясөзді көрсету", enter: "Кіру", empty: "Логин мен құпиясөзді енгізіңіз.", blocked: "Тым көп әрекет. Бір минут күтіңіз.",
    wrong: "Логин немесе құпиясөз қате.", offline: "Сервермен байланыс жоқ.",
  },
  ru: {
    page: "Голос пассажира — вход", app: "Голос пассажира", title: "Вход", login: "Логин", password: "Пароль",
    show: "Показать пароль", enter: "Войти", empty: "Введите логин и пароль.", blocked: "Слишком много попыток. Подождите минуту.",
    wrong: "Неверный логин или пароль.", offline: "Нет связи с сервером.",
  },
  en: {
    page: "Passenger Voice — sign in", app: "Passenger Voice", title: "Sign in", login: "Username", password: "Password",
    show: "Show password", enter: "Sign in", empty: "Enter your username and password.", blocked: "Too many attempts. Wait a minute.",
    wrong: "Wrong username or password.", offline: "Cannot reach the server.",
  },
};

export default function Login() {
  const [ui, setUi] = useUiLang();
  const [login, setLogin] = useState("");
  const [password, setPassword] = useState("");
  const [shown, setShown] = useState(false);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const t = TEXT[ui];

  useEffect(() => { document.title = t.page; }, [t]);

  const submit = async (event) => {
    event.preventDefault();
    if (!login.trim() || !password) return setError("empty");
    setBusy(true);
    setError("");
    try {
      const response = await fetch("/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ login, password }),
      });
      if (response.ok) return location.assign("/results");
      setError(response.status === 429 ? "blocked" : "wrong");
    } catch {
      setError("offline");
    }
    setBusy(false);
  };

  return (
    <main className="login">
      <section className="card login-card">
        <LangSwitch langs={UI_LANGS} value={ui} onChange={setUi} />
        <img className="emblem" src={logo} alt="КТЖ" />
        <p className="app-name">{t.app}</p>
        <h1>{t.title}</h1>
        <form noValidate onSubmit={submit}>
          <label htmlFor="login">{t.login}</label>
          <div className="input-group">
            <input id="login" autoComplete="username" autoCapitalize="none" autoFocus value={login} onChange={(e) => setLogin(e.target.value)} />
            <span>@railways.kz</span>
          </div>
          <label htmlFor="password">{t.password}</label>
          <div className="password">
            <input id="password" type={shown ? "text" : "password"} autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} />
            <button type="button" className="eye" aria-label={t.show} aria-pressed={shown} onClick={() => setShown(!shown)}>
              <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7-10-7-10-7Z" /><circle cx="12" cy="12" r="3" /></svg>
            </button>
          </div>
          <p className="error" role="alert">{error && t[error]}</p>
          <button type="submit" className="primary" disabled={busy}>
            <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M15 3h4a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2h-4M10 17l5-5-5-5M15 12H3" /></svg>
            {t.enter}
          </button>
        </form>
      </section>
      <footer>© 2026 АО «НК «ҚТЖ»</footer>
    </main>
  );
}
