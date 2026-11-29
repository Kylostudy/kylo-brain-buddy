import React from 'react';
import {Fit, Obj, Panel} from './Fit';
import {palettes, PRACTICE_LABEL} from './theme';
import {prog} from './timing';

const c = palettes['goethe-b2'];
const POINTS = ['Äußern Sie Ihre Meinung.', 'Nennen Sie Gründe für die Nutzung digitaler Werkzeuge.', 'Beschreiben Sie andere Möglichkeiten des Lernens.', 'Nennen Sie Vorteile dieser Möglichkeiten.'];
const CORRECTIONS = [
  {wrong:'digitale Werkzeuge sind hilfreich', right:'digitale Werkzeuge hilfreich sind', type:'Szórend · dass', hu:'A dass utáni mellékmondatban a ragozott ige a mondat végére kerül.'},
  {wrong:'Ein gute Lernplan', right:'Ein guter Lernplan', type:'Melléknévragozás · ein', hu:'A hímnemű alanyhoz itt az ein guter alak illik.'},
  {wrong:'weil ich möchte besser Deutsch sprechen', right:'weil ich besser Deutsch sprechen möchte', type:'Szórend · weil', hu:'A weil utáni mellékmondatban a ragozott möchte a végére kerül.'},
];

// Excerpt of a longer answer; marks sit inline on the exact incorrect spans (no counted badge).
function Excerpt({marks, corrected}: {marks: number[]; corrected: boolean}) {
  const span = (i: number) => {
    const k = CORRECTIONS[i]!;
    if (corrected) return <span style={{color:c.accent, fontWeight:800}}>{k.right}</span>;
    const m = marks[i] ?? 0;
    return <span style={{background: m > 0 ? c.mark : 'transparent', textDecoration: m > 0 ? 'underline wavy #C0392B' : 'none', textDecorationThickness:3}}>{k.wrong}</span>;
  };
  return <Fit box={[135, 520, 745, 290]} role="task" size={40} weight={500} color={c.ink} lineHeight={1.45}>
    Ich finde, dass {span(0)}. {span(1)} ist wichtig. Ich lerne jeden Tag, {span(2)}.
  </Fit>;
}

function Pencil({local}: {local: number}) {
  const y = 930 + Math.round(10 * Math.sin(local / 9));
  return <Obj box={[700, y, 190, 34]} style={{background:'#E9B44C', borderRadius:8, borderRight:`26px solid ${c.ink}`, boxSizing:'border-box'}}/>;
}

export function GoetheScene({index, local, length}: {index: number; local: number; length: number}) {
  const desk = <Panel box={[85, 400, 845, 720]} style={{background:c.panel, border:`3px solid ${c.border}`}}/>;
  if (index === 0 || index === 1 || index === 5) {
    const marks = index === 1 ? CORRECTIONS.map((_, i) => prog(local, i * (length / 4), i * (length / 4) + 8)) : index === 5 ? [1, 1, 1] : [0, 0, 0];
    return <>{desk}
      <Panel box={[110, 420, 795, 80]} style={{background:c.soft}}/>
      <Fit box={[130, 430, 755, 60]} role="task" size={34} weight={800} color={c.accent}>{index === 5 ? 'Javított változat · új próba' : 'Forum · Lernen mit digitalen Werkzeugen'}</Fit>
      <Panel box={[110, 510, 795, 310]} style={{background:'#FFFFFF', border:`2px solid ${c.border}`}}/>
      <Excerpt marks={marks} corrected={index === 5 && local > length * .3}/>
      <Fit box={[130, 840, 755, 56]} role="task" size={28} weight={600} color={c.ink}>{index === 5 ? 'A jelölések feloldódnak, jöhet a következő bejegyzés.' : 'Részlet egy hosszabb fórumválaszból'}</Fit>
      <Pencil local={local}/>
    </>;
  }
  if (index === 2) return <>{desk}
    <Fit box={[115, 420, 785, 250]} role="task" size={34} weight={600} color={c.ink} style={{opacity: prog(local, 0, 12)}}>Sie schreiben einen Forumsbeitrag zum Thema „Lernen mit digitalen Werkzeugen“.</Fit>
    {POINTS.map((point, i) => {
      const y = 690 + i * 105, show = prog(local, 20 + i * (length - 40) / 5, 32 + i * (length - 40) / 5);
      return <React.Fragment key={point}>
        <Panel box={[110, y, 795, 92]} style={{background:c.soft, border:`2px solid ${c.border}`, opacity: show}}/>
        <Fit box={[130, y + 8, 755, 76]} role="task" size={32} weight={700} color={c.ink} style={{opacity: show}}>{i + 1}. {point}</Fit>
      </React.Fragment>;
    })}
  </>;
  if (index === 3) {
    const rest = prog(local, length * .45, length * .45 + 14);
    const first = CORRECTIONS[0]!;
    return <>{desk}
      <Panel box={[110, 420, 795, 345]} style={{background:'#FFFFFF', border:`3px solid ${c.accent}`}}/>
      <Fit box={[130, 435, 755, 70]} role="task" size={34} weight={600} color="#B03A2E" style={{textDecoration:'line-through'}}>{first.wrong}</Fit>
      <Fit box={[130, 515, 755, 70]} role="task" size={36} weight={800} color={c.accent}>{first.right}</Fit>
      <Fit box={[130, 600, 755, 150]} role="task" size={32} weight={500} color={c.ink}>{first.hu}</Fit>
      {CORRECTIONS.slice(1).map((k, i) => {
        const y = 790 + i * 160;
        return <React.Fragment key={k.wrong}>
          <Panel box={[110, y, 795, 145]} style={{background:c.soft, border:`2px solid ${c.border}`, opacity: rest}}/>
          <Fit box={[130, y + 12, 755, 121]} role="task" size={32} weight={700} color={c.ink} style={{opacity: rest}}>{k.wrong} → <span style={{color:c.accent}}>{k.right}</span></Fit>
        </React.Fragment>;
      })}
    </>;
  }
  return <>{desk}
    <Panel box={[110, 420, 795, 140]} style={{background:c.soft, border:`2px solid ${c.border}`}}/>
    <Fit box={[130, 430, 250, 120]} role="task" size={72} weight={900} color={c.accent}>72%</Fit>
    <Fit box={[400, 430, 485, 120]} role="task" size={32} weight={700} color={c.ink}>{PRACTICE_LABEL}</Fit>
    {CORRECTIONS.map((k, i) => {
      const y = 580 + i * 175, show = prog(local, 10 + i * 18, 24 + i * 18);
      return <React.Fragment key={k.type}>
        <Panel box={[110, y, 795, 160]} style={{background:'#FFFFFF', border:`2px solid ${c.border}`, opacity: show}}/>
        <Fit box={[130, y + 8, 755, 50]} role="task" size={30} weight={800} color={c.accent} style={{opacity: show}}>{k.type}</Fit>
        <Fit box={[130, y + 64, 755, 88]} role="task" size={28} weight={500} color={c.ink} style={{opacity: show}}>{k.hu}</Fit>
      </React.Fragment>;
    })}
  </>;
}
