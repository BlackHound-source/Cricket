import {tools,openTool} from '../../store/cricket';
import {Section} from './Section';

export function ChapterCapabilities(){
  return <Section index={7} title="CHOOSE A" accent="CRICKET TOOL.">
    <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-3">
      {(Object.keys(tools) as Array<keyof typeof tools>).map(page=>
        <button key={page} onClick={()=>openTool(page)} className="hud-panel text-left p-5 hover:border-lime">
          <strong className="text-lime font-display text-xl">{page} ↗</strong>
          <p className="text-sm mt-2 text-white/75">{tools[page]}</p>
        </button>)}
    </div>
  </Section>
}
