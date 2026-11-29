import React, {useLayoutEffect, useRef} from 'react';
import {Img, staticFile, useCurrentFrame, delayRender, continueRender, cancelRender} from 'remotion';
import {Fit, Obj, Panel} from './Fit';
import {CAPTION, SAFE, TASK, TITLE, outro, palettes, titles, type MasterProps} from './theme';
import {displayText, prog, sceneAt} from './timing';
import {IeltsScene} from './Ielts';
import {GoetheScene} from './Goethe';
import {ToeflScene} from './Toefl';
import {checkTexts} from './browserPolicy';

type Rect = {left: number; right: number; top: number; bottom: number};
const inside = (b: Rect, r: Rect) => b.left >= r.left - .5 && b.right <= r.right + .5 && b.top >= r.top - .5 && b.bottom <= r.bottom + .5;
const hit = (a: Rect, b: Rect) => a.left < b.right - .5 && a.right > b.left + .5 && a.top < b.bottom - .5 && a.bottom > b.top + .5;
const regions: Record<string, Rect> = {title: TITLE, task: TASK, caption: CAPTION};

export function Master(p: MasterProps) {
  const frame = useCurrentFrame();
  const CTA = p.texts.cta;
  const {index, local, length} = sceneAt(frame, p.sceneFrames);
  const c = palettes[p.exam];
  const ms = frame * 1000 / 30;
  const sub = p.subtitles.find(s => ms >= s.start_ms && ms < s.end_ms);
  const gold = frame >= p.goldStart && frame < p.blackStart, black = frame >= p.blackStart;
  const rootRef = useRef<HTMLDivElement>(null);
  useLayoutEffect(() => {
    const handle = delayRender('exsit_frame_bounds');
    let cancelled = false;
    document.fonts.ready.then(() => {
      if (cancelled) return;
      const poll = () => {
        if (cancelled) return;
        try {
          const root = rootRef.current;
          if (!root) throw new Error('exsit_root_missing');
          const texts = Array.from(root.querySelectorAll<HTMLElement>('[data-exsit-text]'));
          const imgs = Array.from(root.querySelectorAll('img'));
          if (texts.some(el => el.dataset.fitted !== el.textContent) || imgs.some(i => !i.complete)) {requestAnimationFrame(poll); return;}
          const base = root.getBoundingClientRect();
          if (base.width <= 0 || base.height <= 0) throw new Error('exsit_empty_layout');
          const sx = 1080 / base.width, sy = 1920 / base.height;
          const bounds = (r: DOMRect) => ({left:(r.left - base.left) * sx, right:(r.right - base.left) * sx, top:(r.top - base.top) * sy, bottom:(r.bottom - base.top) * sy});
          const records = texts.map(el => {
            const range = document.createRange(); range.selectNodeContents(el);
            return {kind:'text', role:el.dataset.role, text:el.textContent ?? '', ...bounds(range.getBoundingClientRect())};
          });
          const objects = Array.from(root.querySelectorAll<HTMLElement>('[data-exsit-object]')).map(el => ({kind:'object', role:'task', text:'', ...bounds(el.getBoundingClientRect())}));
          const panels = Array.from(root.querySelectorAll<HTMLElement>('[data-exsit-panel]')).map(el => ({kind:'panel', role:el.dataset.role ?? 'task', text:'', ...bounds(el.getBoundingClientRect())}));
          for (const b of [...records, ...objects, ...panels]) {
            if (!inside(b, SAFE) || b.right <= b.left || b.bottom <= b.top) throw new Error('exsit_unsafe_bounds');
            if (!inside(b, regions[b.role ?? ''] ?? SAFE) || !regions[b.role ?? '']) throw new Error('exsit_region_violation');
          }
          for (const a of records) for (const b of objects) if (hit(a, b)) throw new Error('exsit_text_object_overlap');
          for (let i = 0; i < records.length; i++) {
            const a = records[i];
            if (!a) continue;
            for (const b of records.slice(i + 1)) if (hit(a, b)) throw new Error('exsit_text_overlap');
          }
          checkTexts(records, p, frame);
          console.log('EXSIT_LAYOUT ' + JSON.stringify({frame, exam:p.exam, scene:index, language:p.language, records:[...records, ...objects, ...panels]}));
          continueRender(handle);
        } catch (e) {cancelRender(e instanceof Error ? e : new Error(String(e)));}
      };
      poll();
    }).catch(e => cancelRender(e instanceof Error ? e : new Error(String(e))));
    return () => {cancelled = true; continueRender(handle);};
  }, [frame, p.exam]);
  const title = p.exam === 'toefl' ? p.texts.labels['title_main'] ?? '' : titles[p.exam][0];
  const label = p.exam === 'toefl' ? 'Take an Interview' : p.texts.labels['title_sub'] ?? '';
  const Scene = p.exam === 'ielts' ? IeltsScene : p.exam === 'goethe-b2' ? GoetheScene : ToeflScene;
  const raise = Math.round(36 * prog(frame - p.goldStart, 0, 18));
  return <div dir={p.direction} lang={p.language} ref={rootRef} data-exsit-root style={{position:'absolute', inset:0, width:1080, height:1920, overflow:'hidden',
    backgroundColor: black ? outro.black : gold ? outro.background : c.bg}}>
    {index < 6 && <>
      <Fit box={[85, 246, 845, 74]} role="title" size={60} weight={900} color={c.ink}>{title}</Fit>
      <Fit box={[85, 322, 845, 60]} role="title" size={38} weight={700} color={c.accent}>{label}</Fit>
      <Scene index={index} local={local} length={length} texts={p.texts}/>
    </>}
    {index === 6 && !black && <>
      <Obj box={[380, 470 - raise, 320, 320]} style={{borderRadius:'50%', background:`radial-gradient(${outro.goldLight}, ${outro.gold})`}}/>
      <Obj box={[420, 510 - raise, 240, 240]}><Img src={staticFile(p.dogAsset)} style={{width:240, height:240, objectFit:'contain', filter:'sepia(1) saturate(2.4) hue-rotate(-8deg) brightness(1.08)'}}/></Obj>
      <Fit box={[110, 880, 795, 160]} role="task" size={68} weight={900} color={outro.gold} align="center">{CTA}</Fit>
    </>}
    {black && <>
      <Obj box={[440, 560, 200, 200]}><Img src={staticFile(p.dogAsset)} style={{width:200, height:200, objectFit:'contain'}}/></Obj>
      <Fit box={[110, 820, 795, 110]} role="task" size={76} weight={900} color={outro.white} align="center">{p.texts.domain}</Fit>
      <Fit box={[110, 945, 795, 80]} role="task" size={44} weight={600} color={outro.gold} align="center">{p.texts.slogan}</Fit>
    </>}
    {sub && displayText(sub.text) !== CTA && !black && <>
      <Panel role="caption" box={[85, 1170, 845, 230]} style={{background:c.caption}}/>
      <Fit box={[105, 1182, 805, 206]} role="caption" size={54} weight={800} color={c.captionInk} align="center" lineHeight={1.2}>{displayText(sub.text)}</Fit>
    </>}
  </div>;
}
