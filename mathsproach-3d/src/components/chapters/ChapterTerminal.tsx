import { Cricket } from '../../Cricket';

export function ChapterTerminal() {
  return (
    <section id="terminal" className="relative h-[100svh] px-4 md:px-14 lg:px-20 pt-28 sm:pt-32 pb-8 flex flex-col">
      <div className="font-mono-tech text-xs tracking-[0.22em] text-cyan mb-2">
        CH // 05 — IPL CRICKET INTELLIGENCE
      </div>
      <h2 className="font-display font-bold text-2xl sm:text-4xl tracking-tight mb-4">
        ANALYTICS TERMINAL <span className="text-lime">// CRICKET LAB</span>
      </h2>
      <Cricket />
    </section>
  );
}
