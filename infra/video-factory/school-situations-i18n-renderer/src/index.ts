// VPS-only fixed adapter: inert checksum-pinned inputs of one language, isolated renderer, full unchanged narration.
import fs from 'node:fs';
import path from 'node:path';
import {createHash} from 'node:crypto';
import {fileURLToPath} from 'node:url';
import {execFileSync} from 'node:child_process';
import {bundle} from '@remotion/bundler';
import {renderMedia, selectComposition} from '@remotion/renderer';
import {stageVerified} from './files';
import type {MasterProps, Shots} from './theme';

async function main() {
  if (fs.lstatSync('/request.json').isSymbolicLink() || fs.statSync('/request.json').size > 1024 * 1024) throw new Error('sci_request_too_large');
  const req = JSON.parse(fs.readFileSync('/request.json', 'utf8'));
  const v = req.video, lang: string = v.language, stage = '/tmp/stage';
  const keys = {vo:`audio/${lang}/narration-mp3`, alignment:`timing/${lang}/alignment-json`, timeline:`timing/${lang}/timeline-json`, translations:`text/${lang}/translations-json`};
  for (const key of Object.values(keys)) stageVerified(key, req.manifest.files);
  // Python contract decides acceptance, including every rule of the staged timeline.
  execFileSync('python3', ['-c', 'import json,sys;sys.path.insert(0,"/app/validation");from school_situations_i18n import validate_request;validate_request(json.load(open("/request.json")),stage="/tmp/stage")'], {stdio:'pipe'});
  const t = JSON.parse(fs.readFileSync(path.join(stage, keys.timeline), 'utf8'));
  const tr = JSON.parse(fs.readFileSync(path.join(stage, keys.translations), 'utf8'));
  const approved = JSON.parse(fs.readFileSync('/app/validation/school-situations-i18n-approved.json', 'utf8'));
  const logo = fs.readFileSync('/app/public/kylo-dog.png');
  if (createHash('sha256').update(logo).digest('hex') !== approved.dog_sha256) throw new Error('sci_logo_checksum');
  fs.mkdirSync(path.join(stage, 'brand'), {recursive:true});
  fs.writeFileSync(path.join(stage, 'brand/kylo-dog.png'), logo, {flag:'wx'});
  // Only this language's checksum-pinned crops of its own real Kylo screens are staged.
  const shots: Shots = {};
  const groups: Record<string, string[]> = {};
  fs.mkdirSync(path.join(stage, 'screens'), {recursive:true});
  for (const s of approved.screens[v.topic][lang]) {
    const bytes = fs.readFileSync(path.join('/app/public', s.asset));
    if (createHash('sha256').update(bytes).digest('hex') !== s.sha256) throw new Error('sci_screen_checksum');
    fs.writeFileSync(path.join(stage, 'screens', `${v.topic}-${s.id}.png`), bytes, {flag:'wx'});
    shots[`${v.topic}-${s.id}`] = [s.width, s.height, s.source_text_px];
    (groups[s.group] ??= []).push(`${v.topic}-${s.id}`);
  }
  const audio = path.join(stage, keys.vo);
  const measured = JSON.parse(execFileSync('python3', ['/app/validation/school_situations_i18n_media.py', 'duration', audio], {encoding:'utf8'}));
  const frames = t.sceneFrames.reduce((a: number, b: number) => a + b, 0);
  if (Math.abs(measured.seconds - t.audio_duration_seconds) > .002 || t.outro.black_start_frame / 30 < measured.seconds + .9 || frames !== t.outro.end_frame) throw new Error('sci_full_audio_hold_required');
  const scene0 = tr.topics[v.topic].scenes[0];
  const props: MasterProps = {topic:v.topic, language:lang, direction:t.direction, sceneFrames:t.sceneFrames, goldStart:t.outro.gold_start_frame, blackStart:t.outro.black_start_frame,
    dogAsset:'brand/kylo-dog.png', subtitles:t.subtitles, title:[scene0[0].display, scene0[1].display], cta:t.texts.cta, topicQuestion:t.texts.topic_question, domain:t.texts.domain, shots, groups};
  const serveUrl = await bundle({entryPoint:fileURLToPath(new URL('./entry.tsx', import.meta.url)), outDir:'/tmp/bundle', publicDir:stage});
  const options = {serveUrl, browserExecutable:'/usr/bin/chromium', chromeMode:'chrome-for-testing' as const, inputProps:props as unknown as Record<string, unknown>};
  const composition = await selectComposition({...options, id:'SchoolSituationsI18n'});
  const records = new Map<number, unknown>();
  await renderMedia({...options, composition, concurrency:1, codec:'h264', pixelFormat:'yuv420p', muted:true, crf:18, x264Preset:'medium', outputLocation:'/tmp/silent.mp4',
    onBrowserLog:log => {const marker = 'SCHOOL_LAYOUT ', i = log.text.indexOf(marker); if (i >= 0) {const r = JSON.parse(log.text.slice(i + marker.length)); records.set(r.frame, r);}}});
  if (composition.durationInFrames !== frames || records.size !== frames || Array.from({length:frames}, (_, i) => i).some(i => !records.has(i))) throw new Error('sci_layout_frames_missing');
  fs.writeFileSync('/work/layout.jsonl', [...records.entries()].sort((a, b) => a[0] - b[0]).map(([, r]) => JSON.stringify(r)).join('\n') + '\n', {flag:'wx'});
  // No -shortest, trim, time stretch, tempo or sample-rate change: silence is padded after speech only.
  execFileSync('ffmpeg', ['-nostdin', '-v', 'error', '-n', '-i', '/tmp/silent.mp4', '-i', audio,
    '-map', '0:v:0', '-map', '1:a:0', '-c:v', 'copy', '-af', `apad=whole_dur=${frames / 30}`,
    '-c:a', 'aac', '-b:a', '256k', '-ar', '48000', '-movflags', '+faststart', '/work/output.mp4']);
  execFileSync('python3', ['/app/validation/school_situations_i18n_media.py', 'verify', '/work/output.mp4', audio, '/work/layout.jsonl', '/request.json', stage], {stdio:'pipe'});
}
main().catch(e => {console.error(e instanceof Error ? e.stack : String(e)); process.exit(1);});
