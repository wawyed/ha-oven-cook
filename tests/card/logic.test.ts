import { describe, expect, test } from 'vitest';
import { validate } from '../../src/config';
import { bands, probe, trace, graphSvg } from '../../src/graph';
import { formatPlan, parsePlan, stepMinutes } from '../../src/plan';
import { animSync, ringSvg } from '../../src/ring';
import { editorConfirm, view, type ViewInput } from '../../src/view';
import { tapOk } from '../../src/tap';

describe('plan text', () => {
  test('parses plus, comma and spaces', () => {
    expect(parsePlan('10+10')).toEqual([10, 10]);
    expect(parsePlan('10,10,5')).toEqual([10, 10, 5]);
    expect(parsePlan(' 10 + 15 ')).toEqual([10, 15]);
    expect(parsePlan('10+15+5')).toEqual([10, 15, 5]);
  });
  test('rejects malformed text, silly lengths and a sixth stage', () => {
    for (const text of ['10++10', '', '   ', 'abc', '10+', '+10'])
      expect(() => parsePlan(text)).toThrow(/plan/i);
    for (const text of ['0', '181']) expect(() => parsePlan(text)).toThrow(/1 to 180/);
    expect(parsePlan('1+4')).toEqual([1, 4]);
    expect(() => parsePlan('5+5+5+5+5+5')).toThrow(/five stages/);
  });
  test('a tap moves by one minute, a hold by fives', () => {
    const run = (from: number, dir: 1 | -1, held: boolean, n: number) => {
      const seen = [from];
      while (seen.length <= n) seen.push(stepMinutes(seen[seen.length - 1], dir, held));
      return seen.slice(1);
    };
    expect(run(20, 1, false, 3)).toEqual([21, 22, 23]);
    expect(run(20, -1, false, 2)).toEqual([19, 18]);
    expect(run(21, 1, true, 3)).toEqual([25, 30, 35]);
    expect(run(19, -1, true, 3)).toEqual([15, 10, 5]);
    expect(run(5, -1, true, 6)).toEqual([4, 3, 2, 1, 1, 1]);
    expect(run(1, 1, true, 5)).toEqual([2, 3, 4, 5, 10]);
    expect(run(178, 1, true, 2)).toEqual([180, 180]);
    expect(run(180, 1, false, 1)).toEqual([180]);
  });
  test('formats for display', () => {
    expect(formatPlan([30])).toBe('30 min');
    expect(formatPlan([10, 15, 5])).toBe('10 + 15 + 5 min');
  });
});

const NOW = Date.UTC(2026, 11, 9, 19, 0, 0);
const ago = (sec: number) => NOW - sec * 1000;
const ahead = (sec: number) => NOW + sec * 1000;
const V = (o: Partial<ViewInput>) =>
  view({
    phase: 'off',
    cookState: 'idle',
    plan: [],
    stage: 0,
    timerEndsAt: null,
    waitingSince: null,
    preheatSince: null,
    power: null,
    estimate: null,
    now: NOW,
    ...o,
  });
const labels = (v: ReturnType<typeof V>) => v.buttons.map((b) => b.label);
const btn = (v: ReturnType<typeof V>, label: string) => v.buttons.find((b) => b.label === label)!;
const PRESETS = ['20', '30', '45', '10+10', '15+15', 'Custom…'];
const hhmm = (ms: number) => new Date(ms).toTimeString().slice(0, 5);

describe('view', () => {
  test('oven just on', () => {
    const v = V({ phase: 'starting', preheatSince: ago(80), power: 2400 });
    expect([v.headline, v.lines, v.ring.mode, v.ring.text, v.accent]).toEqual([
      'Oven on',
      ["Confirming it's heating…"],
      'sweep',
      '1:20',
      'heat',
    ]);
  });
  test('preheating shows time so far, power and the presets', () => {
    const v = V({ phase: 'preheating', preheatSince: ago(492), power: 2400 });
    expect(v.headline).toBe('Preheating');
    expect(v.lines).toEqual(['Heating for 8 min', 'Oven at 2.4 kW']);
    expect(v.ring.text).toBe('8:12');
    expect(labels(v)).toEqual(PRESETS);
    expect(btn(v, '10+10').call).toEqual({ service: 'oven_cook.set_plan', data: { plan: '10+10' } });
    expect(btn(v, 'Custom…').edit).toBe(true);
  });
  test('preheating counts down from the estimate', () => {
    expect(V({ phase: 'preheating', preheatSince: ago(180), power: 2400, estimate: 7.7 }).lines).toEqual([
      'Ready in about 5 min',
      'Oven at 2.4 kW',
    ]);
    expect(V({ phase: 'preheating', preheatSince: ago(540), power: 2400, estimate: 7.7 }).lines[0]).toBe(
      'Ready soon',
    );
  });
  test('a plan set while preheating', () => {
    const v = V({
      phase: 'preheating',
      cookState: 'planned',
      plan: [10, 15, 5],
      preheatSince: ago(492),
      power: 2400,
    });
    expect(v.lines).toContain('Plan: 10 + 15 + 5 min');
    expect(labels(v)).toEqual(['Change', 'Clear']);
    expect(btn(v, 'Clear').call).toEqual({ service: 'oven_cook.clear' });
  });
  test('planned and preheated offers Dinner in', () => {
    const v = V({
      phase: 'preheated',
      cookState: 'planned',
      plan: [10, 15, 5],
      preheatSince: ago(240),
      power: 100,
    });
    expect([v.headline, v.accent, v.ring.mode, v.ring.text]).toEqual([
      'Preheated',
      'ready',
      'outline',
      'Ready',
    ]);
    expect(v.lines).toEqual(['Ready 4 min ago', 'Plan: 10 + 15 + 5 min']);
    expect(labels(v)).toEqual(['Dinner in (30 min)', 'Change']);
    expect(btn(v, 'Dinner in (30 min)').call).toEqual({ service: 'oven_cook.start' });
  });
  test('cooking stage 2 of 3', () => {
    const endsAt = ahead(570);
    const v = V({
      phase: 'preheated',
      cookState: 'cooking',
      plan: [10, 15, 5],
      stage: 2,
      timerEndsAt: endsAt,
      power: 400,
    });
    expect([v.headline, v.accent, v.ring.text, v.ring.sub, v.warning]).toEqual([
      'Cooking, stage 2 of 3',
      'cook',
      '9:30',
      'left',
      null,
    ]);
    expect(v.ring.fills[0]).toBe(1);
    expect(v.ring.fills[1]).toBeCloseTo(1 - 9.5 / 15);
    expect(v.ring.fills[2]).toBe(0);
    expect(v.lines).toEqual([`Done at ${hhmm(endsAt + 300000)}`, 'Oven at 0.4 kW']);
    expect(btn(v, '+5 min').call).toEqual({ service: 'oven_cook.extend', data: { minutes: 5 } });
  });
  test('oven off shows the last cook', () => {
    const now = new Date(2026, 11, 12, 18, 0).getTime();
    const at = (d: number, kwh: number | null = 0.6) =>
      V({ now, lastCook: { at: new Date(2026, 11, d, 16, 22).getTime(), plan: [10, 10], minutes: 23, kwh } });
    expect(at(12).lines).toEqual(['Last cook today 16:22', 'Plan 10 + 10 min', 'Took 23 min · 0.6 kWh']);
    expect(at(11).lines[0]).toBe('Last cook yesterday 16:22');
    expect(at(10).lines[0]).toBe('Last cook 10 Dec 16:22');
    expect(at(12, null).lines[2]).toBe('Took 23 min');
    expect(at(12, 1).lines[2]).toBe('Took 23 min · 1.0 kWh');
    expect(btn(at(12), 'Cook again')).toMatchObject({
      top: true,
      call: { service: 'oven_cook.set_plan', data: { plan: '10+10' } },
    });
    expect(labels(at(12))).toEqual(['Cook again', ...PRESETS]);
  });
  test('the last cook shows only with the oven off and nothing planned', () => {
    const lastCook = { at: NOW, plan: [20], minutes: 20, kwh: null };
    for (const o of [
      { phase: 'starting' as const, preheatSince: ago(30) },
      { phase: 'preheating' as const, preheatSince: ago(300) },
      { phase: 'preheated' as const, preheatSince: ago(300) },
      { cookState: 'planned' as const, plan: [20] },
      { cookState: 'done' as const, plan: [20], stage: 1 },
    ])
      expect(labels(V({ ...o, lastCook }))).not.toContain('Cook again');
  });
  test('cooking can end the stage early', () => {
    const at = (stage: number) =>
      V({ cookState: 'cooking', plan: [10, 15], stage, timerEndsAt: ahead(60), phase: 'preheated' });
    expect(labels(at(1))).toEqual(['Continue', '+5 min', 'Cancel']);
    expect(labels(at(2))).toEqual(['Finish', '+5 min', 'Cancel']);
    expect(btn(at(2), 'Finish').call).toEqual({ service: 'oven_cook.finish_stage', data: { stage: 2 } });
  });
  test('one stage, and extended past its length', () => {
    const v = V({
      phase: 'preheated',
      cookState: 'cooking',
      plan: [10],
      stage: 1,
      timerEndsAt: ahead(900),
      power: 400,
    });
    expect([v.headline, v.ring.stages, v.ring.fills[0]]).toEqual(['Cooking', [10], 0]);
  });
  test('turn the food waits for a tap', () => {
    const v = V({
      phase: 'preheated',
      cookState: 'turn_food',
      plan: [10, 15, 5],
      stage: 1,
      waitingSince: ago(80),
      power: 100,
    });
    expect([v.headline, v.pulse, v.ring.text, v.ring.sub]).toEqual([
      'Turn the food',
      true,
      '1:20',
      'waiting',
    ]);
    expect(v.lines).toEqual(['Stage 1 of 3 is done', 'Next: stage 2, 15 min']);
    expect(btn(v, 'Continue').call).toEqual({ service: 'oven_cook.continue' });
  });
  test('done', () => {
    const v = V({
      phase: 'preheated',
      cookState: 'done',
      plan: [10, 15, 5],
      stage: 3,
      waitingSince: ago(120),
      power: 0,
    });
    expect(v.lines).toEqual(['Ready 2 min ago', 'Oven still on at 0.0 kW']);
    expect(labels(v)).toEqual(['+5 min', 'Dismiss']);
    expect(btn(v, 'Dismiss').call).toEqual({ service: 'oven_cook.dismiss' });
  });
  test('oven off during a stage warns; off and idle offers presets', () => {
    const v = V({
      phase: 'off',
      cookState: 'cooking',
      plan: [30],
      stage: 1,
      timerEndsAt: ahead(600),
      power: 34,
    });
    expect([v.warning, v.ring.text]).toEqual(['Oven is off, timer still running', '10:00']);
    expect(labels(V({}))).toEqual(PRESETS);
  });
  test('editor confirm, with plans joined by plus', () => {
    expect(editorConfirm('preheated', [10, 15, 5])).toEqual({
      label: 'Start now',
      call: { service: 'oven_cook.start', data: { plan: '10+15+5' } },
    });
    expect(editorConfirm('preheating', [5, 5])).toEqual({
      label: 'Set',
      call: { service: 'oven_cook.set_plan', data: { plan: '5+5' } },
    });
  });
});

const BASE = Date.UTC(2026, 11, 9, 18, 0, 0);
const min = (m: number) => BASE + m * 60000;
const H = (rows: [number, string][]) => rows.map(([m, state]) => ({ t: min(m), state }));
const stagesAt = (rows: [number, number][]) => rows.map(([m, stage]) => ({ t: min(m), stage }));
const brief = (bs: ReturnType<typeof bands>) =>
  bs.map(
    (b) => `${b.kind}${b.label ? ':' + b.label : ''}@${(b.from - BASE) / 60000}-${(b.to - BASE) / 60000}`,
  );
const PHASES = H([
  [0, 'off'],
  [1, 'starting'],
  [4, 'preheating'],
  [14, 'preheated'],
  [50, 'off'],
]);
const STATES = H([
  [0, 'idle'],
  [5, 'planned'],
  [17, 'cooking'],
  [27, 'turn_food'],
  [29, 'cooking'],
  [39, 'done'],
  [50, 'idle'],
]);
const STAGES = stagesAt([
  [0, 0],
  [17, 1],
  [29, 2],
]);

describe('graph', () => {
  test('a full evening', () => {
    expect(brief(bands(PHASES, STATES, STAGES, min(0), min(45)))).toEqual([
      'heating@1-14',
      'preheated@14-17',
      'stage:1@17-27',
      'turn@27-29',
      'stage:2@29-39',
      'done@39-45',
    ]);
  });
  test('no cook yet: preheated runs to the window end', () => {
    expect(brief(bands(PHASES, [], [], min(0), min(20)))).toEqual(['heating@1-14', 'preheated@14-20']);
  });
  test('bands stay inside the window', () => {
    const bs = bands(PHASES, STATES, STAGES, min(10), min(45));
    expect(bs[0]).toMatchObject({ kind: 'heating', from: min(10) });
    bs.forEach((b, k) => {
      expect(b.from >= min(10) && b.to <= min(45) && b.from < b.to).toBe(true);
      if (k) expect(bs[k - 1].to <= b.from).toBe(true);
    });
  });
  test('a run that goes back to off never counts as heating', () => {
    expect(
      bands(
        H([
          [0, 'off'],
          [1, 'starting'],
          [3, 'off'],
        ]),
        [],
        [],
        min(0),
        min(10),
      ),
    ).toEqual([]);
  });
  test('unavailable phase readings are ignored; a window opening mid-preheat still draws', () => {
    const p = H([
      [0, 'preheating'],
      [2, 'unavailable'],
      [4, 'preheating'],
      [6, 'preheated'],
    ]);
    expect(brief(bands(p, [], [], min(0), min(10)))).toEqual(['heating@0-6', 'preheated@6-10']);
  });
  const S = (rows: [number, number | null][]) => rows.map(([m, w]) => ({ t: min(m), w }));
  test('trace: steps, gaps, clamping and carry-over', () => {
    expect(
      trace(
        S([
          [0, 0],
          [5, 100],
        ]),
        min(0),
        min(10),
        100,
        50,
        100,
      ),
    ).toEqual(['0,50 50,50 50,0 100,0']);
    expect(
      trace(
        S([
          [0, 100],
          [2, null],
          [4, 100],
        ]),
        min(0),
        min(10),
        100,
        50,
        100,
      ),
    ).toHaveLength(2);
    expect(trace(S([[0, 5000]]), min(0), min(10), 100, 50, 2400)).toEqual(['0,0 100,0']);
    expect(
      trace(
        S([
          [0, 100],
          [7, 0],
        ]),
        min(5),
        min(10),
        100,
        50,
        100,
      ),
    ).toEqual(['0,0 40,0 40,50 100,50']);
  });
  test('the svg names the window and labels heating and stages', () => {
    const svg = graphSvg(
      S([
        [0, 0],
        [1, 2400],
      ]),
      PHASES,
      STATES,
      STAGES,
      min(0),
      min(45),
      'u',
    );
    expect(svg).toContain('Oven power over the last 45 minutes');
    expect(svg).toContain('>heating<');
    expect(ringSvg({ mode: 'sweep', stages: [1], fills: [0], text: '1:20', sub: null }, 'heat')).toContain(
      'class="spin"',
    );
  });
});

describe('config and small rules', () => {
  test('defaults, and overrides are kept', () => {
    expect(validate({})).toEqual({ history_minutes: 90 });
    expect(
      validate({ type: 'custom:oven-cook-card', entity: 'sensor.oven_state', history_minutes: 60 }),
    ).toEqual({
      entity: 'sensor.oven_state',
      history_minutes: 60,
    });
  });
  test('bad values are rejected', () => {
    expect(() => validate({ entity: 5 })).toThrow(/entity/);
    expect(() => validate({ entity: 'oven' })).toThrow(/entity/);
    expect(() => validate({ history_minutes: 2 })).toThrow(/history_minutes/);
  });
  test('a tap counts only when released on the same button without moving', () => {
    expect(tapOk({ id: 'cancel', x: 100, y: 200 }, { id: 'cancel', x: 103, y: 204 })).toBe(true);
    expect(tapOk({ id: 'cancel', x: 100, y: 200 }, { id: 'cancel', x: 100, y: 260 })).toBe(false);
    expect(tapOk({ id: 'cancel', x: 100, y: 200 }, { id: 'plus5', x: 100, y: 200 })).toBe(false);
    expect(tapOk(null, { id: 'cancel', x: 1, y: 1 })).toBe(false);
  });
  test('animations carry on across redraws', () => {
    expect(animSync(48000)).toBe('--oc-spin-at:-0ms;--oc-pulse-at:-0ms');
    expect(animSync(49000)).toBe('--oc-spin-at:-1000ms;--oc-pulse-at:-1000ms');
    expect(animSync(50500)).toBe('--oc-spin-at:-100ms;--oc-pulse-at:-900ms');
  });
});

describe('graph hover probe', () => {
  test('gives the held power reading and the band name at a moment', () => {
    const bs = bands(PHASES, STATES, STAGES, min(0), min(45));
    const heat = bs.find((b) => b.kind === 'heating')!;
    const r = probe(
      [
        { t: min(0), w: 0 },
        { t: heat.from, w: 2400 },
      ],
      bs,
      (heat.from + heat.to) / 2,
    );
    expect(r.label).toBe('Heating');
    expect(r.w).toBe(2400);
    const stage = bs.find((b) => b.kind === 'stage')!;
    expect(probe([], bs, stage.from + 1).label).toBe(`Stage ${stage.label}`);
  });
  test('no reading before the first, no label outside every band', () => {
    const r = probe([{ t: min(5), w: 100 }], [], min(1));
    expect(r).toEqual({ t: min(1), w: null, label: null });
  });
  test('the graph draws the probe only while hovered', () => {
    const g = (hover: number | null) =>
      graphSvg([{ t: min(0), w: 100 }], PHASES, STATES, STAGES, min(0), min(45), 'u', hover);
    expect(g(null)).not.toContain('gp');
    expect(g(0.5)).toContain('class="gt gp"');
  });
});
