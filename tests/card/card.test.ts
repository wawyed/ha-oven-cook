// @vitest-environment happy-dom
import { afterEach, describe, expect, it, vi } from 'vitest';
import type { OvenCookCard } from '../../src/card';
import { editorSchema, fromForm } from '../../src/editor';
import '../../src/index';
import type { Hass } from '../../src/types';

const iso = (secondsAgo: number) => new Date(Date.now() - secondsAgo * 1000).toISOString();

function oven(name: string, state = 'idle', extra: Record<string, unknown> = {}) {
  return {
    state,
    attributes: {
      oven_cook: true,
      plan: '',
      stage: 0,
      ends_at: null,
      changed_at: iso(60),
      power_entity: `sensor.${name}_power`,
      phase_entity: `sensor.${name}_phase`,
      stage_entity: `sensor.${name}_renamed_stage`,
      phase: 'off',
      phase_since: null,
      preheat_minutes: null,
      ...extra,
    },
  };
}

function fakeHass(states: Hass['states'], history: Record<string, [number, string][]> = {}) {
  const calls: unknown[][] = [];
  const queries: Record<string, unknown>[] = [];
  const hass: Hass = {
    states,
    callService: (...args: unknown[]) => void calls.push(args),
    callWS: async (msg: Record<string, unknown>) => {
      queries.push(msg);
      return Object.fromEntries(
        Object.entries(history).map(([id, rows]) => [
          id,
          rows.map(([ago, s]) => ({ s, lu: Date.now() / 1000 - ago })),
        ]),
      ) as never;
    },
  };
  return { hass, calls, queries };
}

async function mount(hass: Hass, config: Record<string, unknown> = {}) {
  const card = document.createElement('oven-cook-card') as OvenCookCard;
  card.setConfig({ type: 'custom:oven-cook-card', ...config });
  card.hass = hass;
  document.body.appendChild(card);
  await card.updateComplete;
  await new Promise((r) => setTimeout(r, 0));
  await card.updateComplete;
  return card;
}

const text = (card: OvenCookCard) => card.shadowRoot!.textContent!;
const button = (card: OvenCookCard, id: string) =>
  card.shadowRoot!.querySelector<HTMLElement>(`[data-btn="${id}"]`)!;
const pointer = (el: Element, type: string, x: number, y: number) =>
  el.dispatchEvent(
    new MouseEvent(type, { bubbles: true, composed: true, clientX: x, clientY: y, button: 0 }),
  );

afterEach(() => {
  document.body.innerHTML = '';
  vi.restoreAllMocks();
});

describe('card', () => {
  it('finds the only oven by itself and asks for its history, renamed entities included', async () => {
    const { hass, queries } = fakeHass({ 'sensor.oven_state': oven('oven') });
    const card = await mount(hass);
    expect(text(card)).toContain('Oven off');
    expect(queries[0].entity_ids).toEqual([
      'sensor.oven_power',
      'sensor.oven_state',
      'sensor.oven_renamed_stage',
      'sensor.oven_phase',
    ]);
  });
  it('asks for a choice with two ovens or none', async () => {
    const two = fakeHass({ 'sensor.a': oven('a'), 'sensor.b': oven('b') });
    expect(text(await mount(two.hass))).toContain('Choose an oven in the card settings');
    expect(text(await mount(fakeHass({}).hass))).toContain('Choose an oven in the card settings');
    expect(text(await mount(two.hass, { entity: 'sensor.b' }))).toContain('Oven off');
  });
  it('calls the action on the chosen oven, on release only', async () => {
    const { hass, calls } = fakeHass({ 'sensor.a': oven('a'), 'sensor.b': oven('b') });
    const card = await mount(hass, { entity: 'sensor.b' });
    const b = button(card, 'preset-20');
    pointer(b, 'pointerdown', 10, 10);
    expect(calls).toEqual([]);
    pointer(b, 'pointerup', 12, 11);
    expect(calls).toEqual([['oven_cook', 'set_plan', { plan: '20' }, { entity_id: 'sensor.b' }]]);
    pointer(b, 'pointerdown', 10, 10);
    pointer(b, 'pointerup', 10, 90); // a scroll
    expect(calls).toHaveLength(1);
  });
  it('shows the last cook beside the headline and sets the same plan again', async () => {
    const last_cook = { finished_at: iso(60), plan: '10+10', minutes: 23, kwh: 0.6 };
    const { hass, calls } = fakeHass({ 'sensor.oven_state': oven('oven', 'idle', { last_cook }) });
    const card = await mount(hass);
    expect(text(card)).toContain('Took 23 min · 0.6 kWh');
    expect(button(card, 'again').closest('.top')).not.toBeNull();
    expect(button(card, 'again').closest('.btns')).toBeNull();
    pointer(button(card, 'again'), 'pointerdown', 1, 1);
    pointer(button(card, 'again'), 'pointerup', 1, 1);
    expect(calls[0]).toEqual([
      'oven_cook',
      'set_plan',
      { plan: '10+10' },
      { entity_id: 'sensor.oven_state' },
    ]);
  });
  it('ignores a last cook it cannot read', async () => {
    const last_cook = { finished_at: 'x', plan: 'x', minutes: 1, kwh: null };
    const card = await mount(fakeHass({ 'sensor.oven_state': oven('oven', 'idle', { last_cook }) }).hass);
    expect(text(card)).toContain('Oven off');
    expect(button(card, 'again')).toBeNull();
  });
  it('a second tap straight after Continue does not skip the next stage', async () => {
    const stage = (n: number) =>
      oven('oven', 'cooking', { plan: '10+15', stage: n, ends_at: iso(-600), phase: 'preheated' });
    const { hass, calls } = fakeHass({ 'sensor.oven_state': stage(1) });
    const card = await mount(hass);
    const tap = async () => {
      pointer(button(card, 'next'), 'pointerdown', 1, 1);
      pointer(button(card, 'next'), 'pointerup', 1, 1);
      await card.updateComplete;
    };
    await tap();
    card.hass = { ...hass, states: { 'sensor.oven_state': stage(2) } };
    await card.updateComplete;
    await tap();
    expect(calls).toHaveLength(1);
    const later = Date.now() + 2001;
    vi.spyOn(Date, 'now').mockReturnValue(later);
    await tap();
    expect(calls[1]).toEqual(['oven_cook', 'finish_stage', { stage: 2 }, { entity_id: 'sensor.oven_state' }]);
  });
  it.each([
    ['dinner-in', oven('oven', 'planned', { plan: '30', phase: 'preheated' })],
    ['continue', oven('oven', 'turn_food', { plan: '10+15', stage: 1, phase: 'preheated' })],
    ['extend', oven('oven', 'done', { plan: '30', stage: 1, phase: 'preheated' })],
  ])('a double tap on %s does not end the stage it starts', async (first, before) => {
    const { hass, calls } = fakeHass({ 'sensor.oven_state': before });
    const card = await mount(hass);
    const tap = async (id: string) => {
      pointer(button(card, id), 'pointerdown', 1, 1);
      pointer(button(card, id), 'pointerup', 1, 1);
      await card.updateComplete;
    };
    await tap(first);
    const cooking = oven('oven', 'cooking', { plan: '10+15', stage: 1, ends_at: iso(-600) });
    card.hass = { ...hass, states: { 'sensor.oven_state': cooking } };
    await card.updateComplete;
    await tap('next');
    expect(calls).toHaveLength(1);
  });
  it.each([
    ['after a tap on Finish', true],
    ['as the timer ran out', false],
  ])('+5 min that has just appeared %s is not pressed', async (_when, tappedFinish) => {
    const cooking = oven('oven', 'cooking', { plan: '30', stage: 1, ends_at: iso(-1) });
    const { hass, calls } = fakeHass({ 'sensor.oven_state': cooking });
    const card = await mount(hass);
    const tap = async (id: string) => {
      pointer(button(card, id), 'pointerdown', 1, 1);
      pointer(button(card, id), 'pointerup', 1, 1);
      await card.updateComplete;
    };
    if (tappedFinish) await tap('next');
    const done = oven('oven', 'done', { plan: '30', stage: 1 });
    card.hass = { ...hass, states: { 'sensor.oven_state': done } };
    await card.updateComplete;
    const before = calls.length;
    await tap('extend');
    expect(calls).toHaveLength(before);
    const later = Date.now() + 2001;
    vi.spyOn(Date, 'now').mockReturnValue(later);
    await tap('extend');
    expect(calls).toHaveLength(before + 1);
  });
  it('repeated history rows of one state make one band', async () => {
    const state = oven('oven', 'cooking', { plan: '30', stage: 1, ends_at: iso(-1200), phase: 'preheated' });
    const { hass } = fakeHass(
      {
        'sensor.oven_state': state,
        'sensor.oven_power': { state: '0.4', attributes: { unit_of_measurement: 'kW' } },
      },
      {
        'sensor.oven_state': [
          [600, 'cooking'],
          [400, 'cooking'],
          [200, 'cooking'],
        ],
        'sensor.oven_renamed_stage': [[600, '1']],
        'sensor.oven_power': [[600, '2.4']],
      },
    );
    const card = await mount(hass);
    const labels = [...card.shadowRoot!.querySelectorAll('.graph text.gt')].map((t) => t.textContent);
    expect(labels).toEqual(['2.4 kW', '1']);
    expect(text(card)).toContain('Oven at 0.4 kW');
  });
  it('the custom editor opens and sends a plan', async () => {
    const { hass, calls } = fakeHass({ 'sensor.oven_state': oven('oven') });
    const card = await mount(hass);
    pointer(button(card, 'custom'), 'pointerdown', 1, 1);
    pointer(button(card, 'custom'), 'pointerup', 1, 1);
    await card.updateComplete;
    pointer(card.shadowRoot!.querySelector('[data-ed="confirm"]')!, 'pointerdown', 1, 1);
    expect(calls).toEqual([['oven_cook', 'set_plan', { plan: '20' }, { entity_id: 'sensor.oven_state' }]]);
  });
  describe('custom editor buttons', () => {
    const open = async (plan: string) => {
      const { hass, calls } = fakeHass({ 'sensor.oven_state': oven('oven', 'planned', { plan }) });
      const card = await mount(hass);
      pointer(button(card, 'change'), 'pointerdown', 1, 1);
      pointer(button(card, 'change'), 'pointerup', 1, 1);
      await card.updateComplete;
      const ed = (id: string) => card.shadowRoot!.querySelector(`[data-ed="${id}"]`)!;
      const press = async (id: string, ms = 0) => {
        vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout', 'setInterval', 'clearInterval'] });
        pointer(ed(id), 'pointerdown', 1, 1);
        vi.advanceTimersByTime(ms);
        pointer(card.shadowRoot!.querySelector('.tot')!, 'pointerup', 1, 1);
        vi.useRealTimers();
        await card.updateComplete;
      };
      const sent = () => {
        pointer(ed('confirm'), 'pointerdown', 1, 1);
        return (calls[0][2] as { plan: string }).plan;
      };
      return { press, sent };
    };
    it('a tap changes a stage by one minute', async () => {
      const { press, sent } = await open('20+10');
      await press('inc:0');
      await press('dec:1');
      expect(sent()).toBe('21+9');
    });
    it('holding goes on in fives', async () => {
      const { press, sent } = await open('20');
      await press('inc:0', 450 + 140 * 2);
      expect(sent()).toBe('30');
    });
    it('holding minus stops at one minute and keeps the stage', async () => {
      const { press, sent } = await open('10+10');
      await press('dec:0', 5000);
      expect(sent()).toBe('1+10');
    });
    it('a tap at one minute removes the stage, and holding on leaves the next one alone', async () => {
      const { press, sent } = await open('1+10');
      await press('dec:0', 5000);
      expect(sent()).toBe('10');
    });
    it('the only stage stays at one minute', async () => {
      const { press, sent } = await open('1');
      await press('dec:0');
      expect(sent()).toBe('1');
    });
  });
  it('is listed in the card picker and takes the full width', () => {
    const w = window as unknown as { customCards: { type: string }[] };
    expect(w.customCards.map((c) => c.type)).toContain('oven-cook-card');
    expect((document.createElement('oven-cook-card') as OvenCookCard).getGridOptions().columns).toBe(12);
  });
});

describe('editor', () => {
  it('offers only ovens', () => {
    const { hass } = fakeHass({ 'sensor.a': oven('a'), 'sensor.other': { state: '1', attributes: {} } });
    const [entity] = editorSchema(hass);
    expect(entity.selector).toEqual({ entity: { include_entities: ['sensor.a'] } });
  });
  it('clearing a field removes its key, and other keys survive', () => {
    const previous = {
      type: 'custom:oven-cook-card',
      entity: 'sensor.a',
      history_minutes: 60,
      grid_options: { columns: 6 },
    };
    expect(fromForm({ entity: '', history_minutes: undefined }, previous)).toEqual({
      type: 'custom:oven-cook-card',
      grid_options: { columns: 6 },
    });
  });
});
