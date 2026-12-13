import { formatPlan } from './plan';
import type { Button, Call, CookState, LastCook, Phase, Ring, View } from './types';

export interface ViewInput {
  phase: Phase;
  cookState: CookState;
  plan: number[];
  stage: number;
  timerEndsAt: number | null;
  waitingSince: number | null;
  preheatSince: number | null;
  power: number | null;
  estimate: number | null;
  lastCook?: LastCook | null;
  now: number;
}

export const sum = (a: number[]) => a.reduce((x, y) => x + y, 0);
const PRESETS = ['20', '30', '45', '10+10', '15+15'];
const call = (service: string, data?: Record<string, unknown>): Call =>
  data ? { service, data } : { service };
const kw = (w: number | null) => (w === null ? null : `${(w / 1000).toFixed(1)} kW`);
const mmss = (ms: number) => {
  const s = Math.max(0, Math.round(ms / 1000));
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`;
};
const hhmm = (ms: number) => {
  const d = new Date(ms);
  return `${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`;
};
const minutesSince = (now: number, t: number | null) =>
  t === null ? 0 : Math.max(0, Math.floor((now - t) / 60000));
const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
const day = (ms: number, now: number) => {
  const d = new Date(ms);
  const y = new Date(now);
  if (d.toDateString() === y.toDateString()) return 'today';
  y.setDate(y.getDate() - 1); // the calendar day before, also across a clock change
  if (d.toDateString() === y.toDateString()) return 'yesterday';
  return `${d.getDate()} ${MONTHS[d.getMonth()]}`;
};
const presetButtons = (): Button[] =>
  PRESETS.map((plan): Button => ({
    id: `preset-${plan}`,
    label: plan,
    call: call('oven_cook.set_plan', { plan }),
  })).concat([{ id: 'custom', label: 'Custom…', edit: true }]);
const oven = (i: ViewInput, still: boolean): string[] => {
  const p = kw(i.power);
  return p === null ? [] : [`${still ? 'Oven still on at' : 'Oven at'} ${p}`];
};

export function view(i: ViewInput): View {
  const plan = i.plan || [];
  const out: View = {
    headline: '',
    lines: [],
    accent: 'heat',
    pulse: false,
    warning: null,
    buttons: [],
    ring: { mode: 'fill', stages: [1], fills: [0], text: '–', sub: null },
  };
  const fillRing = (fills: number[], text: string, sub: string | null): Ring => ({
    mode: 'fill',
    stages: plan.length ? plan : [1],
    fills,
    text,
    sub,
  });

  if (i.cookState === 'cooking') {
    const left = Math.max(0, (i.timerEndsAt || i.now) - i.now);
    const stageMs = (plan[i.stage - 1] || 0) * 60000;
    const fills = plan.map((_m, k) =>
      k + 1 < i.stage
        ? 1
        : k + 1 === i.stage
          ? Math.min(1, Math.max(0, stageMs ? 1 - left / stageMs : 0))
          : 0,
    );
    out.headline = plan.length > 1 ? `Cooking, stage ${i.stage} of ${plan.length}` : 'Cooking';
    out.accent = 'cook';
    out.ring = fillRing(fills, mmss(left), 'left');
    out.lines = [
      `Done at ${hhmm((i.timerEndsAt || i.now) + sum(plan.slice(i.stage)) * 60000)}`,
      ...oven(i, false),
    ];
    out.warning = i.phase === 'off' ? 'Oven is off, timer still running' : null;
    out.buttons = [
      {
        id: 'next',
        label: i.stage < plan.length ? 'Continue' : 'Finish',
        call: call('oven_cook.finish_stage', { stage: i.stage }),
      },
      { id: 'extend', label: '+5 min', call: call('oven_cook.extend', { minutes: 5 }) },
      { id: 'cancel', label: 'Cancel', call: call('oven_cook.clear') },
    ];
  } else if (i.cookState === 'turn_food') {
    out.headline = 'Turn the food';
    out.pulse = true;
    out.ring = fillRing(
      plan.map((_m, k) => (k < i.stage ? 1 : 0)),
      mmss(i.now - (i.waitingSince || i.now)),
      'waiting',
    );
    out.lines = [
      `Stage ${i.stage} of ${plan.length} is done`,
      `Next: stage ${i.stage + 1}, ${plan[i.stage]} min`,
    ];
    out.buttons = [
      { id: 'continue', label: 'Continue', primary: true, call: call('oven_cook.continue') },
      { id: 'cancel', label: 'Cancel', call: call('oven_cook.clear') },
    ];
  } else if (i.cookState === 'done') {
    const n = minutesSince(i.now, i.waitingSince);
    out.headline = "Dinner's ready";
    out.accent = 'done';
    out.ring = fillRing(
      plan.map(() => 1),
      'Done',
      null,
    );
    out.lines = [
      n < 1 ? 'Ready just now' : `Ready ${n} min ago`,
      ...(i.phase === 'off' ? ['Oven is off'] : oven(i, true)),
    ];
    out.buttons = [
      { id: 'extend', label: '+5 min', call: call('oven_cook.extend', { minutes: 5 }) },
      { id: 'dismiss', label: 'Dismiss', call: call('oven_cook.dismiss') },
    ];
  } else {
    const planned = i.cookState === 'planned' && plan.length > 0;
    const n = minutesSince(i.now, i.preheatSince);
    if (i.phase === 'starting') {
      out.headline = 'Oven on';
      out.lines = ["Confirming it's heating…"];
      out.ring = {
        mode: 'sweep',
        stages: [1],
        fills: [0],
        text: mmss(i.now - (i.preheatSince || i.now)),
        sub: null,
      };
    } else if (i.phase === 'preheating') {
      out.headline = 'Preheating';
      // With a preheat estimate (minutes) say how long is left; without one, how long it has been heating.
      const left =
        i.estimate !== null && i.estimate > 0
          ? i.estimate * 60000 - (i.now - (i.preheatSince || i.now))
          : null;
      const when =
        left === null
          ? n < 1
            ? 'Heating for less than a minute'
            : `Heating for ${n} min`
          : left > 30000
            ? `Ready in about ${Math.ceil(left / 60000)} min`
            : 'Ready soon';
      out.lines = [when, ...oven(i, false)];
      out.ring = {
        mode: 'sweep',
        stages: [1],
        fills: [0],
        text: mmss(i.now - (i.preheatSince || i.now)),
        sub: null,
      };
    } else if (i.phase === 'preheated') {
      out.headline = 'Preheated';
      out.accent = 'ready';
      out.lines = [n < 1 ? 'Ready just now' : `Ready ${n} min ago`];
      out.ring = planned
        ? { mode: 'outline', stages: plan, fills: plan.map(() => 0), text: 'Ready', sub: null }
        : { mode: 'fill', stages: [1], fills: [1], text: 'Ready', sub: null };
    } else {
      out.headline = 'Oven off';
      out.ring = { mode: 'fill', stages: [1], fills: [0], text: '–', sub: null };
    }
    if (planned) {
      out.lines.push(`Plan: ${formatPlan(plan)}`);
      out.buttons =
        i.phase === 'preheated'
          ? [
              {
                id: 'dinner-in',
                label: `Dinner in (${sum(plan)} min)`,
                primary: true,
                call: call('oven_cook.start'),
              },
              { id: 'change', label: 'Change', edit: true },
            ]
          : [
              { id: 'change', label: 'Change', edit: true },
              { id: 'clear', label: 'Clear', call: call('oven_cook.clear') },
            ];
    } else {
      out.buttons = presetButtons();
      const last = i.phase === 'off' ? i.lastCook : null;
      if (last) {
        const used = last.kwh === null ? '' : ` · ${last.kwh.toFixed(1)} kWh`;
        out.lines = [
          `Last cook ${day(last.at, i.now)} ${hhmm(last.at)}`,
          `Plan ${formatPlan(last.plan)}`,
          `Took ${last.minutes} min${used}`,
        ];
        const again = call('oven_cook.set_plan', { plan: last.plan.join('+') });
        out.buttons.unshift({ id: 'again', label: 'Cook again', top: true, call: again });
      }
    }
  }
  return out;
}

/** The Custom editor's confirm button: Start now once preheated, otherwise Set. */
export function editorConfirm(phase: Phase, plan: number[]): { label: string; call: Call } {
  const data = { plan: plan.join('+') }; // not commas: HA templates turn "5,5" into a tuple
  return phase === 'preheated'
    ? { label: 'Start now', call: call('oven_cook.start', data) }
    : { label: 'Set', call: call('oven_cook.set_plan', data) };
}
