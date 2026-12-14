/** Composition text used by the review lists and the selected-point widget. */
export function formatComposition(comp?: Record<string, number | null | undefined>): string {
  if (!comp) return '';
  return Object.entries(comp)
    .filter(([, value]) => value != null)
    .map(([name, value]) => `${name} ${Number(value).toFixed(1)}`)
    .join(' · ');
}
