import {useWorkspace} from '../../store/cricket';
import {Section,Loading,count,Link} from './Section';

export function ChapterAlgorithm(){
  const {status,teams}=useWorkspace();
  return <Section index={2} title="EVERY DELIVERY" accent="TELLS A STORY.">
    <p className="max-w-2xl text-white/75">Explore the T20 records behind player comparisons and match simulations. The figures below reflect the history and squads loaded in Data Centre.</p>
    {status ? <>
      <div className="font-mono-tech text-cyan text-sm my-6">{status.first_date} — {status.last_date}</div>
      <div className="grid grid-cols-2 lg:grid-cols-3 gap-3">
        {Object.entries({
          'Delivery records':status.delivery_rows, Matches:status.matches, Seasons:status.seasons?.length,
          Competitions:status.competitions.length, 'Squad entries':status.squad_rows, Franchises:teams.length
        }).map(([label,value])=><div key={label} className="hud-panel p-5">
          <div className="uppercase text-xs font-mono-tech text-white/70">{label}</div>
          <div className="mt-2 text-2xl sm:text-4xl font-display font-bold text-lime">{count(value)}</div>
        </div>)}
      </div>
    </>:<Loading/>}
    <Link page="Data Centre"/>
  </Section>
}
