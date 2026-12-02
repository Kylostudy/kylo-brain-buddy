import React, {useContext} from 'react';
import {Fit, Obj, Panel, Scroll, ShotsContext, scrollHeight} from './Fit';
import {palettes, type Topic} from './theme';
import {prog} from './timing';

type P = {index: number; local: number; length: number};
// Same scene rhythm for every language: task (01), student mistake (03), Kylo hint -> fix -> result (04, 05, 06).
// Crops are real Kylo screens of that language at 845 px width; they scroll instead of shrinking.
const TOP = 400, FULL = 720;
const fade = (local: number, from: number) => ({opacity: prog(local - from, 0, 8)});

function UnitCircle({box, c}: {box: [number, number, number, number]; c: typeof palettes.trigonometria}) {
  return <Obj box={box}><svg viewBox="0 0 100 100" width={box[2]} height={box[3]}>
    <line x1="0" y1="50" x2="100" y2="50" stroke={c.soft} strokeWidth="1"/><line x1="50" y1="0" x2="50" y2="100" stroke={c.soft} strokeWidth="1"/>
    <circle cx="50" cy="50" r="46" fill="none" stroke={c.ink} strokeWidth="1.5"/>
    <line x1="50" y1="50" x2="89.8" y2="27" stroke={c.accent} strokeWidth="2"/><line x1="50" y1="50" x2="10.2" y2="27" stroke={c.accent} strokeWidth="2" strokeDasharray="3 2"/>
  </svg></Obj>;
}
function Graph({box, c, draw}: {box: [number, number, number, number]; c: typeof palettes['analizis-zh']; draw: number}) {
  return <Obj box={box}><svg viewBox="0 0 200 100" width={box[2]} height={box[3]} preserveAspectRatio="none">
    <line x1="0" y1="90" x2="200" y2="90" stroke={c.soft} strokeWidth="1"/><line x1="100" y1="0" x2="100" y2="100" stroke={c.soft} strokeWidth="1"/>
    <path d="M5 80 C 60 72, 90 55, 100 45 S 150 20, 195 12" fill="none" stroke={c.accent} strokeWidth="1.5" strokeDasharray="300" strokeDashoffset={300 * (1 - draw)}/>
  </svg></Obj>;
}
function Diver({box}: {box: [number, number, number, number]}) {
  return <Obj box={box}><svg viewBox="0 0 110 80" width={box[2]} height={box[3]}>
    <ellipse cx="55" cy="40" rx="38" ry="14" fill="#FFB74D"/><circle cx="18" cy="36" r="12" fill="#FFE0B2" stroke="#263238" strokeWidth="3"/>
    <rect x="40" y="18" width="34" height="10" rx="5" fill="#90A4AE"/><path d="M92 40 L108 28 L108 52 Z" fill="#263238"/>
  </svg></Obj>;
}

// Language-neutral topic decoration under the task crop, only when it fits the task region.
function Decoration({topic, below, local, length}: {topic: Topic; below: number; local: number; length: number}) {
  const room = 1120 - below;
  if (room < 200) return null;
  const c = palettes[topic];
  const s = Math.min(300, room - 40);
  if (topic === 'tortes-egyenlet') return <Fit box={[85, below + 30, 845, Math.min(200, room - 40)]} role="task" size={120} weight={900} color={c.accent} align="center" style={{opacity: prog(local, 30, 45)}}>x = ?</Fit>;
  if (topic === 'trigonometria') return <UnitCircle box={[540 - Math.round(s / 2), below + 20, s, s]} c={palettes.trigonometria}/>;
  if (topic === 'analizis-zh') return <Graph box={[135, below + 30, 750, room - 50]} c={palettes['analizis-zh']} draw={prog(local, 0, length)}/>;
  return <Diver box={[400, below + 30, 220, Math.min(160, room - 50)]}/>;
}

// A sequence of crops sharing one scene: equal shares of the scene, each holds, scrolls, holds.
function Sequence({ids, local, length}: {ids: string[]; local: number; length: number}) {
  const at = ids.map((_, i) => Math.round(length * i / ids.length)).concat(length);
  const k = Math.min(ids.length - 1, Math.max(0, at.filter(x => local >= x).length - 1));
  return <Scroll id={ids[k]!} top={TOP} viewH={FULL} local={local} from={at[k]!} to={at[k + 1]!} style={k ? fade(local, at[k]!) : undefined}/>;
}

export function TopicScene({topic, groups, index, local, length}: P & {topic: Topic; groups: Record<string, string[]>}) {
  const shots = useContext(ShotsContext);
  const c = palettes[topic];
  const bg = <Panel box={[85, 400, 845, 720]} style={{background:c.panel}}/>;
  if (index === 0) {
    const task = groups['01']?.[0];
    if (!task) return <>{bg}<Decoration topic={topic} below={TOP + 120} local={local} length={length}/></>;
    const h = scrollHeight(shots, task, FULL);
    return <>{bg}<Scroll id={task} top={TOP} viewH={FULL} local={local} from={0} to={length}/>
      <Decoration topic={topic} below={TOP + h} local={local} length={length}/></>;
  }
  if (index === 1) return <>{bg}<Sequence ids={groups['03'] ?? []} local={local} length={length}/></>;
  return <>{bg}<Sequence ids={[...(groups['04'] ?? []), ...(groups['05'] ?? []), ...(groups['06'] ?? [])]} local={local} length={length}/></>;
}
