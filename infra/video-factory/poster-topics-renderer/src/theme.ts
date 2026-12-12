export type PosterScene = {line:string; audio:string; alignment:string; display:string; spoken:string; start_frame:number; frames:number;
 visual:'exam-poster'|'gold-dog-cta'|'black-brand-outro'; overlay:string[]|null; audio_duration_seconds:number};
export type PosterTexts = {short_title:string; headline:string; highlight:string; footer:string};
export type MasterProps = {video_id:string; language:string; direction:'ltr'|'rtl'; exam:string; texts:PosterTexts;
 scenes:PosterScene[]; sceneFrames:number[]; dogAsset:string; domain:'kylo.study'; brandSlogan:string; identity:Identity};
export type Identity = {ink:string; paper:string; muted:string; accent:string; line:string; titleFamily:string; bodyFamily:string};
export const SAFE = {left:65,right:950,top:231,bottom:1459};
export const BODY = {left:85,right:930,top:250,bottom:1370};
export const OVERLAY = {left:85,right:930,top:1000,bottom:1370};
export const FONT = "'Archivo','Noto Sans','Noto Sans Arabic','Noto Sans Devanagari','Noto Sans CJK JP','Noto Sans CJK KR','Noto Sans CJK SC',sans-serif";
export const colors = {navy:'#071426',gold:'#E9B44C',goldLight:'#FFE3A3',white:'#F7FAFC',black:'#000000'};
// Every system face is declared via local() so a missing family fails font loading instead of silently falling back.
export const SYSTEM_FACES:[string,string[]][] = [
 ['FEP Noto Sans',['Noto Sans Bold','NotoSans-Bold','Noto Sans']], ['FEP Noto Serif',['Noto Serif Bold','NotoSerif-Bold','Noto Serif']],
 ['FEP Noto Naskh Arabic',['Noto Naskh Arabic Bold','NotoNaskhArabic-Bold','Noto Naskh Arabic']], ['FEP Noto Sans Arabic',['Noto Sans Arabic Bold','NotoSansArabic-Bold','Noto Sans Arabic']],
 ['FEP Noto Serif Devanagari',['Noto Serif Devanagari Bold','NotoSerifDevanagari-Bold','Noto Serif Devanagari']], ['FEP Noto Sans Devanagari',['Noto Sans Devanagari Bold','NotoSansDevanagari-Bold','Noto Sans Devanagari']],
 ['FEP Noto Sans CJK JP',['Noto Sans CJK JP Bold','NotoSansCJKjp-Bold','Noto Sans CJK JP']], ['FEP Noto Sans CJK KR',['Noto Sans CJK KR Bold','NotoSansCJKkr-Bold','Noto Sans CJK KR']],
 ['FEP Noto Sans CJK SC',['Noto Sans CJK SC Bold','NotoSansCJKsc-Bold','Noto Sans CJK SC']]];
export const stack=(fonts:string[])=>fonts.map(f=>`'${f}'`).join(',');
