import React, {useLayoutEffect, useRef} from 'react';
import {Img, staticFile, useCurrentFrame, delayRender, continueRender, cancelRender} from 'remotion';
import {Fit, Obj, Panel} from './Fit';
import {CAPTION, CTA, SAFE, TASK, TITLE, outro, palettes, type MasterProps} from './theme';
import {displayText, prog, sceneAt} from './timing';
import {scenes} from './Scenes';

type Rect = {left: number; right: number; top: number; bottom: number};
const inside = (b: Rect, r: Rect) => b.left >= r.left - .5 && b.right <= r.right + .5 && b.top >= r.top - .5 && b.bottom <= r.bottom + .5;
const hit = (a: Rect, b: Rect) => a.left < b.right - .5 && a.right > b.left + .5 && a.top < b.bottom - .5 && a.bottom > b.top + .5;
const regions: Record<string, Rect> = {title: TITLE, task: TASK, caption: CAPTION};

export function Master(p: MasterProps) {
  const frame = useCurrentFrame();
  const {index, local, length} = sceneAt(frame, p.sceneFrames);
  const c = palettes[p.topic];
  const ms = frame * 1000 / 30;
  const sub = p.subtitles.find(s => ms >= s.start_ms && ms < s.end_ms);
  const gold = frame >= p.goldStart && frame < p.blackStart, black = frame >= p.blackStart;
  const rootRef = useRef<HTMLDivElement>(null);
  useLayoutEffect(() => {
    const handle = delayRender('school_frame_bounds');
    let cancelled = false;
    document.fonts.ready.then(() => {
      if (cancelled) return;
      const poll = () => {
        if (cancelled) return;
        try {
          const root = rootRef.current;
          if (!root) throw new Error('school_root_missing');
          const texts = Array.from(root.querySelectorAll<HTMLElement>('[data-school-text]'));
          const imgs = Array.from(root.querySelectorAll('img'));
          if (texts.some(el => el.dataset.fitted !== el.textContent) || imgs.some(i => !i.complete)) {requestAnimationFrame(poll); return;}
          const base = root.getBoundingClientRect();
          if (base.width <= 0 || base.height <= 0) throw new Error('school_empty_layout');
          const sx = 1080 / base.width, sy = 1920 / base.height;
          const bounds = (r: DOMRect) => ({left:(r.left - base.left) * sx, right:(r.right - base.left) * sx, top:(r.top - base.top) * sy, bottom:(r.bottom - base.top) * sy});
          const records = texts.map(el => {
            const range = document.createRange(); range.selectNodeContents(el);
            return {kind:'text', role:el.dataset.role, text:el.textContent ?? '', ...bounds(range.getBoundingClientRect())};
          });
          const objects = Array.from(root.querySelectorAll<HTMLElement>('[data-school-object]')).map(el => ({kind:'object', role:'task', text:'', ...bounds(el.getBoundingClientRect())}));
          const panels = Array.from(root.querySelectorAll<HTMLElement>('[data-school-panel]')).map(el => ({kind:'panel', role:el.dataset.role ?? 'task', text:'', ...bounds(el.getBoundingClientRect())}));
          const images = Array.from(root.querySelectorAll<HTMLElement>('[data-school-image]')).map(el => ({kind:'image', role:'task', text:'', src:el.dataset.src ?? '', ...bounds(el.getBoundingClientRect())}));
          for (const b of [...records, ...objects, ...panels, ...images]) {
            if (!inside(b, SAFE) || b.right <= b.left || b.bottom <= b.top) throw new Error('school_unsafe_bounds');
            if (!inside(b, regions[b.role ?? ''] ?? SAFE) || !regions[b.role ?? '']) throw new Error('school_region_violation');
          }
          if (gold) {
            const t = records.map(r => r.text).sort();
            if (images.length || panels.some(r => r.role === 'caption') || JSON.stringify(t) !== JSON.stringify([CTA, p.commentQuestion].sort())) throw new Error('school_outro_duplicate_text');
          }
          for (const a of records) for (const b of [...objects, ...images]) if (hit(a, b)) throw new Error('school_text_object_overlap');
          for (let i = 0; i < records.length; i++) for (const b of records.slice(i + 1)) if (hit(records[i]!, b)) throw new Error('school_text_overlap');
          console.log('SCHOOL_LAYOUT ' + JSON.stringify({frame, topic:p.topic, scene:index, records:[...records, ...objects, ...panels, ...images]}));
          continueRender(handle);
        } catch (e) {cancelRender(e instanceof Error ? e : new Error(String(e)));}
      };
      poll();
    }).catch(e => cancelRender(e instanceof Error ? e : new Error(String(e))));
    return () => {cancelled = true; continueRender(handle);};
  }, [frame, p.topic]);
  const [title, label] = p.title;
  const Scene = scenes[p.topic];
  const raise = Math.round(36 * prog(frame - p.goldStart, 0, 18));
  return <div ref={rootRef} data-school-root style={{position:'absolute', inset:0, width:1080, height:1920, overflow:'hidden',
    backgroundColor: black ? outro.black : gold ? outro.background : c.bg}}>
    {index < 3 && <>
      <Fit box={[85, 246, 845, 74]} role="title" size={60} weight={900} color={c.ink}>{title}</Fit>
      <Fit box={[85, 322, 845, 60]} role="title" size={38} weight={700} color={c.accent}>{label}</Fit>
      <Scene index={index} local={local} length={length}/>
    </>}
    {index === 3 && !black && <>
      <Obj box={[380, 470 - raise, 320, 320]} style={{borderRadius:'50%', background:`radial-gradient(${outro.goldLight}, ${outro.gold})`}}/>
      <Obj box={[420, 510 - raise, 240, 240]}><Img src={staticFile(p.dogAsset)} style={{width:240, height:240, objectFit:'contain', filter:'sepia(1) saturate(2.4) hue-rotate(-8deg) brightness(1.08)'}}/></Obj>
      <Fit box={[110, 850, 795, 130]} role="task" size={68} weight={900} color={outro.gold} align="center">{CTA}</Fit>
      <Fit box={[110, 995, 795, 115]} role="task" size={44} weight={700} color={outro.white} align="center">{p.commentQuestion}</Fit>
    </>}
    {black && <>
      <Obj box={[440, 560, 200, 200]}><Img src={staticFile(p.dogAsset)} style={{width:200, height:200, objectFit:'contain'}}/></Obj>
      <Fit box={[110, 820, 795, 110]} role="task" size={76} weight={900} color={outro.white} align="center">kylo.study</Fit>
      <Fit box={[110, 945, 795, 80]} role="task" size={44} weight={600} color={outro.gold} align="center">A te AI magántanárod</Fit>
    </>}
    {/* v2: the gold outro shows only the dog, CTA and topic question — never a caption box. */}
    {sub && !gold && !black && <>
      <Panel role="caption" box={[85, 1170, 845, 230]} style={{background:c.caption}}/>
      <Fit box={[105, 1182, 805, 206]} role="caption" size={54} weight={800} color={c.captionInk} align="center" lineHeight={1.2}>{displayText(sub.text)}</Fit>
    </>}
  </div>;
}
