export default function LegalPage({ title, sections }) {
  return (
    <div className="p-8 max-w-3xl mx-auto pt-24 min-h-screen">
      <h1 className="text-3xl font-display font-bold text-white mb-8 tracking-widest uppercase">{title}</h1>
      {sections.map(([heading, text]) => (
        <section key={heading} className="mb-8">
          <h2 className="text-lg font-bold text-white mb-2">{heading}</h2>
          <p className="text-gray-400 leading-relaxed">{text}</p>
        </section>
      ))}
    </div>
  );
}
