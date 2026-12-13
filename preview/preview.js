/* Fake hass for the preview page: each scenario is the oven sensor's attributes plus power, state and phase history. */
customElements.define(
  'ha-card',
  class extends HTMLElement {
    constructor() {
      super();
      this.attachShadow({ mode: 'open' }).innerHTML =
        '<style>:host{display:block;background:var(--card-background-color);border-radius:12px}</style><slot></slot>';
    }
  },
);
const NOW = Date.now();
const ago = (m) => NOW - m * 60000;
const iso = (ms) => new Date(ms).toISOString();
// power change points, oldest first, as [minutes ago, watts]
const cycles = (from, to) => {
  const o = [];
  for (let m = from; m > to; m -= 3.7) {
    o.push([m, 2400], [m - 1.2, 100]);
  }
  return o;
};

const SCENARIOS = [
  {
    cap: '1. Preheating, no plan: presets',
    cook: 'idle',
    plan: '',
    stage: 0,
    power: [
      [40, 0],
      [8.2, 2400],
    ],
  },
  {
    cap: '2. Custom editor, still heating',
    cook: 'idle',
    plan: '10+15+5',
    stage: 0,
    power: [
      [40, 0],
      [8.2, 2400],
    ],
    editor: true,
  },
  {
    cap: '3. Preheated, plan set',
    cook: 'planned',
    plan: '10+15+5',
    stage: 0,
    power: [
      [40, 0],
      [12.2, 2400],
      [4, 100],
    ],
    states: [[10, 'planned']],
  },
  {
    cap: '4. Cooking, stage 2 of 3',
    cook: 'cooking',
    plan: '10+15+5',
    stage: 2,
    ends: ago(-9.5),
    power: [[45, 0], [34, 2400], [20, 100], ...cycles(17, 0)],
    states: [
      [30, 'planned'],
      [17.5, 'cooking'],
      [7.5, 'turn_food'],
      [5.5, 'cooking'],
    ],
    stages: [
      [17.5, 1],
      [5.5, 2],
    ],
  },
  {
    cap: '5. Turn the food',
    cook: 'turn_food',
    plan: '10+15+5',
    stage: 1,
    power: [[45, 0], [34, 2400], [20, 100], ...cycles(11, 1.4)],
    states: [
      [30, 'planned'],
      [11.3, 'cooking'],
      [1.33, 'turn_food'],
    ],
    stages: [[11.3, 1]],
  },
  {
    cap: '6. Done',
    cook: 'done',
    plan: '10+15+5',
    stage: 3,
    power: [[60, 0], [50, 2400], [35, 100], ...cycles(32, 2)],
    states: [
      [45, 'planned'],
      [30, 'cooking'],
      [20, 'turn_food'],
      [18, 'cooking'],
      [2, 'done'],
    ],
    stages: [
      [30, 1],
      [18, 2],
    ],
  },
];

SCENARIOS.push({
  cap: '7. Oven off, after a cook',
  cook: 'idle',
  plan: '',
  stage: 0,
  power: [[60, 0], [50, 2400], [35, 100], ...cycles(32, 8), [7, 0]],
  states: [
    [32, 'cooking'],
    [20, 'turn_food'],
    [19, 'cooking'],
    [8, 'done'],
    [2, 'idle'],
  ],
  stages: [
    [32, 1],
    [19, 2],
  ],
  lastCook: { finished_at: iso(ago(8)), plan: '10+10', minutes: 23, kwh: 0.6 },
});

// the phase sensor's history for each scenario, as [minutes ago, phase]
const PHASES = [
  [
    [40, 'off'],
    [8.2, 'starting'],
    [5.2, 'preheating'],
  ],
  [
    [40, 'off'],
    [8.2, 'starting'],
    [5.2, 'preheating'],
  ],
  [
    [40, 'off'],
    [12.2, 'starting'],
    [9.2, 'preheating'],
    [4, 'preheated'],
  ],
  [
    [45, 'off'],
    [34, 'starting'],
    [31, 'preheating'],
    [20, 'preheated'],
  ],
  [
    [45, 'off'],
    [34, 'starting'],
    [31, 'preheating'],
    [20, 'preheated'],
  ],
  [
    [60, 'off'],
    [50, 'starting'],
    [47, 'preheating'],
    [35, 'preheated'],
  ],
  [
    [60, 'off'],
    [50, 'starting'],
    [47, 'preheating'],
    [35, 'preheated'],
    [7, 'off'],
  ],
];

function makeHass(sc) {
  const calls = [];
  const phases = PHASES[SCENARIOS.indexOf(sc)];
  const [since, phase] = phases[phases.length - 1];
  const runStart = (phases.find(([, p]) => p === 'starting') || [null])[0];
  const states = {
    'sensor.oven_power': {
      state: String(sc.power[sc.power.length - 1][1]),
      attributes: { unit_of_measurement: 'W' },
    },
    'sensor.oven_state': {
      state: sc.cook,
      attributes: {
        oven_cook: true,
        plan: sc.plan,
        stage: sc.stage,
        ends_at: sc.ends ? iso(sc.ends) : null,
        changed_at: iso(sc.cook === 'turn_food' ? ago(1.33) : sc.cook === 'done' ? ago(2) : ago(10)),
        power_entity: 'sensor.oven_power',
        phase_entity: 'sensor.oven_phase',
        stage_entity: 'sensor.oven_stage',
        phase,
        phase_since: iso(ago(phase === 'preheating' ? runStart : since)),
        preheat_minutes: null,
        last_cook: sc.lastCook || null,
      },
    },
  };
  const row = (m, v) => ({ s: String(v), lu: ago(m) / 1000 });
  return {
    states,
    calls,
    callService: (...args) => calls.push(args),
    callWS: async () => ({
      'sensor.oven_power': sc.power.map(([m, w]) => row(m, w)),
      'sensor.oven_state': (sc.states || []).map(([m, v]) => row(m, v)),
      'sensor.oven_stage': (sc.stages || []).map(([m, v]) => row(m, v)),
      'sensor.oven_phase': phases.map(([m, v]) => row(m, v)),
    }),
  };
}

const out = document.getElementById('out');
SCENARIOS.forEach((sc) => {
  const wrap = document.createElement('div');
  wrap.innerHTML = `<div class="cap">${sc.cap}</div><div class="pair"><div class="theme dark"></div><div class="theme light"></div></div>`;
  out.appendChild(wrap);
  wrap.querySelectorAll('.theme').forEach((slot) => {
    const card = document.createElement('oven-cook-card');
    card.setConfig({ type: 'custom:oven-cook-card' });
    const hass = makeHass(sc);
    card.hass = hass;
    slot.appendChild(card);
    window.__cards = (window.__cards || []).concat({ card, hass, sc });
    // history arrives after the first fetch; open the editor once the card has rendered
    setTimeout(() => {
      if (sc.editor) card._button('custom');
    }, 300);
  });
});
