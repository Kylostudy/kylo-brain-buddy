// Three distinct exam palettes; outro colours are the shared Kylo motion palette.
export type Exam = 'ielts' | 'goethe-b2' | 'toefl';
export type Subtitle = {start_ms: number; end_ms: number; text: string};
export type Texts = {cta: string; slogan: string; domain: string; practice_label: string; labels: Record<string,string>};
export type SceneProps = {index: number; local: number; length: number; texts: Texts};
export type MasterProps = {texts: Texts; direction: "ltr" | "rtl"; language: string; exam: Exam; sceneFrames: number[]; goldStart: number; blackStart: number; dogAsset: string; subtitles: Subtitle[]};
export type Palette = {bg: string; panel: string; border: string; ink: string; accent: string; soft: string; caption: string; captionInk: string; mark: string};
export const palettes: Record<Exam, Palette> = {
  ielts: {bg:'#DCEBF8', panel:'#FFFFFF', border:'#8DB8E2', ink:'#13294B', accent:'#2F7DD1', soft:'#EAF3FC', caption:'#13294B', captionInk:'#FFFFFF', mark:'#FFE08A'},
  'goethe-b2': {bg:'#F2EFD3', panel:'#FFFDF3', border:'#B9C98A', ink:'#2B2A1E', accent:'#4E7D2E', soft:'#E7EEC9', caption:'#23331A', captionInk:'#FFFFFF', mark:'#FFE45C'},
  toefl: {bg:'#140F24', panel:'#221A3A', border:'#4A3B7A', ink:'#F3EEFF', accent:'#FF7A6B', soft:'#2D2350', caption:'#0B0816', captionInk:'#FFFFFF', mark:'#9B7BFF'},
};
export const outro = {background:'#050C18', gold:'#E9B44C', goldLight:'#FFE3A3', white:'#E8EEF7', black:'#000000'};
export const SAFE = {left:65,right:950,top:231,bottom:1459};
export const TITLE = {left:65,right:950,top:231,bottom:395};
export const TASK = {left:85,right:930,top:400,bottom:1120};
export const CAPTION = {left:85,right:930,top:1170,bottom:1400};
export const titles: Record<Exam, [string, string]> = {ielts:['IELTS Writing Task 2',''], 'goethe-b2':['Goethe B2',''], toefl:['TOEFL','Take an Interview']};
