export function sceneAt(frame: number, lens: number[]) {
  if (lens.length !== 4 || lens.some(n => !Number.isSafeInteger(n) || n <= 0)) throw new Error('school_invalid_scene_frames');
  let start = 0;
  for (let i = 0; i < lens.length; i++) {
    const n = lens[i] as number;
    if (frame < start + n) return {index: i, local: frame - start, length: n, start};
    start += n;
  }
  throw new Error('school_frame_outside_video');
}
// 0..1 progress between two local frames, clamped.
export const prog = (local: number, a: number, b: number) => Math.max(0, Math.min(1, (local - a) / Math.max(1, b - a)));
// Pronunciation spellings never appear on screen.
export function displayText(text: string) {
  return text.replaceAll('Kájló', 'Kylo').replaceAll('zéhá', 'ZH').replaceAll('Lopitál', "L'Hospital");
}
