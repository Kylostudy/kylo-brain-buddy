import React from 'react';
import {Fit, Obj, Panel, Scroll, scrollHeight} from './Fit';
import {palettes, PRACTICE_LABEL, type Topic} from './theme';
import {prog} from './timing';

type P = {index: number; local: number; length: number};
// v2: real phone crops fill the task width (>= 44 px text) and scroll; no grid, pencil or stripe in front of them.
const TOP = 400, FULL = 720, LABELLED = 660;
// Phase boundaries inside a scene are fixed fractions of its sceneFrames length.
const cutsAt = (length: number, cuts: number[]) => [0, ...cuts.map(c => Math.round(length * c)), length];
const Label = ({color}: {color: string}) =>
  <Fit box={[85, 1066, 845, 50]} role="task" size={30} weight={700} color={color} align="center">{PRACTICE_LABEL}</Fit>;
const fade = (local: number, from: number) => ({opacity: prog(local - from, 0, 8)});

// Sequence of crops inside one scene; percent crops reserve the label line under the viewport.
function Steps({topic, ids, cuts, percent, local, length, color}: {topic: Topic; ids: string[]; cuts: number[]; percent: boolean[]; local: number; length: number; color: string}) {
  const at = cutsAt(length, cuts);
  const i = Math.max(0, at.filter(c => local >= c).length - 1);
  const k = Math.min(i, ids.length - 1);
  return <><Scroll id={`${topic}-${ids[k]}`} top={TOP} viewH={percent[k] ? LABELLED : FULL} local={local} from={at[k]!} to={at[k + 1]!} style={fade(local, at[k]!)}/>
    {percent[k] && <Label color={color}/>}</>;
}

// Meleg íróasztal-fény; a feladat valódi telefonos képe, alatta füzetlap-hangulat.
function Tortes({index, local, length}: P) {
  const c = palettes['tortes-egyenlet'];
  const bg = <Panel box={[85, 400, 845, 720]} style={{background:c.panel}}/>;
  if (index === 0) {
    const h = scrollHeight('tortes-egyenlet-01', FULL);
    return <>{bg}<Scroll id="tortes-egyenlet-01" top={TOP} viewH={FULL} local={local} from={0} to={length}/>
      <Fit box={[85, TOP + h + 60, 845, 200]} role="task" size={120} weight={900} color={c.accent} align="center" style={{opacity: prog(local, 30, 45)}}>x = ?</Fit></>;
  }
  if (index === 1) return <>{bg}<Scroll id="tortes-egyenlet-03" top={TOP} viewH={FULL} local={local} from={0} to={length}/></>;
  return <>{bg}<Steps topic="tortes-egyenlet" ids={['04', '05', '06']} cuts={[.38, .62]} percent={[true, true, true]} local={local} length={length} color={c.ink}/></>;
}

function UnitCircle({box, c}: {box: [number, number, number, number]; c: typeof palettes.trigonometria}) {
  return <Obj box={box}><svg viewBox="0 0 100 100" width={box[2]} height={box[3]}>
    <line x1="0" y1="50" x2="100" y2="50" stroke={c.soft} strokeWidth="1"/><line x1="50" y1="0" x2="50" y2="100" stroke={c.soft} strokeWidth="1"/>
    <circle cx="50" cy="50" r="46" fill="none" stroke={c.ink} strokeWidth="1.5"/>
    <line x1="50" y1="50" x2="89.8" y2="27" stroke={c.accent} strokeWidth="2"/><line x1="50" y1="50" x2="10.2" y2="27" stroke={c.accent} strokeWidth="2" strokeDasharray="3 2"/>
  </svg></Obj>;
}

// Sötétzöld tábla, egységkör a feladat alatt.
function Trig({index, local, length}: P) {
  const c = palettes.trigonometria;
  const board = <Panel box={[85, 400, 845, 720]} style={{background:c.panel}}/>;
  if (index === 0) {
    const h = scrollHeight('trigonometria-01', FULL);
    return <>{board}<Scroll id="trigonometria-01" top={TOP} viewH={FULL} local={local} from={0} to={length}/>
      <UnitCircle box={[390, TOP + h + 20, 300, 300]} c={c}/></>;
  }
  if (index === 1) return <>{board}<Scroll id="trigonometria-03" top={TOP} viewH={FULL} local={local} from={0} to={length}/></>;
  return <>{board}<Steps topic="trigonometria" ids={['04', '05', '06']} cuts={[.45, .78]} percent={[true, true, false]} local={local} length={length} color={c.ink}/></>;
}

function Graph({box, c, draw}: {box: [number, number, number, number]; c: typeof palettes['analizis-zh']; draw: number}) {
  return <Obj box={box}><svg viewBox="0 0 200 100" width={box[2]} height={box[3]} preserveAspectRatio="none">
    <line x1="0" y1="90" x2="200" y2="90" stroke={c.soft} strokeWidth="1"/><line x1="100" y1="0" x2="100" y2="100" stroke={c.soft} strokeWidth="1"/>
    <path d="M5 80 C 60 72, 90 55, 100 45 S 150 20, 195 12" fill="none" stroke={c.accent} strokeWidth="1.5" strokeDasharray="300" strokeDashoffset={300 * (1 - draw)}/>
  </svg></Obj>;
}

// Letisztult egyetemi jegyzetlap, vékony vonalas grafikon a feladat alatt.
function Analizis({index, local, length}: P) {
  const c = palettes['analizis-zh'];
  const sheet = <Panel box={[85, 400, 845, 720]} style={{background:c.panel}}/>;
  if (index === 0) {
    const h = scrollHeight('analizis-zh-01', FULL);
    return <>{sheet}<Scroll id="analizis-zh-01" top={TOP} viewH={FULL} local={local} from={0} to={length}/>
      <Graph box={[135, TOP + h + 40, 750, 1080 - TOP - h - 40]} c={c} draw={prog(local, 0, length)}/></>;
  }
  if (index === 1) return <>{sheet}<Scroll id="analizis-zh-03" top={TOP} viewH={FULL} local={local} from={0} to={length}/></>;
  return <>{sheet}<Steps topic="analizis-zh" ids={['04', '05', '06']} cuts={[.36, .6]} percent={[true, true, true]} local={local} length={length} color={c.ink}/></>;
}

// Mélykék víz, búvár, fehér tábla a mértékegységekkel (saját jelenet, nem képernyőkép).
function Diver({box}: {box: [number, number, number, number]}) {
  return <Obj box={box}><svg viewBox="0 0 110 80" width={box[2]} height={box[3]}>
    <ellipse cx="55" cy="40" rx="38" ry="14" fill="#FFB74D"/><circle cx="18" cy="36" r="12" fill="#FFE0B2" stroke="#263238" strokeWidth="3"/>
    <rect x="40" y="18" width="34" height="10" rx="5" fill="#90A4AE"/><path d="M92 40 L108 28 L108 52 Z" fill="#263238"/>
  </svg></Obj>;
}
function Hidro({index, local, length}: P) {
  const c = palettes['hidrosztatikai-nyomas'];
  if (index === 0) return <>
    <Panel box={[85, 400, 845, 720]} style={{background:'linear-gradient(#1565C0, #0A2342)'}}/>
    <Obj box={[100, 470, 815, 6]} style={{background:'#B3E5FC'}}/>
    <Obj box={[250, 476, 14, Math.max(14, Math.round(500 * prog(local, 10, 60)))]} style={{background:'#FFFFFF', borderRadius:7}}/>
    <Fit box={[285, 650, 260, 140]} role="task" size={42} weight={800} color="#FFFFFF" style={{opacity: prog(local, 40, 55)}}>vízoszlop magassága</Fit>
    <Diver box={[600, 900 + Math.round(8 * Math.sin(local / 9)), 220, 160]}/></>;
  if (index === 1) {
    const lines = ['Pa = N/m²', 'kg/m³ · m/s² · m', '= N/m²', '= Pa'];
    const at = [0, .3, .55, .78];
    return <>
      <Panel box={[85, 400, 845, 720]} style={{background:c.panel, border:'8px solid #B0BEC5'}}/>
      {lines.map((text, i) => <Fit key={text} box={[130, 440 + i * 130, 760, 110]} role="task" size={68} weight={800}
        color={i === 3 ? '#0D47A1' : '#102A43'} style={{opacity: prog(local, Math.round(length * at[i]!), Math.round(length * at[i]!) + 10)}}>{text}</Fit>)}
      <Obj box={[100, 980, 815, 100]} style={{background:'linear-gradient(#4FC3F7, #1565C0)', borderRadius:12}}/></>;
  }
  const at = cutsAt(length, [.22, .5, .7]);
  const k = Math.max(0, at.filter(x => local >= x).length - 1);
  const bg = <Panel box={[85, 400, 845, 720]} style={{background:c.soft}}/>;
  if (k === 2) {
    const h = scrollHeight('hidrosztatikai-nyomas-07c', FULL);
    return <>{bg}<Scroll id="hidrosztatikai-nyomas-07c" top={TOP} viewH={FULL} local={local} from={at[2]!} to={at[3]!} style={fade(local, at[2]!)}/>
      <Diver box={[400, TOP + h + 60, 220, 160]}/></>;
  }
  const map = [['04a', false], ['04b', true], ['07c', false], ['06', true]] as const;
  const [id, pct] = map[Math.min(k, 3)]!;
  return <>{bg}<Scroll id={`hidrosztatikai-nyomas-${id}`} top={TOP} viewH={pct ? LABELLED : FULL} local={local} from={at[k]!} to={at[k + 1]!} style={fade(local, at[k]!)}/>
    {pct && <Label color={c.ink}/>}</>;
}

export const scenes: Record<Topic, (p: P) => React.ReactElement> = {
  'tortes-egyenlet': Tortes, trigonometria: Trig, 'analizis-zh': Analizis, 'hidrosztatikai-nyomas': Hidro,
};
