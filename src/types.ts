export type Phase = 'off' | 'starting' | 'preheating' | 'preheated';
export type CookState = 'idle' | 'planned' | 'cooking' | 'turn_food' | 'done';
export type Accent = 'heat' | 'ready' | 'cook' | 'done';

export interface LastCook {
  at: number;
  plan: number[];
  minutes: number;
  kwh: number | null;
}

export interface Config {
  entity?: string;
  history_minutes: number;
}

export interface Sample {
  t: number;
  w: number | null;
}

export interface StateSample {
  t: number;
  state: string;
}

export interface StageSample {
  t: number;
  stage: number;
}

export interface Ring {
  mode: 'fill' | 'sweep' | 'outline';
  stages: number[];
  fills: number[];
  text: string;
  sub: string | null;
}

export interface Call {
  service: string;
  data?: Record<string, unknown>;
}

export interface Button {
  id: string;
  label: string;
  call?: Call;
  edit?: boolean;
  primary?: boolean;
  top?: boolean; // beside the headline, not in the button row
}

export interface View {
  headline: string;
  lines: string[];
  accent: Accent;
  ring: Ring;
  pulse: boolean;
  warning: string | null;
  buttons: Button[];
}

export interface HassEntity {
  state: string;
  attributes: Record<string, unknown>;
}

export interface Hass {
  states: Record<string, HassEntity | undefined>;
  callService(domain: string, service: string, data?: object, target?: object): unknown;
  callWS<T>(message: Record<string, unknown>): Promise<T>;
}
