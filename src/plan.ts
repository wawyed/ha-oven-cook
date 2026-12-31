export const MIN_STAGE = 1;
export const MAX_STAGE = 180;
export const MAX_STAGES = 5;

/** "10+10", "10,10,5" or "30" -> minutes per stage. Throws a plain Error with a readable message. */
export function parsePlan(text: unknown): number[] {
  const parts = String(text ?? '')
    .trim()
    .split(/\s*[+,]\s*/);
  if (!parts.every((p) => /^\d+$/.test(p))) {
    throw new Error('Plan not understood: use minutes such as 30 or 10+10');
  }
  const stages = parts.map(Number);
  if (stages.length > MAX_STAGES) throw new Error('A plan has at most five stages');
  if (stages.some((m) => m < MIN_STAGE || m > MAX_STAGE)) {
    throw new Error(`Each stage must be ${MIN_STAGE} to ${MAX_STAGE} minutes`);
  }
  return stages;
}

/** The next stage length: one minute for a tap; while held, the next multiple of 5 (single minutes under 5). */
export function stepMinutes(minutes: number, dir: 1 | -1, held: boolean): number {
  let next = minutes + dir;
  if (held && dir > 0 && minutes >= 5) next = (Math.floor(minutes / 5) + 1) * 5;
  if (held && dir < 0 && minutes > 5) next = (Math.ceil(minutes / 5) - 1) * 5;
  return Math.min(MAX_STAGE, Math.max(MIN_STAGE, next));
}

/** [10, 15, 5] -> "10 + 15 + 5 min". */
export function formatPlan(stages: number[]): string {
  return `${stages.join(' + ')} min`;
}
