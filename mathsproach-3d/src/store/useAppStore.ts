import { create } from 'zustand';

interface AppState {
  scene: number;
  selectScene: (scene:number)=>void;
  introComplete: boolean;
  setIntroComplete: (v: boolean) => void;
  scrollProgress: number;
  setScrollProgress: (v: number) => void;
  activeChapter: number;
  setActiveChapter: (v: number) => void;

  mobileMenuOpen: boolean;
  setMobileMenuOpen: (v: boolean) => void;
}

export const useAppStore = create<AppState>((set) => ({
  scene: 0,
  selectScene: scene=>set({scene}),
  introComplete: false,
  setIntroComplete: (v) => set({ introComplete: v }),
  scrollProgress: 0,
  setScrollProgress: (v) => set({ scrollProgress: v }),
  activeChapter: 0,
  setActiveChapter: (v) => set({ activeChapter: v }),

  mobileMenuOpen: false,
  setMobileMenuOpen: (v) => set({ mobileMenuOpen: v }),
}));
