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
// Pixel sizes of the checksum-pinned real-screen phone crops (public/screens); all shown at 845 px width.
export const SHOTS: Record<string, [number, number]> = {'tortes-egyenlet-01':[880,290],'tortes-egyenlet-03':[760,1550],'tortes-egyenlet-04':[715,1100],'tortes-egyenlet-05':[760,1060],'tortes-egyenlet-06':[770,1960],'trigonometria-01':[880,390],'trigonometria-03':[750,1130],'trigonometria-04':[715,1480],'trigonometria-05':[760,1285],'trigonometria-06':[775,620],'analizis-zh-01':[760,210],'analizis-zh-03':[760,1260],'analizis-zh-04':[715,1170],'analizis-zh-05':[760,940],'analizis-zh-06':[760,1520],'hidrosztatikai-nyomas-04a':[760,820],'hidrosztatikai-nyomas-04b':[715,1180],'hidrosztatikai-nyomas-07c':[890,350],'hidrosztatikai-nyomas-06':[760,1200]};
export const SOURCE_TEXT_PX = 48;
export const MIN_TEXT_PX = 44;
