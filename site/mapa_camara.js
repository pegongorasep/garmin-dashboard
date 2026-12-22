// Map camera (`MAPA_CAMARA`): pure math, no DOM. A camera looks at a world (map units) through a screen of `width` x `height`;
// `zoom` = screen units per world unit. `limits` (optional) = {box: {x, y, w, h}, minZoom, maxZoom}: the view never leaves the box.
const MAPA_CAMARA = (() => {
  const clampNumber = (value, low, high) => Math.min(Math.max(value, low), high);

  /** Keeps one axis of the view inside the box; when the view is wider than the box, the box is centered. */
  function clampAxis(center, viewSize, start, size) {
    if (viewSize >= size) return start + size / 2;
    return clampNumber(center, start + viewSize / 2, start + size - viewSize / 2);
  }

  function create({ width, height, limits = null }) {
    const state = { cx: 0, cy: 0, zoom: 1, width, height, limits };

    const clampZoom = (zoom) => (state.limits ? clampNumber(zoom, state.limits.minZoom, state.limits.maxZoom) : zoom);

    function clamp(newLimits = state.limits) {
      state.limits = newLimits;
      if (!state.limits) return api;
      state.zoom = clampZoom(state.zoom);
      const box = state.limits.box;
      state.cx = clampAxis(state.cx, state.width / state.zoom, box.x, box.w);
      state.cy = clampAxis(state.cy, state.height / state.zoom, box.y, box.h);
      return api;
    }

    /** Screen point -> world point. */
    function toWorld(point) {
      return {
        x: state.cx + (point.x - state.width / 2) / state.zoom,
        y: state.cy + (point.y - state.height / 2) / state.zoom,
      };
    }

    /** World point -> screen point. */
    function toScreen(point) {
      return {
        x: (point.x - state.cx) * state.zoom + state.width / 2,
        y: (point.y - state.cy) * state.zoom + state.height / 2,
      };
    }

    /** Shows the whole world `box`, leaving `padding` screen units around it. */
    function fit(box, padding = 0) {
      const freeWidth = state.width - 2 * padding;
      const freeHeight = state.height - 2 * padding;
      state.zoom = clampZoom(Math.min(freeWidth / box.w, freeHeight / box.h));
      state.cx = box.x + box.w / 2;
      state.cy = box.y + box.h / 2;
      return clamp();
    }

    function centerOn(point, zoom = state.zoom) {
      state.zoom = clampZoom(zoom);
      state.cx = point.x;
      state.cy = point.y;
      return clamp();
    }

    /** The world follows the finger: `dx` and `dy` are screen units. */
    function panBy(dx, dy) {
      state.cx -= dx / state.zoom;
      state.cy -= dy / state.zoom;
      return clamp();
    }

    /** Zooms so that the world point under `point` (screen units) stays there. */
    function zoomAt(point, factor) {
      const anchor = toWorld(point);
      state.zoom = clampZoom(state.zoom * factor);
      state.cx = anchor.x - (point.x - state.width / 2) / state.zoom;
      state.cy = anchor.y - (point.y - state.height / 2) / state.zoom;
      return clamp();
    }

    function resize(newWidth, newHeight) {
      state.width = newWidth;
      state.height = newHeight;
      return api;
    }

    /** The part of the world on screen: {x, y, w, h}. */
    function viewBox() {
      const w = state.width / state.zoom;
      const h = state.height / state.zoom;
      return { x: state.cx - w / 2, y: state.cy - h / 2, w, h };
    }

    const api = { state, clamp, fit, centerOn, panBy, zoomAt, resize, viewBox, toWorld, toScreen };
    return api;
  }

  return { create };
})();
