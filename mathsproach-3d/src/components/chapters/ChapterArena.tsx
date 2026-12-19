import {useWorkspace} from '../../store/cricket';
import {Section,Loading,Link} from './Section';

export function ChapterArena(){
  const {status,teams}=useWorkspace();
  return <Section index={3} title="FROM SQUAD" accent="TO PLAYING XI.">
    <p className="max-w-xl text-white/75">Start with the players in your squad file. Choose a venue and pitch, then adjust the batting and bowling balance to see who makes the XI.</p>
    {!status?<Loading/>:teams.length?<div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-3 mt-6">
      {teams.map(team=><div key={team.name} className="hud-panel p-5 flex justify-between gap-3 items-center">
        <strong className="font-display text-xl">{team.name}</strong>
        <span className="text-lime font-mono-tech text-sm">{team.players} players</span>
      </div>)}
    </div>:<p className="mt-5">Upload a squad CSV to start building a team.</p>}
    <Link page={teams.length?'Squad Lab':'Data Centre'}/>
  </Section>
}
