import { OvenCookCard } from './card';
import { OvenCookCardEditor } from './editor';

const TYPE = 'oven-cook-card';

if (!customElements.get(`${TYPE}-editor`)) customElements.define(`${TYPE}-editor`, OvenCookCardEditor);

if (!customElements.get(TYPE)) {
  customElements.define(TYPE, OvenCookCard);
  const w = window as unknown as { customCards?: object[] };
  w.customCards = w.customCards || [];
  w.customCards.push({ type: TYPE, name: 'Oven cook card', description: 'Plan, run and watch an oven cook' });
}
