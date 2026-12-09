"""Bidirectional Streamlit v2 component: 3D Cinema POV + BookMyShow Seat Map.

Renders an interactive Three.js WebGL 3D auditorium modeled after real cinema
architecture (angled acoustic walls, warm vertical sconce lighting, ceiling pin
spots, proscenium curtains, tiered stadium seating, dynamic movie artwork on
the screen) synchronized 1:1 with the decrypted BookMyShow 2D seat layout.
"""

from __future__ import annotations

import streamlit as st

_HTML = """
<div id="pov-root" class="pov-root">
  <div id="pov-stage" class="pov-stage">
    <canvas id="pov-canvas" class="pov-canvas"></canvas>

    <!-- Top-Left Controls: Seat / Hall / Clear View / Heatmap -->
    <div class="pov-hud-tl">
      <div class="pov-segmented">
        <button id="btn-mode-seat" class="pov-seg-btn active" title="First-person view from selected seat">
          <span class="ico">👁</span> Seat
        </button>
        <button id="btn-mode-hall" class="pov-seg-btn" title="3D Auditorium Overview">
          <span class="ico">🧊</span> Hall
        </button>
      </div>
      <button id="btn-clear-view" class="pov-pill-btn" title="Unobstructed crystal-clear 3D sightline perspective">
        ✨ Clear View
      </button>
      <button id="btn-heatmap" class="pov-pill-btn" title="Color seats by optical POV score (0-100)">
        🔥 POV Map
      </button>
    </div>

    <!-- Top-Right Selected Seat Badges -->
    <div id="pov-hud-tr" class="pov-hud-tr">
      <div id="selected-badges" class="selected-badges"></div>
      <button id="btn-reset-gaze" class="pov-pill-btn pov-reset-btn" title="Re-center gaze at screen">
        ⌖ Center Gaze
      </button>
    </div>

    <!-- Hover Tooltip (e.g. D13 · Okay view · 64) -->
    <div id="pov-tooltip" class="pov-tooltip" style="display:none;"></div>

    <!-- Bottom Caption & Controls -->
    <div class="pov-hud-bottom">
      <div id="pov-telemetry" class="pov-telemetry"></div>
      <div id="pov-caption" class="pov-caption">Your view from seat · drag or scroll to look around</div>
      <div class="pov-bottom-actions">
        <button id="btn-trailer" class="pov-action-btn" style="display:none;">▶ Trailer</button>
        <button id="btn-fullscreen" class="pov-action-btn" title="Toggle Fullscreen">⛶</button>
      </div>
    </div>

    <!-- Trailer Overlay Modal -->
    <div id="trailer-modal" class="trailer-modal" style="display:none;">
      <div class="trailer-box">
        <button id="btn-close-trailer" class="trailer-close">✕ Close Trailer</button>
        <iframe id="trailer-frame" src="" allow="autoplay; encrypted-media" allowfullscreen></iframe>
      </div>
    </div>

    <!-- Loading / WebGL Fallback Banner -->
    <div id="pov-loading" class="pov-loading">Initializing 3D Cinema POV...</div>
  </div>

  <!-- Synchronized 2D BookMyShow Seat Alignment Grid -->
  <div class="pov-map-panel">
    <div class="pov-map-header">
      <div class="pov-map-title-group">
        <span class="pov-map-title">BookMyShow Live Seat Alignment</span>
        <span id="pov-map-subtitle" class="pov-map-subtitle">Click available seats to select (up to 10) · Click a seat badge above to switch POV</span>
      </div>
      <div class="pov-legend">
        <span class="leg-item"><i class="leg-box avail"></i> Available</span>
        <span class="leg-item"><i class="leg-box active"></i> Active POV</span>
        <span class="leg-item"><i class="leg-box sel"></i> Selected</span>
        <span class="leg-item"><i class="leg-box best"></i> Bestseller</span>
        <span class="leg-item"><i class="leg-box sold"></i> Sold</span>
      </div>
    </div>
    <div id="pov-seat-grid" class="pov-seat-grid"></div>
    <div class="pov-screen-bar-wrap">
      <div class="pov-screen-curve"></div>
      <div class="pov-screen-label">ALL EYES THIS WAY PLEASE! · SCREEN</div>
    </div>
  </div>
</div>
"""

_CSS = """
.pov-root {
  font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
  color: #f4f4f6;
  background: #09090d;
  border-radius: 16px;
  overflow: hidden;
  border: 1px solid rgba(255,255,255,0.08);
  box-shadow: 0 20px 60px rgba(0,0,0,0.65);
  user-select: none;
}

.pov-stage {
  position: relative;
  width: 100%;
  height: 490px;
  background: radial-gradient(circle at 50% 45%, #161117 0%, #07070a 80%);
  overflow: hidden;
}

.pov-stage:fullscreen {
  height: 100vh !important;
  width: 100vw !important;
}

.pov-canvas {
  width: 100%;
  height: 100%;
  display: block;
  cursor: grab;
}
.pov-canvas:active {
  cursor: grabbing;
}

.pov-hud-tl {
  position: absolute;
  top: 14px;
  left: 16px;
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  align-items: center;
  z-index: 12;
}

.pov-segmented {
  display: inline-flex;
  background: rgba(18, 18, 24, 0.78);
  backdrop-filter: blur(12px);
  border: 1px solid rgba(255,255,255,0.12);
  border-radius: 999px;
  padding: 3px;
  gap: 2px;
}

.pov-seg-btn {
  border: none;
  background: transparent;
  color: #b7b9c6;
  font-size: 12.5px;
  font-weight: 600;
  padding: 6px 14px;
  border-radius: 999px;
  cursor: pointer;
  transition: all 0.24s cubic-bezier(0.22, 1, 0.36, 1);
  display: inline-flex;
  align-items: center;
  gap: 5px;
}
.pov-seg-btn.active {
  background: #f5f5f7;
  color: #111218;
  box-shadow: 0 3px 14px rgba(255,255,255,0.22);
}

.pov-pill-btn {
  background: rgba(18, 18, 26, 0.72);
  backdrop-filter: blur(16px);
  border: 1px solid rgba(255,255,255,0.13);
  color: #e4e5ec;
  font-size: 12px;
  font-weight: 600;
  padding: 7px 13px;
  border-radius: 999px;
  cursor: pointer;
  transition: all 0.22s cubic-bezier(0.22, 1, 0.36, 1);
}
.pov-pill-btn:hover {
  transform: translateY(-1px);
  border-color: rgba(255,255,255,0.34);
  background: rgba(32, 32, 44, 0.88);
}
.pov-pill-btn.active {
  background: linear-gradient(135deg, #ff5858, #f04848);
  border-color: #ff7a7a;
  color: #fff;
  box-shadow: 0 0 16px rgba(240, 72, 72, 0.45);
}

.pov-hud-tr {
  position: absolute;
  top: 14px;
  right: 16px;
  display: flex;
  align-items: center;
  gap: 8px;
  z-index: 12;
}

.selected-badges {
  display: flex;
  gap: 6px;
  flex-wrap: wrap;
  justify-content: flex-end;
  max-width: 340px;
}

.seat-badge {
  padding: 6px 13px;
  border-radius: 999px;
  font-size: 12.5px;
  font-weight: 700;
  letter-spacing: 0.3px;
  cursor: pointer;
  border: 1px solid rgba(255,255,255,0.16);
  background: rgba(24, 24, 32, 0.84);
  color: #e6e7ef;
  backdrop-filter: blur(10px);
  transition: transform 0.15s ease, background 0.15s ease;
}
.seat-badge:hover {
  transform: translateY(-1px);
}
.seat-badge.active-pov {
  background: #f24c4c;
  border-color: #ff7a7a;
  color: #ffffff;
  box-shadow: 0 4px 16px rgba(242, 76, 76, 0.48);
}
.seat-badge.sold-preview {
  background: rgba(55, 58, 72, 0.88);
  border-color: rgba(255, 190, 90, 0.45);
  color: #ffd58a;
}

.pov-tooltip {
  position: absolute;
  pointer-events: none;
  z-index: 20;
  background: rgba(252, 252, 254, 0.96);
  color: #14151c;
  padding: 6px 12px;
  border-radius: 10px;
  font-size: 12.5px;
  font-weight: 600;
  box-shadow: 0 8px 24px rgba(0,0,0,0.45);
  white-space: nowrap;
  transform: translate(-50%, -135%);
  display: flex;
  align-items: center;
  gap: 6px;
}
.pov-tooltip .tt-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  display: inline-block;
}

.pov-hud-bottom {
  position: absolute;
  bottom: 12px;
  left: 16px;
  right: 16px;
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 12px;
  z-index: 12;
  pointer-events: none;
}
.pov-hud-bottom > * {
  pointer-events: auto;
}

.pov-telemetry {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  max-width: 340px;
}
.tel-pill {
  background: rgba(14, 15, 21, 0.78);
  backdrop-filter: blur(10px);
  border: 1px solid rgba(255,255,255,0.1);
  border-radius: 8px;
  padding: 4px 9px;
  font-size: 11px;
  color: #cfd2df;
  font-weight: 500;
}
.tel-pill strong {
  color: #fff;
}

.pov-caption {
  position: absolute;
  left: 50%;
  bottom: 2px;
  transform: translateX(-50%);
  font-size: 12px;
  color: rgba(235, 236, 244, 0.75);
  background: rgba(10, 10, 14, 0.55);
  padding: 4px 12px;
  border-radius: 999px;
  backdrop-filter: blur(8px);
  white-space: nowrap;
  pointer-events: none;
}

.pov-bottom-actions {
  display: flex;
  gap: 8px;
  align-items: center;
}

.pov-action-btn {
  background: rgba(18, 18, 25, 0.85);
  backdrop-filter: blur(12px);
  border: 1px solid rgba(255,255,255,0.18);
  color: #ffffff;
  font-size: 12.5px;
  font-weight: 600;
  padding: 7px 14px;
  border-radius: 10px;
  cursor: pointer;
  transition: all 0.16s ease;
}
.pov-action-btn:hover {
  background: rgba(40, 40, 52, 0.95);
  border-color: rgba(255,255,255,0.38);
}

.pov-loading {
  position: absolute;
  inset: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  background: rgba(7, 7, 11, 0.86);
  color: #d6d8e6;
  font-size: 14px;
  font-weight: 600;
  z-index: 25;
}

.trailer-modal {
  position: absolute;
  inset: 0;
  background: rgba(4, 4, 8, 0.92);
  z-index: 30;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 20px;
}
.trailer-box {
  position: relative;
  width: min(760px, 95%);
  aspect-ratio: 16 / 9;
  background: #000;
  border-radius: 12px;
  overflow: hidden;
  border: 1px solid rgba(255,255,255,0.16);
}
.trailer-box iframe {
  width: 100%;
  height: 100%;
  border: none;
}
.trailer-close {
  position: absolute;
  top: 10px;
  right: 10px;
  z-index: 32;
  background: rgba(20, 20, 28, 0.9);
  color: #fff;
  border: 1px solid rgba(255,255,255,0.25);
  border-radius: 999px;
  padding: 5px 12px;
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
}

/* 2D BookMyShow Seat Map */
.pov-map-panel {
  background: #0e0f15;
  border-top: 1px solid rgba(255,255,255,0.08);
  padding: 16px 18px 20px;
}
.pov-map-header {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  margin-bottom: 14px;
}
.pov-map-title-group {
  display: flex;
  flex-direction: column;
  gap: 2px;
}
.pov-map-title {
  font-size: 14px;
  font-weight: 700;
  color: #f3f4f8;
}
.pov-map-subtitle {
  font-size: 12px;
  color: #8f93a8;
}
.pov-legend {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
  font-size: 11.5px;
  color: #b7bac9;
}
.leg-item {
  display: inline-flex;
  align-items: center;
  gap: 5px;
}
.leg-box {
  width: 13px;
  height: 13px;
  border-radius: 3px;
  display: inline-block;
}
.leg-box.avail { border: 1.5px solid #22c55e; background: rgba(34,197,94,0.12); }
.leg-box.active { background: #f24c4c; border: 1.5px solid #ff8787; }
.leg-box.sel { background: #22c55e; border: 1.5px solid #4ade80; }
.leg-box.best { border: 1.5px solid #f59e0b; background: rgba(245,158,11,0.16); }
.leg-box.sold { background: #2a2d3a; border: 1.5px solid #3c4052; }

.pov-seat-grid {
  overflow-x: auto;
  padding-bottom: 10px;
}
.pov-seat-grid-inner {
  width: max-content;
  min-width: 100%;
  margin: 0 auto;
  display: flex;
  flex-direction: column;
  align-items: center;
}
.tier-banner {
  width: 100%;
  font-size: 11.5px;
  font-weight: 700;
  color: #a8adc2;
  letter-spacing: 0.7px;
  text-transform: uppercase;
  padding: 12px 4px 6px;
  border-bottom: 1px solid rgba(255,255,255,0.06);
  margin-bottom: 8px;
  display: flex;
  justify-content: space-between;
  box-sizing: border-box;
}
.seat-row {
  display: flex;
  align-items: center;
  justify-content: flex-start;
  gap: 4px;
  margin-bottom: 5px;
  width: max-content;
}
.seat-row.spacer-row {
  height: 12px;
  margin-bottom: 2px;
}
.row-label {
  width: 22px;
  font-size: 11px;
  font-weight: 700;
  color: #7c8199;
  text-align: center;
  flex-shrink: 0;
}
.seat-aisle {
  width: 22px;
  height: 22px;
  flex-shrink: 0;
}
.seat-btn {
  width: 24px;
  height: 24px;
  border-radius: 5px 5px 3px 3px;
  font-size: 9.5px;
  font-weight: 700;
  border: 1.5px solid #22c55e;
  background: rgba(34, 197, 94, 0.08);
  color: #b9f3cc;
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  padding: 0;
  transition: transform 0.12s ease, background 0.12s ease, box-shadow 0.12s ease;
  flex-shrink: 0;
}
.seat-btn:hover {
  transform: scale(1.14);
  z-index: 2;
  box-shadow: 0 0 10px rgba(255,255,255,0.25);
}
.seat-btn.bestseller {
  border-color: #f59e0b;
  background: rgba(245, 158, 11, 0.12);
  color: #fde68a;
}
.seat-btn.accessible {
  border-color: #38bdf8;
  background: rgba(56, 189, 248, 0.12);
  color: #bae6fd;
}
.seat-btn.sold {
  border-color: #343848;
  background: #232632;
  color: #5d6278;
  cursor: not-allowed;
  opacity: 0.65;
}
.seat-btn.sold:hover {
  transform: none;
  box-shadow: none;
}
.seat-btn.selected {
  border-color: #4ade80;
  background: #22c55e;
  color: #06180d;
}
.seat-btn.active-pov {
  border-color: #ff9898;
  background: #f24c4c;
  color: #ffffff;
  box-shadow: 0 0 12px rgba(242, 76, 76, 0.6);
  transform: scale(1.1);
}

.pov-screen-bar-wrap {
  margin-top: 16px;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 5px;
}
.pov-screen-curve {
  width: min(460px, 78%);
  height: 12px;
  border-top: 3px solid rgba(130, 185, 255, 0.72);
  border-radius: 50% / 100% 100% 0 0;
  box-shadow: 0 -6px 18px rgba(100, 165, 255, 0.25);
}
.pov-screen-label {
  font-size: 10.5px;
  letter-spacing: 1.5px;
  color: #7d839b;
  font-weight: 700;
}

@media (max-width: 720px) {
  .pov-stage { height: 390px; }
  .pov-caption { display: none; }
  .pov-telemetry { max-width: 220px; }
}
"""

_JS = r"""
let THREE_MOD = null;
async function loadThree() {
  if (THREE_MOD) return THREE_MOD;
  const cdns = [
    "https://cdn.jsdelivr.net/npm/three@0.169.0/build/three.module.js",
    "https://unpkg.com/three@0.169.0/build/three.module.js",
  ];
  for (const url of cdns) {
    try {
      THREE_MOD = await import(url);
      return THREE_MOD;
    } catch (e) {
      console.warn("Three.js CDN load failed:", url, e);
    }
  }
  throw new Error("Unable to load Three.js WebGL library.");
}

function scoreColorHex(score) {
  if (score >= 90) return 0x22c55e;
  if (score >= 78) return 0x38bdf8;
  if (score >= 65) return 0xf59e0b;
  return 0xef4444;
}

class PovCinemaEngine {
  constructor(rootEl, component) {
    this.rootEl = rootEl;
    this.component = component;
    this.data = component.data || {};

    this.stageEl = rootEl.querySelector("#pov-stage");
    this.canvas = rootEl.querySelector("#pov-canvas");
    this.tooltipEl = rootEl.querySelector("#pov-tooltip");
    this.loadingEl = rootEl.querySelector("#pov-loading");
    this.telemetryEl = rootEl.querySelector("#pov-telemetry");
    this.captionEl = rootEl.querySelector("#pov-caption");
    this.badgesEl = rootEl.querySelector("#selected-badges");
    this.seatGridEl = rootEl.querySelector("#pov-seat-grid");
    this.trailerBtn = rootEl.querySelector("#btn-trailer");
    this.trailerModal = rootEl.querySelector("#trailer-modal");
    this.trailerFrame = rootEl.querySelector("#trailer-frame");

    this.viewMode = "seat";      // "seat" | "hall"
    this.clearView = false;
    this.heatmapMode = false;

    this.selectedKeys = [];
    this.activeSeatKey = null;
    this.hoveredSeatKey = null;
    this._lastPythonSyncVersion = -1;

    // Camera animation state (frame-rate independent)
    this.camPos = { x: 0, y: 3.2, z: 14 };
    this.camTarget = { x: 0, y: 4.5, z: 0 };
    this.goalPos = { x: 0, y: 3.2, z: 14 };
    this.goalTarget = { x: 0, y: 4.5, z: 0 };
    this.yawOffset = 0;
    this.pitchOffset = 0;
    this.yawVel = 0;
    this.pitchVel = 0;
    this.fov = 56;
    this.goalFov = 56;
    this._lastFrameTs = performance.now();

    // Hall orbit state
    this.hallAzimuth = 0.0;
    this.hallElevation = 0.58;
    this.hallDistance = 24;

    this.isDragging = false;
    this.dragMoved = false;
    this.lastMouse = { x: 0, y: 0 };

    this.seatMap = new Map();       // seatKey -> seat obj
    this.rowCellsMap = new Map();   // rowIdx -> array of cells
    this.seatMeshes = new Map();    // seatKey -> { group, parts, headMesh, matBody, matHead }
    this.pickables = [];
    this.sightlineGroup = null;
    this.disposed = false;

    this._bindUI();
  }

  async init() {
    try {
      this.THREE = await loadThree();
      if (this.disposed) return;
      this._initThree();
      this.updateData(this.data, true);
      this.loadingEl.style.display = "none";
      this._animate();
    } catch (err) {
      this.loadingEl.textContent = "3D WebGL unavailable: " + err.message;
    }
  }

  _bindUI() {
    const btnSeat = this.rootEl.querySelector("#btn-mode-seat");
    const btnHall = this.rootEl.querySelector("#btn-mode-hall");
    const btnClear = this.rootEl.querySelector("#btn-clear-view");
    const btnHeat = this.rootEl.querySelector("#btn-heatmap");
    const btnReset = this.rootEl.querySelector("#btn-reset-gaze");
    const btnFs = this.rootEl.querySelector("#btn-fullscreen");
    const btnCloseTrailer = this.rootEl.querySelector("#btn-close-trailer");

    btnSeat.onclick = () => {
      this.viewMode = "seat";
      btnSeat.classList.add("active");
      btnHall.classList.remove("active");
      this.yawOffset = 0;
      this.pitchOffset = 0;
      this.goalFov = 56;
      this._updateCameraGoals();
      this._updateCaption();
    };

    btnHall.onclick = () => {
      this.viewMode = "hall";
      btnHall.classList.add("active");
      btnSeat.classList.remove("active");
      this.goalFov = 52;
      this._updateCameraGoals();
      this._updateCaption();
    };

    btnClear.onclick = () => {
      this.clearView = !this.clearView;
      btnClear.classList.toggle("active", this.clearView);
      this._refreshSeatMaterials();
      this._refreshSightlineCone();
    };

    btnHeat.onclick = () => {
      this.heatmapMode = !this.heatmapMode;
      btnHeat.classList.toggle("active", this.heatmapMode);
      this._refreshSeatMaterials();
    };

    btnReset.onclick = () => {
      this.yawOffset = 0;
      this.pitchOffset = 0;
      this.goalFov = this.viewMode === "seat" ? 56 : 52;
      this.hallAzimuth = 0;
      this.hallElevation = 0.58;
      this._updateCameraGoals();
    };

    btnFs.onclick = () => {
      if (!document.fullscreenElement) {
        this.stageEl.requestFullscreen?.();
      } else {
        document.exitFullscreen?.();
      }
    };

    this.trailerBtn.onclick = () => {
      const tid = this.data?.movie?.trailerId;
      if (!tid) return;
      this.trailerFrame.src = `https://www.youtube.com/embed/${tid}?autoplay=1&rel=0`;
      this.trailerModal.style.display = "flex";
    };

    btnCloseTrailer.onclick = () => {
      this.trailerFrame.src = "";
      this.trailerModal.style.display = "none";
    };

    // Canvas mouse & wheel interactions
    this.canvas.addEventListener("pointerdown", (e) => {
      this.isDragging = true;
      this.dragMoved = false;
      this.lastMouse = { x: e.clientX, y: e.clientY };
    });

    window.addEventListener("pointermove", (e) => {
      if (this.disposed) return;
      if (this.isDragging) {
        const dx = e.clientX - this.lastMouse.x;
        const dy = e.clientY - this.lastMouse.y;
        if (Math.abs(dx) > 3 || Math.abs(dy) > 3) this.dragMoved = true;
        this.lastMouse = { x: e.clientX, y: e.clientY };

        if (this.viewMode === "seat") {
          const dyaw = -dx * 0.0042;
          const dpitch = -dy * 0.0038;
          this.yawOffset = Math.max(-1.25, Math.min(1.25, this.yawOffset + dyaw));
          this.pitchOffset = Math.max(-0.55, Math.min(0.65, this.pitchOffset + dpitch));
          this.yawVel = dyaw * 0.65;
          this.pitchVel = dpitch * 0.65;
        } else {
          const daz = -dx * 0.0062;
          const del = dy * 0.0048;
          this.hallAzimuth += daz;
          this.hallElevation = Math.max(0.18, Math.min(1.25, this.hallElevation + del));
          this.yawVel = daz * 0.65;
          this.pitchVel = del * 0.65;
        }
        this._updateCameraGoals();
      } else {
        this._handleHover(e);
      }
    });

    window.addEventListener("pointerup", (e) => {
      if (this.disposed) return;
      if (this.isDragging && !this.dragMoved) {
        this._handleCanvasClick(e);
      }
      this.isDragging = false;
    });

    this.canvas.addEventListener("mouseleave", () => {
      this.tooltipEl.style.display = "none";
    });

    this.canvas.addEventListener("wheel", (e) => {
      e.preventDefault();
      if (this.viewMode === "seat") {
        this.goalFov = Math.max(30, Math.min(78, this.goalFov + e.deltaY * 0.03));
      } else {
        this.hallDistance = Math.max(10, Math.min(42, this.hallDistance + e.deltaY * 0.02));
        this._updateCameraGoals();
      }
    }, { passive: false });

    this.canvas.addEventListener("dblclick", () => {
      this.yawOffset = 0;
      this.pitchOffset = 0;
      this.goalFov = 56;
      this._updateCameraGoals();
    });
  }

  _initThree() {
    const THREE = this.THREE;
    this.scene = new THREE.Scene();
    this.scene.background = new THREE.Color(0x060609);
    this.scene.fog = new THREE.FogExp2(0x060609, 0.018);

    const w = this.stageEl.clientWidth || 900;
    const h = this.stageEl.clientHeight || 490;
    this.camera = new THREE.PerspectiveCamera(this.fov, w / h, 0.1, 120);

    this.renderer = new THREE.WebGLRenderer({
      canvas: this.canvas,
      antialias: true,
      powerPreference: "high-performance",
    });
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    this.renderer.setSize(w, h, false);
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping;
    this.renderer.toneMappingExposure = 1.15;

    this.raycaster = new THREE.Raycaster();
    this.pointerNDC = new THREE.Vector2();

    this.auditoriumGroup = new THREE.Group();
    this.scene.add(this.auditoriumGroup);

    this.seatsGroup = new THREE.Group();
    this.scene.add(this.seatsGroup);

    this.sightlineGroup = new THREE.Group();
    this.scene.add(this.sightlineGroup);

    this._resizeObserver = new ResizeObserver(() => {
      if (this.disposed || !this.renderer) return;
      const rw = this.stageEl.clientWidth || 900;
      const rh = this.stageEl.clientHeight || 490;
      this.camera.aspect = rw / rh;
      this.camera.updateProjectionMatrix();
      this.renderer.setSize(rw, rh, false);
    });
    this._resizeObserver.observe(this.stageEl);
  }

  updateData(newData, forceRebuild = false) {
    const prevKey = this.data?.layoutSignature || "";
    const nextKey = newData?.layoutSignature || "";
    const nextQty = Number(newData?.maxTickets || 2);
    const nextSyncVer = Number(newData?.pythonSyncVersion ?? 0);
    this.data = newData || {};

    const subEl = this.rootEl.querySelector("#pov-map-subtitle");
    if (subEl) {
      subEl.textContent = `Choose ${nextQty} seat${nextQty > 1 ? "s" : ""} — click your preferred place on the map · Click selected badges above to switch 3D POV`;
    }

    // Trailer button
    if (this.data?.movie?.trailerId) {
      this.trailerBtn.style.display = "inline-flex";
    } else {
      this.trailerBtn.style.display = "none";
    }

    if (forceRebuild || prevKey !== nextKey) {
      this.selectedKeys = Array.isArray(this.data.selectedSeats) ? [...this.data.selectedSeats] : [];
      this.activeSeatKey = this.selectedKeys.includes(this.data.activeSeatKey)
        ? this.data.activeSeatKey
        : (this.selectedKeys[0] || null);
      this._lastPythonSyncVersion = nextSyncVer;
      this._buildAuditoriumAndSeats();
      this._render2DSeatMap();
      this._snapCameraToGoal();
    } else if (nextSyncVer !== this._lastPythonSyncVersion) {
      // Sync from Python ONLY when Python explicitly triggered a change (Clear / Side Panel POV switch)
      this._lastPythonSyncVersion = nextSyncVer;
      const nextSeats = Array.isArray(this.data.selectedSeats) ? this.data.selectedSeats : [];
      const nextActive = this.data.activeSeatKey || null;
      this.selectedKeys = [...nextSeats];
      this.activeSeatKey = this.selectedKeys.includes(nextActive)
        ? nextActive
        : (this.selectedKeys[0] || null);
      this._refreshSeatMaterials();
      this._refresh2DGridClasses();
      this._updateCameraGoals();
    }

    this._renderBadges();
    this._updateTelemetry();
    this._updateCaption();
    this._refreshSightlineCone();
  }

  _pickDefaultActiveSeat() {
    // Pick highest-scored available seat, or center-most seat
    let best = null;
    for (const s of this.seatMap.values()) {
      const avail = s.status === "available" || s.status === "bestseller";
      if (!best) best = s;
      else if (avail && !(best.status === "available" || best.status === "bestseller")) best = s;
      else if (avail === (best.status === "available" || best.status === "bestseller")) {
        if ((s.pov?.score || 0) > (best.pov?.score || 0)) best = s;
      }
    }
    if (best) this.activeSeatKey = best.seatKey;
  }

  _buildScreenTexture() {
    const THREE = this.THREE;
    const movie = this.data?.movie || {};
    const bannerDataUri = this.data?.bannerDataUri || "";

    const canvas = document.createElement("canvas");
    canvas.width = 1024;
    canvas.height = 460;
    const ctx = canvas.getContext("2d");

    const drawFallback = () => {
      const grad = ctx.createLinearGradient(0, 0, 1024, 460);
      grad.addColorStop(0, "#1c1221");
      grad.addColorStop(0.5, "#3b1724");
      grad.addColorStop(1, "#0d1322");
      ctx.fillStyle = grad;
      ctx.fillRect(0, 0, 1024, 460);

      // Subtle glow circle
      const rad = ctx.createRadialGradient(512, 220, 20, 512, 220, 380);
      rad.addColorStop(0, "rgba(255, 160, 80, 0.28)");
      rad.addColorStop(1, "rgba(0, 0, 0, 0)");
      ctx.fillStyle = rad;
      ctx.fillRect(0, 0, 1024, 460);

      ctx.fillStyle = "#ffffff";
      ctx.font = "bold 54px Inter, Segoe UI, sans-serif";
      ctx.textAlign = "center";
      ctx.fillText((movie.title || "POV CINEMA").slice(0, 32), 512, 215);

      ctx.fillStyle = "rgba(255, 220, 180, 0.9)";
      ctx.font = "600 22px Inter, Segoe UI, sans-serif";
      const sub = [movie.formatLabel || "2D", movie.language || "", this.data?.showtime?.showTime || ""].filter(Boolean).join("  •  ");
      ctx.fillText(sub, 512, 265);
    };

    drawFallback();
    const tex = new THREE.CanvasTexture(canvas);
    tex.colorSpace = THREE.SRGBColorSpace;

    if (bannerDataUri) {
      const img = new Image();
      img.onload = () => {
        ctx.drawImage(img, 0, 0, canvas.width, canvas.height);
        // Subtle cinematic vignette & play cue
        const vig = ctx.createLinearGradient(0, 320, 0, 460);
        vig.addColorStop(0, "rgba(0,0,0,0)");
        vig.addColorStop(1, "rgba(0,0,0,0.62)");
        ctx.fillStyle = vig;
        ctx.fillRect(0, 320, 1024, 140);

        ctx.fillStyle = "rgba(255,255,255,0.92)";
        ctx.font = "bold 26px Inter, Segoe UI, sans-serif";
        ctx.textAlign = "left";
        ctx.fillText((movie.title || "").slice(0, 36), 34, 424);
        tex.needsUpdate = true;
      };
      img.src = bannerDataUri;
    }
    return tex;
  }

  _clearGroup(grp) {
    while (grp.children.length > 0) {
      const child = grp.children.pop();
      child.traverse?.((o) => {
        if (o.geometry) o.geometry.dispose();
        if (o.material) {
          if (Array.isArray(o.material)) o.material.forEach((m) => m.dispose());
          else o.material.dispose();
        }
      });
    }
  }

  _makeWallWashTexture(numSconces) {
    const THREE = this.THREE;
    const c = document.createElement("canvas");
    c.width = 1024;
    c.height = 512;
    const ctx = c.getContext("2d");

    ctx.fillStyle = "#0e0c11";
    ctx.fillRect(0, 0, 1024, 512);

    // Subtle vertical acoustic ribs
    for (let x = 0; x < 1024; x += 16) {
      ctx.fillStyle = x % 32 === 0 ? "rgba(255,255,255,0.025)" : "rgba(0,0,0,0.22)";
      ctx.fillRect(x, 0, 6, 512);
    }

    // Soft warm sconce light cones matching real cinema wall sconces
    const count = Math.max(6, numSconces);
    for (let i = 0; i < count; i++) {
      const cx = (1024 / count) * (i + 0.5);
      const cy = 285 - (i / count) * 65;
      const grad = ctx.createRadialGradient(cx, cy, 4, cx, cy, 130);
      grad.addColorStop(0, "rgba(255, 185, 110, 0.36)");
      grad.addColorStop(0.35, "rgba(235, 130, 55, 0.14)");
      grad.addColorStop(1, "rgba(0, 0, 0, 0)");
      ctx.fillStyle = grad;
      ctx.fillRect(cx - 130, 0, 260, 512);
    }

    const tex = new THREE.CanvasTexture(c);
    tex.colorSpace = THREE.SRGBColorSpace;
    return tex;
  }

  _makeFabricTexture() {
    const THREE = this.THREE;
    const c = document.createElement("canvas");
    c.width = 128;
    c.height = 128;
    const ctx = c.getContext("2d");
    ctx.fillStyle = "#e6e6e6";
    ctx.fillRect(0, 0, 128, 128);
    for (let y = 0; y < 128; y += 4) {
      for (let x = 0; x < 128; x += 4) {
        const v = ((x + y) % 8 === 0) ? 215 : 238;
        ctx.fillStyle = `rgb(${v},${v},${v})`;
        ctx.fillRect(x, y, 2, 2);
      }
    }
    const tex = new THREE.CanvasTexture(c);
    tex.wrapS = THREE.RepeatWrapping;
    tex.wrapT = THREE.RepeatWrapping;
    tex.repeat.set(3, 3);
    return tex;
  }

  _buildAuditoriumAndSeats() {
    const THREE = this.THREE;
    this._clearGroup(this.auditoriumGroup);
    this._clearGroup(this.seatsGroup);
    this.seatMap.clear();
    this.rowCellsMap.clear();
    this.seatMeshes.clear();
    this.pickables = [];

    const layout = this.data?.layout || {};
    const hall = layout.hall || {
      screenWidth: 14, screenHeight: 6.2, screenCenterY: 4.65,
      screenBaseY: 1.55, hallWidth: 18, hallDepth: 22, hallHeight: 10,
      seatWidth: 0.56, rowPitch: 1.05, rowRake: 0.24
    };
    const rows = layout.rows || [];

    const W = hall.hallWidth;
    const D = hall.hallDepth;
    const H = hall.hallHeight;

    // Ambient & hemisphere lighting
    this.auditoriumGroup.add(new THREE.AmbientLight(0x28222a, 1.25));
    const hemi = new THREE.HemisphereLight(0x46332a, 0x090910, 0.95);
    this.auditoriumGroup.add(hemi);

    // Cinema screen bounce glow
    const screenLight = new THREE.PointLight(0xffc694, 34, D * 1.5, 1.45);
    screenLight.position.set(0, hall.screenCenterY, 2.4);
    this.auditoriumGroup.add(screenLight);

    const fillLight = new THREE.DirectionalLight(0xffd7b5, 0.65);
    fillLight.position.set(0, H - 0.8, 1.5);
    this.auditoriumGroup.add(fillLight);

    const numSconces = Math.max(7, Math.floor(D / 2.4));
    const wallWashTex = this._makeWallWashTexture(numSconces);
    const fabricTex = this._makeFabricTexture();

    // Dark matte walls, ceiling, floor shell
    const wallMat = new THREE.MeshStandardMaterial({ color: 0x0f0e13, roughness: 0.92, metalness: 0.05 });
    const sideWallMat = new THREE.MeshStandardMaterial({ map: wallWashTex, roughness: 0.88, metalness: 0.06 });
    const panelMat = new THREE.MeshStandardMaterial({ color: 0x17141c, roughness: 0.85, metalness: 0.08 });
    const floorMat = new THREE.MeshStandardMaterial({ color: 0x0a0a0f, map: fabricTex, roughness: 0.95 });

    // Main floor
    const floor = new THREE.Mesh(new THREE.PlaneGeometry(W, D), floorMat);
    floor.rotation.x = -Math.PI / 2;
    floor.position.set(0, 0, D / 2 - 1.0);
    this.auditoriumGroup.add(floor);

    // Ceiling
    const ceil = new THREE.Mesh(new THREE.PlaneGeometry(W, D), wallMat);
    ceil.rotation.x = Math.PI / 2;
    ceil.position.set(0, H, D / 2 - 1.0);
    this.auditoriumGroup.add(ceil);

    // Back wall & front screen wall
    const frontWall = new THREE.Mesh(new THREE.PlaneGeometry(W, H), wallMat);
    frontWall.position.set(0, H / 2, -0.4);
    this.auditoriumGroup.add(frontWall);

    const backWall = new THREE.Mesh(new THREE.PlaneGeometry(W, H), wallMat);
    backWall.rotation.y = Math.PI;
    backWall.position.set(0, H / 2, D - 1.0);
    this.auditoriumGroup.add(backWall);

    // Side walls with warm sconce wash texture
    [-1, 1].forEach((side) => {
      const sw = new THREE.Mesh(new THREE.PlaneGeometry(D, H), sideWallMat);
      sw.rotation.y = side === -1 ? Math.PI / 2 : -Math.PI / 2;
      sw.position.set(side * (W / 2), H / 2, D / 2 - 1.0);
      this.auditoriumGroup.add(sw);
    });

    // Warm vertical wall-sconce lights + angled acoustic panels
    const sconceGeo = new THREE.BoxGeometry(0.06, 0.68, 0.04);
    const sconceMat = new THREE.MeshBasicMaterial({ color: 0xffd39a });
    for (let i = 0; i < numSconces; i++) {
      const sz = 2.0 + i * ((D - 4.0) / Math.max(1, numSconces - 1));
      const sy = 2.3 + (i / numSconces) * Math.max(1.5, H * 0.34);
      [-1, 1].forEach((side) => {
        const rib = new THREE.Mesh(new THREE.BoxGeometry(0.14, H, 0.16), panelMat);
        rib.position.set(side * (W / 2 - 0.07), H / 2, sz + 0.55);
        this.auditoriumGroup.add(rib);

        const sconce = new THREE.Mesh(sconceGeo, sconceMat);
        sconce.position.set(side * (W / 2 - 0.11), sy, sz);
        this.auditoriumGroup.add(sconce);

        if (i % 3 === 0) {
          const wLight = new THREE.PointLight(0xff9b4a, 3.6, 8.5, 1.7);
          wLight.position.set(side * (W / 2 - 0.7), sy, sz);
          this.auditoriumGroup.add(wLight);
        }
      });
    }

    // Ceiling recessed pin-spot lights (matching screenshot ceiling dots!)
    const spotGeo = new THREE.CircleGeometry(0.07, 12);
    const spotMat = new THREE.MeshBasicMaterial({ color: 0xffe8c7, side: THREE.DoubleSide });
    for (let zPos = 2.2; zPos < D - 1.8; zPos += 2.2) {
      [-W * 0.15, 0, W * 0.15].forEach((xPos) => {
        const dot = new THREE.Mesh(spotGeo, spotMat);
        dot.rotation.x = Math.PI / 2;
        dot.position.set(xPos, H - 0.03, zPos);
        this.auditoriumGroup.add(dot);
      });
    }

    // Cinema Screen + Frame + Stage Platform + Pleated Velvet Curtains + Speakers
    const sw = hall.screenWidth;
    const sh = hall.screenHeight;
    const scy = hall.screenCenterY;

    const frameMesh = new THREE.Mesh(
      new THREE.BoxGeometry(sw + 0.48, sh + 0.48, 0.2),
      new THREE.MeshStandardMaterial({ color: 0x050508, roughness: 0.9 })
    );
    frameMesh.position.set(0, scy, -0.16);
    this.auditoriumGroup.add(frameMesh);

    // Stage apron below screen
    const stageMesh = new THREE.Mesh(
      new THREE.BoxGeometry(W - 0.6, 0.36, 1.4),
      new THREE.MeshStandardMaterial({ color: 0x131018, roughness: 0.9 })
    );
    stageMesh.position.set(0, 0.18, 0.35);
    this.auditoriumGroup.add(stageMesh);

    const screenTex = this._buildScreenTexture();
    const screenMat = new THREE.MeshBasicMaterial({ map: screenTex });
    const screenMesh = new THREE.Mesh(new THREE.PlaneGeometry(sw, sh), screenMat);
    screenMesh.position.set(0, scy, 0.0);
    this.auditoriumGroup.add(screenMesh);

    // Subtle atmospheric projector beam from rear booth toward screen
    const beamLen = Math.max(8, D - 2.0);
    const beamGeo = new THREE.ConeGeometry(sw * 0.42, beamLen, 24, 1, true);
    const beamMat = new THREE.MeshBasicMaterial({
      color: 0xffdfb8,
      transparent: true,
      opacity: 0.028,
      side: THREE.DoubleSide,
      depthWrite: false,
      blending: THREE.AdditiveBlending,
    });
    const beam = new THREE.Mesh(beamGeo, beamMat);
    beam.rotation.x = -Math.PI / 2;
    beam.position.set(0, (H - 0.6 + scy) / 2, beamLen / 2 + 0.5);
    this.auditoriumGroup.add(beam);

    // Pleated side curtains & speaker towers flanking screen
    const curtainMat = new THREE.MeshStandardMaterial({ color: 0x3f0912, roughness: 0.9 });
    const speakerMat = new THREE.MeshStandardMaterial({ color: 0x0c0c10, roughness: 0.65, metalness: 0.2 });
    const curtainW = Math.max(0.8, (W - sw) / 2);
    [-1, 1].forEach((side) => {
      const pleatCount = Math.max(4, Math.floor(curtainW / 0.28));
      const pGeo = new THREE.CylinderGeometry(0.16, 0.16, H - 0.4, 10);
      for (let p = 0; p < pleatCount; p++) {
        const pleat = new THREE.Mesh(pGeo, curtainMat);
        const offset = sw / 2 + 0.25 + (p + 0.5) * (curtainW / pleatCount);
        pleat.position.set(side * offset, (H - 0.4) / 2, -0.05);
        this.auditoriumGroup.add(pleat);
      }
      // Speaker stack beside screen
      const spk = new THREE.Mesh(new THREE.BoxGeometry(0.55, 1.45, 0.45), speakerMat);
      spk.position.set(side * (sw / 2 + 0.48), 1.08, 0.25);
      this.auditoriumGroup.add(spk);
    });

    // Tiered stadium risers & contoured cinema seats
    const riserMat = new THREE.MeshStandardMaterial({ color: 0x101017, map: fabricTex, roughness: 0.92 });
    const riserLedMat = new THREE.MeshBasicMaterial({ color: 0xf59e0b, transparent: true, opacity: 0.65 });
    const armMat = new THREE.MeshStandardMaterial({ color: 0x14141c, roughness: 0.55, metalness: 0.18 });
    const cupMat = new THREE.MeshStandardMaterial({ color: 0x09090d, roughness: 0.4, metalness: 0.4 });

    // Contoured seat geometries
    const cushionGeo = new THREE.BoxGeometry(0.46, 0.13, 0.45);
    const backGeo = new THREE.BoxGeometry(0.45, 0.64, 0.11);
    const headGeo = new THREE.CylinderGeometry(0.11, 0.12, 0.40, 12);
    const armGeo = new THREE.BoxGeometry(0.06, 0.17, 0.39);
    const cupGeo = new THREE.CylinderGeometry(0.035, 0.032, 0.04, 10);

    rows.forEach((row) => {
      if (row.isSpacer) return;
      this.rowCellsMap.set(row.rowIdx, row.cells || []);

      // Riser step under row + subtle LED edge trim
      const riserH = Math.max(0.18, row.floorY + 0.12);
      const riser = new THREE.Mesh(
        new THREE.BoxGeometry(W - 0.4, riserH, hall.rowPitch + 0.04),
        riserMat
      );
      riser.position.set(0, row.floorY - riserH / 2, row.z);
      this.auditoriumGroup.add(riser);

      (row.cells || []).forEach((cell) => {
        if (cell.kind === "aisle") {
          const strip = new THREE.Mesh(new THREE.BoxGeometry(0.22, 0.014, 0.05), riserLedMat);
          strip.position.set(cell.x, row.floorY + 0.008, row.z - 0.38);
          this.auditoriumGroup.add(strip);
          return;
        }
        if (cell.kind !== "seat") return;

        this.seatMap.set(cell.seatKey, cell);

        const g = new THREE.Group();
        g.position.set(cell.x, row.floorY, row.z);

        const matBody = new THREE.MeshStandardMaterial({
          color: 0x7c1622,
          map: fabricTex,
          roughness: 0.78,
          metalness: 0.05,
          transparent: true,
          opacity: 1.0,
        });
        const matHead = new THREE.MeshStandardMaterial({
          color: 0x8e1b29,
          map: fabricTex,
          roughness: 0.7,
          metalness: 0.05,
          transparent: true,
          opacity: 1.0,
        });

        const cushion = new THREE.Mesh(cushionGeo, matBody);
        cushion.position.set(0, 0.42, 0);

        const backrest = new THREE.Mesh(backGeo, matBody);
        backrest.position.set(0, 0.75, 0.21);
        backrest.rotation.x = 0.09;

        const headrest = new THREE.Mesh(headGeo, matHead);
        headrest.rotation.z = Math.PI / 2;
        headrest.position.set(0, 1.11, 0.24);

        const armL = new THREE.Mesh(armGeo, armMat);
        armL.position.set(-0.24, 0.56, 0.02);
        const armR = new THREE.Mesh(armGeo, armMat);
        armR.position.set(0.24, 0.56, 0.02);
        const cupR = new THREE.Mesh(cupGeo, cupMat);
        cupR.position.set(0.24, 0.65, -0.13);

        g.add(cushion, backrest, headrest, armL, armR, cupR);
        [cushion, backrest, headrest].forEach((m) => {
          m.userData.seatKey = cell.seatKey;
          this.pickables.push(m);
        });

        this.seatsGroup.add(g);
        this.seatMeshes.set(cell.seatKey, { group: g, matBody, matHead, cell });
      });
    });

    this.hallDistance = Math.max(18, hall.hallDepth * 0.98);
    this._refreshSeatMaterials();
  }

  _refreshSeatMaterials() {
    const activeSeat = this.activeSeatKey ? this.seatMap.get(this.activeSeatKey) : null;
    const selSet = new Set(this.selectedKeys);

    for (const [key, item] of this.seatMeshes.entries()) {
      const { cell, matBody, matHead } = item;
      const isActive = key === this.activeSeatKey;
      const isSelected = selSet.has(key);

      let bodyHex = 0x7c1622;
      let headHex = 0x8e1b29;
      let emissiveHex = 0x000000;
      let emissiveInt = 0.0;
      let opacity = 1.0;

      if (this.heatmapMode && cell.pov) {
        const hc = scoreColorHex(cell.pov.score);
        bodyHex = cell.status === "sold" ? 0x1d1f29 : hc;
        headHex = cell.status === "sold" ? 0x262936 : hc;
      } else if (cell.status === "sold") {
        bodyHex = 0x1a1c24;
        headHex = 0x242733;
      } else if (cell.status === "bestseller") {
        bodyHex = 0x8d2028;
        headHex = 0xc58a2d;
      } else if (cell.status === "accessible") {
        bodyHex = 0x1e487a;
        headHex = 0x38bdf8;
      }

      if (isSelected) {
        bodyHex = 0x1e9e54;
        headHex = 0x4ade80;
        emissiveHex = 0x14532d;
        emissiveInt = 0.35;
      }
      if (isActive) {
        bodyHex = 0xd9383a;
        headHex = 0xf2ede8; // Crisp ivory/coral headrest marker like attached screenshot
        emissiveHex = 0xff4b4b;
        emissiveInt = 0.32;
      }

      // Clear View Mode: make rows strictly in front of active seat semi-translucent!
      if (this.clearView && activeSeat && this.viewMode === "seat") {
        if (cell.z < activeSeat.z - 0.15) {
          opacity = 0.22;
        }
      }

      matBody.color.setHex(bodyHex);
      matHead.color.setHex(headHex);
      matBody.emissive.setHex(emissiveHex);
      matHead.emissive.setHex(emissiveHex);
      matBody.emissiveIntensity = emissiveInt;
      matHead.emissiveIntensity = emissiveInt;
      matBody.opacity = opacity;
      matHead.opacity = opacity;
      matBody.depthWrite = opacity > 0.5;
      matHead.depthWrite = opacity > 0.5;
    }
  }

  _refreshSightlineCone() {
    const THREE = this.THREE;
    this._clearGroup(this.sightlineGroup);
    if (!this.clearView || !this.activeSeatKey || this.viewMode !== "seat") return;

    const seat = this.seatMap.get(this.activeSeatKey);
    const hall = this.data?.layout?.hall;
    if (!seat || !hall) return;

    const sw = hall.screenWidth / 2;
    const sh = hall.screenHeight / 2;
    const scy = hall.screenCenterY;

    const eye = new THREE.Vector3(seat.x, seat.eyeY - 0.05, seat.z);
    const corners = [
      new THREE.Vector3(-sw, scy + sh, 0.02),
      new THREE.Vector3(sw, scy + sh, 0.02),
      new THREE.Vector3(sw, scy - sh, 0.02),
      new THREE.Vector3(-sw, scy - sh, 0.02),
    ];

    const lineMat = new THREE.LineBasicMaterial({
      color: 0x38bdf8,
      transparent: true,
      opacity: 0.45,
    });
    corners.forEach((c) => {
      const geo = new THREE.BufferGeometry().setFromPoints([eye, c]);
      this.sightlineGroup.add(new THREE.Line(geo, lineMat));
    });
  }

  _updateCameraGoals() {
    const hall = this.data?.layout?.hall || { screenCenterY: 4.5, hallDepth: 22 };
    if (this.viewMode === "seat") {
      // Strictly use an actually selected seat for Seat POV (or neutral center if 0 selected)
      const validActive = this.activeSeatKey && this.selectedKeys.includes(this.activeSeatKey)
        ? this.activeSeatKey
        : (this.selectedKeys[0] || null);
      const seat = validActive ? this.seatMap.get(validActive) : null;
      const sx = seat ? seat.x : 0;
      const sy = seat ? seat.eyeY : 3.2;
      const sz = seat ? seat.z : Math.max(8.0, hall.hallDepth * 0.56);

      this.goalPos = { x: sx, y: sy, z: sz };
      const dist = Math.max(4, sz);
      const basePitch = Math.atan2(hall.screenCenterY - sy, dist);
      const baseYaw = Math.atan2(-sx, dist);

      const yaw = baseYaw + this.yawOffset;
      const pitch = basePitch + this.pitchOffset;
      const lookDist = dist;

      this.goalTarget = {
        x: sx + Math.sin(yaw) * Math.cos(pitch) * lookDist,
        y: sy + Math.sin(pitch) * lookDist,
        z: sz - Math.cos(yaw) * Math.cos(pitch) * lookDist,
      };
    } else {
      const cz = hall.hallDepth * 0.48;
      this.goalTarget = { x: 0, y: 2.6, z: cz * 0.55 };
      const r = this.hallDistance;
      this.goalPos = {
        x: Math.sin(this.hallAzimuth) * Math.cos(this.hallElevation) * r,
        y: 2.6 + Math.sin(this.hallElevation) * r,
        z: cz * 0.55 + Math.cos(this.hallAzimuth) * Math.cos(this.hallElevation) * r,
      };
    }
  }

  _snapCameraToGoal() {
    this._updateCameraGoals();
    this.camPos = { ...this.goalPos };
    this.camTarget = { ...this.goalTarget };
    this.fov = this.goalFov;
  }

  _animate() {
    if (this.disposed) return;
    requestAnimationFrame(() => this._animate());

    const now = performance.now();
    const dt = Math.min(0.05, Math.max(0.001, (now - this._lastFrameTs) / 1000));
    this._lastFrameTs = now;

    // Gentle inertia glide after releasing drag
    if (!this.isDragging && (Math.abs(this.yawVel) > 0.0002 || Math.abs(this.pitchVel) > 0.0002)) {
      if (this.viewMode === "seat") {
        this.yawOffset = Math.max(-1.25, Math.min(1.25, this.yawOffset + this.yawVel));
        this.pitchOffset = Math.max(-0.55, Math.min(0.65, this.pitchOffset + this.pitchVel));
      } else {
        this.hallAzimuth += this.yawVel;
        this.hallElevation = Math.max(0.18, Math.min(1.25, this.hallElevation + this.pitchVel));
      }
      const damp = Math.exp(-9.0 * dt);
      this.yawVel *= damp;
      this.pitchVel *= damp;
      this._updateCameraGoals();
    }

    // Frame-rate independent smooth exponential damping
    const lerp = 1 - Math.exp(-9.5 * dt);
    this.camPos.x += (this.goalPos.x - this.camPos.x) * lerp;
    this.camPos.y += (this.goalPos.y - this.camPos.y) * lerp;
    this.camPos.z += (this.goalPos.z - this.camPos.z) * lerp;

    this.camTarget.x += (this.goalTarget.x - this.camTarget.x) * lerp;
    this.camTarget.y += (this.goalTarget.y - this.camTarget.y) * lerp;
    this.camTarget.z += (this.goalTarget.z - this.camTarget.z) * lerp;

    if (Math.abs(this.fov - this.goalFov) > 0.03) {
      this.fov += (this.goalFov - this.fov) * lerp;
      this.camera.fov = this.fov;
      this.camera.updateProjectionMatrix();
    }

    this.camera.position.set(this.camPos.x, this.camPos.y, this.camPos.z);
    this.camera.lookAt(this.camTarget.x, this.camTarget.y, this.camTarget.z);
    this.renderer.render(this.scene, this.camera);
  }

  _pickSeatAtEvent(e) {
    if (!this.raycaster || !this.camera || this.pickables.length === 0) return null;
    const rect = this.canvas.getBoundingClientRect();
    this.pointerNDC.x = ((e.clientX - rect.left) / rect.width) * 2 - 1;
    this.pointerNDC.y = -((e.clientY - rect.top) / rect.height) * 2 + 1;
    this.raycaster.setFromCamera(this.pointerNDC, this.camera);
    const hits = this.raycaster.intersectObjects(this.pickables, false);
    if (hits.length > 0) {
      const seatKey = hits[0].object.userData?.seatKey;
      if (seatKey && seatKey !== this.activeSeatKey) {
        return { seat: this.seatMap.get(seatKey), x: e.clientX - rect.left, y: e.clientY - rect.top };
      }
      // If active seat in Hall mode, still return it
      if (seatKey && this.viewMode === "hall") {
        return { seat: this.seatMap.get(seatKey), x: e.clientX - rect.left, y: e.clientY - rect.top };
      }
    }
    return null;
  }

  _handleHover(e) {
    const hit = this._pickSeatAtEvent(e);
    if (!hit || !hit.seat) {
      this.tooltipEl.style.display = "none";
      this.canvas.style.cursor = this.isDragging ? "grabbing" : "grab";
      return;
    }
    const s = hit.seat;
    const score = s.pov?.score ?? 70;
    const qLabel = s.pov?.label ?? "View";
    const dotColor = s.status === "sold" ? "#9ca3af" : (score >= 85 ? "#22c55e" : score >= 65 ? "#f59e0b" : "#ef4444");
    const soldTag = s.status === "sold" ? " (Sold)" : "";

    this.tooltipEl.innerHTML = `<span class="tt-dot" style="background:${dotColor}"></span><strong>${s.label}</strong> · ${qLabel} · ${score}${soldTag}`;
    this.tooltipEl.style.left = `${hit.x}px`;
    this.tooltipEl.style.top = `${hit.y}px`;
    this.tooltipEl.style.display = "flex";
    this.canvas.style.cursor = this.viewMode === "hall" && s.status !== "sold" ? "pointer" : (this.isDragging ? "grabbing" : "grab");
  }

  _handleCanvasClick(e) {
    // Only pick seats on 3D canvas in Hall overview mode; in Seat POV mode dragging/clicking is strictly for looking around
    if (this.viewMode !== "hall") return;
    const hit = this._pickSeatAtEvent(e);
    if (!hit || !hit.seat) return;
    this._selectOrPreviewSeat(hit.seat.seatKey, true);
  }

  _isBookableCell(cell) {
    if (!cell || cell.kind !== "seat") return false;
    return (
      cell.status === "available" ||
      cell.status === "bestseller" ||
      cell.status === "accessible" ||
      cell.status === "companion"
    );
  }

  _selectOrPreviewSeat(seatKey, switchToSeatMode = false) {
    const seat = this.seatMap.get(seatKey);
    if (!this._isBookableCell(seat)) return;

    const targetQty = Math.max(1, Math.min(10, Number(this.data?.maxTickets || 2)));

    // If user clicks a seat that is already selected while holding full targetQty, switch POV to that seat
    if (this.selectedKeys.includes(seatKey) && this.selectedKeys.length === targetQty) {
      this._switchPovToSelectedSeat(seatKey);
      return;
    }

    // BookMyShow-style contiguous block selection for `need` seats
    const isAppending = this.selectedKeys.length > 0 && this.selectedKeys.length < targetQty;
    const need = isAppending ? (targetQty - this.selectedKeys.length) : targetQty;

    const rowCells = this.rowCellsMap.get(seat.rowIdx) || [];
    const colIdx = seat.colIdx;
    let left = colIdx;
    while (left > 0 && this._isBookableCell(rowCells[left - 1]) && ! (isAppending && this.selectedKeys.includes(rowCells[left - 1].seatKey))) {
      left--;
    }
    let right = colIdx;
    while (right + 1 < rowCells.length && this._isBookableCell(rowCells[right + 1]) && ! (isAppending && this.selectedKeys.includes(rowCells[right + 1].seatKey))) {
      right++;
    }

    const run = [];
    for (let i = left; i <= right; i++) {
      const c = rowCells[i];
      if (!isAppending || !this.selectedKeys.includes(c.seatKey)) {
        run.push(c);
      }
    }

    const clickPos = Math.max(0, run.findIndex((c) => c.seatKey === seatKey));
    let picked = [];
    if (clickPos + need <= run.length) {
      picked = run.slice(clickPos, clickPos + need);
    } else if (run.length >= need) {
      picked = run.slice(run.length - need, run.length);
    } else {
      picked = run;
    }

    const pickedKeys = picked.map((c) => c.seatKey);
    if (isAppending) {
      this.selectedKeys = [...this.selectedKeys, ...pickedKeys.filter((k) => !this.selectedKeys.includes(k))];
    } else {
      this.selectedKeys = pickedKeys;
    }
    this.activeSeatKey = this.selectedKeys.includes(seatKey) ? seatKey : (this.selectedKeys[0] || null);

    if (switchToSeatMode && this.viewMode === "hall") {
      this.viewMode = "seat";
      this.rootEl.querySelector("#btn-mode-seat").classList.add("active");
      this.rootEl.querySelector("#btn-mode-hall").classList.remove("active");
    }

    this.yawOffset = 0;
    this.pitchOffset = 0;
    this._updateCameraGoals();
    this._refreshSeatMaterials();
    this._refreshSightlineCone();
    this._refresh2DGridClasses();
    this._renderBadges();
    this._updateTelemetry();
    this._updateCaption();

    // Sync selection back to Streamlit Python tagged with current pythonSyncVersion
    this.component.setStateValue("selection", {
      selectedSeats: [...this.selectedKeys],
      activeSeatKey: this.activeSeatKey,
      syncVersion: this._lastPythonSyncVersion,
    });
  }

  _switchPovToSelectedSeat(seatKey) {
    if (!this.selectedKeys.includes(seatKey)) return;
    this.activeSeatKey = seatKey;
    if (this.viewMode === "hall") {
      this.viewMode = "seat";
      this.rootEl.querySelector("#btn-mode-seat").classList.add("active");
      this.rootEl.querySelector("#btn-mode-hall").classList.remove("active");
    }
    this.yawOffset = 0;
    this.pitchOffset = 0;
    this._updateCameraGoals();
    this._refreshSeatMaterials();
    this._refreshSightlineCone();
    this._refresh2DGridClasses();
    this._renderBadges();
    this._updateTelemetry();
    this._updateCaption();

    this.component.setStateValue("selection", {
      selectedSeats: [...this.selectedKeys],
      activeSeatKey: this.activeSeatKey,
      syncVersion: this._lastPythonSyncVersion,
    });
  }

  _renderBadges() {
    this.badgesEl.innerHTML = "";
    const targetQty = Math.max(1, Math.min(10, Number(this.data?.maxTickets || 2)));
    if (this.selectedKeys.length === 0) {
      const hint = document.createElement("span");
      hint.className = "seat-badge";
      hint.style.cursor = "default";
      hint.textContent = `Select ${targetQty} seat${targetQty > 1 ? "s" : ""} below`;
      this.badgesEl.appendChild(hint);
      return;
    }

    this.selectedKeys.forEach((key) => {
      const s = this.seatMap.get(key);
      if (!s) return;
      const b = document.createElement("button");
      b.className = "seat-badge" + (key === this.activeSeatKey ? " active-pov" : "");
      b.textContent = key === this.activeSeatKey ? `👁 ${s.label}` : s.label;
      b.title = `Switch 3D POV to selected seat ${s.label} (${s.areaName} ₹${s.price})`;
      b.onclick = () => this._switchPovToSelectedSeat(key);
      this.badgesEl.appendChild(b);
    });
  }

  _updateTelemetry() {
    const s = this.activeSeatKey ? this.seatMap.get(this.activeSeatKey) : null;
    if (!s || !s.pov) {
      this.telemetryEl.innerHTML = "";
      return;
    }
    const p = s.pov;
    this.telemetryEl.innerHTML = `
      <span class="tel-pill"><strong>${p.score}/100</strong> ${p.label}</span>
      <span class="tel-pill">Dist <strong>${p.distanceM}m</strong></span>
      <span class="tel-pill">Angle <strong>${p.horizAngleDeg}°</strong></span>
      <span class="tel-pill">Fill <strong>${p.screenFillPct}%</strong></span>
    `;
  }

  _updateCaption() {
    if (this.viewMode === "hall") {
      this.captionEl.textContent = "3D Hall Overview · drag to orbit, scroll to zoom, click any available seat";
      return;
    }
    if (this.selectedKeys.length === 0) {
      this.captionEl.textContent = "Select one or more available seats below to preview their 3D POV";
      return;
    }
    const s = this.activeSeatKey ? this.seatMap.get(this.activeSeatKey) : null;
    const label = s ? `${s.label} (${s.areaName})` : "Selected Seat";
    const extra = this.clearView ? " · Clear View ON" : "";
    this.captionEl.textContent = `Your view from ${label}${extra} · click selected badges above to switch seat POV`;
  }

  _render2DSeatMap() {
    const rows = this.data?.layout?.rows || [];
    const maxCols = Number(this.data?.layout?.hall?.maxCols || 0) || Math.max(
      ...rows.map((r) => (r.cells || []).length),
      0
    );
    this.seatGridEl.innerHTML = "";
    const inner = document.createElement("div");
    inner.className = "pov-seat-grid-inner";
    this.seatGridEl.appendChild(inner);

    let lastAreaKey = null;

    rows.forEach((row) => {
      if (row.isSpacer) {
        const sp = document.createElement("div");
        sp.className = "seat-row spacer-row";
        inner.appendChild(sp);
        return;
      }

      const areaKey = `${row.areaId}|${row.areaName}`;
      if (areaKey !== lastAreaKey && row.areaName) {
        lastAreaKey = areaKey;
        const tb = document.createElement("div");
        tb.className = "tier-banner";
        const priceStr = row.price ? `₹${Number(row.price).toFixed(2)}` : "";
        tb.innerHTML = `<span>${row.areaName}</span><span>${priceStr}</span>`;
        inner.appendChild(tb);
      }

      const rowEl = document.createElement("div");
      rowEl.className = "seat-row";

      const lblL = document.createElement("span");
      lblL.className = "row-label";
      lblL.textContent = row.rowLabel || "";
      rowEl.appendChild(lblL);

      const cells = row.cells || [];
      for (let cIdx = 0; cIdx < maxCols; cIdx++) {
        const cell = cells[cIdx];
        if (!cell || cell.kind === "aisle") {
          const sp = document.createElement("span");
          sp.className = "seat-aisle";
          rowEl.appendChild(sp);
          continue;
        }
        if (cell.kind !== "seat") {
          const sp = document.createElement("span");
          sp.className = "seat-aisle";
          rowEl.appendChild(sp);
          continue;
        }

        const btn = document.createElement("button");
        btn.className = "seat-btn";
        btn.dataset.seatKey = cell.seatKey;
        btn.textContent = cell.seatNumber;
        const sc = cell.pov?.score ?? "";
        const ql = cell.pov?.label ?? "";
        if (cell.status === "sold") {
          btn.disabled = true;
          btn.title = `${cell.label} · Sold Out`;
        } else {
          btn.title = `${cell.label} · ${cell.areaName} ₹${cell.price} · POV ${sc}/100 (${ql})`;
          btn.onclick = () => this._selectOrPreviewSeat(cell.seatKey, true);
        }
        rowEl.appendChild(btn);
      }

      const lblR = document.createElement("span");
      lblR.className = "row-label";
      lblR.textContent = row.rowLabel || "";
      rowEl.appendChild(lblR);

      inner.appendChild(rowEl);
    });

    this._refresh2DGridClasses();
  }

  _refresh2DGridClasses() {
    const selSet = new Set(this.selectedKeys);
    const buttons = this.seatGridEl.querySelectorAll(".seat-btn");
    buttons.forEach((btn) => {
      const key = btn.dataset.seatKey;
      const seat = this.seatMap.get(key);
      if (!seat) return;
      btn.classList.remove("bestseller", "accessible", "sold", "selected", "active-pov");
      if (seat.status === "sold") btn.classList.add("sold");
      else if (seat.status === "bestseller") btn.classList.add("bestseller");
      else if (seat.status === "accessible") btn.classList.add("accessible");

      if (selSet.has(key)) btn.classList.add("selected");
      if (key === this.activeSeatKey) btn.classList.add("active-pov");
    });
  }

  dispose() {
    this.disposed = true;
    this._resizeObserver?.disconnect();
    this.renderer?.dispose();
  }
}

export default function(component) {
  const { parentElement } = component;
  if (!parentElement.__povEngine) {
    const engine = new PovCinemaEngine(parentElement, component);
    parentElement.__povEngine = engine;
    engine.init();
  } else {
    parentElement.__povEngine.component = component;
    parentElement.__povEngine.updateData(component.data || {}, false);
  }

  return () => {
    setTimeout(() => {
      if (!parentElement.isConnected && parentElement.__povEngine) {
        parentElement.__povEngine.dispose();
        delete parentElement.__povEngine;
      }
    }, 150);
  };
}
"""

def _get_pov_component():
    """Register or retrieve the pov_cinema_3d component on the active Streamlit runtime."""
    return st.components.v2.component(
        "pov_cinema_3d",
        html=_HTML,
        css=_CSS,
        js=_JS,
        isolate_styles=True,
    )


def render_pov_theater(
    *,
    key: str,
    layout: dict,
    movie: dict,
    showtime: dict,
    banner_data_uri: str,
    selected_seats: list[str],
    active_seat_key: str | None,
    max_tickets: int,
    layout_signature: str,
    python_sync_version: int = 0,
    on_selection_change=None,
):
    """Mount or update the bidirectional 3D Cinema POV + 2D Seat Map component."""
    payload = {
        "layout": layout,
        "movie": movie,
        "showtime": showtime,
        "bannerDataUri": banner_data_uri,
        "selectedSeats": selected_seats,
        "activeSeatKey": active_seat_key,
        "maxTickets": max_tickets,
        "layoutSignature": layout_signature,
        "pythonSyncVersion": python_sync_version,
    }
    pov_comp = _get_pov_component()
    return pov_comp(
        key=key,
        data=payload,
        default={"selection": {"selectedSeats": selected_seats, "activeSeatKey": active_seat_key, "syncVersion": python_sync_version}},
        on_selection_change=on_selection_change or (lambda: None),
        width="stretch",
        height="content",
    )
