"""All-frame localized readback; no frame sampling, audio shifting or speed compensation."""
import hashlib
import itertools
import json
import sys
from pathlib import Path
import exam_situations_i18n as ex
from exam_situations_media import duration, pcm, waveform_metrics, _inside, _hit

ESSAY = 'Some people argue that students should be free to choose every subject, because motivation grows when learners follow their interests. Others believe that certain subjects, such as mathematics and a first language, must remain compulsory, since they give everyone a shared foundation. In my opinion, a balanced system works best: a small core of compulsory subjects, combined with genuine choice in the rest of the timetable.'
STATIC = {
 'ielts': {'Your answer','Some people believe that students should choose all their school subjects. Others think that certain subjects should be compulsory.','Discuss both views and give your own opinion.','Some people think that young people should work for a year before starting university. Do the advantages of this outweigh the disadvantages?','Students should choose their subjects because it is more interest.'},
 'goethe-b2': {'Forum · Lernen mit digitalen Werkzeugen','Sie schreiben einen Forumsbeitrag zum Thema „Lernen mit digitalen Werkzeugen“.','1. Äußern Sie Ihre Meinung.','2. Nennen Sie Gründe für die Nutzung digitaler Werkzeuge.','3. Beschreiben Sie andere Möglichkeiten des Lernens.','4. Nennen Sie Vorteile dieser Möglichkeiten.','digitale Werkzeuge sind hilfreich','digitale Werkzeuge hilfreich sind','Ein gute Lernplan → Ein guter Lernplan','weil ich möchte besser Deutsch sprechen → weil ich besser Deutsch sprechen möchte','72%'},
 'toefl': {'Interview question','What helps you stay motivated when learning something difficult? Explain your answer with an example.','Describe a time when practising with another person helped you improve a skill.','“I stay motivated when I break a difficult goal into small steps. For example, when I learned to swim, I practised a little every day.”','78%'}
}


def allowed_tasks(video):
    t=video['timeline']['texts']; labels=t['labels']
    allowed=set(STATIC[video['exam']]) | set(labels.values()) | {t[k] for k in ('cta','slogan','domain','practice_label')}
    if video['exam']=='ielts':
        allowed.add(labels['four_criteria']+' · '+t['practice_label'])
        allowed.update('⏱ '+x for x in ('40:00','34:10','27:45','21:30'))
        allowed.update(str(x)+'/250 '+labels['words_unit'] for x in (0,87,164,251))
    elif video['exam']=='goethe-b2':
        options=[('digitale Werkzeuge sind hilfreich','digitale Werkzeuge hilfreich sind'),('Ein gute Lernplan','Ein guter Lernplan'),('weil ich möchte besser Deutsch sprechen','weil ich besser Deutsch sprechen möchte')]
        allowed.update('Ich finde, dass %s. %s ist wichtig. Ich lerne jeden Tag, %s.'%parts for parts in itertools.product(*options))
    else: allowed.update('● '+labels[k] for k in ('recording','continuing'))
    return allowed


def check_frame(row, frame, video):
    import math,re
    t=video['timeline']; exam=video['exam']; records=row.get('records');codes=[]
    if not isinstance(records,list) or not any(r.get('kind')=='text' for r in records): return ['exi_layout_empty']
    regions={'title':ex.TITLE_REGION,'task':t['task_region'],'caption':t['caption_region']}
    for r in records:
        if any(type(r.get(k)) not in (int,float) or not math.isfinite(r[k]) for k in ('left','right','top','bottom')): return ['exi_layout_bounds_missing']
        if not _inside(r,ex.SAFE): codes.append('exi_unsafe_bounds')
        elif r.get('role') not in regions or not _inside(r,regions[r['role']]): codes.append('exi_region_violation')
    texts=[r for r in records if r.get('kind')=='text'];objects=[r for r in records if r.get('kind')=='object']
    if any(_hit(a,b) for a in texts for b in objects): codes.append('exi_text_object_overlap')
    if any(_hit(a,b) for i,a in enumerate(texts) for b in texts[i+1:]): codes.append('exi_text_overlap')
    strings=[r.get('text','') for r in texts]; allowed=allowed_tasks(video)
    title = {'ielts':'IELTS Writing Task 2','goethe-b2':'Goethe B2','toefl':t['texts']['labels'].get('title_main')}[exam]
    title_sub='Take an Interview' if exam=='toefl' else t['texts']['labels']['title_sub']
    subtitle=next((s for s in t['subtitles'] if s['start_ms']<=frame*1000/30<s['end_ms']),None)
    for r in texts:
        s=r['text']; role=r['role']
        if role=='task' and s not in allowed and not (exam=='ielts' and bool(s) and ESSAY.startswith(s)):
            codes.append('exi_unverified_claim_or_text')
        elif role=='title' and s not in {title,title_sub}: codes.append('exi_title_text_invalid')
        elif role=='caption' and (not subtitle or s!=subtitle['text']): codes.append('exi_caption_text_invalid')
    if re.search(r'\d+\s?%', '\n'.join(strings)) and t['texts']['practice_label'] not in strings:
        codes.append('exi_percentage_without_practice_label')
    o=t['outro']
    if frame<o['gold_start_frame']:
        if title not in [r['text'] for r in texts if r['role']=='title']: codes.append('exi_exam_title_missing')
        if subtitle and subtitle['text'] not in [r['text'] for r in texts if r['role']=='caption']: codes.append('exi_caption_missing')
    elif frame<o['black_start_frame']:
        if t['texts']['cta'] not in strings: codes.append('exi_gold_cta_missing')
        if any(r['role']=='caption' and r['text']==t['texts']['cta'] for r in texts): codes.append('exi_cta_in_caption_band')
        if subtitle and subtitle['text']!=t['texts']['cta'] and subtitle['text'] not in [r['text'] for r in texts if r['role']=='caption']: codes.append('exi_caption_missing')
    elif not {t['texts']['domain'],t['texts']['slogan']} <= set(strings): codes.append('exi_outro_missing')
    return codes


def verify_layout(path,video):
    if Path(path).is_symlink(): raise ValueError('exi_unsafe_layout')
    rows=[json.loads(line) for line in Path(path).read_text().splitlines()];lens=video['timeline']['sceneFrames']
    if len(rows)!=sum(lens): raise ValueError('exi_layout_frames_missing')
    offset=scene=0
    for frame,row in enumerate(rows):
        while frame>=offset+lens[scene]: offset+=lens[scene];scene+=1
        if row.get('frame')!=frame or row.get('exam')!=video['exam'] or row.get('language')!=video['language'] or row.get('scene')!=scene: raise ValueError('exi_layout_frame_mismatch')
        codes=check_frame(row,frame,video)
        if codes: raise ValueError(codes[0])
    return {'frames':len(rows),'all_frames_checked':True,'layout_sha256':hashlib.sha256(Path(path).read_bytes()).hexdigest()}


def verify(output,audio,layout,video):
    reference=pcm(audio);actual=pcm(output);t=video['timeline']
    if abs(len(actual)/48-t['duration_ms'])>100 or len(actual)-len(reference)<48000*2.9: raise ValueError('exi_full_audio_hold_required')
    return {'waveform':waveform_metrics(reference,actual),'layout':verify_layout(layout,video),'tight_cut':False,'original_audio_sha256':hashlib.sha256(Path(audio).read_bytes()).hexdigest()}


if __name__=='__main__':
    if sys.argv[1]=='duration': print(json.dumps(duration(sys.argv[2])))
    elif sys.argv[1]=='verify': print(json.dumps(verify(sys.argv[2],sys.argv[3],sys.argv[4],json.loads(Path(sys.argv[5]).read_text())['video'])))
    else: raise SystemExit(2)
