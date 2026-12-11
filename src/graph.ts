import { ACCENT, esc } from './ring';
import type { Sample, StageSample, StateSample } from './types';

const STAGE_KIND: Record<string, 'stage' | 'turn' | 'done'> = {
  cooking: 'stage',
  turn_food: 'turn',
  done: 'done',
};
const BAND_ACCENT = {
  heating: 'heat',
  preheated: 'ready',
  stage: 'cook',
  turn: 'heat',
  done: 'done',
} as const;

export interface Band {
  kind: 'heating' | 'preheated' | 'stage' | 'turn' | 'done';
  label: string | null;
  from: number;
  to: number;
}

interface Heating {
  from: number;
  confirmed: boolean;
  ready: number | null;
  end: number;
}

/** One entry per heating run in the phase sensor's history. A run that never reached preheating is dropped. */
function heatingRuns(phases: StateSample[], to: number): Heating[] {
  const runs: Heating[] = [];
  let open: Heating | null = null;
  const close = (t: number) => {
    if (open?.confirmed) runs.push({ ...open, end: t });
    open = null;
  };
  for (const { t, state } of phases) {
    if (state === 'off') close(t);
    else if (state === 'starting' || state === 'preheating' || state === 'preheated') {
      open ??= { from: t, confirmed: false, ready: null, end: to };
      if (state !== 'starting') open.confirmed = true;
      if (state === 'preheated') open.ready ??= t;
    }
  }
  close(to);
  return runs;
}

/**
 * Bands for the graph, in time order, inside [from, to] and never overlapping. Heating / preheated come from
 * the phase sensor's history; stage / turn / done from the cook state's, a stage labelled with its number.
 */
export function bands(
  phases: StateSample[],
  states: StateSample[],
  stages: StageSample[],
  from: number,
  to: number,
): Band[] {
  const cook: Band[] = [];
  states.forEach((st, k) => {
    const kind = STAGE_KIND[st.state];
    if (!kind) return;
    const end = k + 1 < states.length ? states[k + 1].t : to;
    let label: string | null = null;
    if (kind === 'stage') {
      const mid = (st.t + end) / 2;
      const rec = stages.filter((g) => g.t <= mid).pop();
      label = rec ? String(rec.stage) : null;
    }
    cook.push({ kind, label, from: st.t, to: end });
  });
  const out: Band[] = [];
  heatingRuns(phases, to).forEach((s) => {
    const firstCook = cook
      .map((c) => c.from)
      .filter((t) => t >= s.from)
      .sort((a, b) => a - b)[0];
    const end = firstCook === undefined ? s.end : Math.min(s.end, firstCook);
    const heatEnd = Math.min(s.ready ?? end, end);
    out.push({ kind: 'heating', label: null, from: s.from, to: heatEnd });
    if (s.ready !== null) out.push({ kind: 'preheated', label: null, from: s.ready, to: end });
  });
  return out
    .concat(cook)
    .map((b) => ({ ...b, from: Math.max(b.from, from), to: Math.min(b.to, to) }))
    .filter((b) => b.from < b.to)
    .sort((a, b) => a.from - b.from);
}

/**
 * SVG "points" strings for the power line, one per unbroken run. Readings are change points, so each value
 * is held (a step) until the next reading, and the last one is held to the window end.
 */
export function trace(
  power: Sample[],
  from: number,
  to: number,
  width: number,
  height: number,
  maxW: number,
): string[] {
  const X = (t: number) => ((t - from) / (to - from)) * width;
  const Y = (w: number) => height - Math.min(1, Math.max(0, w / maxW)) * height;
  const num = (n: number) => String(+n.toFixed(1));
  const pt = (t: number, w: number | null) => `${num(X(t))},${num(Y(w ?? 0))}`;
  const runs: string[][] = [];
  let run: string[] | null = null;
  let last: Sample | null = null; // last reading seen, null after a gap
  const close = (t: number) => {
    if (run && last) {
      run.push(pt(t, last.w));
    }
    run = null;
  };
  for (const p of power) {
    if (p.t > to) break;
    const hasValue: boolean = p.w !== null;
    if (p.t < from) {
      last = hasValue ? p : null;
      continue;
    }
    if (!hasValue) {
      close(p.t);
      last = null;
      continue;
    }
    if (!run) {
      run = [];
      runs.push(run);
      if (last && p.t > from) run.push(pt(from, last.w), pt(p.t, last.w));
    } else {
      run.push(pt(p.t, last!.w));
    }
    run.push(pt(p.t, p.w));
    last = p;
  }
  if (!run && last && runs.length === 0) {
    run = [pt(from, last.w)];
    runs.push(run);
  }
  close(to);
  return runs.map((r) => r.join(' '));
}

const BAND_NAME = {
  heating: 'Heating',
  preheated: 'Preheated',
  turn: 'Turn the food',
  done: 'Done',
} as const;

/** What the graph shows at time t: the power reading held at that moment (null before the first) and the band name. */
export function probe(
  power: Sample[],
  bs: Band[],
  t: number,
): { t: number; w: number | null; label: string | null } {
  let w: number | null = null;
  for (const p of power) {
    if (p.t > t) break;
    w = p.w;
  }
  const b = bs.find((x) => t >= x.from && t < x.to);
  const label = !b
    ? null
    : b.kind === 'stage'
      ? b.label
        ? `Stage ${b.label}`
        : 'Cooking'
      : BAND_NAME[b.kind];
  return { t, w, label };
}

/** The power graph: phase bands, the trace coloured inside each band, stage labels and a kW scale line. */
export function graphSvg(
  power: Sample[],
  phases: StateSample[],
  states: StateSample[],
  stages: StageSample[],
  from: number,
  to: number,
  uid: string,
  hover: number | null = null,
): string {
  const W = 300;
  const H = 56;
  const maxW = Math.max(2400, ...power.filter((p) => p.t >= from && p.w !== null).map((p) => p.w as number));
  const bs = bands(phases, states, stages, from, to);
  const X = (t: number) => ((t - from) / (to - from)) * W;
  const runs = trace(power, from, to, W, H, maxW);
  const lines = (stroke: string) =>
    runs
      .map(
        (r) =>
          `<polyline points="${r}" fill="none" stroke="${stroke}" stroke-width="1.8" stroke-linejoin="round"/>`,
      )
      .join('');
  let h = `<svg class="graph" viewBox="0 0 ${W} 70" width="100%" role="img" aria-label="Oven power over the last ${Math.round((to - from) / 60000)} minutes">`;
  h += `<defs><pattern id="${uid}h" width="5" height="5" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="5" height="5" fill="${ACCENT.heat}" fill-opacity=".10"/><line x1="0" y1="0" x2="0" y2="5" stroke="${ACCENT.heat}" stroke-width="2" stroke-opacity=".5"/></pattern>`;
  bs.forEach((b, k) => {
    h += `<clipPath id="${uid}c${k}"><rect x="${X(b.from).toFixed(1)}" y="0" width="${(X(b.to) - X(b.from)).toFixed(1)}" height="${H}"/></clipPath>`;
  });
  h += '</defs>';
  bs.forEach((b) => {
    const x = X(b.from).toFixed(1);
    const w = (X(b.to) - X(b.from)).toFixed(1);
    h +=
      b.kind === 'turn'
        ? `<rect x="${x}" y="0" width="${w}" height="${H}" fill="url(#${uid}h)"/>`
        : `<rect x="${x}" y="0" width="${w}" height="${H}" fill="${ACCENT[BAND_ACCENT[b.kind]]}" fill-opacity=".14"/>`;
  });
  h += `<line x1="0" y1="${H + 0.5}" x2="${W}" y2="${H + 0.5}" stroke="var(--oc-track)"/>`;
  h += `<line x1="0" y1="0.5" x2="${W}" y2="0.5" stroke="var(--oc-track)" stroke-dasharray="2 3"/>`;
  h += `<text x="2" y="9" class="gt">${(maxW / 1000).toFixed(1)} kW</text>`;
  h += lines('var(--secondary-text-color)');
  bs.forEach((b, k) => {
    h += `<g clip-path="url(#${uid}c${k})">${lines(ACCENT[BAND_ACCENT[b.kind]])}</g>`;
  });
  bs.forEach((b) => {
    const label = b.kind === 'heating' ? 'heating' : b.kind === 'stage' ? b.label : null;
    if (!label || X(b.to) - X(b.from) <= 12) return;
    const half = String(label).length * 2.6 + 1; // keep a label inside the graph when its band touches an edge
    const x = Math.min(W - half, Math.max(half, (X(b.from) + X(b.to)) / 2));
    h += `<text x="${x.toFixed(1)}" y="67" text-anchor="middle" class="gt">${esc(label)}</text>`;
  });
  if (hover !== null) {
    const t = from + hover * (to - from);
    const pr = probe(power, bs, t);
    const x = (hover * W).toFixed(1);
    const clock = new Date(t).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
    const text = [clock, pr.w === null ? 'no reading' : `${Math.round(pr.w)} W`, pr.label]
      .filter(Boolean)
      .join(' · ');
    const bw = text.length * 4.6 + 8;
    const bx = Math.min(W - bw, Math.max(0, hover * W - bw / 2));
    h += `<line x1="${x}" y1="0" x2="${x}" y2="${H}" stroke="var(--primary-text-color)" stroke-opacity=".5" stroke-dasharray="2 2"/>`;
    if (pr.w !== null)
      h += `<circle cx="${x}" cy="${(H - Math.min(1, Math.max(0, pr.w / maxW)) * H).toFixed(1)}" r="2.6" fill="var(--primary-text-color)"/>`;
    h += `<rect x="${bx.toFixed(1)}" y="11" width="${bw.toFixed(1)}" height="14" rx="4" fill="var(--card-background-color, #fff)" stroke="var(--oc-track)"/>`;
    h += `<text x="${(bx + bw / 2).toFixed(1)}" y="21" text-anchor="middle" class="gt gp">${esc(text)}</text>`;
  }
  return `${h}</svg>`;
}
