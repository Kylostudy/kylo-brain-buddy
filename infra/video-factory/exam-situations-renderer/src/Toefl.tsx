import React from 'react';
import {Fit, Obj, Panel} from './Fit';
import {palettes, PRACTICE_LABEL} from './theme';
import {prog} from './timing';

const c = palettes.toefl;
const Q1 = 'What helps you stay motivated when learning something difficult? Explain your answer with an example.';
const Q2 = 'Describe a time when practising with another person helped you improve a skill.';
const TRANSCRIPT = '“I stay motivated when I break a difficult goal into small steps. For example, when I learned to swim, I practised a little every day.”';

function Mic({box}: {box: [number, number, number, number]}) {
  const [l, t, w, h] = box;
  return <Obj box={box}>
    <div style={{position:'absolute', left:w * .2, top:0, width:w * .6, height:h * .62, borderRadius:w, background:`linear-gradient(${c.mark}, ${c.accent})`}}/>
    <div style={{position:'absolute', left:w * .46, top:h * .62, width:w * .08, height:h * .28, background:c.ink}}/>
    <div style={{position:'absolute', left:0, top:h * .9, width:w, height:h * .1, borderRadius:8, background:c.ink}}/>
    {void l}{void t}
  </Obj>;
}

function Headphones({box}: {box: [number, number, number, number]}) {
  const [, , w, h] = box;
  return <Obj box={box}>
    <div style={{position:'absolute', left:0, top:0, width:w, height:h * 2, boxSizing:'border-box', borderRadius:'50%', border:`14px solid ${c.mark}`, clipPath:'inset(0 0 50% 0)'}}/>
    <div style={{position:'absolute', left:0, top:h * .6, width:w * .18, height:h * .4, borderRadius:16, background:c.accent}}/>
    <div style={{position:'absolute', right:0, top:h * .6, width:w * .18, height:h * .4, borderRadius:16, background:c.accent}}/>
  </Obj>;
}

// Waveform amplitude: 0 means silence (hesitation), 1 full speech.
function Wave({box, local, amp, steady = false}: {box: [number, number, number, number]; local: number; amp: number; steady?: boolean}) {
  const [, , w, h] = box;
  const n = 32;
  return <Obj box={box} style={{background:c.soft, borderRadius:20}}>
    {Array.from({length:n}, (_, i) => {
      const wobble = steady ? .55 + .2 * Math.sin(i * .9 + local / 6) : .25 + .7 * Math.abs(Math.sin(i * 1.7 + local / 3.5) * Math.cos(i * .45 - local / 7));
      const bh = Math.max(6, (h - 40) * wobble * amp);
      return <div key={i} style={{position:'absolute', left:20 + i * (w - 40) / n, top:(h - bh) / 2, width:(w - 40) / n * .6, height:bh, borderRadius:6, background: i % 2 ? c.accent : c.mark}}/>;
    })}
  </Obj>;
}

// Non-numeric moving time strip: no invented official seconds.
function Strip({box, local, length}: {box: [number, number, number, number]; local: number; length: number}) {
  const [, , w, h] = box;
  return <Obj box={box} style={{background:c.soft, borderRadius:h / 2, overflow:'hidden'}}>
    <div style={{position:'absolute', left:0, top:0, height:h, width: Math.max(h, w * prog(local, 0, length)), background:c.accent, borderRadius:h / 2}}/>
  </Obj>;
}

export function ToeflScene({index, local, length}: {index: number; local: number; length: number}) {
  const stage = <Panel box={[85, 400, 845, 720]} style={{background:c.panel, border:`3px solid ${c.border}`}}/>;
  if (index === 0) return <>{stage}
    <Fit box={[115, 420, 785, 56]} role="task" size={30} weight={700} color={c.mark}>Interview question</Fit>
    <Fit box={[115, 485, 785, 230]} role="task" size={40} weight={600} color={c.ink} style={{opacity: prog(local, 6, 22)}}>{Q1}</Fit>
    <Headphones box={[370, 760, 340, 190]}/>
    <Mic box={[475, 830, 130, 260]}/>
  </>;
  if (index === 1) return <>{stage}
    <Fit box={[115, 430, 785, 80]} role="task" size={44} weight={800} color={c.ink}>● Felvétel</Fit>
    <Wave box={[110, 560, 795, 220]} local={local} amp={0}/>
    <Strip box={[110, 830, 795, 26]} local={local} length={length}/>
    <Mic box={[475, 900, 130, 200]}/>
  </>;
  if (index === 2) {
    const pause = local > length * .3 && local < length * .62;
    return <>{stage}
      <Fit box={[115, 430, 785, 80]} role="task" size={44} weight={800} color={pause ? c.mark : c.ink}>{pause ? 'Elakadás… az idő megy' : local < length * .3 ? '● Felvétel' : '● Folytatás'}</Fit>
      <Wave box={[110, 560, 795, 220]} local={local} amp={pause ? 0 : 1}/>
      <Strip box={[110, 830, 795, 26]} local={local} length={length}/>
      <Mic box={[475, 900, 130, 200]}/>
    </>;
  }
  if (index === 3) {
    const fade = 1 - .85 * prog(local, 0, 30);
    return <>{stage}
      <Panel box={[110, 425, 300, 150]} style={{background:c.soft, opacity: fade}}/>
      <Fit box={[130, 440, 260, 120]} role="task" size={30} weight={600} color={c.ink} style={{opacity: fade}}>Jegyzetek</Fit>
      <Fit box={[430, 440, 470, 120]} role="task" size={38} weight={800} color={c.ink}>Második próbálkozás</Fit>
      <Mic box={[440, 610, 200, 360]}/>
      <Wave box={[110, 990, 795, 110]} local={local} amp={1}/>
    </>;
  }
  if (index === 4) {
    const show = prog(local, 20, 34), notes = prog(local, length * .45, length * .45 + 14);
    return <>{stage}
      <Fit box={[115, 420, 785, 46]} role="task" size={28} weight={700} color={c.mark}>Átirat a válaszodból</Fit>
      <Fit box={[115, 470, 785, 170]} role="task" size={32} weight={500} color={c.ink}>{TRANSCRIPT}</Fit>
      <Panel box={[110, 655, 795, 135]} style={{background:c.soft, opacity: show}}/>
      <Fit box={[130, 665, 220, 115]} role="task" size={68} weight={900} color={c.accent} style={{opacity: show}}>78%</Fit>
      <Fit box={[370, 665, 515, 115]} role="task" size={30} weight={700} color={c.ink} style={{opacity: show}}>{PRACTICE_LABEL}</Fit>
      <Fit box={[115, 810, 785, 135]} role="task" size={30} weight={600} color={c.ink} style={{opacity: notes}}>Mit mondtál jól: világos példát hoztál, és megindokoltad a válaszod.</Fit>
      <Fit box={[115, 960, 785, 140]} role="task" size={30} weight={600} color={c.ink} style={{opacity: notes}}>Min érdemes javítanod: kösd össze jobban a mondataidat, például: „Because of this, …”</Fit>
    </>;
  }
  return <>{stage}
    <Fit box={[115, 420, 785, 46]} role="task" size={30} weight={700} color={c.mark}>Új kérdés</Fit>
    <Fit box={[115, 475, 785, 200]} role="task" size={40} weight={600} color={c.ink} style={{opacity: prog(local, 0, 14)}}>{Q2}</Fit>
    <Wave box={[110, 720, 795, 200]} local={local} amp={1} steady/>
    <Mic box={[475, 950, 130, 150]}/>
  </>;
}
