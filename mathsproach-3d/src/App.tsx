import { useEffect } from 'react';
import Lenis from 'lenis';
import { useAppStore } from './store/useAppStore';
import { SceneCanvas } from './components/three/SceneCanvas';
import { IntroSequence } from './components/ui/IntroSequence';
import { Navigation } from './components/ui/Navigation';
import { ChapterHero } from './components/chapters/ChapterHero';
import { ChapterAlgorithm } from './components/chapters/ChapterAlgorithm';
import { ChapterArena } from './components/chapters/ChapterArena';
import { ChapterEngine } from './components/chapters/ChapterEngine';
import { ChapterTerminal } from './components/chapters/ChapterTerminal';
import { ChapterDigitalTwin } from './components/chapters/ChapterDigitalTwin';
import { ChapterCapabilities } from './components/chapters/ChapterCapabilities';
import { ChapterGlobal } from './components/chapters/ChapterGlobal';
import { ChapterFinale } from './components/chapters/ChapterFinale';

export function App() {
  const { setScrollProgress, setActiveChapter, setIntroComplete } = useAppStore();

  useEffect(() => {
    const handleKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setIntroComplete(true);
    };
    window.addEventListener('keydown', handleKey);

    const lenis = new Lenis({
      duration: 1.2,
      smoothWheel: true,
    });

    let rafId = 0;
    const raf = (time: number) => {
      lenis.raf(time);
      rafId = requestAnimationFrame(raf);
    };
    rafId = requestAnimationFrame(raf);

    const chapters = Array.from(document.querySelectorAll<HTMLElement>('main > section'));
    const onScroll = () => {
      const y = window.scrollY;
      const index = Math.max(0, chapters.filter(el => el.offsetTop <= y + 1).length - 1);
      const current = chapters[index];
      const next = chapters[index+1];
      const fraction = next ? Math.max(0, Math.min(1, (y-current.offsetTop)/(next.offsetTop-current.offsetTop))) : 0;
      setScrollProgress((index+fraction)/(chapters.length-1));
      setActiveChapter(index + Math.round(fraction));
    };
    const observer = new ResizeObserver(onScroll);
    chapters.forEach(el=>observer.observe(el));

    window.addEventListener('scroll', onScroll, { passive: true });
    onScroll();

    return () => {
      cancelAnimationFrame(rafId);
      observer.disconnect();
      lenis.destroy();
      window.removeEventListener('scroll', onScroll);
      window.removeEventListener('keydown', handleKey);
    };
  }, [setScrollProgress, setActiveChapter, setIntroComplete]);

  return (
    <div className="relative min-h-screen bg-[#050507] text-[#F4F6F8]">
      <IntroSequence />
      <SceneCanvas />
      <div className="fixed inset-0 z-10 film-grain" />
      <Navigation />

      <main className="relative z-20">
        <ChapterHero />
        <ChapterAlgorithm />
        <ChapterArena />
        <ChapterEngine />
        <ChapterTerminal />
        <ChapterDigitalTwin />
        <ChapterCapabilities />
        <ChapterGlobal />
        <ChapterFinale />
      </main>
    </div>
  );
}

export default App;
