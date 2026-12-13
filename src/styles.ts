import { css, unsafeCSS } from 'lit';
import { PULSE_MS, SPIN_MS } from './ring';

export const styles = css`
  :host { display: block; --oc-track: var(--divider-color, #dedede); }
  ha-card { padding: 16px; font-family: var(--ha-font-family-body, Roboto, system-ui, sans-serif); color: var(--primary-text-color); }
  .top { display: flex; gap: 16px; align-items: center; }
  .txt { min-width: 0; }
  .top.last { flex-wrap: wrap; }
  .top.last .txt { flex: 1 1 150px; } /* on a narrow card the button drops below, not the text into a column */
  .h { font-size: 17px; font-weight: 500; line-height: 1.2; }
  .s { font-size: 12px; color: var(--secondary-text-color); margin-top: 3px; }
  .warn { font-size: 12px; font-weight: 500; margin-top: 4px; }
  .rt { fill: var(--primary-text-color); font-variant-numeric: tabular-nums; font-family: inherit; }
  .rs, .gt { fill: var(--secondary-text-color); font-family: inherit; }
  .gt { font-size: 9.5px; }
  .graph { display: block; margin-top: 12px; touch-action: pan-y; }
  .gp { fill: var(--primary-text-color); font-variant-numeric: tabular-nums; }
  .btns { display: flex; gap: 8px; margin-top: 14px; flex-wrap: wrap; }
  button { font: inherit; font-size: 14px; color: var(--primary-text-color); background: var(--secondary-background-color, #eee);
           border: 0; border-radius: 10px; padding: 8px 10px; flex: 1; cursor: pointer; white-space: nowrap; }
  button.p { background: var(--primary-color); color: var(--text-primary-color, #fff); font-weight: 500; flex: 2; }
  button.q { flex: 0 0 auto; padding: 8px 12px; }
  button.t { flex: 0 0 auto; margin-left: auto; padding: 8px 12px; }
  button:focus-visible { outline: 2px solid var(--primary-color); outline-offset: 2px; }
  .stg { display: flex; gap: 8px; margin-top: 14px; flex-wrap: wrap; }
  .st { flex: 1 1 84px; background: var(--secondary-background-color, #eee); border-radius: 10px; padding: 6px 4px; text-align: center; }
  .st small { display: block; font-size: 10px; color: var(--secondary-text-color); margin-bottom: 3px; }
  .st .v { display: flex; align-items: center; justify-content: center; gap: 8px; font-size: 18px; font-variant-numeric: tabular-nums; }
  .st .v button { flex: none; width: 24px; height: 24px; padding: 0; line-height: 22px; border-radius: 6px; background: var(--card-background-color, #fff); color: var(--secondary-text-color); font-size: 15px; }
  .add { flex: 1 1 100%; background: transparent; border: 1px dashed var(--divider-color, #999); color: var(--secondary-text-color); font-size: 12px; padding: 5px; }
  .tot { font-size: 12px; color: var(--secondary-text-color); margin-top: 8px; }
  .err { color: var(--error-color, #db4437); font-size: 12px; margin-top: 6px; }
  @keyframes spin { to { transform: rotate(360deg); } }
  @keyframes pulse { 0%, 100% { opacity: 1; } 50% { opacity: .35; } }
  .spin { transform-box: view-box; transform-origin: 60px 60px; animation: spin ${unsafeCSS(SPIN_MS)}ms linear infinite; animation-delay: var(--oc-spin-at); }
  .pulse .ring { animation: pulse ${unsafeCSS(PULSE_MS)}ms ease-in-out infinite; animation-delay: var(--oc-pulse-at); }
  @media (prefers-reduced-motion: reduce) { .spin, .pulse .ring { animation: none; } }
`;
