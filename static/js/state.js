/** Shared mutable app state (maps, last extraction). */
export const state = {
  lastResult: null,
  lastText: "",
  /** Dernière extraction depuis l’onglet « NeR Model » (export CSV). */
  lastLabResult: null,
  miniMap: null,
  fullMap: null,
  miniMarkers: null,
  fullMarkers: null,
  fullMapInitialized: false,
  /** @type {{ siteId: string; lat: number; lon: number } | null} */
  pendingMapFocus: null,
  /** @type {Map<string, unknown> | null} */
  catalogMarkerById: null,
};
