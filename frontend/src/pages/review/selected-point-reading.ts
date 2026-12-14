import { viewInvariants } from './canvas/viewInvariants';
import { formatComposition } from './format-composition';
import type { SessionView } from './types';

export type SelectedPointReading = {
  id: string;
  temperature_C: number | null;
  composition: string;
};

/** Temperature and composition for a selected review point. */
export function selectedPointReading(id: string, view?: SessionView): SelectedPointReading {
  const liquidus = /^L(\d+)\.(\d+)$/.exec(id);
  if (liquidus && view) {
    const branch = (view.liquidus || []).find((row) => row.index === Number(liquidus[1]));
    const point = branch?.points?.[Number(liquidus[2])];
    if (point && point.length >= 2) {
      return {
        id,
        temperature_C: Number(point[1]),
        composition: formatComposition(binaryComposition(view, Number(point[0]))),
      };
    }
  }
  const invariant = view ? viewInvariants(view).find((row) => row.id === id) : undefined;
  if (invariant) {
    return {
      id,
      temperature_C: invariant.temperature_C == null ? null : Number(invariant.temperature_C),
      composition: formatComposition(invariant.composition),
    };
  }
  return { id, temperature_C: null, composition: '' };
}

function binaryComposition(view: SessionView, xWt: number): Record<string, number> | undefined {
  const components = view.components || [];
  const xName = view.xComponent;
  if (!xName || components.length !== 2) return undefined;
  const other = components.find((name) => name !== xName);
  if (!other) return undefined;
  const values: Record<string, number> = {
    [xName]: xWt,
    [other]: 100 - xWt,
  };
  const ordered: Record<string, number> = {};
  for (const name of components) ordered[name] = values[name];
  return ordered;
}
