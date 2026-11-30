import React, {useLayoutEffect, useRef} from 'react';
import {cancelRender, continueRender, delayRender} from 'remotion';
import {Img, staticFile} from 'remotion';
import {SHOTS} from './theme';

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
    justifyContent: align === 'center' ? 'center' : 'flex-start', textAlign: align, overflow:'visible', ...style}}>
    <span ref={ref} data-school-text data-role={role} style={{fontFamily:"'Noto Sans',sans-serif", fontWeight:weight, lineHeight,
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

// Checksum-pinned real Kylo screen crop, measured as an image; scaled uniformly and centred in the task column.
export function Shot({id, top, maxW = 805, maxH = 640, maxScale = 3, style}: {id: string; top: number; maxW?: number; maxH?: number; maxScale?: number; style?: React.CSSProperties}) {
  const size = SHOTS[id];
  if (!size) throw new Error('school_unknown_screen');
  const scale = Math.min(maxW / size[0], maxH / size[1], maxScale);
  const width = Math.round(size[0] * scale), height = Math.round(size[1] * scale);
  return <div data-school-image data-src={`screens/${id}.png`} style={{position:'absolute', left:85 + Math.round((845 - width) / 2), top, width, height,
    borderRadius:14, overflow:'hidden', ...style}}>
    <Img src={staticFile(`screens/${id}.png`)} style={{width, height, display:'block'}}/>
  </div>;
}
export const shotHeight = (id: string, maxW = 805, maxH = 640, maxScale = 3) => {
  const s = SHOTS[id]!; return Math.round(s[1] * Math.min(maxW / s[0], maxH / s[1], maxScale));
};
