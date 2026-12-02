import React, {useContext, useLayoutEffect, useRef} from 'react';
import {cancelRender, continueRender, delayRender} from 'remotion';
import {Img, staticFile} from 'remotion';
import {FONT, MIN_TEXT_PX, type Shots} from './theme';

// Pinned crop sizes of the current video, provided once by Master.
export const ShotsContext = React.createContext<Shots>({});

export type Box = [number, number, number, number];
type Props = {box: Box; role: 'title' | 'task' | 'caption'; size: number; min?: number; weight?: number; color: string;
  align?: 'left' | 'center'; lineHeight?: number; style?: React.CSSProperties; children: React.ReactNode};

// Shrinks until the inline glyph range fits its fixed box; never measures container scroll size.
export function Fit({box, role, size, min = 22, weight = 700, color, align = 'left', lineHeight = 1.25, style, children}: Props) {
  const ref = useRef<HTMLSpanElement>(null);
  const [left, top, width, height] = box;
  const key = `${box.join(',')}|${size}|${ref.current?.textContent ?? ''}`;
  useLayoutEffect(() => {
    const handle = delayRender('school_fit');
    let cancelled = false;
    document.fonts.ready.then(() => {
      if (cancelled) return;
      try {
        const el = ref.current;
        if (!el) throw new Error('school_text_missing');
        const root = el.closest('[data-school-root]');
        if (!root) throw new Error('school_root_missing');
        const scale = root.getBoundingClientRect().width / 1080;
        if (scale <= 0) throw new Error('school_empty_layout');
        const range = document.createRange(); range.selectNodeContents(el);
        let font = size;
        el.style.fontSize = `${font}px`;
        const over = () => {const r = range.getBoundingClientRect(); return r.height > height * scale + .5 || r.width > width * scale + .5;};
        while (over() && font > min) el.style.fontSize = `${--font}px`;
        if (over()) throw new Error('school_text_cannot_fit');
        el.dataset.fitted = el.textContent ?? '';
        continueRender(handle);
      } catch (e) {cancelRender(e instanceof Error ? e : new Error(String(e)));}
    }).catch(e => cancelRender(e instanceof Error ? e : new Error(String(e))));
    return () => {cancelled = true; continueRender(handle);};
  });
  void key;
  return <div style={{position:'absolute', left, top, width, height, display:'flex', alignItems:'center',
    justifyContent: align === 'center' ? 'center' : 'flex-start', textAlign: align === 'center' ? 'center' : 'start', overflow:'visible', ...style}}>
    <span dir="auto" ref={ref} data-school-text data-role={role} style={{fontFamily:FONT, fontWeight:weight, lineHeight,
      color, fontSize:size, letterSpacing:0, overflowWrap:'anywhere'}}>{children}</span>
  </div>;
}

// Measured non-text element (no shadows, so its rectangle is its full visual extent).
export function Obj({box, style, children}: {box: Box; style?: React.CSSProperties; children?: React.ReactNode}) {
  const [left, top, width, height] = box;
  return <div data-school-object style={{position:'absolute', left, top, width, height, ...style}}>{children}</div>;
}

// Unmeasured background container; text inside it is measured on its own.
export function Panel({box, style, role = 'task'}: {box: Box; style?: React.CSSProperties; role?: 'task' | 'caption'}) {
  const [left, top, width, height] = box;
  return <div data-school-panel data-role={role} style={{position:'absolute', left, top, width, height, boxSizing:'border-box', borderRadius:22, ...style}}/>;
}

// Checksum-pinned real Kylo phone crop, always shown at the full 845 px task width so body text stays
// >= MIN_TEXT_PX tall. A crop taller than its viewport scrolls: hold, scroll at constant speed, hold.
export function Scroll({id, top, viewH, local, from, to, style}: {id: string; top: number; viewH: number; local: number; from: number; to: number; style?: React.CSSProperties}) {
  const size = useContext(ShotsContext)[id];
  if (!size) throw new Error('school_unknown_screen');
  const scale = 845 / size[0];
  if (size[2] * scale < MIN_TEXT_PX) throw new Error('school_screen_text_too_small');
  const height = Math.round(size[1] * scale), view = Math.min(viewH, height);
  const span = Math.max(1, to - from), t = Math.min(1, Math.max(0, (local - from - span * .12) / (span * .76)));
  const offset = Math.round((height - view) * t);
  return <div data-school-image data-src={`screens/${id}.png`} style={{position:'absolute', left:85, top, width:845, height:view,
    borderRadius:14, overflow:'hidden', ...style}}>
    <Img src={staticFile(`screens/${id}.png`)} style={{width:845, height, display:'block', transform:`translateY(${-offset}px)`}}/>
  </div>;
}
export const scrollHeight = (shots: Shots, id: string, viewH: number) => Math.min(viewH, Math.round(shots[id]![1] * 845 / shots[id]![0]));
