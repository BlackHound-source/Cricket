import {useState} from 'react';
import {request} from '../../Cricket';
import {Section,Link,count} from './Section';

type Player = {player:string; runs:number; balls_faced:number; fours:number; sixes:number};

export function ChapterDigitalTwin(){
  const [rows,setRows]=useState<Player[]>([]);
  const [message,setMessage]=useState('');
  const [busy,setBusy]=useState(false);
  async function search(name:string){
    if(!name.trim())return;
    setBusy(true);
    setRows([]);
    setMessage('');
    try{
      const data=await request('/api/players/search?limit=5&q='+encodeURIComponent(name.trim())) as {results:Player[]};
      setRows(data.results);
      if(!data.results.length)setMessage('No matches found. Try a shorter name.');
    }catch(error){
      setMessage(error instanceof Error?error.message:'Player search failed.');
    }finally{setBusy(false)}
  }
  return <Section index={6} title="LOOK UP A" accent="BATTER.">
    <p className="text-white/75">Search the loaded T20 history for batting totals. Up to five matching names appear here.</p>
    <form className="flex max-w-xl mt-6" onSubmit={e=>{e.preventDefault();search(String(new FormData(e.currentTarget).get('name')));}}>
      <input name="name" required pattern=".*\S.*" aria-label="Player name" placeholder="Enter a surname" className="bg-graphite border border-white/20 p-3 min-w-0 flex-1" />
      <button disabled={busy} className="bg-cyan text-obsidian font-bold px-5">{busy?'Searching…':'Search'}</button>
    </form>
    <p role="status" className="mt-3">{message}</p>
    {!!rows.length&&<div className="overflow-auto hud-panel max-w-3xl" data-lenis-prevent>
      <table className="w-full text-right font-mono-tech text-sm whitespace-nowrap">
        <thead className="text-cyan"><tr>{['Player','Runs','Balls faced','Fours','Sixes'].map(h=><th key={h} className="p-3 first:text-left">{h}</th>)}</tr></thead>
        <tbody>{rows.map(p=><tr key={p.player} className="border-t border-white/10"><th className="text-left p-3">{p.player}</th>
          {[p.runs,p.balls_faced,p.fours,p.sixes].map((v,i)=><td className="p-3" key={i}>{count(v)}</td>)}
        </tr>)}</tbody>
      </table>
    </div>}
    <Link page="Player Intelligence"/>
  </Section>
}
