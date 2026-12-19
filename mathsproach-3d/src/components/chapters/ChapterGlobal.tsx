import {useWorkspace} from '../../store/cricket';
import {Section,Loading,Link,count} from './Section';

export function ChapterGlobal(){
  const status=useWorkspace(s=>s.status);
  const rows=Object.entries(status?.competition_counts??{}).sort((a,b)=>b[1].matches-a[1].matches);
  return <Section index={8} title="T20 HISTORY" accent="BY COMPETITION.">
    {!status?<Loading/>:!rows.length?<p>No competition records available.</p>:
      <div className="hud-panel max-w-3xl max-h-[48vh] overflow-auto" data-lenis-prevent>
        <table className="w-full text-right text-sm">
          <thead className="sticky top-0 bg-graphite text-cyan"><tr><th className="p-4 text-left">Competition</th><th>Matches</th><th className="p-4">Deliveries</th></tr></thead>
          <tbody>{rows.map(([name,row])=><tr key={name} className="border-t border-white/10 font-mono-tech">
            <th className="text-left p-4">{name}</th><td className="text-lime">{count(row.matches)}</td><td className="p-4">{count(row.delivery_rows)}</td>
          </tr>)}</tbody>
        </table>
      </div>}
    <Link page="Data Centre"/>
  </Section>
}
