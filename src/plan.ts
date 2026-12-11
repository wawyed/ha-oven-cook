export const MIN_STAGE = 5;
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

/** [10, 15, 5] -> "10 + 15 + 5 min". */
export function formatPlan(stages: number[]): string {
  return `${stages.join(' + ')} min`;
}
