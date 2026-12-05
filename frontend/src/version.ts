// The page left open over an update (the owner's report of 2026-12-05: a laptop asleep through
// the update kept the old page — its curve card and its pump as they were — until reloaded).
// The plugin serves the page at an address that carries its version (`panel.py`); each answer of
// "installation" says which version it serves now. Pure.

/** The page's own version: the `v` of the address its module was loaded from; `null` where it
 * has none (the preview, the tests). */
export function versionOf(url: string): string | null {
  try {
    return new URL(url).searchParams.get("v") || null;
  } catch {
    return null;
  }
}

/** Whether the plugin now serves another page than the one running: only where both are known. */
export function isStale(own: string | null, served: unknown): boolean {
  return own != null && typeof served === "string" && served !== "" && served !== own;
}
