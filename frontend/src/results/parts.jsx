export function Card({ title, note, className = "", children }) {
  return (
    <section className={`card ${className}`}>
      {title && <h3>{title}</h3>}
      {note && <p className="note">{note}</p>}
      {children}
    </section>
  );
}

export const Swatch = ({ color }) => <i style={{ background: color }} />;
