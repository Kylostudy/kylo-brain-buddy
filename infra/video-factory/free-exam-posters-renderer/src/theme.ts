export type PosterScene = {line:string; audio:string; alignment:string; display:string; spoken:string; start_frame:number; frames:number;
  visual:'exam-poster'|'gold-dog-cta'|'black-brand-outro'; overlay:string[]|null; audio_duration_seconds:number};
export type MasterProps = {video_id:string; language:string; direction:'ltr'|'rtl'; exam:string; opening_display_name:string;
  scenes:PosterScene[]; sceneFrames:number[]; dogAsset:string; domain:'kylo.study'};
export const SAFE = {left:65,right:950,top:231,bottom:1459};
export const BODY = {left:85,right:930,top:250,bottom:1370};
export const OVERLAY = {left:85,right:930,top:1000,bottom:1370};
export const FONT = "'Noto Sans','Noto Sans Arabic','Noto Sans Devanagari','Noto Sans CJK JP','Noto Sans CJK KR','Noto Sans CJK SC',sans-serif";
export const colors = {navy:'#071426',navy2:'#102A43',cream:'#FFF8E8',ink:'#17212B',gold:'#E9B44C',goldLight:'#FFE3A3',white:'#F7FAFC',coral:'#D95D45',black:'#000000'};
