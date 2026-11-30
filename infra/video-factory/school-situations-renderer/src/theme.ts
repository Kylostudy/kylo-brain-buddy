// Four distinct topic identities; outro colours are the shared Kylo motion palette.
export type Topic = 'tortes-egyenlet' | 'trigonometria' | 'analizis-zh' | 'hidrosztatikai-nyomas';
export type Subtitle = {start_ms: number; end_ms: number; text: string};
export type MasterProps = {topic: Topic; sceneFrames: number[]; goldStart: number; blackStart: number; dogAsset: string;
  subtitles: Subtitle[]; title: [string, string]; commentQuestion: string};
export type Palette = {bg: string; panel: string; ink: string; accent: string; soft: string; caption: string; captionInk: string; mark: string};
export const palettes: Record<Topic, Palette> = {
  'tortes-egyenlet': {bg:'#F6E7C8', panel:'#FFFDF6', ink:'#3A2A18', accent:'#C8462E', soft:'#EAD6AE', caption:'#3A2A18', captionInk:'#FFFFFF', mark:'#E23B2E'},
  trigonometria: {bg:'#13261E', panel:'#1F3D2F', ink:'#F1F5EE', accent:'#F4D35E', soft:'#2C5240', caption:'#0A1510', captionInk:'#FFFFFF', mark:'#F4D35E'},
  'analizis-zh': {bg:'#F4F6FA', panel:'#FFFFFF', ink:'#1D2433', accent:'#3557C4', soft:'#DDE3F0', caption:'#1D2433', captionInk:'#FFFFFF', mark:'#D93A3A'},
  'hidrosztatikai-nyomas': {bg:'#0A2342', panel:'#F7FAFC', ink:'#F2F7FF', accent:'#4FC3F7', soft:'#123A66', caption:'#051427', captionInk:'#FFFFFF', mark:'#4FC3F7'},
};
export const outro = {background:'#050C18', gold:'#E9B44C', goldLight:'#FFE3A3', white:'#E8EEF7', black:'#000000'};
export const SAFE = {left:65,right:950,top:231,bottom:1459};
export const TITLE = {left:65,right:950,top:231,bottom:395};
export const TASK = {left:85,right:930,top:400,bottom:1120};
export const CAPTION = {left:85,right:930,top:1170,bottom:1400};
export const CTA = 'Próbáld ki ingyen 14 napig!';
export const PRACTICE_LABEL = 'gyakorlási visszajelzés, nem hivatalos eredmény';
// Pixel sizes of the checksum-pinned real-screen crops (public/screens).
export const SHOTS: Record<string, [number, number]> = {
  'tortes-egyenlet-01':[730,115],'tortes-egyenlet-03':[670,190],'tortes-egyenlet-04':[644,175],'tortes-egyenlet-05':[670,156],'tortes-egyenlet-06':[670,252],
  'trigonometria-01':[730,115],'trigonometria-03':[670,156],'trigonometria-04':[644,201],'trigonometria-05':[644,83],'trigonometria-06':[650,35],
  'analizis-zh-01':[730,110],'analizis-zh-03':[670,160],'analizis-zh-04':[644,202],'analizis-zh-05':[644,85],'analizis-zh-06':[650,167],
  'hidrosztatikai-nyomas-03':[255,28],'hidrosztatikai-nyomas-04':[644,185],'hidrosztatikai-nyomas-08':[730,552],
};
