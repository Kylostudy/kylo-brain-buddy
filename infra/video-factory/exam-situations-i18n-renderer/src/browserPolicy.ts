import type {MasterProps} from './theme';
const staticTasks: Record<string,string[]> = {"ielts": ["Discuss both views and give your own opinion.", "Some people believe that students should choose all their school subjects. Others think that certain subjects should be compulsory.", "Some people think that young people should work for a year before starting university. Do the advantages of this outweigh the disadvantages?", "Students should choose their subjects because it is more interest.", "Your answer"], "goethe-b2": ["1. Äußern Sie Ihre Meinung.", "2. Nennen Sie Gründe für die Nutzung digitaler Werkzeuge.", "3. Beschreiben Sie andere Möglichkeiten des Lernens.", "4. Nennen Sie Vorteile dieser Möglichkeiten.", "72%", "Ein gute Lernplan → Ein guter Lernplan", "Forum · Lernen mit digitalen Werkzeugen", "Sie schreiben einen Forumsbeitrag zum Thema „Lernen mit digitalen Werkzeugen“.", "digitale Werkzeuge hilfreich sind", "digitale Werkzeuge sind hilfreich", "weil ich möchte besser Deutsch sprechen → weil ich besser Deutsch sprechen möchte"], "toefl": ["78%", "Describe a time when practising with another person helped you improve a skill.", "Interview question", "What helps you stay motivated when learning something difficult? Explain your answer with an example.", "“I stay motivated when I break a difficult goal into small steps. For example, when I learned to swim, I practised a little every day.”"]};
const essay = "Some people argue that students should be free to choose every subject, because motivation grows when learners follow their interests. Others believe that certain subjects, such as mathematics and a first language, must remain compulsory, since they give everyone a shared foundation. In my opinion, a balanced system works best: a small core of compulsory subjects, combined with genuine choice in the rest of the timetable.";
export function checkTexts(records: {role?:string; text:string}[], p:MasterProps, frame:number) {
 const t=p.texts, labels=t.labels, allowed=new Set([...staticTasks[p.exam] ?? [], ...Object.values(labels),t.cta,t.slogan,t.domain,t.practice_label]);
 if(p.exam==='ielts') {
  allowed.add(`${labels['four_criteria']} · ${t.practice_label}`);
  ['40:00','34:10','27:45','21:30'].forEach(s=>allowed.add('⏱ '+s));
  [0,87,164,251].forEach(n=>allowed.add(`${n}/250 ${labels['words_unit']}`));
 } else if(p.exam==='goethe-b2') {
  for(const a of ['digitale Werkzeuge sind hilfreich','digitale Werkzeuge hilfreich sind'])
   for(const b of ['Ein gute Lernplan','Ein guter Lernplan'])
    for(const c of ['weil ich möchte besser Deutsch sprechen','weil ich besser Deutsch sprechen möchte']) allowed.add(`Ich finde, dass ${a}. ${b} ist wichtig. Ich lerne jeden Tag, ${c}.`);
 } else ['recording','continuing'].forEach(k=>allowed.add('● '+labels[k]));
 const sub=p.subtitles.find(s=>s.start_ms<=frame*1000/30 && frame*1000/30<s.end_ms);
 for(const r of records) {
  if(r.role==='task' && !allowed.has(r.text) && !(p.exam==='ielts' && r.text.length>0 && essay.startsWith(r.text)))throw new Error('exi_unverified_claim_or_text');
  if(r.role==='caption' && (!sub || r.text!==sub.text))throw new Error('exi_caption_text_invalid');
 }
 if(records.some(r=>/\d+\s?%/.test(r.text)) && !records.some(r=>r.text===t.practice_label))throw new Error('exi_percentage_without_practice_label');
}
