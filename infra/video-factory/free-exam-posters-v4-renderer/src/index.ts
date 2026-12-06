// VPS-only fixed adapter for checksum-pinned poster clips. No narration generation or publication.
import fs from 'node:fs';import path from 'node:path';import {createHash} from 'node:crypto';import {fileURLToPath} from 'node:url';import {execFileSync} from 'node:child_process';
import {bundle} from '@remotion/bundler';import {renderMedia,selectComposition} from '@remotion/renderer';import {stageVerified} from './files';import {stack,type MasterProps} from './theme';
async function main(){
 if(fs.lstatSync('/request.json').isSymbolicLink()||fs.statSync('/request.json').size>4*1024*1024)throw new Error('fep_request_too_large');
 const req=JSON.parse(fs.readFileSync('/request.json','utf8')),v=req.video,stage='/tmp/stage';
 for(const s of v.scenes){stageVerified(s.audio,req.manifest.files);stageVerified(s.alignment,req.manifest.files);}
 execFileSync('python3',['-c','import json,sys;sys.path.insert(0,"/app/validation");from free_exam_posters_v4 import validate_request;validate_request(json.load(open("/request.json")),stage="/tmp/stage")'],{stdio:'pipe'});
 const logo=fs.readFileSync('/app/public/kylo-dog.png');if(createHash('sha256').update(logo).digest('hex')!=='cf92d631602ae73b26d2f7ea7a5d05447d8bac0a66d4099289879d37c330f064')throw new Error('fep_logo_checksum');
 fs.cpSync('/app/public/fonts',path.join(stage,'fonts'),{recursive:true});fs.mkdirSync(path.join(stage,'brand'),{recursive:true});fs.writeFileSync(path.join(stage,'brand/kylo-dog.png'),logo,{flag:'wx'});
 for(const s of v.scenes){const measured=JSON.parse(execFileSync('python3',['/app/validation/free_exam_posters_v4_media.py','duration',path.join(stage,s.audio)],{encoding:'utf8'}));if(Math.abs(measured.seconds-s.audio_duration_seconds)>.002||measured.seconds>s.frames/30+.002)throw new Error('fep_audio_duration');}
 const contract=JSON.parse(fs.readFileSync('/app/validation/free-exam-posters-v4-contract.json','utf8'));
 if(v.video_id===contract.reused_trial.video_id)throw new Error('fep_reused_trial_not_rendered');
 const ident=contract.identities[v.poster_identity];if(!ident||v.poster_identity!==v.language||ident.direction!==v.direction)throw new Error('fep_identity_missing');
 const identity={...ident.colors,titleFamily:stack(ident.title_fonts),bodyFamily:stack(ident.body_fonts)};
 const frames=v.frames,sceneFrames=v.scenes.map((s:any)=>s.frames);
 const props:MasterProps={video_id:v.video_id,language:v.language,direction:v.direction,exam:v.exam,opening_display_name:v.opening_display_name,scenes:v.scenes,sceneFrames,dogAsset:'brand/kylo-dog.png',domain:'kylo.study',brandSlogan:v.brand_slogan,identity};
 const serveUrl=await bundle({entryPoint:fileURLToPath(new URL('./entry.tsx',import.meta.url)),outDir:'/tmp/bundle',publicDir:stage});
 const options={serveUrl,browserExecutable:'/usr/bin/chromium',chromeMode:'chrome-for-testing' as const,inputProps:props as unknown as Record<string,unknown>};
 const composition=await selectComposition({...options,id:'FreeExamPosters'});const records=new Map<number,unknown>();
 await renderMedia({...options,composition,concurrency:1,codec:'h264',pixelFormat:'yuv420p',muted:true,crf:18,x264Preset:'medium',outputLocation:'/tmp/silent.mp4',onBrowserLog:log=>{const marker='FEP_LAYOUT ',i=log.text.indexOf(marker);if(i>=0){const r=JSON.parse(log.text.slice(i+marker.length));records.set(r.frame,r);}}});
 if(composition.durationInFrames!==frames||records.size!==frames||Array.from({length:frames},(_,i)=>i).some(i=>!records.has(i)))throw new Error('fep_layout_frames_missing');
 fs.writeFileSync('/work/layout.jsonl',[...records.entries()].sort((a,b)=>a[0]-b[0]).map(([,r])=>JSON.stringify(r)).join('\n')+'\n',{flag:'wx'});
 execFileSync('python3',['-c',`import sys;sys.path.insert(0,'/app/validation');from pathlib import Path;from free_exam_posters_v4_media import audio_graph;v=__import__('json').load(open('/request.json'))['video'];audio_graph([Path('/tmp/stage')/s['audio'] for s in v['scenes']],[s['frames'] for s in v['scenes']],Path('/tmp/reference.s16le'))`],{stdio:'pipe'});
 const inputs=v.scenes.flatMap((s:any)=>['-i',path.join(stage,s.audio)]);const labels=v.scenes.map((_:any,i:number)=>`[a${i}]`);
 const filters=v.scenes.map((s:any,i:number)=>`[${i+1}:a:0]apad=whole_dur=${(s.frames/30).toFixed(12)}[a${i}]`).concat(`${labels.join('')}concat=n=${labels.length}:v=0:a=1,apad=whole_dur=${(frames/30).toFixed(12)}[out]`);
 execFileSync('ffmpeg',['-nostdin','-v','error','-n','-i','/tmp/silent.mp4',...inputs,'-map','0:v:0','-filter_complex',filters.join(';'),'-map','[out]','-c:v','copy','-c:a','aac','-b:a','256k','-ar','48000','-movflags','+faststart','/work/output.mp4']);
 execFileSync('python3',['/app/validation/free_exam_posters_v4_media.py','verify','/work/output.mp4','/request.json','/work/layout.jsonl',stage],{stdio:'pipe'});
}
main().catch(e=>{console.error(e instanceof Error?e.stack:String(e));process.exit(1);});
