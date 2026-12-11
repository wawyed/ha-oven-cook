import { html, LitElement, nothing } from 'lit';
import { ovens } from './card';
import type { Hass } from './types';

type Obj = Record<string, unknown>;

const LABELS: Record<string, string> = { entity: 'Oven', history_minutes: 'Minutes shown in the graph' };

export function editorSchema(hass: Hass) {
  return [
    { name: 'entity', selector: { entity: { include_entities: ovens(hass) } } },
    {
      name: 'history_minutes',
      selector: { number: { min: 10, max: 360, mode: 'box', unit_of_measurement: 'min' } },
    },
  ];
}

/** Applies the form to the previous config; an emptied field removes its key. */
export function fromForm(data: Obj, previous: Obj): Obj {
  const out: Obj = { ...previous };
  for (const key of Object.keys(LABELS)) {
    const value = data[key];
    if (value === undefined || value === null || value === '') delete out[key];
    else out[key] = value;
  }
  return out;
}

export class OvenCookCardEditor extends LitElement {
  static properties = { hass: { attribute: false }, _config: { state: true } };

  declare hass?: Hass;
  declare private _config?: Obj;

  setConfig(config: Obj) {
    this._config = config;
  }

  private _changed(ev: CustomEvent<{ value: Obj }>) {
    ev.stopPropagation();
    if (!this._config) return;
    this._config = fromForm(ev.detail.value, this._config);
    this.dispatchEvent(
      new CustomEvent('config-changed', { bubbles: true, composed: true, detail: { config: this._config } }),
    );
  }

  render() {
    if (!this.hass || !this._config) return nothing;
    return html`<ha-form
      .hass=${this.hass}
      .data=${this._config}
      .schema=${editorSchema(this.hass)}
      .computeLabel=${(f: { name: string }) => LABELS[f.name]}
      @value-changed=${this._changed}
    ></ha-form>`;
  }
}
