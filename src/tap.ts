export interface Press {
  id: string;
  x: number;
  y: number;
}

/** A service button fires on release, on the same button, without moving: a scroll must not press it. */
export const tapOk = (down: Press | null, up: Press | null): boolean =>
  !!down && !!up && down.id === up.id && Math.hypot(up.x - down.x, up.y - down.y) < 10;
