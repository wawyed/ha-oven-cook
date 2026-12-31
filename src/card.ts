import { html, LitElement, nothing } from 'lit';
import { unsafeHTML } from 'lit/directives/unsafe-html.js';
import { validate } from './config';
import { graphSvg } from './graph';
import { MAX_STAGES, MIN_STAGE, parsePlan, stepMinutes } from './plan';
import { animSync, ringSvg } from './ring';
import { styles } from './styles';
import { tapOk, type Press } from './tap';
import type {
  Call,
  Config,
  CookState,
  Hass,
  HassEntity,
  LastCook,
  Phase,
  Sample,
  StageSample,
  StateSample,
  View,
} from './types';
import { editorConfirm, sum, view, type ViewInput } from './view';

interface HistoryRow {
  s: string;
  lu: number;
  lc?: number;
}

const BAD = ['unavailable', 'unknown', 'none', ''];
const watts = (state: string, factor: number): number | null =>
  BAD.includes(state.toLowerCase()) || !Number.isFinite(Number(state)) ? null : Number(state) * factor;
const time = (value: unknown): number | null => (typeof value === 'string' ? Date.parse(value) : null);
const lastCook = (value: unknown): LastCook | null => {
  const v = value as { finished_at?: unknown; plan?: unknown; minutes?: unknown; kwh?: unknown } | null;
  const at = time(v?.finished_at);
  if (at === null || Number.isNaN(at)) return null;
  try {
    const kwh = typeof v!.kwh === 'number' ? v!.kwh : null;
    return { at, plan: parsePlan(v!.plan), minutes: Number(v!.minutes) | 0, kwh };
  } catch {
    return null;
  }
};

/** History has a row for every attribute change too; keep only the changes of state. */
const changes = (rows: StateSample[]) => rows.filter((r, k) => k === 0 || r.state !== rows[k - 1].state);

export const ovens = (hass: Hass): string[] =>
  Object.keys(hass.states).filter(
    (id) => id.startsWith('sensor.') && hass.states[id]?.attributes.oven_cook === true,
  );

let uidCounter = 0;

export class OvenCookCard extends LitElement {
  static styles = styles;
  static properties = {
    hass: { attribute: false },
    _config: { state: true },
    _tick: { state: true },
    _hover: { state: true },
  };

  static getConfigElement() {
    return document.createElement('oven-cook-card-editor');
  }
  static getStubConfig() {
    return {};
  }

  declare hass?: Hass;
  declare private _config?: Config;
  declare private _tick: number;
  declare private _hover: number | null; // pointer position across the graph, 0..1; a fraction so it survives the redraw

  private _uid = `oc${++uidCounter}`;
  private _samples: { power: Sample[]; states: StateSample[]; stages: StageSample[]; phases: StateSample[] } =
    {
      power: [],
      states: [],
      stages: [],
      phases: [],
    };
  private _stages: number[] | null = null; // the custom editor, when open
  private _error: string | null = null;
  private _lastFetch = 0;
  private _timer?: ReturnType<typeof setInterval>;
  private _hold?: ReturnType<typeof setTimeout>;
  private _repeat?: ReturnType<typeof setInterval>;
  private _down: Press | null = null;
  private _view?: View;
  private _power: Sample[] = [];
  private _phase: Phase = 'off';
  private _ring = '';

  constructor() {
    super();
    this._tick = 0;
    this._hover = null;
  }

  setConfig(config: unknown) {
    this._config = validate(config);
    this._lastFetch = 0;
  }

  getCardSize() {
    return 5;
  }
  getGridOptions() {
    return { columns: 12, min_columns: 6, rows: 'auto' };
  }

  connectedCallback() {
    super.connectedCallback();
    this._timer = setInterval(() => this._tick++, 1000);
  }
  disconnectedCallback() {
    super.disconnectedCallback();
    clearInterval(this._timer);
    this._stopRepeat();
  }

  protected firstUpdated() {
    const root = this.renderRoot as ShadowRoot;
    root.addEventListener('pointerdown', (e) => this._press(e as PointerEvent, true));
    root.addEventListener('click', (e) => {
      if ((e as MouseEvent).detail === 0) this._press(e as PointerEvent, false); // keyboard
    });
    root.addEventListener('pointerup', (e) => this._release(e as PointerEvent));
    const hover = (e: Event) => {
      const g = e.composedPath().find((n) => n instanceof Element && n.classList.contains('graph')) as
        Element | undefined;
      if (!g) {
        this._hover = null;
        return;
      }
      const r = g.getBoundingClientRect();
      this._hover =
        r.width > 0 ? Math.min(1, Math.max(0, ((e as PointerEvent).clientX - r.left) / r.width)) : null;
    };
    root.addEventListener('pointermove', hover);
    root.addEventListener('pointerdown', hover);
    root.addEventListener('pointerleave', () => {
      this._stopRepeat();
      this._hover = null;
    });
    root.addEventListener('pointercancel', () => {
      this._stopRepeat();
      this._down = null;
    });
  }

  protected updated() {
    if (Date.now() - this._lastFetch > 20000) void this._fetch();
  }

  private get _entity(): string | undefined {
    if (!this.hass) return undefined;
    if (this._config?.entity) return this._config.entity;
    const found = ovens(this.hass);
    return found.length === 1 ? found[0] : undefined;
  }

  private _oven(): { id: string; state: HassEntity } | undefined {
    const id = this._entity;
    const state = id ? this.hass!.states[id] : undefined;
    return id && state?.attributes.oven_cook === true ? { id, state } : undefined;
  }

  private _factor(entity: string): number {
    return this.hass!.states[entity]?.attributes.unit_of_measurement === 'kW' ? 1000 : 1;
  }

  private async _fetch() {
    const oven = this._oven();
    if (!oven || !this._config) return;
    this._lastFetch = Date.now();
    const a = oven.state.attributes as Record<string, string>;
    const now = Date.now();
    try {
      const res = await this.hass!.callWS<Record<string, HistoryRow[]>>({
        type: 'history/history_during_period',
        start_time: new Date(now - this._config.history_minutes * 60000).toISOString(),
        end_time: new Date(now).toISOString(),
        entity_ids: [a.power_entity, oven.id, a.stage_entity, a.phase_entity],
        include_start_time_state: true,
        significant_changes_only: false,
        minimal_response: true,
        no_attributes: true,
      });
      const at = (r: HistoryRow) => (r.lc ?? r.lu) * 1000;
      const factor = this._factor(a.power_entity);
      const states = (id: string) => changes((res[id] ?? []).map((r) => ({ t: at(r), state: r.s })));
      this._samples = {
        power: (res[a.power_entity] ?? []).map((r) => ({ t: at(r), w: watts(r.s, factor) })),
        states: states(oven.id),
        phases: states(a.phase_entity),
        stages: (res[a.stage_entity] ?? []).map((r) => ({ t: at(r), stage: Number(r.s) | 0 })),
      };
      this._tick++;
    } catch {
      /* keep what we have; the next poll retries */
    }
  }

  private _plan(): number[] {
    try {
      return parsePlan(this._oven()?.state.attributes.plan);
    } catch {
      return [];
    }
  }

  private _input(state: HassEntity): ViewInput {
    const a = state.attributes;
    const now = Date.now();
    const entity = a.power_entity as string;
    const live = watts(this.hass!.states[entity]?.state ?? '', this._factor(entity));
    const power = this._samples.power.slice();
    if (live !== null && (!power.length || power[power.length - 1].w !== live))
      power.push({ t: now, w: live });
    this._power = power;
    this._phase = (a.phase as Phase) ?? 'off';
    return {
      phase: this._phase,
      cookState: state.state as CookState,
      plan: this._plan(),
      stage: Number(a.stage) | 0,
      timerEndsAt: time(a.ends_at),
      waitingSince: time(a.changed_at),
      preheatSince: time(a.phase_since),
      power: live,
      estimate: typeof a.preheat_minutes === 'number' ? a.preheat_minutes : null,
      lastCook: lastCook(a.last_cook),
      now,
    };
  }

  render() {
    if (!this._config || !this.hass) return nothing;
    const oven = this._oven();
    if (!oven) return html`<ha-card><div class="s">Choose an oven in the card settings</div></ha-card>`;
    const input = this._input(oven.state);
    const v = (this._view = view(input));
    const shown = `${input.cookState}:${input.stage}`;
    if (this._shown !== undefined && this._shown !== shown) this._changedAt = Date.now();
    this._shown = shown;
    const ring = ringSvg(v.ring, v.accent);
    // A changed ring is a new element, which restarts its animation: resume it from the clock.
    if (ring !== this._ring) {
      this._ring = ring;
      for (const part of animSync(Date.now()).split(';')) {
        const [name, value] = part.split(':');
        this.style.setProperty(name, value);
      }
    }
    const to = input.now;
    const s = this._samples;
    const row = v.buttons.filter((b) => !b.top);
    return html`<ha-card
      ><div>
        <div class="top${v.pulse ? ' pulse' : ''}${row.length < v.buttons.length ? ' last' : ''}">
          ${unsafeHTML(ring)}
          <div class="txt">
            <div class="h">${v.headline}</div>
            ${v.lines.map((l) => html`<div class="s">${l}</div>`)}
            ${v.warning ? html`<div class="warn">${v.warning}</div>` : nothing}
          </div>
          ${
            this._stages
              ? nothing
              : v.buttons
                  .filter((b) => b.top)
                  .map((b) => html`<button class="t" data-btn=${b.id}>${b.label}</button>`)
          }
        </div>
        ${
          this._stages
            ? this._editorView(this._stages)
            : html`${unsafeHTML(
                graphSvg(
                  this._power,
                  s.phases,
                  s.states,
                  s.stages,
                  to - this._config.history_minutes * 60000,
                  to,
                  this._uid,
                  this._hover,
                ),
              )}
              <div class="btns">
                ${row.map(
                  (b, k) =>
                    // narrow button after the primary one
                    html`<button class=${b.primary ? 'p' : k > 0 && row[k - 1].primary ? 'q' : ''} data-btn=${b.id}>
                      ${b.label}
                    </button>`,
                )}
              </div>`
        }
      </div></ha-card
    >`;
  }

  private _editorView(stages: number[]) {
    const confirm = editorConfirm(this._phase, stages);
    return html`<div class="stg">
        ${stages.map(
          (m, k) =>
            html`<div class="st">
              <small>Stage ${k + 1}</small>
              <div class="v">
                <button data-ed="dec:${k}" aria-label="Stage ${k + 1} shorter">–</button>${m}<button
                  data-ed="inc:${k}"
                  aria-label="Stage ${k + 1} longer"
                >
                  +
                </button>
              </div>
            </div>`,
        )}
        ${stages.length < MAX_STAGES ? html`<button class="add" data-ed="add">+ add</button>` : nothing}
      </div>
      <div class="tot">${sum(stages)} min in total</div>
      ${this._error ? html`<div class="err">${this._error}</div>` : nothing}
      <div class="btns">
        <button class="p" data-ed="confirm">${confirm.label}</button>
        <button class="q" data-ed="cancel">Cancel</button>
      </div>`;
  }

  private _target(e: Event): HTMLElement | undefined {
    return e.composedPath().find((n) => {
      const data = (n as HTMLElement).dataset;
      return !!data && (data.btn !== undefined || data.ed !== undefined);
    }) as HTMLElement | undefined;
  }

  private _press(e: PointerEvent, isPointer: boolean) {
    const el = this._target(e);
    if (!el || (isPointer && e.button !== undefined && e.button !== 0)) return;
    const { btn, ed } = el.dataset;
    if (btn !== undefined) {
      if (isPointer)
        this._down = { id: btn, x: e.clientX, y: e.clientY }; // acts on release
      else this._button(btn);
      return;
    }
    const count = this._stages?.length;
    this._edit(ed!);
    this._stopRepeat();
    // not after removing a stage: the button would now belong to the next one
    if (isPointer && /^(inc|dec):/.test(ed!) && this._stages?.length === count) {
      this._hold = setTimeout(() => (this._repeat = setInterval(() => this._edit(ed!, true), 140)), 450);
    }
    if (isPointer) e.preventDefault();
  }

  private _release(e: PointerEvent) {
    this._stopRepeat();
    const el = this._target(e);
    const down = this._down;
    this._down = null;
    const id = el?.dataset.btn;
    if (id !== undefined && tapOk(down, { id, x: e.clientX, y: e.clientY })) this._button(id);
  }

  private _stopRepeat() {
    clearTimeout(this._hold);
    clearInterval(this._repeat);
  }

  private _changedAt = 0;
  private _shown?: string;

  private _button(id: string) {
    const b = this._view?.buttons.find((x) => x.id === id);
    if (!b) return;
    // these appear under a finger aimed at the button that was there: ignore them just after a change
    if ((id === 'next' || id === 'extend') && Date.now() - this._changedAt < 2000) return;
    if (b.edit) {
      const plan = this._plan();
      this._stages = plan.length ? plan : [20];
      this._error = null;
      this._tick++;
    } else if (b.call) this._call(b.call);
  }

  private _edit(action: string, held = false) {
    const stages = this._stages;
    if (!stages) return;
    const [op, k] = action.split(':');
    const i = Number(k);
    if (op === 'inc') stages[i] = stepMinutes(stages[i], 1, held);
    else if (op === 'dec') {
      if (stages[i] > MIN_STAGE) stages[i] = stepMinutes(stages[i], -1, held);
      else if (!held && stages.length > 1) stages.splice(i, 1);
    } else if (op === 'add') {
      if (stages.length < MAX_STAGES) stages.push(stages[stages.length - 1] || 10);
    } else if (op === 'cancel') this._stages = null;
    else if (op === 'confirm') {
      try {
        parsePlan(stages.join('+'));
        this._call(editorConfirm(this._phase, stages).call);
        this._stages = null;
      } catch (err) {
        this._error = (err as Error).message;
      }
    }
    this._tick++;
  }

  private _call(call: Call) {
    const [domain, service] = call.service.split('.');
    void this.hass!.callService(domain, service, call.data ?? {}, { entity_id: this._entity });
  }
}
