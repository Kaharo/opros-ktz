export default function LangSwitch({ langs, value, onChange }) {
  return (
    <div className="langs" role="group" aria-label="Тіл · Язык · Language">
      {langs.map(([id, name]) => (
        <button key={id} type="button" aria-pressed={id === value} onClick={() => onChange(id)}>{name}</button>
      ))}
    </div>
  );
}
