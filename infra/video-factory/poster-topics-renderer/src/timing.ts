export function sceneAt(frame:number,lens:number[]){
 if(![3,4,5].includes(lens.length)||lens.some(n=>!Number.isSafeInteger(n)||n<=0))throw new Error('pt_invalid_scene_frames');
 let start=0;for(let i=0;i<lens.length;i++){const n=lens[i]!;if(frame<start+n)return{index:i,local:frame-start,length:n,start};start+=n;}
 throw new Error('pt_frame_outside_video');
}
export const prog=(local:number,a:number,b:number)=>Math.max(0,Math.min(1,(local-a)/Math.max(1,b-a)));
