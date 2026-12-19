import { ReactNode } from 'react';
import { CHAPTERS } from '../../data/sportsData';
import { openTool, tools, useWorkspace } from '../../store/cricket';

export function Section({index,title,accent,children}:{index:number;title:string;accent:string;children:ReactNode}) {
  const chapter = CHAPTERS[index-1];
  return <section id={chapter.id} className="min-h-screen flex items-center px-6 md:px-14 lg:px-20 pt-32 pb-28">
    <div className="w-full max-w-6xl">
      <div className="font-mono-tech text-xs tracking-[0.22em] text-lime mb-4">CH // {chapter.number} — {chapter.label}</div>
      <h2 className="font-display font-bold text-4xl sm:text-6xl tracking-tight mb-6">{title} <span className="text-cyan">{accent}</span></h2>
      {children}
    </div>
  </section>
}
export function Link({page}:{page:keyof typeof tools}) {
  return <button onClick={()=>openTool(page)} className="mt-6 px-5 py-3 bg-lime text-obsidian font-display font-bold hover:bg-white">{page} ↗</button>
}
export function Loading(){
  const error = useWorkspace(s=>s.error);
  return <p role="status">{error || 'Loading cricket records…'}</p>
}
export const count = (value?:number)=>value?.toLocaleString('en-IN') ?? '—';
