import { sports } from '../../data/sportsData';
import { useAppStore } from '../../store/useAppStore';
import { ArrowDownRight, Play } from 'lucide-react';

export function ChapterHero() {
  const scene = useAppStore(s=>s.scene);
  const selectScene = useAppStore(s=>s.selectScene);
  const scrollTo = (id: string) => {
    document.getElementById(id)?.scrollIntoView({ behavior: 'smooth' });
  };

  return (
    <section
      id="hero"
      className="relative min-h-screen flex flex-col justify-between px-6 md:px-14 lg:px-20 pt-32 sm:pt-36 pb-12"
    >
      {/* Top Technical Status */}
      <div className="flex items-center justify-between font-mono-tech text-[11px] tracking-[0.22em] text-[#F4F6F8]/60">
        <div className="flex items-center gap-2.5">
          <span className="w-2 h-2 rounded-full bg-[#C6FF00] animate-pulse" />
          <span>CH // 01 — TEAM SPORTS</span>
        </div>
        <span className="hidden sm:inline">MATHSPROACH / TEAM STRATEGY</span>
      </div>

      {/* Main Editorial Headline */}
      <div className="max-w-xl my-auto py-8">
        <div className="font-mono-tech text-xs tracking-[0.3em] text-[#00D9FF] mb-4 uppercase">
          Team sports analytics
        </div>

        <h1 className="font-display font-bold text-5xl sm:text-7xl lg:text-[5.5rem] leading-[0.92] tracking-[-0.03em] text-[#F4F6F8]">
          THE GAME.
          <br />
          <span className="text-[#C6FF00]">DECODED.</span>
        </h1>

        <div className="mt-7 flex flex-wrap gap-2" role="group" aria-label="Choose a team sport scene">
          {sports.map(({name},i)=><button key={name} aria-pressed={scene===i}
            className={`px-3 py-2 font-mono-tech text-sm border transition-colors ${scene===i
              ? 'bg-cyan text-obsidian border-cyan' : 'bg-obsidian/75 border-white/25 hover:border-cyan'}`}
            onClick={()=>selectScene(i)}>{name}</button>)}
        </div>
        <p aria-live="polite" className="mt-5 text-lg min-h-14 font-display">{sports[scene].question}</p>
        <p className="mt-3 text-white/75">Explore team strategy across sports. The analytics tools currently cover cricket, from squad selection to match simulation.</p>

        <div className="mt-9 flex flex-wrap items-center gap-4">
          <button
            onClick={() => scrollTo('arena')}
            className="group inline-flex items-center gap-2.5 px-6 py-3.5 bg-[#C6FF00] text-[#050507] font-display font-semibold text-sm tracking-wider uppercase hover:bg-[#d8ff4d] transition-all"
          >
            <span>Explore cricket squads</span>
            <ArrowDownRight className="w-4 h-4 group-hover:translate-x-0.5 group-hover:translate-y-0.5 transition-transform" />
          </button>

          <button
            onClick={() => scrollTo('terminal')}
            className="inline-flex items-center gap-2.5 px-6 py-3.5 hud-panel text-[#F4F6F8] font-display font-medium text-sm tracking-wider uppercase hover:border-[#00D9FF]/60 hover:text-[#00D9FF] transition-all"
          >
            <Play className="w-3.5 h-3.5 fill-current" />
            <span>Open Cricket Lab</span>
          </button>
        </div>
      </div>

      {/* Bottom Scroll Indicator */}
      <div className="flex items-end justify-between">
        <div className="flex items-center gap-3 font-mono-tech text-[11px] tracking-[0.25em] text-[#F4F6F8]/50">
          <div className="w-[1px] h-10 bg-gradient-to-b from-[#C6FF00] to-transparent" />
          <span>SCROLL TO EXPLORE</span>
        </div>

        <div className="hidden md:flex gap-8 font-mono-tech text-xs">
          <div>
            <div className="text-[#F4F6F8]/40 text-[10px]">FEATURED SPORT</div>
            <div className="text-[#00D9FF]">{sports[scene].name.toUpperCase()}</div>
          </div>
          <div>
            <div className="text-[#F4F6F8]/40 text-[10px]">ANALYTICS AVAILABLE</div>
            <div className="text-[#C6FF00]">CRICKET</div>
          </div>
        </div>
      </div>
    </section>
  );
}
