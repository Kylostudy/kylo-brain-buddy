import React,{useLayoutEffect,useRef} from 'react';
import {staticFile,useCurrentFrame,delayRender,continueRender,cancelRender,Img} from 'remotion';
import {Fit} from './Fit';import {BODY,OVERLAY,SAFE,SYSTEM_FACES,colors,type MasterProps} from './theme';import {prog,sceneAt} from './timing';
type Rect={left:number;right:number;top:number;bottom:number};
const inside=(b:Rect,r:Rect)=>b.left>=r.left-.5&&b.right<=r.right+.5&&b.top>=r.top-.5&&b.bottom<=r.bottom+.5;
const hit=(a:Rect,b:Rect)=>a.left<b.right-.5&&a.right>b.left+.5&&a.top<b.bottom-.5&&a.bottom>b.top+.5;
export function Master(p:MasterProps){
 const frame=useCurrentFrame();const {index,local,length}=sceneAt(frame,p.sceneFrames);const scene=p.scenes[index];
 const rootRef=useRef<HTMLDivElement>(null);
 useLayoutEffect(()=>{const handle=delayRender('pt_frame_bounds');let cancelled=false;document.fonts.ready.then(()=>{if(cancelled)return;
  const poll=()=>{if(cancelled)return;try{const root=rootRef.current;if(!root)throw new Error('pt_root_missing');
   const texts=Array.from(root.querySelectorAll<HTMLElement>('[data-fep-text]'));const dogs=Array.from(root.querySelectorAll<HTMLElement>('[data-fep-dog]'));
   if(texts.some(el=>el.dataset.fitted!==el.textContent)||dogs.some(el=>!el.querySelector('img')?.complete)){requestAnimationFrame(poll);return;}
   const base=root.getBoundingClientRect();if(base.width<=0||base.height<=0)throw new Error('pt_empty_layout');const sx=1080/base.width,sy=1920/base.height;
   const bounds=(r:DOMRect)=>({left:(r.left-base.left)*sx,right:(r.right-base.left)*sx,top:(r.top-base.top)*sy,bottom:(r.bottom-base.top)*sy});
   const records=texts.map(el=>{const range=document.createRange();range.selectNodeContents(el);return{kind:'text',role:el.dataset.role,text:el.textContent??'',box:JSON.parse(el.dataset.box??'[]'),brand_role:el.dataset.brandRole,lines:Number(el.dataset.lines),font_px:parseFloat(getComputedStyle(el).fontSize),font_loaded:el.dataset.fontLoaded==='true',...bounds(range.getBoundingClientRect())};});
   const images=dogs.map(el=>({kind:'image',role:'dog',text:'',...bounds(el.getBoundingClientRect())}));
   for(const b of [...records,...images])if(!inside(b,SAFE)||b.right<=b.left||b.bottom<=b.top)throw new Error('pt_unsafe_bounds');
   for(const r of records){if(!inside(r,r.role==='overlay'?OVERLAY:BODY))throw new Error('pt_region_violation');}
   for(let i=0;i<records.length;i++){const a=records[i];if(a)for(const b of records.slice(i+1))if(hit(a,b))throw new Error('pt_text_overlap');}
   for(const a of records)for(const b of images)if(hit(a,b))throw new Error('pt_text_dog_overlap');
   console.log('FEP_LAYOUT '+JSON.stringify({frame,video_id:p.video_id,language:p.language,scene:index,records:[...records,...images]}));continueRender(handle);
  }catch(e){cancelRender(e instanceof Error?e:new Error(String(e)));}};poll();}).catch(e=>cancelRender(e instanceof Error?e:new Error(String(e))));
  return()=>{cancelled=true;continueRender(handle);};
 },[frame,p.video_id]);
 if(!scene)throw new Error('pt_scene_missing');
 const identity=p.identity;
 const gold=scene.visual==='gold-dog-cta',black=scene.visual==='black-brand-outro',feedback=!!scene.overlay;
 const shift=Math.round(18*(1-prog(local,0,18)));
 return <div dir={p.direction} lang={p.language} ref={rootRef} data-fep-root style={{position:'absolute',inset:0,width:1080,height:1920,overflow:'hidden',background:black?colors.black:gold?colors.navy:identity.ink}}>
  <style>{`@font-face{font-family:'Archivo';src:url('${staticFile('fonts/Archivo.ttf')}') format('truetype');font-weight:100 900;font-display:block}@font-face{font-family:'Playfair Display';src:url('${staticFile('fonts/PlayfairDisplay.ttf')}') format('truetype');font-weight:400 900;font-display:block}${SYSTEM_FACES.map(([name,faces])=>`@font-face{font-family:'${name}';src:${faces.map(f=>`local('${f}')`).join(',')};font-weight:700;font-display:block}`).join('')}`}</style>
  {!gold&&!black&&<>
   <div style={{position:'absolute',left:90,top:265,width:830,height:1100,border:`2px solid ${identity.line}`,borderRadius:'95px 95px 0 0'}}/>
   <div style={{position:'absolute',left:p.direction==='rtl'?901:100,top:400,width:9,height:890,background:identity.accent}}/>
   <Fit box={[150,300,740,240]} role="body" size={96} min={52} family={identity.titleFamily} color={identity.paper}>{p.texts.headline}</Fit>
   <Fit box={[150,560,740,120]} role="body" size={46} min={30} family={identity.bodyFamily} color={identity.accent}>{p.texts.highlight}</Fit>
   <div style={{position:'absolute',left:155,top:700,width:730,height:2,background:identity.line}}/>
   <div style={{position:'absolute',inset:0,transform:`translateY(${shift}px)`}}>
    <Fit box={[150,715,740,270]} role="body" size={58} min={34} family={identity.bodyFamily} color={identity.paper}>{scene.display}</Fit>
   </div>
   {feedback&&scene.overlay&&<>
    <div style={{position:'absolute',left:150,top:1000,width:740,height:2,background:identity.accent}}/>
    <Fit box={[150,1015,740,100]} role="overlay" size={44} min={30} family={identity.bodyFamily} color={identity.paper}>{scene.overlay[0]}</Fit>
    <Fit box={[150,1125,740,110]} role="overlay" size={38} min={28} family={identity.bodyFamily} color={identity.paper}>{scene.overlay[1]}</Fit>
   </>}
   <Fit box={[150,1255,740,105]} role="body" size={36} min={28} family={identity.bodyFamily} color={identity.muted}>{p.texts.footer}</Fit>
  </>}
  {gold&&<>
   <div style={{position:'absolute',left:370,top:450,width:340,height:340,borderRadius:'50%',background:colors.gold}}/>
   <div data-fep-dog style={{position:'absolute',left:420,top:500,width:240,height:240}}><Img src={staticFile(p.dogAsset)} style={{width:240,height:240,objectFit:'contain',filter:'sepia(1) saturate(2.4) hue-rotate(-8deg) brightness(1.08)'}}/></div>
   <Fit box={[150,900,780,280]} role="body" size={60} min={36} family={identity.bodyFamily} color={colors.goldLight}>{scene.display}</Fit>
  </>}
  {black&&<>
   <div data-fep-dog style={{position:'absolute',left:440,top:540,width:200,height:200}}><Img src={staticFile(p.dogAsset)} style={{width:200,height:200,objectFit:'contain'}}/></div>
   <Fit box={[150,850,780,130]} role="body" brandRole="domain" size={76} family={identity.bodyFamily} color={colors.white}>{p.domain}</Fit>
   <Fit box={[150,1010,780,110]} role="body" brandRole="slogan" size={54} min={32} nowrap family={identity.bodyFamily} color={colors.white}>{p.brandSlogan}</Fit>
  </>}
 </div>;
}
