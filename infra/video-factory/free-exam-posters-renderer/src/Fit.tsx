import React,{useLayoutEffect,useRef} from 'react';
import {cancelRender,continueRender,delayRender} from 'remotion';
import {FONT} from './theme';
export type Box=[number,number,number,number];
type Props={box:Box;role:'body'|'overlay';size:number;min?:number;weight?:number;color:string;align?:'left'|'center';lineHeight?:number;children:React.ReactNode};
export function Fit({box,role,size,min=26,weight=800,color,align='center',lineHeight=1.22,children}:Props){
 const ref=useRef<HTMLSpanElement>(null);
 useLayoutEffect(()=>{
  const handle=delayRender('fep_fit');let cancelled=false;
  document.fonts.ready.then(()=>{if(cancelled)return;try{
   const el=ref.current;if(!el)throw new Error('fep_text_missing');
   const root=el.closest('[data-fep-root]');if(!root)throw new Error('fep_root_missing');
   const scale=root.getBoundingClientRect().width/1080;if(scale<=0)throw new Error('fep_empty_layout');
   const range=document.createRange();range.selectNodeContents(el);let font=size;
   const [,,width,height]=box;el.style.fontSize=`${font}px`;
   const over=()=>{const r=range.getBoundingClientRect();return r.height>height*scale+.5||r.width>width*scale+.5;};
   while(over()&&font>min)el.style.fontSize=`${--font}px`;
   if(over())throw new Error('fep_text_cannot_fit');el.dataset.fitted=el.textContent??'';continueRender(handle);
  }catch(e){cancelRender(e instanceof Error?e:new Error(String(e)));}}).catch(e=>cancelRender(e instanceof Error?e:new Error(String(e))));
  return()=>{cancelled=true;continueRender(handle);};
 });
 const [left,top,width,height]=box;
 return <div style={{position:'absolute',left,top,width,height,display:'flex',alignItems:'center',justifyContent:align==='center'?'center':'flex-start',textAlign:align==='center'?'center':'start'}}>
  <span dir="auto" ref={ref} data-fep-text data-role={role} style={{fontFamily:FONT,fontWeight:weight,lineHeight,color,fontSize:size,letterSpacing:0,overflowWrap:'anywhere'}}>{children}</span>
 </div>;
}
export function DogMark({box,src,gold=false}:{box:Box;src:string;gold?:boolean}){
 const [left,top,width,height]=box;
 return <div data-fep-dog style={{position:'absolute',left,top,width,height}}><img src={src} style={{width,height,objectFit:'contain',filter:gold?'sepia(1) saturate(2.4) hue-rotate(-8deg) brightness(1.08)':'none'}}/></div>;
}
