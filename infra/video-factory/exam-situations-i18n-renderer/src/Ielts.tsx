import React from 'react';
import {Fit, Obj, Panel} from './Fit';
import {palettes, type SceneProps} from './theme';
import {prog} from './timing';

const c = palettes.ielts;
const QUESTION_1 = 'Some people believe that students should choose all their school subjects. Others think that certain subjects should be compulsory.';
const QUESTION_HIGHLIGHT = 'Discuss both views and give your own opinion.';
const QUESTION_2 = 'Some people think that young people should work for a year before starting university. Do the advantages of this outweigh the disadvantages?';
const ESSAY = 'Some people argue that students should be free to choose every subject, because motivation grows when learners follow their interests. Others believe that certain subjects, such as mathematics and a first language, must remain compulsory, since they give everyone a shared foundation. In my opinion, a balanced system works best: a small core of compulsory subjects, combined with genuine choice in the rest of the timetable.';
const BARS = [.78, .64, .70, .58];

function TopBar({timer, words, label}: {timer: string; words: string; label: string}) {
  return <>
    <Panel box={[100, 412, 815, 86]} style={{background:c.soft, border:`2px solid ${c.border}`}}/>
    <Fit box={[120, 422, 290, 66]} role="task" size={40} weight={800} color={c.ink}>⏱ {timer}</Fit>
    <Fit box={[420, 422, 240, 66]} role="task" size={24} weight={600} color={c.accent} align="center">{label}</Fit>
    <Fit box={[670, 422, 225, 66]} role="task" size={36} weight={800} color={c.ink} align="left">{words}</Fit>
  </>;
}

function Cursor({local, box}: {local: number; box: [number, number, number, number]}) {
  return <Obj box={box} style={{background:c.accent, opacity: Math.floor(local / 15) % 2 ? .25 : 1}}/>;
}

export function IeltsScene({index, local, length, texts}: SceneProps) {
  const labels = texts.labels;
  const CRITERIA = ['criterion_task_response','criterion_coherence','criterion_vocabulary','criterion_grammar'].map(k => labels[k] ?? '');
  const laptop = <Panel box={[85, 400, 845, 720]} style={{background:c.panel, border:`3px solid ${c.border}`}}/>;
  if (index === 0) return <>{laptop}
    <TopBar timer="40:00" words={`0/250 ${labels['words_unit'] ?? ''}`} label={labels['label_practice'] ?? ''}/>
    <Panel box={[110, 520, 795, 575]} style={{background:c.soft, border:`2px dashed ${c.border}`}}/>
    <Cursor local={local} box={[135, 545, 6, 52]}/>
    <Fit box={[160, 545, 700, 52]} role="task" size={30} weight={500} color={c.accent}>Your answer</Fit>
  </>;
  if (index === 1) {
    const second = prog(local, length * .45, length * .45 + 12);
    return <>{laptop}
      <TopBar timer="40:00" words={`0/250 ${labels['words_unit'] ?? ''}`} label={labels['label_practice'] ?? ''}/>
      <Fit box={[115, 525, 785, 330]} role="task" size={40} weight={600} color={c.ink} style={{opacity: prog(local, 0, 12)}}>{QUESTION_1}</Fit>
      <Panel box={[110, 880, 795, 200]} style={{background:c.mark, opacity: second}}/>
      <Fit box={[135, 895, 745, 170]} role="task" size={42} weight={800} color={c.ink} style={{opacity: second}}>{QUESTION_HIGHLIGHT}</Fit>
    </>;
  }
  if (index === 2) {
    const step = Math.min(2, Math.floor(local / (length / 3)));
    const typed = ESSAY.slice(0, Math.max(1, Math.round(ESSAY.length * prog(local, 0, length - 8))));
    return <>{laptop}
      <TopBar timer={['34:10', '27:45', '21:30'][step] as string} words={`${[87, 164, 251][step]}/250 ${labels['words_unit'] ?? ''}`} label={labels['label_accelerated'] ?? ''}/>
      <Panel box={[110, 520, 795, 575]} style={{background:c.soft, border:`2px solid ${c.border}`}}/>
      <Fit box={[135, 540, 745, 535]} role="task" size={30} min={30} weight={500} color={c.ink} lineHeight={1.35}>{typed}</Fit>
    </>;
  }
  if (index === 3) return <>{laptop}
    {CRITERIA.map((name, i) => {
      const y = 430 + i * 152, grow = prog(local, i * 6, i * 6 + 36);
      return <React.Fragment key={name}>
        <Fit box={[120, y, 775, 56]} role="task" size={36} weight={700} color={c.ink}>{name}</Fit>
        <Panel box={[120, y + 70, 775, 34]} style={{background:c.soft, borderRadius:17}}/>
        <Obj box={[120, y + 70, Math.max(34, Math.round(775 * (BARS[i] ?? 0) * grow)), 34]} style={{background:c.accent, borderRadius:17}}/>
      </React.Fragment>;
    })}
    <Fit box={[120, 1046, 775, 56]} role="task" size={28} min={20} weight={600} color={c.accent}>{labels['four_criteria']} · {texts.practice_label}</Fit>
  </>;
  if (index === 4) {
    const active = Math.min(3, Math.floor(local / (length / 4)));
    const reveal = prog(local, length * .5, length * .5 + 14);
    return <>{laptop}
      {CRITERIA.map((name, i) => {
        const x = 110 + (i % 2) * 405, y = 425 + Math.floor(i / 2) * 125;
        return <React.Fragment key={name}>
          <Panel box={[x, y, 390, 110]} style={{background: i === active ? c.accent : c.soft, border:`2px solid ${c.border}`}}/>
          <Fit box={[x + 16, y + 10, 358, 90]} role="task" size={30} weight={800} color={i === active ? '#FFFFFF' : c.ink} align="center">{name}</Fit>
        </React.Fragment>;
      })}
      <Panel box={[110, 690, 795, 170]} style={{background:c.soft, border:`2px solid ${c.border}`}}/>
      <Fit box={[135, 705, 745, 140]} role="task" size={36} weight={600} color={c.ink}>Students should choose their subjects because it is <span style={{background:c.mark}}>more interest</span>.</Fit>
      <Panel box={[110, 880, 795, 215]} style={{background:c.panel, border:`3px solid ${c.accent}`, opacity: reveal}}/>
      <Fit box={[135, 895, 745, 185]} role="task" size={32} weight={600} color={c.ink} style={{opacity: reveal}}>{labels['grammar_note']}</Fit>
    </>;
  }
  return <>{laptop}
    <TopBar timer="40:00" words={`0/250 ${labels['words_unit'] ?? ''}`} label={labels['label_new_task'] ?? ''}/>
    <Fit box={[115, 525, 785, 300]} role="task" size={40} weight={600} color={c.ink} style={{opacity: prog(local, 0, 14)}}>{QUESTION_2}</Fit>
    <Panel box={[110, 850, 795, 245]} style={{background:c.soft, border:`2px dashed ${c.border}`}}/>
    <Cursor local={local} box={[135, 875, 6, 52]}/>
  </>;
}
