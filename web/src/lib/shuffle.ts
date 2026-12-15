/** Перемешивание с зерном: одно и то же зерно даёт один и тот же порядок (без скачков при перерисовке). */
export function shuffled<T>(items: T[], seed: number): T[] {
  if (!seed) return items;
  let s = seed * 2654435761;
  const rand = () => {
    s = (s ^ (s >>> 15)) * 2246822519;
    s = (s ^ (s >>> 13)) * 3266489917;
    s ^= s >>> 16;
    return ((s >>> 0) % 100000) / 100000;
  };
  const out = items.slice();
  for (let i = out.length - 1; i > 0; i--) {
    const j = Math.floor(rand() * (i + 1));
    [out[i], out[j]] = [out[j], out[i]];
  }
  return out;
}
