// Four topic identities shared with HU v2; outro colours are the Kylo motion palette.
export type Topic = 'tortes-egyenlet' | 'trigonometria' | 'analizis-zh' | 'hidrosztatikai-nyomas';
export type Subtitle = {start_ms: number; end_ms: number; text: string; scene: number};
// Pinned crop: displayed id -> [width, height, measured source body text px].
export type Shots = Record<string, [number, number, number]>;
export type MasterProps = {topic: Topic; language: string; direction: 'ltr' | 'rtl'; sceneFrames: number[]; goldStart: number; blackStart: number;
  dogAsset: string; subtitles: Subtitle[]; title: [string, string]; cta: string; topicQuestion: string; domain: string; shots: Shots;
  // Pinned crop ids per screen group: '01' task (optional), '03' mistake, '04'-'06' hint, fix, result.
  groups: Record<string, string[]>};
export type Palette = {bg: string; panel: string; ink: string; accent: string; soft: string; caption: string; captionInk: string};
export const palettes: Record<Topic, Palette> = {
  'tortes-egyenlet': {bg:'#F6E7C8', panel:'#FFFDF6', ink:'#3A2A18', accent:'#C8462E', soft:'#EAD6AE', caption:'#3A2A18', captionInk:'#FFFFFF'},
  trigonometria: {bg:'#13261E', panel:'#1F3D2F', ink:'#F1F5EE', accent:'#F4D35E', soft:'#2C5240', caption:'#0A1510', captionInk:'#FFFFFF'},
  'analizis-zh': {bg:'#F4F6FA', panel:'#FFFFFF', ink:'#1D2433', accent:'#3557C4', soft:'#DDE3F0', caption:'#1D2433', captionInk:'#FFFFFF'},
  'hidrosztatikai-nyomas': {bg:'#0A2342', panel:'#123A66', ink:'#F2F7FF', accent:'#4FC3F7', soft:'#123A66', caption:'#051427', captionInk:'#FFFFFF'},
};
export const outro = {background:'#050C18', gold:'#E9B44C', goldLight:'#FFE3A3', white:'#E8EEF7', black:'#000000'};
export const SAFE = {left:65,right:950,top:231,bottom:1459};
export const TITLE = {left:65,right:950,top:231,bottom:395};
export const TASK = {left:85,right:930,top:400,bottom:1120};
export const CAPTION = {left:85,right:930,top:1170,bottom:1400};
export const MIN_TEXT_PX = 44;
export const FONT = "'Noto Sans','Noto Sans Arabic','Noto Sans Devanagari','Noto Sans CJK JP','Noto Sans CJK KR','Noto Sans CJK SC',sans-serif";
