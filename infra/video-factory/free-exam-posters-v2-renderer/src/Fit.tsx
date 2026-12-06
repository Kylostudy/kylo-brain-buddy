import React,{useLayoutEffect,useRef} from 'react';
import {cancelRender,continueRender,delayRender} from 'remotion';
import {FONT} from './theme';
export type Box=[number,number,number,number];
type Props={box:Box;role:'body'|'overlay';size:number;min?:number;weight?:number;color:string;family?:string;brandRole?:'domain'|'slogan';children:React.ReactNode};
export function Fit({box,role,size,min=26,weight=700,color,family=FONT,brandRole,children}:Props){
 const ref=useRef<HTMLSpanElement>(null);
 useLayoutEffect(()=>{
  const handle=delayRender('fep_fit');let cancelled=false;
  document.fonts.ready.then(()=>{if(cancelled)return;try{
   const el=ref.current;if(!el)throw new Error('fep_text_missing');
   const root=el.closest('[data-fep-root]');if(!root)throw new Error('fep_root_missing');
   const scale=root.getBoundingClientRect().width/1080;if(scale<=0)throw new Error('fep_empty_layout');
   const primary=family.split(',')[0]?.replaceAll("'",'').trim();
   if(!primary||!Array.from(document.fonts).some(f=>f.family.replaceAll('"','')===primary&&f.status==='loaded'))throw new Error('fep_v2_font_not_loaded');
   const range=document.createRange();range.selectNodeContents(el);let font=size;
   const [,,width,height]=box;el.style.fontSize=`${font}px`;
   const over=()=>{const r=range.getBoundingClientRect();return r.height>height*scale+.5||r.width>width*scale+.5;};
   while(over()&&font>min)el.style.fontSize=`${--font}px`;
   if(over())throw new Error('fep_text_cannot_fit');el.dataset.fontLoaded='true';el.dataset.fitted=el.textContent??'';continueRender(handle);
  }catch(e){cancelRender(e instanceof Error?e:new Error(String(e)));}}).catch(e=>cancelRender(e instanceof Error?e:new Error(String(e))));
  return()=>{cancelled=true;continueRender(handle);};
 });
 const [left,top,width,height]=box;
 return <div style={{position:'absolute',left,top,width,height,display:'flex',alignItems:'center',justifyContent:'center',textAlign:'center'}}>
  <span dir="auto" ref={ref} data-fep-text data-role={role} data-brand-role={brandRole} data-box={JSON.stringify(box)} style={{fontFamily:family,fontWeight:weight,lineHeight:1.18,color,fontSize:size,letterSpacing:0,overflowWrap:'anywhere',unicodeBidi:'isolate'}}>{children}</span>
 </div>;
}
