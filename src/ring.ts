import { sum } from './view';
import type { Accent, Ring } from './types';

export const ACCENT: Record<Accent, string> = {
  heat: '#f28c1b',
  ready: '#2fa866',
  cook: '#2f8be0',
  done: '#e5484d',
};
export const esc = (s: unknown) =>
  String(s).replace(
    /[&<>"]/g,
    (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c] as string,
  );
const polar = (r: number, deg: number) => {
  const a = ((deg - 90) * Math.PI) / 180;
  return [60 + r * Math.cos(a), 60 + r * Math.sin(a)];
};
const arcPath = (r: number, a0: number, a1: number) => {
  const [x0, y0] = polar(r, a0);
  const [x1, y1] = polar(r, a1);
  return `M${x0.toFixed(2)} ${y0.toFixed(2)}A${r} ${r} 0 ${a1 - a0 > 180 ? 1 : 0} 1 ${x1.toFixed(2)} ${y1.toFixed(2)}`;
};

/** One arc per stage (18 degree gaps), or a sweeping arc while the oven heats. */
export function ringSvg(ring: Ring, accent: Accent): string {
  const col = ACCENT[accent];
  const track = (d: string) =>
    `<path d="${d}" fill="none" stroke="var(--oc-track)" stroke-width="9" stroke-linecap="round"/>`;
  const fill = (d: string, op?: string) =>
    `<path d="${d}" fill="none" stroke="${col}"${op ? ` stroke-opacity="${op}"` : ''} stroke-width="9" stroke-linecap="round"/>`;
  let h = '<svg class="ring" viewBox="0 0 120 120" width="112" height="112" aria-hidden="true">';
  if (ring.mode === 'sweep') {
    h += `<circle cx="60" cy="60" r="50" fill="none" stroke="var(--oc-track)" stroke-width="9"/>`;
    h += `<g class="spin">${fill(arcPath(50, 0, 95))}</g>`;
  } else {
    const n = ring.stages.length;
    const gap = n > 1 ? 18 : 0;
    const avail = (n > 1 ? 360 : 359.9) - gap * n;
    const total = sum(ring.stages);
    let a = gap / 2;
    ring.stages.forEach((m, k) => {
      const span = (avail * m) / total;
      const a0 = a + 2;
      const a1 = a + span - 2;
      a += span + gap;
      h += track(arcPath(50, a0, a1));
      if (ring.mode === 'outline') h += fill(arcPath(50, a0, a1), '.55');
      else if (ring.fills[k] > 0) h += fill(arcPath(50, a0, a0 + (a1 - a0) * ring.fills[k]));
    });
  }
  const clock = /^\d+:\d\d$/.test(ring.text);
  const size = clock ? (ring.text.length > 4 ? 24 : 27) : 20;
  h += `<text x="60" y="${ring.sub ? 64 : 68}" text-anchor="middle" font-size="${size}" font-weight="300" class="rt">${esc(ring.text)}</text>`;
  if (ring.sub)
    h += `<text x="60" y="82" text-anchor="middle" font-size="10" class="rs">${esc(ring.sub)}</text>`;
  return `${h}</svg>`;
}

/* The card rebuilds itself every second, which restarts CSS animations; a negative delay taken from the clock resumes them. */
export const SPIN_MS = 2400;
export const PULSE_MS = 1600;
export const animSync = (now: number) =>
  `--oc-spin-at:-${now % SPIN_MS}ms;--oc-pulse-at:-${now % PULSE_MS}ms`;
