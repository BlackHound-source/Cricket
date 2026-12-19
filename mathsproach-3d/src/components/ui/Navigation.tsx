import { Menu, X } from 'lucide-react';
import { useAppStore } from '../../store/useAppStore';
import { ASSETS, CHAPTERS } from '../../data/sportsData';

export function Navigation() {
  const { activeChapter, mobileMenuOpen, setMobileMenuOpen } = useAppStore();

  const scrollToSection = (id: string) => {
    setMobileMenuOpen(false);
    const el = document.getElementById(id);
    if (el) {
      el.scrollIntoView({ behavior: 'smooth' });
    }
  };

  return (
    <>
      {/* Top Floating Nav */}
      <header className="fixed top-0 inset-x-0 z-40 px-2 sm:px-6 2xl:px-10 py-4 flex items-center justify-between pointer-events-none bg-gradient-to-b from-[#050507]/90 via-[#050507]/55 to-transparent backdrop-blur-[2px]">
        <button
          onClick={() => scrollToSection('hero')}
          className="pointer-events-auto flex items-center gap-3 group"
        >
          <div className="w-14 h-14 sm:w-20 sm:h-20 shrink-0 rounded-full overflow-hidden border border-[#C6FF00]/50 bg-[#F4F6F8]">
            <img src={ASSETS.logo} alt="Mathsproach" className="w-full h-full object-cover" />
          </div>
          <div className="text-left">
            <div className="font-display font-bold text-[clamp(18px,5.6vw,22px)] sm:text-3xl tracking-[0.07em] text-[#F4F6F8] group-hover:text-[#C6FF00] transition-colors">
              MATHSPROACH
            </div>
            <div className="font-mono-tech text-xs sm:text-base tracking-[0.16em] text-[#F4F6F8]/75">
              TEAM SPORTS ANALYTICS
            </div>
          </div>
        </button>

        {/* Desktop Links */}
        <nav className="hidden xl:flex items-center gap-4 2xl:gap-8 pointer-events-auto hud-panel px-5 py-4 rounded-full">
          {[
            { label: 'History', id: 'algorithm' },
            { label: 'Simulation', id: 'engine' },
            { label: 'Analytics', id: 'terminal' },
            { label: 'Tools', id: 'motion' },
            { label: 'Leagues', id: 'global' },
          ].map((item) => (
            <button
              key={item.id}
              onClick={() => scrollToSection(item.id)}
              className="text-[17px] 2xl:text-lg font-semibold tracking-wide uppercase text-[#F4F6F8]/90 hover:text-[#C6FF00] transition-colors"
            >
              {item.label}
            </button>
          ))}
        </nav>

        <div className="flex items-center gap-3 pointer-events-auto">
          <button
            onClick={() => scrollToSection('terminal')}
            className="hidden md:inline-flex items-center px-6 py-4 bg-[#C6FF00] text-[#050507] font-display font-bold text-[17px] 2xl:text-lg tracking-wide uppercase hover:bg-[#d8ff4d] transition-colors"
          >
            Open Cricket Lab
          </button>

          <button
            onClick={() => setMobileMenuOpen(!mobileMenuOpen)}
            aria-label="Toggle Menu"
            className="xl:hidden p-2.5 hud-panel rounded-full text-[#F4F6F8]"
          >
            {mobileMenuOpen ? <X className="w-7 h-7" /> : <Menu className="w-7 h-7" />}
          </button>
        </div>
      </header>

      {/* Vertical Chapter Navigator (Desktop) */}
      <aside className="hidden xl:flex fixed right-6 top-1/2 -translate-y-1/2 z-40 flex-col gap-3 items-end">
        {CHAPTERS.map((ch, idx) => {
          const isActive = activeChapter === idx;
          return (
            <button
              key={ch.id}
              onClick={() => scrollToSection(ch.id)}
              className="group flex items-center gap-2.5 py-0.5"
            >
              <span
                className={`font-mono-tech text-[10px] tracking-widest transition-all ${
                  isActive
                    ? 'text-[#C6FF00] opacity-100 translate-x-0'
                    : 'text-[#F4F6F8]/40 opacity-0 group-hover:opacity-100 translate-x-2 group-hover:translate-x-0'
                }`}
              >
                {ch.number} {ch.label}
              </span>
              <span
                className={`h-[2px] transition-all ${
                  isActive ? 'w-6 bg-[#C6FF00]' : 'w-2.5 bg-white/25 group-hover:w-4 group-hover:bg-white/60'
                }`}
              />
            </button>
          );
        })}
      </aside>

      {/* Mobile Fullscreen Menu */}
      {mobileMenuOpen && (
        <div className="fixed inset-0 z-50 bg-[#050507]/95 backdrop-blur-xl flex flex-col overflow-y-auto px-6 py-20 xl:hidden" data-lenis-prevent="true">
          <button
            onClick={() => setMobileMenuOpen(false)}
            className="absolute top-5 right-5 p-3 text-[#F4F6F8]"
          >
            <X className="w-7 h-7" />
          </button>
          <div className="flex flex-col gap-5 my-auto">
            {CHAPTERS.map((ch) => (
              <button
                key={ch.id}
                onClick={() => scrollToSection(ch.id)}
                className="text-left font-display text-2xl font-bold tracking-tight text-[#F4F6F8] hover:text-[#C6FF00] flex items-baseline gap-4"
              >
                <span className="font-mono-tech text-xs text-[#C6FF00]">{ch.number}</span>
                <span>{ch.label}</span>
              </button>
            ))}
          </div>
        </div>
      )}
    </>
  );
}
