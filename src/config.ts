import type { Config } from './types';

export function validate(config: unknown): Config {
  const { entity, history_minutes = 90 } = (config ?? {}) as Record<string, unknown>;
  if (entity !== undefined && (typeof entity !== 'string' || !entity.includes('.'))) {
    throw new Error('entity must be an entity id such as sensor.oven_state');
  }
  if (typeof history_minutes !== 'number' || history_minutes < 10 || history_minutes > 360) {
    throw new Error('history_minutes must be a number from 10 to 360');
  }
  return entity === undefined ? { history_minutes } : { entity, history_minutes };
}
