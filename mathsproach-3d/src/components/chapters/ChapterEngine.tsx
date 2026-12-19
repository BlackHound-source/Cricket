import {Section,Link} from './Section';

export function ChapterEngine(){
  return <Section index={4} title="HOW MIGHT THE" accent="MATCH UNFOLD?">
    <div className="max-w-2xl space-y-3">
      {[
        ['Choose two teams','Set the venue, pitch and batting weight for the matchup.'],
        ['Run repeated matches','Choose the number of simulations. The model uses historical cricket records to generate possible outcomes.'],
        ['Read the spread','Compare win percentages, median scores and the range from the 10th to the 90th percentile.']
      ].map(([title,copy],i)=><div className="hud-panel flex gap-5 p-5" key={title}>
        <span className="text-lime font-mono-tech">0{i+1}</span><div><strong>{title}</strong><p className="text-white/70 mt-1">{copy}</p></div>
      </div>)}
      <p className="text-sm text-white/75">Win percentages describe the simulated matches. Their accuracy for future fixtures has yet to be established.</p>
    </div>
    <Link page="Match Simulator"/>
  </Section>
}
