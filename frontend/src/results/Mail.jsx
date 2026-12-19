import { useEffect, useState } from "react";
import { Card } from "./parts.jsx";

const json = (method, body) => ({ method, headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });

/* Ежедневная сводка: кому отправлять и проверочное письмо. */
export default function Mail({ t }) {
  const [settings, setSettings] = useState(null);
  const [text, setText] = useState("");
  const [note, setNote] = useState({ ok: true, text: "" });
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    fetch("/api/settings").then((r) => r.json()).then((s) => {
      setSettings(s);
      setText(s.emails.join("\n"));
    }).catch(() => setNote({ ok: false, text: t.mail.loadFailed }));
  }, []);

  const run = async (action) => {
    setBusy(true);
    setNote({ ok: true, text: "" });
    try {
      await action();
    } catch (error) {
      setNote({ ok: false, text: error.message || t.mail.failed });
    }
    setBusy(false);
  };

  const save = () => run(async () => {
    const response = await fetch("/api/settings", json("PUT", { emails: text }));
    const body = await response.json();
    if (!response.ok) throw new Error(body.detail);
    setText(body.emails.join("\n"));
    setSettings((s) => ({ ...s, emails: body.emails }));
    setNote({ ok: true, text: t.mail.saved(body.emails.length) });
  });

  const test = () => run(async () => {
    const response = await fetch("/api/report/send", json("POST", {}));
    if (!response.ok) throw new Error((await response.json()).detail);
    setNote({ ok: true, text: t.mail.sent });
  });

  if (!settings) return <Card title={t.mail.title}><p className={note.ok ? "" : "error"}>{note.text || t.loading}</p></Card>;
  return (
    <Card title={t.mail.title} note={t.mail.note}>
      {!settings.mailReady && <p className="demo">{t.mail.notReady}</p>}
      <label className="mail-list">{t.mail.label}
        <textarea rows={6} value={text} onChange={(e) => setText(e.target.value)} placeholder="name@railways.kz" />
      </label>
      <div className="actions mail-actions">
        <button type="button" className="primary" disabled={busy} onClick={save}>{t.mail.save}</button>
        <button type="button" disabled={busy || !settings.mailReady || !settings.emails.length} onClick={test}>{t.mail.test}</button>
      </div>
      {note.text && <p className={note.ok ? "mail-ok" : "error"} role="status">{note.text}</p>}
    </Card>
  );
}
