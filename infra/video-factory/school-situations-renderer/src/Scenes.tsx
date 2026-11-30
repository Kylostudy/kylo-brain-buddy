import React from 'react';
import {Fit, Obj, Panel, Shot, shotHeight} from './Fit';
import {palettes, PRACTICE_LABEL, type Topic} from './theme';
import {prog} from './timing';

type P = {index: number; local: number; length: number};
const blink = (local: number, period = 15) => Math.floor(local / period) % 2 ? .3 : 1;
// Phase boundaries inside a scene are fixed fractions of its sceneFrames length.
const phase = (local: number, length: number, cuts: number[]) => cuts.filter(c => local >= Math.round(length * c)).length;
const Label = ({top, color}: {top: number; color: string}) =>
  <Fit box={[85, top, 845, 50]} role="task" size={30} weight={700} color={color} align="center">{PRACTICE_LABEL}</Fit>;

// Kockás füzet és ceruza, meleg íróasztal-fény.
function Tortes({index, local, length}: P) {
  const c = palettes['tortes-egyenlet'];
  const paper = <Panel box={[85, 400, 845, 720]} style={{background:c.panel, backgroundImage:`linear-gradient(${c.soft} 1px, transparent 1px), linear-gradient(90deg, ${c.soft} 1px, transparent 1px)`, backgroundSize:'36px 36px'}}/>;
  const pencil = (top: number) => <Obj box={[200, top, 600, 26]} style={{borderRadius:13, background:'linear-gradient(90deg,#F2C14E 0 88%,#E9A6A6 88% 94%,#555 94%)'}}/>;
  if (index === 0) return <>{paper}<Shot id="tortes-egyenlet-01" top={430}/>
    <Obj box={[470, 650, 140, 28]} style={{background:c.mark, borderRadius:14, opacity: local > 40 ? blink(local) : 0}}/>{pencil(820)}</>;
  if (index === 1) return <>{paper}<Shot id="tortes-egyenlet-03" top={440} maxScale={1.2}/>
    <Obj box={[95, 440 + 120, 825, 110]} style={{border:`5px solid ${c.mark}`, borderRadius:16, opacity: blink(local, 10)}}/>
    <Obj box={[470, 760, 140, 28]} style={{background:c.mark, borderRadius:14, opacity: blink(local, 10)}}/>{pencil(900)}</>;
  const id = ['tortes-egyenlet-04', 'tortes-egyenlet-05', 'tortes-egyenlet-06'][phase(local, length, [.45, .75])] as string;
  return <>{paper}<Shot id={id} top={440} maxScale={1.25} style={{opacity: prog(local % 999, 0, 8)}}/><Label top={1060} color={c.ink}/>{pencil(980)}</>;
}

function UnitCircle({box, c}: {box: [number, number, number, number]; c: ReturnType<() => typeof palettes.trigonometria>}) {
  return <Obj box={box}><svg viewBox="0 0 100 100" width={box[2]} height={box[3]}>
    <line x1="0" y1="50" x2="100" y2="50" stroke={c.soft} strokeWidth="1"/><line x1="50" y1="0" x2="50" y2="100" stroke={c.soft} strokeWidth="1"/>
    <circle cx="50" cy="50" r="46" fill="none" stroke={c.ink} strokeWidth="1.5"/>
    <line x1="50" y1="50" x2="89.8" y2="27" stroke={c.accent} strokeWidth="2"/><line x1="50" y1="50" x2="10.2" y2="27" stroke={c.accent} strokeWidth="2" strokeDasharray="3 2"/>
  </svg></Obj>;
}

// Sötétzöld tábla, kréta, egységkör.
function Trig({index, local, length}: P) {
  const c = palettes.trigonometria;
  const board = <Panel box={[85, 400, 845, 720]} style={{background:c.panel, border:'10px solid #6B4F2E'}}/>;
  if (index === 0) return <>{board}<Shot id="trigonometria-01" top={430}/>
    <UnitCircle box={[330, 640, 360, 360]} c={c}/>
    <Fit box={[710, 700, 200, 70]} role="task" size={56} weight={800} color={c.accent} style={{opacity: prog(local, 30, 45)}}>π/6</Fit></>;
  if (index === 1) return <>{board}<Shot id="trigonometria-03" top={430} maxScale={1.2}/>
    <UnitCircle box={[330, 660, 360, 360]} c={c}/>
    <Fit box={[110, 760, 200, 90]} role="task" size={70} weight={900} color={c.accent} align="center" style={{opacity: blink(local)}}>?</Fit>
    <Fit box={[710, 760, 200, 90]} role="task" size={60} weight={900} color={c.accent} align="center" style={{opacity: blink(local)}}>+ ?</Fit></>;
  const p = phase(local, length, [.5, .8]);
  const shots = p === 0 ? <Shot id="trigonometria-04" top={430}/> : p === 1 ? <Shot id="trigonometria-05" top={430}/> : <>
    <Shot id="trigonometria-05" top={430}/><Shot id="trigonometria-06" top={430 + shotHeight('trigonometria-05') + 16}/></>;
  return <>{board}{shots}<Label top={700} color={c.ink}/>
    <UnitCircle box={[395, 790, 230, 230]} c={c}/>
    <Fit box={[110, 800, 260, 60]} role="task" size={48} weight={800} color={c.ink}>π/6</Fit>
    {p >= 1 && <Fit box={[110, 880, 260, 60]} role="task" size={48} weight={800} color={c.accent}>5π/6</Fit>}
    {p >= 2 && <Fit box={[650, 880, 260, 60]} role="task" size={48} weight={800} color={c.accent}>+ 2kπ</Fit>}</>;
}

function Graph({box, c, draw}: {box: [number, number, number, number]; c: typeof palettes['analizis-zh']; draw: number}) {
  return <Obj box={box}><svg viewBox="0 0 200 100" width={box[2]} height={box[3]} preserveAspectRatio="none">
    <line x1="0" y1="90" x2="200" y2="90" stroke={c.soft} strokeWidth="1"/><line x1="100" y1="0" x2="100" y2="100" stroke={c.soft} strokeWidth="1"/>
    <path d="M5 80 C 60 72, 90 55, 100 45 S 150 20, 195 12" fill="none" stroke={c.accent} strokeWidth="1.5" strokeDasharray="300" strokeDashoffset={300 * (1 - draw)}/>
  </svg></Obj>;
}

// Letisztult egyetemi jegyzetlap, vékony vonalas grafikon.
function Analizis({index, local, length}: P) {
  const c = palettes['analizis-zh'];
  const sheet = <Panel box={[85, 400, 845, 720]} style={{background:c.panel, border:`2px solid ${c.soft}`, backgroundImage:`linear-gradient(${c.soft} 1px, transparent 1px)`, backgroundSize:'100% 44px'}}/>;
  if (index === 0) return <>{sheet}<Shot id="analizis-zh-01" top={430}/><Graph box={[135, 620, 750, 380]} c={c} draw={prog(local, 0, length)}/></>;
  if (index === 1) return <>{sheet}<Shot id="analizis-zh-03" top={430} maxScale={1.2}/>
    <Panel box={[400, 690, 220, 220]} style={{background:c.mark, borderRadius:0, clipPath:'polygon(30% 0,70% 0,100% 30%,100% 70%,70% 100%,30% 100%,0 70%,0 30%)', transform:`scale(${.85 + .15 * prog(local, 0, 10)})`}}/>
    <Fit box={[410, 760, 200, 80]} role="task" size={54} weight={900} color="#FFFFFF" align="center">Várj!</Fit></>;
  const id = ['analizis-zh-04', 'analizis-zh-05', 'analizis-zh-06'][phase(local, length, [.4, .68])] as string;
  return <>{sheet}<Shot id={id} top={430}/><Label top={700} color={c.ink}/><Graph box={[235, 800, 550, 250]} c={c} draw={1}/></>;
}

// Mélykék víz, búvár, fehér tábla a mértékegységekkel.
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
  const p = phase(local, length, [.3, .75]);
  return <>
    <Panel box={[85, 400, 845, 720]} style={{background:c.soft}}/>
    {p === 0 && <Shot id="hidrosztatikai-nyomas-03" top={460} maxScale={3}/>}
    {p === 1 && <><Shot id="hidrosztatikai-nyomas-04" top={440} maxScale={1.25}/><Label top={1060} color={c.ink}/></>}
    {p === 2 && <Shot id="hidrosztatikai-nyomas-08" top={420} maxH={600}/>}
    {p === 0 && <Diver box={[400, 800, 220, 160]}/>}</>;
}

export const scenes: Record<Topic, (p: P) => React.ReactElement> = {
  'tortes-egyenlet': Tortes, trigonometria: Trig, 'analizis-zh': Analizis, 'hidrosztatikai-nyomas': Hidro,
};
