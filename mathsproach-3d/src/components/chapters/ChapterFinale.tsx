import {useWorkspace} from '../../store/cricket';
import {Section,Loading,Link} from './Section';

export function ChapterFinale(){
  const {status,teams}=useWorkspace();
  return <Section index={9} title="PLAN YOUR" accent="NEXT MATCH.">
    {status?<div className="hud-panel-lime max-w-xl p-6">
      <p className="font-mono-tech text-lime mb-3">WORKSPACE CHECK</p>
      <p>{teams.length} squads loaded · {status.fixtures_uploaded?'Fixture file uploaded':'No fixture file uploaded'}</p>
      <p className="mt-3 text-white/75">{teams.length<2?'Upload at least two squads with 11 or more players each to simulate a match.':'Check the playing XIs and compare the two teams under different pitch conditions.'}</p>
      <p className="mt-2 text-white/75">For tournament simulations, every team in the fixture file needs a matching squad.</p>
    </div>:<Loading/>}
    <div className="flex gap-3 flex-wrap"><Link page="Data Centre"/>
      {teams.length>=2&&<Link page="Match Simulator"/>}
      {teams.length>=2&&status?.fixtures_uploaded&&<Link page="Tournament"/>}
    </div>
  </Section>
}
