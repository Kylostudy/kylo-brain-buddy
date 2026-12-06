import React,{useLayoutEffect,useRef} from 'react';
import {staticFile,useCurrentFrame,delayRender,continueRender,cancelRender,Img} from 'remotion';
import {Fit} from './Fit';import {BODY,OVERLAY,SAFE,colors,type MasterProps} from './theme';import {prog,sceneAt} from './timing';
type Rect={left:number;right:number;top:number;bottom:number};
const inside=(b:Rect,r:Rect)=>b.left>=r.left-.5&&b.right<=r.right+.5&&b.top>=r.top-.5&&b.bottom<=r.bottom+.5;
const hit=(a:Rect,b:Rect)=>a.left<b.right-.5&&a.right>b.left+.5&&a.top<b.bottom-.5&&a.bottom>b.top+.5;
export function Master(p:MasterProps){
 const frame=useCurrentFrame();const {index,local,length}=sceneAt(frame,p.sceneFrames);const scene=p.scenes[index]!;
 const gold=scene.visual==='gold-dog-cta',black=scene.visual==='black-brand-outro',feedback=scene.line==='value-03';
 const rootRef=useRef<HTMLDivElement>(null);
 useLayoutEffect(()=>{const handle=delayRender('fep_frame_bounds');let cancelled=false;document.fonts.ready.then(()=>{if(cancelled)return;
  const poll=()=>{if(cancelled)return;try{const root=rootRef.current;if(!root)throw new Error('fep_root_missing');
   const texts=Array.from(root.querySelectorAll<HTMLElement>('[data-fep-text]'));const dogs=Array.from(root.querySelectorAll<HTMLElement>('[data-fep-dog]'));
   if(texts.some(el=>el.dataset.fitted!==el.textContent)||dogs.some(el=>{const img=el.querySelector('img');return !img?.complete;})){requestAnimationFrame(poll);return;}
   const base=root.getBoundingClientRect();if(base.width<=0||base.height<=0)throw new Error('fep_empty_layout');const sx=1080/base.width,sy=1920/base.height;
   const bounds=(r:DOMRect)=>({left:(r.left-base.left)*sx,right:(r.right-base.left)*sx,top:(r.top-base.top)*sy,bottom:(r.bottom-base.top)*sy});
   const records=texts.map(el=>{const range=document.createRange();range.selectNodeContents(el);return{kind:'text',role:el.dataset.role,text:el.textContent??'',...bounds(range.getBoundingClientRect())};});
   const images=dogs.map(el=>({kind:'image',role:'dog',text:'',...bounds(el.getBoundingClientRect())}));
   for(const b of [...records,...images])if(!inside(b,SAFE)||b.right<=b.left||b.bottom<=b.top)throw new Error('fep_unsafe_bounds');
   for(const r of records){const region=r.role==='overlay'?OVERLAY:BODY;if(!inside(r,region))throw new Error('fep_region_violation');}
   for(let i=0;i<records.length;i++)for(const b of records.slice(i+1))if(hit(records[i]!,b))throw new Error('fep_text_overlap');
   for(const a of records)for(const b of images)if(hit(a,b))throw new Error('fep_text_dog_overlap');
   console.log('FEP_LAYOUT '+JSON.stringify({frame,video_id:p.video_id,language:p.language,scene:index,records:[...records,...images]}));continueRender(handle);
  }catch(e){cancelRender(e instanceof Error?e:new Error(String(e)));}};poll();}).catch(e=>cancelRender(e instanceof Error?e:new Error(String(e))));
  return()=>{cancelled=true;continueRender(handle);};
 },[frame,p.video_id]);
 const raise=Math.round(36*prog(local,0,18));const opacity=prog(local,0,8)*prog(length-local,0,8);
 return <div dir={p.direction} lang={p.language} ref={rootRef} data-fep-root style={{position:'absolute',inset:0,width:1080,height:1920,overflow:'hidden',background:black?colors.black:gold?colors.navy:feedback?colors.cream:colors.navy}}>
  {!gold&&!black&&<>
   <div style={{position:'absolute',left:85,top:280,width:845,height:6,background:feedback?colors.coral:colors.gold,opacity}}/>
   <div style={{position:'absolute',left:640,top:1050,width:300,height:300,borderRadius:'50%',background:feedback?colors.goldLight:colors.navy2,opacity:.7}}/>
   <Fit box={[90,400,840,420]} role="body" size={66} weight={900} color={feedback?colors.ink:colors.white}>{scene.display}</Fit>
   {feedback&&scene.overlay&&<><div style={{position:'absolute',left:105,top:1010,width:800,height:280,borderRadius:28,background:colors.navy}}/>
    <Fit box={[130,1030,750,105]} role="overlay" size={48} color={colors.goldLight}>{scene.overlay[0]}</Fit>
    <Fit box={[130,1145,750,115]} role="overlay" size={42} color={colors.white}>{scene.overlay[1]}</Fit></>}
  </>}
  {gold&&<>
   <div style={{position:'absolute',left:370,top:450-raise,width:340,height:340,borderRadius:'50%',background:colors.gold}}/>
   <div data-fep-dog style={{position:'absolute',left:420,top:500-raise,width:240,height:240}}><Img src={staticFile(p.dogAsset)} style={{width:240,height:240,objectFit:'contain',filter:'sepia(1) saturate(2.4) hue-rotate(-8deg) brightness(1.08)'}}/></div>
   <Fit box={[100,900,780,280]} role="body" size={60} weight={900} color={colors.goldLight}>{scene.display}</Fit>
  </>}
  {black&&<>
   <div data-fep-dog style={{position:'absolute',left:440,top:540,width:200,height:200}}><Img src={staticFile(p.dogAsset)} style={{width:200,height:200,objectFit:'contain'}}/></div>
   <Fit box={[100,850,780,130]} role="body" size={76} weight={900} color={colors.white}>{p.domain}</Fit>
  </>}
 </div>;
}
