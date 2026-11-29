import React, {useLayoutEffect, useRef} from 'react';
import {cancelRender, continueRender, delayRender} from 'remotion';

export type Box = [number, number, number, number];
type Props = {box: Box; role: 'title' | 'task' | 'caption'; size: number; min?: number; weight?: number; color: string;
  align?: 'left' | 'center' | 'start'; lineHeight?: number; style?: React.CSSProperties; children: React.ReactNode};

// Shrinks until the inline glyph range fits its fixed box; never measures container scroll size.
export function Fit({box, role, size, min = 22, weight = 700, color, align = 'start', lineHeight = 1.25, style, children}: Props) {
  const ref = useRef<HTMLSpanElement>(null);
  const [left, top, width, height] = box;
  const key = `${box.join(',')}|${size}|${ref.current?.textContent ?? ''}`;
  useLayoutEffect(() => {
    const handle = delayRender('exsit_fit');
    let cancelled = false;
    document.fonts.ready.then(() => {
      if (cancelled) return;
      try {
        const el = ref.current;
        if (!el) throw new Error('exsit_text_missing');
        const root = el.closest('[data-exsit-root]');
        if (!root) throw new Error('exsit_root_missing');
        const scale = root.getBoundingClientRect().width / 1080;
        if (scale <= 0) throw new Error('exsit_empty_layout');
        const range = document.createRange(); range.selectNodeContents(el);
        let font = size;
        el.style.fontSize = `${font}px`;
        const over = () => {const r = range.getBoundingClientRect(); return r.height > height * scale + .5 || r.width > width * scale + .5;};
        while (over() && font > min) el.style.fontSize = `${--font}px`;
        if (over()) throw new Error('exsit_text_cannot_fit');
        el.dataset.fitted = el.textContent ?? '';
        continueRender(handle);
      } catch (e) {cancelRender(e instanceof Error ? e : new Error(String(e)));}
    }).catch(e => cancelRender(e instanceof Error ? e : new Error(String(e))));
    return () => {cancelled = true; continueRender(handle);};
  });
  void key;
  return <div style={{position:'absolute', left, top, width, height, display:'flex', alignItems:'center',
    justifyContent: align === 'center' ? 'center' : 'flex-start', textAlign: align, overflow:'visible', ...style}}>
    <span dir="auto" ref={ref} data-exsit-text data-role={role} style={{fontFamily:"'Noto Sans','Noto Sans Arabic','Noto Sans Devanagari','Noto Sans CJK JP','Noto Sans CJK KR','Noto Sans CJK SC',sans-serif", fontWeight:weight, lineHeight,
      unicodeBidi:'plaintext', color, fontSize:size, letterSpacing:0, overflowWrap:'anywhere'}}>{children}</span>
  </div>;
}

// Measured non-text element (no shadows, so its rectangle is its full visual extent).
export function Obj({box, style, children}: {box: Box; style?: React.CSSProperties; children?: React.ReactNode}) {
  const [left, top, width, height] = box;
  return <div data-exsit-object style={{position:'absolute', left, top, width, height, ...style}}>{children}</div>;
}

// Unmeasured background container; text inside it is measured on its own.
export function Panel({box, style, role = 'task'}: {box: Box; style?: React.CSSProperties; role?: 'task' | 'caption'}) {
  const [left, top, width, height] = box;
  return <div data-exsit-panel data-role={role} style={{position:'absolute', left, top, width, height, boxSizing:'border-box', borderRadius:22, ...style}}/>;
}
