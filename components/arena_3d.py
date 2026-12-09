"""Bidirectional Streamlit v2 component: Photorealistic 3D Stadium & Event Venue POV.

Renders:
- Daylight 3D Sports Stadium (sky dome, steel roof truss, jumbotrons, stepped concrete
  terraces, cyan/grey aisle steps, glass front railings, football/cricket turf, and
  thousands of sculpted crimson stadium bucket seats via InstancedMesh).
- Concert & Theatre Arena (illuminated stage, overhead truss lights, speaker towers,
  terraced seating decks with individual clickable 3D seats).
- Interactive 2D SVG Aerial Map + Stand/Zone Seat Grid synced 1:1 with per-seat 3D POV.
"""

from __future__ import annotations

import streamlit as st

_HTML = """
<div id="arena-root" class="arena-root">
  <div id="arena-stage" class="arena-stage">
    <canvas id="arena-canvas" class="arena-canvas"></canvas>

    <div class="arena-hud-tl">
      <div class="arena-segmented">
        <button id="abtn-mode-pov" class="arena-seg-btn active" title="First-person view from selected seat / stand">
          <span>👁</span> Seat POV
        </button>
        <button id="abtn-mode-aerial" class="arena-seg-btn" title="360° 3D Stadium / Arena Overview">
          <span>🛰️</span> Aerial 3D
        </button>
      </div>
      <button id="abtn-clear-view" class="arena-pill-btn" title="Highlight sightline rays to pitch/stage">
        ✨ Sightline
      </button>
      <button id="abtn-heatmap" class="arena-pill-btn" title="Color stands by optical POV score (0-100)">
        🔥 POV Map
      </button>
    </div>

    <div class="arena-hud-tr">
      <div id="arena-selected-badge" class="arena-selected-badge">Select a stand & seat below</div>
      <button id="abtn-reset-gaze" class="arena-pill-btn" title="Re-center gaze">⌖ Center</button>
    </div>

    <div id="arena-tooltip" class="arena-tooltip" style="display:none;"></div>

    <div class="arena-hud-bottom">
      <div id="arena-telemetry" class="arena-telemetry"></div>
      <div id="arena-caption" class="arena-caption">Drag to look around · Click any seat in 3D or below for exact POV</div>
      <div class="arena-bottom-actions">
        <button id="abtn-trailer" class="arena-action-btn" style="display:none;">▶ Preview</button>
        <button id="abtn-fullscreen" class="arena-action-btn" title="Toggle Fullscreen">⛶</button>
      </div>
    </div>

    <div id="arena-trailer-modal" class="arena-trailer-modal" style="display:none;">
      <div class="arena-trailer-box">
        <button id="abtn-close-trailer" class="arena-trailer-close">✕ Close</button>
        <iframe id="arena-trailer-frame" src="" allow="autoplay; encrypted-media" allowfullscreen></iframe>
      </div>
    </div>

    <div id="arena-loading" class="arena-loading">Building 3D Stadium & Venue POV...</div>
  </div>

  <!-- Synchronized 2D Aerial Map + Stand Picker + Per-Stand Seat Map -->
  <div class="arena-map-panel">
    <div class="arena-map-header">
      <div>
        <div class="arena-map-title">Live BookMyShow Stands & Interactive Seat Map</div>
        <div id="arena-map-subtitle" class="arena-map-subtitle">Step 1: Click an open stand/zone · Step 2: Pick your exact seats for 3D POV</div>
      </div>
      <div class="arena-legend">
        <span class="aleg"><i class="abox avail"></i> Available</span>
        <span class="aleg"><i class="abox active"></i> Active POV</span>
        <span class="aleg"><i class="abox sel"></i> Selected</span>
        <span class="aleg"><i class="abox sold"></i> Sold Out</span>
      </div>
    </div>

    <div id="arena-grid-wrap" class="arena-grid-wrap">
      <div id="arena-svg-wrap" class="arena-svg-wrap"></div>
      <div id="arena-zones-list" class="arena-zones-list"></div>
    </div>

    <!-- Per-Stand Individual Seat Grid -->
    <div id="arena-seat-drawer" class="arena-seat-drawer" style="display:none;">
      <div class="seat-drawer-head">
        <span id="seat-drawer-title" class="seat-drawer-title">Stand Seats</span>
        <span id="seat-drawer-hint" class="seat-drawer-hint">Click any seat to select your block & preview its 3D row POV</span>
      </div>
      <div id="seat-drawer-grid" class="seat-drawer-grid"></div>
    </div>
  </div>
</div>
"""

_CSS = """
.arena-root {
  font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
  color: #f4f4f6;
  background: #090a10;
  border-radius: 16px;
  overflow: hidden;
  border: 1px solid rgba(255,255,255,0.08);
  box-shadow: 0 20px 60px rgba(0,0,0,0.65);
  user-select: none;
}
.arena-stage {
  position: relative;
  width: 100%;
  height: 510px;
  background: #0b1120;
  overflow: hidden;
}
.arena-stage:fullscreen {
  height: 100vh !important;
  width: 100vw !important;
}
.arena-canvas {
  width: 100%;
  height: 100%;
  display: block;
  cursor: grab;
}
.arena-canvas:active { cursor: grabbing; }

.arena-hud-tl {
  position: absolute;
  top: 14px;
  left: 16px;
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  align-items: center;
  z-index: 12;
}
.arena-segmented {
  display: inline-flex;
  background: rgba(15, 18, 28, 0.8);
  backdrop-filter: blur(14px);
  border: 1px solid rgba(255,255,255,0.14);
  border-radius: 999px;
  padding: 3px;
  gap: 2px;
}
.arena-seg-btn {
  border: none;
  background: transparent;
  color: #cbd5e1;
  font-size: 12.5px;
  font-weight: 600;
  padding: 6px 13px;
  border-radius: 999px;
  cursor: pointer;
  transition: all 0.2s cubic-bezier(0.22, 1, 0.36, 1);
  display: inline-flex;
  align-items: center;
  gap: 5px;
}
.arena-seg-btn.active {
  background: #ffffff;
  color: #0f172a;
  box-shadow: 0 2px 12px rgba(255,255,255,0.25);
}
.arena-pill-btn {
  background: rgba(15, 18, 28, 0.8);
  backdrop-filter: blur(14px);
  border: 1px solid rgba(255,255,255,0.16);
  color: #f1f5f9;
  font-size: 12px;
  font-weight: 600;
  padding: 7px 12px;
  border-radius: 999px;
  cursor: pointer;
  transition: all 0.18s ease;
}
.arena-pill-btn:hover {
  border-color: rgba(255,255,255,0.4);
  background: rgba(30, 34, 48, 0.92);
}
.arena-pill-btn.active {
  background: linear-gradient(135deg, #ff5858, #e11d48);
  border-color: #fda4af;
  color: #fff;
  box-shadow: 0 0 16px rgba(244, 63, 94, 0.45);
}

.arena-hud-tr {
  position: absolute;
  top: 14px;
  right: 16px;
  display: flex;
  align-items: center;
  gap: 8px;
  z-index: 12;
}
.arena-selected-badge {
  padding: 6px 14px;
  border-radius: 999px;
  font-size: 12.5px;
  font-weight: 700;
  background: rgba(225, 29, 72, 0.92);
  border: 1px solid #fda4af;
  color: #fff;
  box-shadow: 0 4px 16px rgba(225, 29, 72, 0.42);
  max-width: 310px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.arena-tooltip {
  position: absolute;
  pointer-events: none;
  z-index: 20;
  background: rgba(255, 255, 255, 0.96);
  color: #0f172a;
  padding: 6px 12px;
  border-radius: 10px;
  font-size: 12px;
  font-weight: 600;
  box-shadow: 0 8px 24px rgba(0,0,0,0.4);
  white-space: nowrap;
  transform: translate(-50%, -135%);
  display: flex;
  align-items: center;
  gap: 6px;
}

.arena-hud-bottom {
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
.arena-hud-bottom > * { pointer-events: auto; }
.arena-telemetry {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  max-width: 360px;
}
.atel-pill {
  background: rgba(15, 18, 28, 0.82);
  backdrop-filter: blur(10px);
  border: 1px solid rgba(255,255,255,0.14);
  border-radius: 8px;
  padding: 4px 9px;
  font-size: 11px;
  color: #cbd5e1;
}
.atel-pill strong { color: #fff; }
.arena-caption {
  position: absolute;
  left: 50%;
  bottom: 2px;
  transform: translateX(-50%);
  font-size: 12px;
  color: rgba(248, 250, 252, 0.88);
  background: rgba(10, 12, 20, 0.68);
  padding: 4px 13px;
  border-radius: 999px;
  backdrop-filter: blur(8px);
  white-space: nowrap;
  pointer-events: none;
}
.arena-bottom-actions { display: flex; gap: 8px; }
.arena-action-btn {
  background: rgba(15, 18, 28, 0.85);
  backdrop-filter: blur(12px);
  border: 1px solid rgba(255,255,255,0.2);
  color: #fff;
  font-size: 12.5px;
  font-weight: 600;
  padding: 7px 14px;
  border-radius: 10px;
  cursor: pointer;
}
.arena-loading {
  position: absolute;
  inset: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  background: rgba(7, 8, 14, 0.88);
  color: #e2e8f0;
  font-size: 14px;
  font-weight: 600;
  z-index: 25;
}
.arena-trailer-modal {
  position: absolute;
  inset: 0;
  background: rgba(4, 4, 8, 0.92);
  z-index: 30;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 20px;
}
.arena-trailer-box {
  position: relative;
  width: min(760px, 95%);
  aspect-ratio: 16 / 9;
  background: #000;
  border-radius: 12px;
  overflow: hidden;
  border: 1px solid rgba(255,255,255,0.16);
}
.arena-trailer-box iframe { width: 100%; height: 100%; border: none; }
.arena-trailer-close {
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

.arena-map-panel {
  background: #0d0e15;
  border-top: 1px solid rgba(255,255,255,0.08);
  padding: 16px 18px 20px;
}
.arena-map-header {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  align-items: center;
  gap: 10px;
  margin-bottom: 14px;
}
.arena-map-title { font-size: 14px; font-weight: 700; color: #f3f4f8; }
.arena-map-subtitle { font-size: 12px; color: #94a3b8; margin-top: 2px; }
.arena-legend { display: flex; gap: 14px; font-size: 11.5px; color: #cbd5e1; }
.aleg { display: inline-flex; align-items: center; gap: 5px; }
.abox { width: 13px; height: 13px; border-radius: 3px; display: inline-block; }
.abox.avail { background: rgba(34,197,94,0.25); border: 1.5px solid #22c55e; }
.abox.active { background: #f24c4c; border: 1.5px solid #ff8787; }
.abox.sel { background: #22c55e; border: 1.5px solid #4ade80; }
.abox.sold { background: #262936; border: 1.5px solid #3c4052; }

.arena-grid-wrap {
  display: grid;
  grid-template-columns: 1.15fr 1fr;
  gap: 16px;
  align-items: start;
}
.arena-svg-wrap {
  background: #0a0b11;
  border: 1px solid rgba(255,255,255,0.08);
  border-radius: 12px;
  padding: 10px;
  display: flex;
  justify-content: center;
  align-items: center;
}
.arena-svg-wrap svg {
  width: 100%;
  max-height: 350px;
  height: auto;
}
.svg-zone { cursor: pointer; transition: opacity 0.14s ease, filter 0.14s ease; }
.svg-zone:hover { filter: brightness(1.3); }
.svg-zone.sold { cursor: not-allowed; opacity: 0.42; }

.arena-zones-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
  max-height: 360px;
  overflow-y: auto;
  padding-right: 4px;
}
.zone-card {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 10px;
  padding: 10px 13px;
  border-radius: 11px;
  background: #141520;
  border: 1px solid rgba(34, 197, 94, 0.35);
  cursor: pointer;
  text-align: left;
  width: 100%;
  color: #f3f4f8;
  transition: transform 0.14s ease, border-color 0.14s ease, background 0.14s ease;
}
.zone-card:hover {
  transform: translateY(-1px);
  background: #191b28;
  border-color: #4ade80;
}
.zone-card.active {
  background: linear-gradient(135deg, rgba(242,76,76,0.22), rgba(20,21,32,0.95));
  border-color: #f24c4c;
  box-shadow: 0 0 16px rgba(242,76,76,0.28);
}
.zone-card.sold {
  border-color: rgba(255,255,255,0.06);
  background: #101119;
  color: #6b7085;
  cursor: not-allowed;
}
.zone-name { font-size: 13px; font-weight: 700; }
.zone-meta { font-size: 11px; color: #9499b0; margin-top: 2px; }
.zone-price { font-size: 14px; font-weight: 800; color: #4ade80; white-space: nowrap; }
.zone-card.sold .zone-price { color: #5b6074; }

/* Per-Stand Individual Seat Picker */
.arena-seat-drawer {
  margin-top: 16px;
  background: #12131d;
  border: 1px solid rgba(255,255,255,0.09);
  border-radius: 12px;
  padding: 14px 16px;
}
.seat-drawer-head {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
  margin-bottom: 12px;
}
.seat-drawer-title { font-size: 13.5px; font-weight: 700; color: #ffffff; }
.seat-drawer-hint { font-size: 11.5px; color: #94a3b8; }
.seat-drawer-grid { overflow-x: auto; padding-bottom: 4px; }
.st-seat-row {
  display: flex;
  align-items: center;
  gap: 5px;
  margin-bottom: 6px;
  min-width: max-content;
}
.st-row-lbl {
  width: 34px;
  font-size: 11px;
  font-weight: 700;
  color: #94a3b8;
  text-align: right;
  padding-right: 4px;
  flex-shrink: 0;
}
.st-seat-btn {
  min-width: 28px;
  height: 26px;
  padding: 0 5px;
  border-radius: 5px 5px 3px 3px;
  font-size: 10px;
  font-weight: 700;
  border: 1.5px solid #22c55e;
  background: rgba(34, 197, 94, 0.1);
  color: #bbf7d0;
  cursor: pointer;
  transition: transform 0.12s ease, background 0.12s ease;
}
.st-seat-btn:hover { transform: scale(1.1); }
.st-seat-btn.selected {
  background: #22c55e;
  border-color: #4ade80;
  color: #052e16;
}
.st-seat-btn.active-pov {
  background: #f24c4c;
  border-color: #fda4af;
  color: #ffffff;
  box-shadow: 0 0 10px rgba(242, 76, 76, 0.55);
}

@media (max-width: 820px) {
  .arena-grid-wrap { grid-template-columns: 1fr; }
  .arena-stage { height: 390px; }
  .arena-caption { display: none; }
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
    } catch (e) {}
  }
  throw new Error("Unable to load Three.js WebGL library.");
}

function scoreColorHex(score) {
  if (score >= 88) return 0x22c55e;
  if (score >= 76) return 0x38bdf8;
  if (score >= 64) return 0xf59e0b;
  return 0xef4444;
}

class PovArenaEngine {
  constructor(rootEl, component) {
    this.rootEl = rootEl;
    this.component = component;
    this.data = component.data || {};

    this.stageEl = rootEl.querySelector("#arena-stage");
    this.canvas = rootEl.querySelector("#arena-canvas");
    this.tooltipEl = rootEl.querySelector("#arena-tooltip");
    this.loadingEl = rootEl.querySelector("#arena-loading");
    this.telemetryEl = rootEl.querySelector("#arena-telemetry");
    this.captionEl = rootEl.querySelector("#arena-caption");
    this.badgeEl = rootEl.querySelector("#arena-selected-badge");
    this.svgWrap = rootEl.querySelector("#arena-svg-wrap");
    this.zonesListEl = rootEl.querySelector("#arena-zones-list");
    this.seatDrawerEl = rootEl.querySelector("#arena-seat-drawer");
    this.seatDrawerTitleEl = rootEl.querySelector("#seat-drawer-title");
    this.seatDrawerGridEl = rootEl.querySelector("#seat-drawer-grid");
    this.trailerBtn = rootEl.querySelector("#abtn-trailer");
    this.trailerModal = rootEl.querySelector("#arena-trailer-modal");
    this.trailerFrame = rootEl.querySelector("#arena-trailer-frame");

    this.viewMode = "pov";
    this.clearView = false;
    this.heatmapMode = false;

    this.selectedZoneId = null;
    this.selectedSeatObjs = [];   // [{ id, label, rowIdx, colIdx, x, eyeY, z }]
    this.activeSeatObj = null;
    this._lastSyncVer = -1;

    this.camPos = { x: 0, y: 18, z: 54 };
    this.camTarget = { x: 0, y: 0.5, z: 0 };
    this.goalPos = { x: 0, y: 18, z: 54 };
    this.goalTarget = { x: 0, y: 0.5, z: 0 };
    this.yawOffset = 0;
    this.pitchOffset = 0;
    this.yawVel = 0;
    this.pitchVel = 0;
    this.fov = 66;
    this.goalFov = 66;
    this._lastTs = performance.now();

    this.orbitAz = 0.52;
    this.orbitEl = 0.62;
    this.orbitDist = 112;

    this.isDragging = false;
    this.dragMoved = false;
    this.lastMouse = { x: 0, y: 0 };

    this.zoneMap = new Map();
    this.zoneMeshes = new Map();
    this.zoneSeatsMap = new Map(); // zoneId -> array of seat objects
    this.activeStandPickables = [];
    this.zonePickables = [];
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
    const btnPov = this.rootEl.querySelector("#abtn-mode-pov");
    const btnAerial = this.rootEl.querySelector("#abtn-mode-aerial");
    const btnClear = this.rootEl.querySelector("#abtn-clear-view");
    const btnHeat = this.rootEl.querySelector("#abtn-heatmap");
    const btnReset = this.rootEl.querySelector("#abtn-reset-gaze");
    const btnFs = this.rootEl.querySelector("#abtn-fullscreen");
    const btnCloseT = this.rootEl.querySelector("#abtn-close-trailer");

    btnPov.onclick = () => {
      this.viewMode = "pov";
      btnPov.classList.add("active");
      btnAerial.classList.remove("active");
      if (this.zonesGroup) this.zonesGroup.visible = false;
      this.yawOffset = 0;
      this.pitchOffset = 0;
      this.goalFov = 66;
      this._updateCameraGoals();
      this._updateCaption();
    };

    btnAerial.onclick = () => {
      this.viewMode = "aerial";
      btnAerial.classList.add("active");
      btnPov.classList.remove("active");
      if (this.zonesGroup) this.zonesGroup.visible = true;
      this.goalFov = 52;
      this._updateCameraGoals();
      this._updateCaption();
    };

    btnClear.onclick = () => {
      this.clearView = !this.clearView;
      btnClear.classList.toggle("active", this.clearView);
      this._refreshZoneMaterials();
      this._refreshSightline();
    };

    btnHeat.onclick = () => {
      this.heatmapMode = !this.heatmapMode;
      btnHeat.classList.toggle("active", this.heatmapMode);
      this._refreshZoneMaterials();
    };

    btnReset.onclick = () => {
      this.yawOffset = 0;
      this.pitchOffset = 0;
      this.goalFov = this.viewMode === "pov" ? 66 : 52;
      this._updateCameraGoals();
    };

    btnFs.onclick = () => {
      if (!document.fullscreenElement) this.stageEl.requestFullscreen?.();
      else document.exitFullscreen?.();
    };

    this.trailerBtn.onclick = () => {
      const tid = this.data?.event?.trailerId;
      if (!tid) return;
      this.trailerFrame.src = `https://www.youtube.com/embed/${tid}?autoplay=1&rel=0`;
      this.trailerModal.style.display = "flex";
    };
    btnCloseT.onclick = () => {
      this.trailerFrame.src = "";
      this.trailerModal.style.display = "none";
    };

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
        if (this.viewMode === "pov") {
          const dyaw = -dx * 0.0042;
          const dpitch = -dy * 0.0038;
          this.yawOffset = Math.max(-1.6, Math.min(1.6, this.yawOffset + dyaw));
          this.pitchOffset = Math.max(-0.7, Math.min(0.6, this.pitchOffset + dpitch));
          this.yawVel = dyaw * 0.6;
          this.pitchVel = dpitch * 0.6;
        } else {
          const daz = -dx * 0.006;
          const del = dy * 0.0048;
          this.orbitAz += daz;
          this.orbitEl = Math.max(0.22, Math.min(1.32, this.orbitEl + del));
          this.yawVel = daz * 0.6;
          this.pitchVel = del * 0.6;
        }
        this._updateCameraGoals();
      } else {
        this._handleHover(e);
      }
    });

    window.addEventListener("pointerup", (e) => {
      if (this.disposed) return;
      if (this.isDragging && !this.dragMoved) {
        if (this.viewMode === "aerial") {
          const hit = this._pickZoneAtEvent(e);
          if (hit && hit.zone && hit.zone.isAvailable) {
            this._selectZone(hit.zone.zoneId, true);
          }
        } else if (this.viewMode === "pov") {
          const sHit = this._pickActiveSeatAtEvent(e);
          if (sHit && sHit.seat) {
            this._selectIndividualSeat(sHit.seat);
          }
        }
      }
      this.isDragging = false;
    });

    this.canvas.addEventListener("wheel", (e) => {
      e.preventDefault();
      if (this.viewMode === "pov") {
        this.goalFov = Math.max(24, Math.min(82, this.goalFov + e.deltaY * 0.03));
      } else {
        this.orbitDist = Math.max(28, Math.min(170, this.orbitDist + e.deltaY * 0.06));
        this._updateCameraGoals();
      }
    }, { passive: false });
  }

  _initThree() {
    const THREE = this.THREE;
    this.scene = new THREE.Scene();
    this.scene.background = new THREE.Color(0x0b1120);

    const w = this.stageEl.clientWidth || 900;
    const h = this.stageEl.clientHeight || 510;
    this.camera = new THREE.PerspectiveCamera(this.fov, w / h, 0.15, 500);

    this.renderer = new THREE.WebGLRenderer({ canvas: this.canvas, antialias: true });
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    this.renderer.setSize(w, h, false);
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping;
    this.renderer.toneMappingExposure = 1.1;

    this.raycaster = new THREE.Raycaster();
    this.pointerNDC = new THREE.Vector2();

    this.envGroup = new THREE.Group();
    this.bowlSeatsGroup = new THREE.Group();
    this.zonesGroup = new THREE.Group();
    this.activeStandSeatsGroup = new THREE.Group();
    this.sightlineGroup = new THREE.Group();
    this.scene.add(this.envGroup, this.bowlSeatsGroup, this.zonesGroup, this.activeStandSeatsGroup, this.sightlineGroup);

    this._resizeObserver = new ResizeObserver(() => {
      if (this.disposed || !this.renderer) return;
      const rw = this.stageEl.clientWidth || 900;
      const rh = this.stageEl.clientHeight || 510;
      this.camera.aspect = rw / rh;
      this.camera.updateProjectionMatrix();
      this.renderer.setSize(rw, rh, false);
    });
    this._resizeObserver.observe(this.stageEl);
  }

  updateData(newData, forceRebuild = false) {
    const prevKey = this.data?.layoutSignature || "";
    const nextKey = newData?.layoutSignature || "";
    const nextVer = Number(newData?.pythonSyncVersion ?? 0);
    this.data = newData || {};

    if (this.data?.event?.trailerId) this.trailerBtn.style.display = "inline-flex";
    else this.trailerBtn.style.display = "none";

    if (forceRebuild || prevKey !== nextKey) {
      this.selectedZoneId = this.data.selectedZoneId || null;
      this.selectedSeatObjs = [];
      this.activeSeatObj = null;
      this._lastSyncVer = nextVer;
      this._buildEnvironmentAndZones();
      this._render2DMaps();
      this._buildActiveStandSeats();
      this._snapCameraToGoal();
    } else if (nextVer !== this._lastSyncVer) {
      this._lastSyncVer = nextVer;
      this.selectedZoneId = this.data.selectedZoneId || null;
      if (!this.selectedZoneId) {
        this.selectedSeatObjs = [];
        this.activeSeatObj = null;
      }
      this._refreshZoneMaterials();
      this._buildActiveStandSeats();
      this._refresh2DStates();
      this._updateCameraGoals();
    }

    this._updateHud();
    this._refreshSightline();
  }

  _clearGroup(grp) {
    while (grp.children.length > 0) {
      const ch = grp.children.pop();
      ch.traverse?.((o) => {
        o.geometry?.dispose?.();
        if (o.material) {
          if (Array.isArray(o.material)) o.material.forEach((m) => m.dispose());
          else o.material.dispose();
        }
      });
    }
  }

  _makeSkyTexture() {
    const THREE = this.THREE;
    const c = document.createElement("canvas");
    c.width = 512;
    c.height = 256;
    const ctx = c.getContext("2d");
    const grad = ctx.createLinearGradient(0, 0, 0, 256);
    grad.addColorStop(0, "#2f78c4");
    grad.addColorStop(0.45, "#72b4eb");
    grad.addColorStop(0.85, "#cbe7fb");
    grad.addColorStop(1, "#e8f4fc");
    ctx.fillStyle = grad;
    ctx.fillRect(0, 0, 512, 256);
    // Soft daylight clouds
    ctx.fillStyle = "rgba(255, 255, 255, 0.55)";
    for (let i = 0; i < 16; i++) {
      const x = (i * 47 + 20) % 512;
      const y = 75 + (i % 4) * 20;
      ctx.beginPath();
      ctx.ellipse(x, y, 48 + (i % 3) * 16, 14 + (i % 2) * 8, 0, 0, Math.PI * 2);
      ctx.fill();
    }
    const tex = new THREE.CanvasTexture(c);
    tex.colorSpace = THREE.SRGBColorSpace;
    return tex;
  }

  _makeFieldTexture(sportType) {
    const THREE = this.THREE;
    const c = document.createElement("canvas");
    c.width = 1024;
    c.height = 1024;
    const ctx = c.getContext("2d");

    if (sportType === "football") {
      // Crisp mowed rectangular football turf matching reference image
      for (let i = 0; i < 16; i++) {
        ctx.fillStyle = i % 2 === 0 ? "#4ba336" : "#3f912c";
        ctx.fillRect(0, i * 64, 1024, 64);
      }
      ctx.strokeStyle = "rgba(255,255,255,0.9)";
      ctx.lineWidth = 5;
      ctx.strokeRect(70, 120, 884, 784);
      ctx.beginPath();
      ctx.moveTo(512, 120);
      ctx.lineTo(512, 904);
      ctx.stroke();
      ctx.beginPath();
      ctx.arc(512, 512, 95, 0, Math.PI * 2);
      ctx.stroke();
      ctx.strokeRect(70, 320, 150, 384);
      ctx.strokeRect(804, 320, 150, 384);
    } else {
      ctx.fillStyle = "#3c8f32";
      ctx.fillRect(0, 0, 1024, 1024);
      for (let r = 490; r > 30; r -= 42) {
        ctx.beginPath();
        ctx.arc(512, 512, r, 0, Math.PI * 2);
        ctx.fillStyle = (r / 42) % 2 === 0 ? "#48a33a" : "#3b8c30";
        ctx.fill();
      }
      ctx.strokeStyle = "rgba(255,255,255,0.85)";
      ctx.lineWidth = 5;
      ctx.beginPath();
      ctx.arc(512, 512, 240, 0, Math.PI * 2);
      ctx.stroke();
      ctx.beginPath();
      ctx.arc(512, 512, 465, 0, Math.PI * 2);
      ctx.stroke();
      ctx.fillStyle = "#d9c298";
      ctx.fillRect(492, 425, 40, 174);
      ctx.strokeStyle = "#ffffff";
      ctx.lineWidth = 3;
      ctx.strokeRect(494, 445, 36, 134);
    }

    const tex = new THREE.CanvasTexture(c);
    tex.colorSpace = THREE.SRGBColorSpace;
    return tex;
  }

  _makeBannerTexture() {
    const THREE = this.THREE;
    const ev = this.data?.event || {};
    const c = document.createElement("canvas");
    c.width = 1024;
    c.height = 460;
    const ctx = c.getContext("2d");
    const g = ctx.createLinearGradient(0, 0, 1024, 460);
    g.addColorStop(0, "#1e1b4b");
    g.addColorStop(0.5, "#4c1d95");
    g.addColorStop(1, "#0f172a");
    ctx.fillStyle = g;
    ctx.fillRect(0, 0, 1024, 460);
    ctx.fillStyle = "#ffffff";
    ctx.font = "bold 44px Inter, Segoe UI, sans-serif";
    ctx.textAlign = "center";
    ctx.fillText((ev.title || "LIVE STAGE").slice(0, 34), 512, 230);

    const tex = new THREE.CanvasTexture(c);
    tex.colorSpace = THREE.SRGBColorSpace;
    if (this.data?.bannerDataUri) {
      const img = new Image();
      img.onload = () => {
        ctx.drawImage(img, 0, 0, 1024, 460);
        tex.needsUpdate = true;
      };
      img.src = this.data.bannerDataUri;
    }
    return tex;
  }

  _buildZoneSeatModel(zone) {
    // Generate structured row/seat definitions for this stand/zone
    const rawRows = Array.isArray(zone.seatRows) && zone.seatRows.length > 0 ? zone.seatRows : null;
    if (rawRows) {
      return rawRows.slice(0, 10).map((r) => ({
        row: r.row,
        seats: r.seats.slice(0, 14),
      }));
    }
    const labels = ["A", "B", "C", "D", "E", "F"];
    return labels.map((r) => ({
      row: r,
      seats: Array.from({ length: 10 }, (_, i) => String(i + 1)),
    }));
  }

  _stadiumStandAnchor(zone) {
    // Snap stadium stand to clean azimuthal slice & tier elevation matching the 3D concrete bowl
    const THREE = this.THREE;
    const ang = Math.atan2((zone.z || 0) / 0.92, (zone.x || 0) / 1.12);
    const tier = Math.max(1, Math.min(3, Number(zone.tierLevel || 1)));
    const anchorR = tier === 1 ? 48.5 : (tier === 2 ? 62.5 : 76.5);
    const anchorBaseY = tier === 1 ? 4.35 : (tier === 2 ? 11.45 : 18.85);
    const ax = Math.cos(ang) * anchorR * 1.12;
    const az = Math.sin(ang) * anchorR * 0.92;
    const dirToCenter = new THREE.Vector3(-ax, 0, -az).normalize();
    return { ang, tier, ax, az, baseY: anchorBaseY, dirToCenter };
  }

  _rebuildBowlSeats(excludeZone) {
    const THREE = this.THREE;
    this._clearGroup(this.bowlSeatsGroup);
    const layout = this.data?.layout || {};
    const arena = layout.arena || {};
    const zones = layout.zones || [];

    if (arena.mode !== "stadium") {
      // Concert / Event Venue: render visible terraced platforms + seats/sofas/barricades for all OTHER zones
      // so picking a back zone shows all front zones & seating stretching toward the stage!
      const tgtPos = arena.target || { x: 0, y: 3.5, z: -18 };
      const deckMat = new THREE.MeshStandardMaterial({ color: 0x1c2030, roughness: 0.82 });
      const riserTrimAvail = new THREE.MeshBasicMaterial({ color: 0x22c55e });
      const riserTrimSold = new THREE.MeshBasicMaterial({ color: 0x475569 });
      const barricadeMat = new THREE.MeshStandardMaterial({ color: 0x94a3b8, metalness: 0.7, roughness: 0.3 });

      const chairTransforms = []; // { x, y, z, col }
      const sofaTransforms = [];

      zones.forEach((z) => {
        if (excludeZone && z.zoneId === excludeZone.zoneId) return;
        const deckY = Math.max(0.25, z.y);
        const nameU = (z.name || "").toUpperCase();
        const isFanpit = nameU.includes("PIT") || nameU.includes("GA") || nameU.includes("STANDING");
        const isSofa = nameU.includes("SOFA") || nameU.includes("ELITE") || nameU.includes("VVIP") || nameU.includes("LOUNGE");

        // Architectural platform block down to ground floor
        const platH = Math.max(0.3, deckY);
        const plat = new THREE.Mesh(new THREE.BoxGeometry(9.8, platH, 5.6), deckMat);
        plat.position.set(z.x, platH * 0.5, z.z);
        plat.lookAt(tgtPos.x, platH * 0.5, tgtPos.z);
        this.bowlSeatsGroup.add(plat);

        // Glowing front rim strip indicating open vs sold zone
        const dirToTgt = new THREE.Vector3(tgtPos.x - z.x, 0, tgtPos.z - z.z).normalize();
        const rightVec = new THREE.Vector3(-dirToTgt.z, 0, dirToTgt.x);
        const rim = new THREE.Mesh(
          new THREE.BoxGeometry(9.82, 0.10, 0.14),
          z.isAvailable ? riserTrimAvail : riserTrimSold
        );
        rim.position.set(z.x + dirToTgt.x * 2.8, deckY + 0.04, z.z + dirToTgt.z * 2.8);
        rim.lookAt(tgtPos.x, deckY + 0.04, tgtPos.z);
        this.bowlSeatsGroup.add(rim);

        if (isFanpit) {
          // Metallic crowd barricade fence at front edge
          const rail = new THREE.Mesh(new THREE.BoxGeometry(9.6, 0.95, 0.08), barricadeMat);
          rail.position.set(z.x + dirToTgt.x * 2.65, deckY + 0.48, z.z + dirToTgt.z * 2.65);
          rail.lookAt(tgtPos.x, deckY + 0.48, tgtPos.z);
          this.bowlSeatsGroup.add(rail);
        } else if (isSofa) {
          for (let r = 0; r < 2; r++) {
            const backOff = (r - 0.5) * 2.1;
            for (let c = -2; c <= 2; c++) {
              const sideOff = c * 1.8;
              sofaTransforms.push({
                x: z.x - dirToTgt.x * backOff + rightVec.x * sideOff,
                y: deckY + r * 0.35,
                z: z.z - dirToTgt.z * backOff + rightVec.z * sideOff,
              });
            }
          }
        } else {
          for (let r = 0; r < 4; r++) {
            const backOff = (r - 1.5) * 1.15;
            for (let c = -4; c <= 4; c++) {
              const sideOff = c * 0.92;
              chairTransforms.push({
                x: z.x - dirToTgt.x * backOff + rightVec.x * sideOff,
                y: deckY + r * 0.38,
                z: z.z - dirToTgt.z * backOff + rightVec.z * sideOff,
              });
            }
          }
        }
      });

      const dummy = new THREE.Object3D();
      if (chairTransforms.length > 0) {
        const cMat = new THREE.MeshStandardMaterial({ color: 0xe11d48, roughness: 0.48 });
        const panInst = new THREE.InstancedMesh(new THREE.BoxGeometry(0.50, 0.08, 0.44), cMat, chairTransforms.length);
        const backInst = new THREE.InstancedMesh(new THREE.BoxGeometry(0.48, 0.48, 0.08), cMat, chairTransforms.length);
        chairTransforms.forEach((p, idx) => {
          dummy.position.set(p.x, p.y + 0.35, p.z);
          dummy.lookAt(tgtPos.x, p.y + 0.35, tgtPos.z);
          dummy.updateMatrix();
          panInst.setMatrixAt(idx, dummy.matrix);

          dummy.position.set(p.x, p.y + 0.58, p.z);
          dummy.lookAt(tgtPos.x, p.y + 0.58, tgtPos.z);
          dummy.translateZ(-0.18);
          dummy.updateMatrix();
          backInst.setMatrixAt(idx, dummy.matrix);
        });
        this.bowlSeatsGroup.add(panInst, backInst);
      }

      if (sofaTransforms.length > 0) {
        const sMat = new THREE.MeshStandardMaterial({ color: 0x9333ea, roughness: 0.42 });
        const sofaInst = new THREE.InstancedMesh(new THREE.BoxGeometry(1.35, 0.62, 0.85), sMat, sofaTransforms.length);
        sofaTransforms.forEach((p, idx) => {
          dummy.position.set(p.x, p.y + 0.31, p.z);
          dummy.lookAt(tgtPos.x, p.y + 0.31, tgtPos.z);
          dummy.updateMatrix();
          sofaInst.setMatrixAt(idx, dummy.matrix);
        });
        this.bowlSeatsGroup.add(sofaInst);
      }
      return;
    }

    if (!this._stadiumBowlTiers) return;

    const exAnc = excludeZone ? this._stadiumStandAnchor(excludeZone) : null;
    const bgPanGeo = new THREE.BoxGeometry(0.82, 0.14, 0.65);
    const bgBackGeo = new THREE.BoxGeometry(0.80, 0.68, 0.16);
    const bgSeatMat = new THREE.MeshStandardMaterial({ color: 0xdc2626, roughness: 0.52 });
    const bgStepMat = new THREE.MeshStandardMaterial({ color: 0x5cc4db, roughness: 0.72 });
    const seatTransforms = [];
    const stepTransforms = [];
    const colsTotal = 160;

    this._stadiumBowlTiers.forEach((tier, tIdx) => {
      for (let r = 0; r < tier.rows; r++) {
        const frac = (r + 0.5) / tier.rows;
        const rad = tier.rIn + frac * (tier.rOut - tier.rIn);
        const y = tier.yIn + frac * (tier.yOut - tier.yIn);
        for (let s = 0; s < colsTotal; s++) {
          const ang = (s / colsTotal) * Math.PI * 2;
          if (exAnc && (tIdx + 1) === exAnc.tier) {
            let diff = Math.abs(ang - exAnc.ang);
            if (diff > Math.PI) diff = Math.PI * 2 - diff;
            if (diff < 0.20) continue; // keep active stand slice clean for detailed seats
          }
          const isAisle = s % 10 === 0;
          const x = Math.cos(ang) * rad * 1.12;
          const z = Math.sin(ang) * rad * 0.92;
          if (isAisle) stepTransforms.push({ x, y, z });
          else seatTransforms.push({ x, y, z });
        }
      }
    });

    const dummy = new THREE.Object3D();
    if (seatTransforms.length > 0) {
      const panInst = new THREE.InstancedMesh(bgPanGeo, bgSeatMat, seatTransforms.length);
      const backInst = new THREE.InstancedMesh(bgBackGeo, bgSeatMat, seatTransforms.length);
      seatTransforms.forEach((p, idx) => {
        dummy.position.set(p.x, p.y + 0.35, p.z);
        dummy.lookAt(0, p.y + 0.35, 0);
        dummy.updateMatrix();
        panInst.setMatrixAt(idx, dummy.matrix);

        dummy.position.set(p.x, p.y + 0.66, p.z);
        dummy.lookAt(0, p.y + 0.66, 0);
        dummy.translateZ(-0.24);
        dummy.updateMatrix();
        backInst.setMatrixAt(idx, dummy.matrix);
      });
      this.bowlSeatsGroup.add(panInst, backInst);
    }

    if (stepTransforms.length > 0) {
      const stepInst = new THREE.InstancedMesh(new THREE.BoxGeometry(1.1, 0.36, 2.3), bgStepMat, stepTransforms.length);
      stepTransforms.forEach((p, idx) => {
        dummy.position.set(p.x, p.y + 0.14, p.z);
        dummy.lookAt(0, p.y + 0.14, 0);
        dummy.updateMatrix();
        stepInst.setMatrixAt(idx, dummy.matrix);
      });
      this.bowlSeatsGroup.add(stepInst);
    }
  }

  _buildEnvironmentAndZones() {
    const THREE = this.THREE;
    this._clearGroup(this.envGroup);
    this._clearGroup(this.zonesGroup);
    this.zoneMap.clear();
    this.zoneMeshes.clear();
    this.zoneSeatsMap.clear();
    this.zonePickables = [];

    const layout = this.data?.layout || {};
    const arena = layout.arena || { mode: "stadium", sportType: "cricket", scaleW: 136, scaleH: 90, canvasWidth: 800, canvasHeight: 530, target: { x: 0, y: 0.5, z: 0 } };
    const zones = layout.zones || [];
    const isStadium = arena.mode === "stadium";

    if (isStadium) {
      this.orbitDist = 112;
      this.scene.background = new THREE.Color(0x7cb9eb);
      this.scene.fog = new THREE.FogExp2(0xb8ddf8, 0.0012);

      // Daylight Sky Dome
      const sky = new THREE.Mesh(
        new THREE.SphereGeometry(240, 32, 20),
        new THREE.MeshBasicMaterial({ map: this._makeSkyTexture(), side: THREE.BackSide })
      );
      this.envGroup.add(sky);

      // Bright daylight illumination
      this.envGroup.add(new THREE.AmbientLight(0xf8fafc, 1.25));
      this.envGroup.add(new THREE.HemisphereLight(0xe0f2fe, 0x475569, 1.15));
      const sun = new THREE.DirectionalLight(0xfffbeb, 1.4);
      sun.position.set(55, 105, 45);
      this.envGroup.add(sun);

      // Concrete stadium ground & 3 continuously sloped concrete bowl tiers
      const concreteMat = new THREE.MeshStandardMaterial({ color: 0xc9c3b8, roughness: 0.88, side: THREE.DoubleSide });
      const fasciaMat = new THREE.MeshStandardMaterial({ color: 0xa8a298, roughness: 0.9, side: THREE.DoubleSide });
      const apronMat = new THREE.MeshStandardMaterial({ color: 0x334155, roughness: 0.92, side: THREE.DoubleSide });

      const outerFloor = new THREE.Mesh(new THREE.CircleGeometry(90, 72), apronMat);
      outerFloor.rotation.x = -Math.PI / 2;
      outerFloor.scale.set(1.12, 0.92, 1);
      outerFloor.position.y = -0.15;
      this.envGroup.add(outerFloor);

      // Touchline perimeter concrete apron wall
      const touchWall = new THREE.Mesh(
        new THREE.CylinderGeometry(41.5, 41.5, 2.6, 72, 1, true),
        fasciaMat
      );
      touchWall.scale.set(1.12, 1, 0.92);
      touchWall.position.y = 1.2;
      this.envGroup.add(touchWall);

      const bowlTiers = [
        { rIn: 41.5, rOut: 55.5, yIn: 2.5, yOut: 9.2, rows: 5 },
        { rIn: 56.0, rOut: 69.5, yIn: 9.8, yOut: 16.5, rows: 5 },
        { rIn: 70.0, rOut: 85.0, yIn: 17.2, yOut: 24.8, rows: 5 },
      ];
      this._stadiumBowlTiers = bowlTiers;
      bowlTiers.forEach((tier, tIdx) => {
        // Sloped conical deck matching spectator rake
        const rise = tier.yOut - tier.yIn;
        const slope = new THREE.Mesh(
          new THREE.CylinderGeometry(tier.rOut, tier.rIn, rise, 72, 1, true),
          concreteMat
        );
        slope.scale.set(1.12, 1, 0.92);
        slope.position.y = tier.yIn + rise * 0.5;
        this.envGroup.add(slope);

        if (tIdx > 0) {
          // Crisp vertical fascia between tiers
          const gapH = tier.yIn - bowlTiers[tIdx - 1].yOut + 1.2;
          const wall = new THREE.Mesh(
            new THREE.CylinderGeometry(tier.rIn, tier.rIn, gapH, 72, 1, true),
            fasciaMat
          );
          wall.scale.set(1.12, 1, 0.92);
          wall.position.y = tier.yIn - gapH * 0.5;
          this.envGroup.add(wall);
        }
      });

      // Overhead Steel Truss Roof Canopy Ring + Diagonal Web Struts
      const roofCanopy = new THREE.Mesh(
        new THREE.RingGeometry(65, 93, 72),
        new THREE.MeshStandardMaterial({ color: 0xe2dfd7, roughness: 0.7, metalness: 0.2, side: THREE.DoubleSide })
      );
      roofCanopy.rotation.x = -Math.PI / 2;
      roofCanopy.scale.set(1.12, 0.92, 1);
      roofCanopy.position.y = 32.0;
      this.envGroup.add(roofCanopy);

      const trussMat = new THREE.MeshStandardMaterial({ color: 0x263244, metalness: 0.72, roughness: 0.35 });
      const innerTrussRing = new THREE.Mesh(new THREE.TorusGeometry(65, 0.55, 8, 72), trussMat);
      innerTrussRing.rotation.x = Math.PI / 2;
      innerTrussRing.scale.set(1.12, 0.92, 1);
      innerTrussRing.position.y = 30.2;
      const lowerTrussRing = new THREE.Mesh(new THREE.TorusGeometry(68, 0.4, 8, 72), trussMat);
      lowerTrussRing.rotation.x = Math.PI / 2;
      lowerTrussRing.scale.set(1.12, 0.92, 1);
      lowerTrussRing.position.y = 28.6;
      this.envGroup.add(innerTrussRing, lowerTrussRing);

      // Radial roof rafters & diagonal web struts (visible in overhead Seat POV)
      for (let i = 0; i < 36; i++) {
        const ang = (i / 36) * Math.PI * 2;
        const rafter = new THREE.Mesh(new THREE.BoxGeometry(0.45, 1.5, 27), trussMat);
        rafter.position.set(Math.cos(ang) * 78 * 1.12, 30.5, Math.sin(ang) * 78 * 0.92);
        rafter.lookAt(0, 30.5, 0);
        this.envGroup.add(rafter);
      }

      // Twin Jumbotron Scoreboards mounted under roof truss
      const jumboFrame = new THREE.MeshStandardMaterial({ color: 0x1e293b, roughness: 0.5 });
      const jumboScreen = new THREE.MeshBasicMaterial({ map: this._makeBannerTexture(), side: THREE.DoubleSide });
      [[-32, -55], [32, -55], [-32, 55], [32, 55]].forEach(([jx, jz]) => {
        const jb = new THREE.Mesh(new THREE.BoxGeometry(15, 7.6, 0.8), jumboFrame);
        jb.position.set(jx, 24.5, jz);
        jb.lookAt(0, 18, 0);
        const scr = new THREE.Mesh(new THREE.PlaneGeometry(13.8, 6.4), jumboScreen);
        scr.position.set(jx, 24.5, jz);
        scr.lookAt(0, 18, 0);
        scr.translateZ(0.45);
        this.envGroup.add(jb, scr);
      });

      // Turf Field (Football or Cricket)
      const isFootball = arena.sportType === "football";
      const fieldMesh = isFootball
        ? new THREE.Mesh(new THREE.PlaneGeometry(82, 62), new THREE.MeshStandardMaterial({ map: this._makeFieldTexture("football"), roughness: 0.85 }))
        : new THREE.Mesh(new THREE.CircleGeometry(40.5, 64), new THREE.MeshStandardMaterial({ map: this._makeFieldTexture("cricket"), roughness: 0.85 }));
      fieldMesh.rotation.x = -Math.PI / 2;
      if (!isFootball) fieldMesh.scale.set(1.12, 1.0, 0.92);
      this.envGroup.add(fieldMesh);

      if (!isFootball) {
        const stumpMat = new THREE.MeshStandardMaterial({ color: 0xfef3c7 });
        const stumpGeo = new THREE.CylinderGeometry(0.06, 0.06, 0.88, 8);
        [-6.0, 6.0].forEach((pz) => {
          [-0.15, 0, 0.15].forEach((px) => {
            const st = new THREE.Mesh(stumpGeo, stumpMat);
            st.position.set(px, 0.44, pz);
            this.envGroup.add(st);
          });
        });
      }

      // Dense Packed Stadium Bowl Red Bucket Seats + Radial Cyan Aisle Stairs built cleanly via _rebuildBowlSeats()
      this._rebuildBowlSeats(null);
    } else {
      this._stadiumBowlTiers = null;
      this._clearGroup(this.bowlSeatsGroup);
      this.orbitDist = 56;
      this.scene.background = new THREE.Color(0x090a12);
      this.scene.fog = new THREE.FogExp2(0x090a12, 0.004);

      this.envGroup.add(new THREE.AmbientLight(0x64748b, 1.55));
      this.envGroup.add(new THREE.HemisphereLight(0xe0e7ff, 0x1e293b, 1.15));
      const houseDir = new THREE.DirectionalLight(0xf1f5f9, 0.85);
      houseDir.position.set(18, 42, 34);
      this.envGroup.add(houseDir);

      const floor = new THREE.Mesh(
        new THREE.PlaneGeometry(110, 110),
        new THREE.MeshStandardMaterial({ color: 0x11131d, roughness: 0.92 })
      );
      floor.rotation.x = -Math.PI / 2;
      this.envGroup.add(floor);

      const tgt = arena.target || { x: 0, y: 3.5, z: -18 };
      const facingSign = tgt.z > 0 ? -1 : 1;

      const stageDeck = new THREE.Mesh(
        new THREE.BoxGeometry(28, 1.6, 12),
        new THREE.MeshStandardMaterial({ color: 0x1e2130, roughness: 0.65, metalness: 0.2 })
      );
      stageDeck.position.set(tgt.x, 0.8, tgt.z);
      this.envGroup.add(stageDeck);

      const stageRim = new THREE.Mesh(
        new THREE.BoxGeometry(28.2, 0.14, 0.2),
        new THREE.MeshBasicMaterial({ color: 0xf43f5e })
      );
      stageRim.position.set(tgt.x, 1.56, tgt.z + facingSign * 6.0);
      this.envGroup.add(stageRim);

      const screenBack = new THREE.Mesh(
        new THREE.PlaneGeometry(24, 10.8),
        new THREE.MeshBasicMaterial({ map: this._makeBannerTexture(), side: THREE.DoubleSide })
      );
      screenBack.position.set(tgt.x, 7.0, tgt.z - facingSign * 4.6);
      this.envGroup.add(screenBack);

      const trussMat = new THREE.MeshStandardMaterial({ color: 0x334155, metalness: 0.65, roughness: 0.35 });
      const topBeam = new THREE.Mesh(new THREE.BoxGeometry(30, 0.65, 0.65), trussMat);
      topBeam.position.set(tgt.x, 13.4, tgt.z + facingSign * 3.5);
      this.envGroup.add(topBeam);

      [-14.5, 14.5].forEach((sx) => {
        const leg = new THREE.Mesh(new THREE.BoxGeometry(0.65, 13.4, 0.65), trussMat);
        leg.position.set(tgt.x + sx, 6.7, tgt.z + facingSign * 3.5);
        const spk = new THREE.Mesh(new THREE.BoxGeometry(1.6, 4.4, 1.2), new THREE.MeshStandardMaterial({ color: 0x0f172a }));
        spk.position.set(tgt.x + sx * 0.85, 8.2, tgt.z + facingSign * 4.2);
        this.envGroup.add(leg, spk);
      });

      const stageLight = new THREE.PointLight(0xffcda3, 280, 120, 1.25);
      stageLight.position.set(tgt.x, 12, tgt.z + facingSign * 4);
      this.envGroup.add(stageLight);
    }

    // Build BookMyShow Zone Markers (shown in Aerial 3D hover/click, hidden in Seat POV to keep pure stadium view)
    const bw = arena.canvasWidth || 800;
    const bh = arena.canvasHeight || 530;
    const sw = arena.scaleW || 136;
    const sh = arena.scaleH || 90;
    const tgtPos = arena.target || { x: 0, y: 0.5, z: 0 };

    zones.forEach((z, zIdx) => {
      this.zoneMap.set(z.zoneId, z);
      const grp = new THREE.Group();
      const mat = new THREE.MeshBasicMaterial({
        color: 0x16a34a,
        transparent: true,
        opacity: 0.55,
        depthWrite: false,
        polygonOffset: true,
        polygonOffsetFactor: -2,
        polygonOffsetUnits: -2,
        side: THREE.DoubleSide,
      });

      // Lift zone overlays cleanly above concrete bowl tiers to prevent z-fighting
      const deckY = isStadium
        ? (z.tierLevel === 3 ? 23.0 : (z.tierLevel === 2 ? 15.2 : 8.2)) + (zIdx % 5) * 0.04
        : Math.max(0.35, z.y);
      const polys = z.polygons2d || [];
      let builtPoly = false;
      if (polys.length > 0) {
        polys.forEach((ring) => {
          if (ring.length < 3) return;
          const shape = new THREE.Shape();
          ring.forEach(([px, py], idx) => {
            const x3 = ((px - bw / 2) / bw) * sw;
            const z3 = ((py - bh / 2) / bh) * sh;
            if (idx === 0) shape.moveTo(x3, -z3);
            else shape.lineTo(x3, -z3);
          });
          shape.closePath();
          const geo = new THREE.ShapeGeometry(shape);
          geo.rotateX(-Math.PI / 2);
          const mesh = new THREE.Mesh(geo, mat);
          mesh.position.y = deckY;
          mesh.userData.zoneId = z.zoneId;
          grp.add(mesh);
          this.zonePickables.push(mesh);
          builtPoly = true;
        });
      }

      if (!builtPoly) {
        const plat = new THREE.Mesh(new THREE.BoxGeometry(10.6, 0.25, 5.6), mat);
        plat.position.set(z.x, deckY, z.z);
        plat.lookAt(tgtPos.x, deckY, tgtPos.z);
        plat.userData.zoneId = z.zoneId;
        grp.add(plat);
        this.zonePickables.push(plat);
      }

      this.zonesGroup.add(grp);
      this.zoneMeshes.set(z.zoneId, { group: grp, mat, zone: z });
    });

    this.zonesGroup.visible = this.viewMode === "aerial";
    this._refreshZoneMaterials();
  }

  _buildActiveStandSeats() {
    // Build detailed stepped concrete terraces + front glass barrier + cyan aisles + individually clickable bucket seats.
    // Row 0 is ALWAYS closest to the pitch/stage & lowest; higher rows step UP and BACK away from pitch.
    const THREE = this.THREE;
    this._clearGroup(this.activeStandSeatsGroup);
    this.activeStandPickables = [];

    const layout = this.data?.layout || {};
    const arena = layout.arena || { mode: "stadium", target: { x: 0, y: 0.5, z: 0 } };
    const tgtPos = arena.target || { x: 0, y: 0.5, z: 0 };
    const zones = layout.zones || [];
    const isStadium = arena.mode === "stadium";

    const activeZone =
      (this.selectedZoneId && this.zoneMap.get(this.selectedZoneId)) ||
      zones.find((z) => z.isAvailable) ||
      zones[0];

    if (!activeZone) return;

    this._rebuildBowlSeats(activeZone);

    const rows = this._buildZoneSeatModel(activeZone);
    const numRows = rows.length;
    const maxCols = Math.max(...rows.map((r) => r.seats.length), 8);

    let ax = activeZone.x;
    let az = activeZone.z;
    let baseY = Math.max(0.5, activeZone.y);
    let dirToTgt = new THREE.Vector3(tgtPos.x - ax, 0, tgtPos.z - az).normalize();

    if (isStadium) {
      const anc = this._stadiumStandAnchor(activeZone);
      ax = anc.ax;
      az = anc.az;
      baseY = anc.baseY;
      dirToTgt = anc.dirToCenter;
    }
    const rightVec = new THREE.Vector3(-dirToTgt.z, 0, dirToTgt.x);

    const concreteMat = new THREE.MeshStandardMaterial({ color: 0xd4cfc5, roughness: 0.85 });
    const riserMat = new THREE.MeshStandardMaterial({ color: 0xb0aaa0, roughness: 0.9 });
    const aisleStepMat = new THREE.MeshStandardMaterial({ color: 0x5cc4db, roughness: 0.72 });
    const glassMat = new THREE.MeshStandardMaterial({
      color: 0xbef2ff,
      transparent: true,
      opacity: 0.24,
      roughness: 0.12,
      metalness: 0.18,
    });
    const railPostMat = new THREE.MeshStandardMaterial({ color: 0x94a3b8, metalness: 0.55 });

    const rowPitch = 1.08;
    const rowRise = 0.62;
    const seatPitch = 0.72;
    const midRow = (numRows - 1) * 0.5;
    const terraceW = (maxCols + 2.6) * seatPitch;

    if (isStadium && this._stadiumBowlTiers) {
      const anc = this._stadiumStandAnchor(activeZone);
      const tSpec = this._stadiumBowlTiers[anc.tier - 1];
      if (tSpec) {
        const frontX = ax + dirToTgt.x * (midRow * rowPitch);
        const frontZ = az + dirToTgt.z * (midRow * rowPitch);
        const backX = ax - dirToTgt.x * (midRow * rowPitch);
        const backZ = az - dirToTgt.z * (midRow * rowPitch);
        const ellipRFront = Math.hypot(frontX / 1.12, frontZ / 0.92);
        const ellipRBack = Math.hypot(backX / 1.12, backZ / 0.92);
        const fracF = Math.max(0, (ellipRFront - tSpec.rIn) / (tSpec.rOut - tSpec.rIn));
        const fracB = Math.max(0, (ellipRBack - tSpec.rIn) / (tSpec.rOut - tSpec.rIn));
        const bowlFrontY = tSpec.yIn + fracF * (tSpec.yOut - tSpec.yIn);
        const bowlBackY = tSpec.yIn + fracB * (tSpec.yOut - tSpec.yIn);
        baseY = Math.max(bowlFrontY + 0.45, bowlBackY - (numRows - 1) * rowRise + 0.45);
      }
    }

    // Concrete terrace steps: r=0 (front, closest to field, lowest) -> r=numRows-1 (back, highest)
    for (let r = 0; r < numRows; r++) {
      const backDist = (r - midRow) * rowPitch; // negative => closer to pitch, positive => further back
      const stepY = baseY + r * rowRise;
      const sx = ax - dirToTgt.x * backDist;
      const sz = az - dirToTgt.z * backDist;

      const step = new THREE.Mesh(new THREE.BoxGeometry(terraceW, rowRise + 0.08, rowPitch + 0.08), concreteMat);
      step.position.set(sx, stepY - rowRise * 0.5, sz);
      step.lookAt(tgtPos.x, stepY - rowRise * 0.5, tgtPos.z);
      this.activeStandSeatsGroup.add(step);

      // Subtle step riser face
      const riser = new THREE.Mesh(new THREE.BoxGeometry(terraceW, rowRise * 0.45, 0.06), riserMat);
      riser.position.set(sx + dirToTgt.x * (rowPitch * 0.5), stepY - rowRise * 0.22, sz + dirToTgt.z * (rowPitch * 0.5));
      riser.lookAt(tgtPos.x, stepY - rowRise * 0.22, tgtPos.z);
      this.activeStandSeatsGroup.add(riser);

      // Left & right cyan concrete aisle stairs matching reference image
      [-terraceW * 0.5 + 0.48, terraceW * 0.5 - 0.48].forEach((sideOff) => {
        const ast = new THREE.Mesh(new THREE.BoxGeometry(0.92, 0.18, rowPitch * 0.96), aisleStepMat);
        ast.position.set(sx + rightVec.x * sideOff, stepY + 0.09, sz + rightVec.z * sideOff);
        ast.lookAt(tgtPos.x, stepY + 0.09, tgtPos.z);
        this.activeStandSeatsGroup.add(ast);
      });
    }

    // Front glass safety railing cleanly IN FRONT of row 0 (closest to field!)
    const frontBackDist = (-midRow - 0.82) * rowPitch;
    const railX = ax - dirToTgt.x * frontBackDist;
    const railZ = az - dirToTgt.z * frontBackDist;
    const railY = baseY + 0.46;
    const glassRail = new THREE.Mesh(new THREE.BoxGeometry(terraceW, 0.88, 0.05), glassMat);
    glassRail.position.set(railX, railY, railZ);
    glassRail.lookAt(tgtPos.x, railY, tgtPos.z);
    const topCap = new THREE.Mesh(new THREE.BoxGeometry(terraceW, 0.06, 0.09), railPostMat);
    topCap.position.set(railX, railY + 0.45, railZ);
    topCap.lookAt(tgtPos.x, railY + 0.45, tgtPos.z);
    this.activeStandSeatsGroup.add(glassRail, topCap);

    // Individual sculpted 3D stadium bucket seats (low-profile backs so spectator sees cleanly across every lower row)
    const seatBaseGeo = new THREE.BoxGeometry(0.46, 0.075, 0.40);
    const seatBackGeo = new THREE.BoxGeometry(0.45, 0.44, 0.065);
    const armGeo = new THREE.BoxGeometry(0.05, 0.05, 0.34);
    const legGeo = new THREE.CylinderGeometry(0.035, 0.035, 0.34, 6);
    const seatObjects = [];

    const selIds = new Set(this.selectedSeatObjs.map((s) => s.id));
    const activeId = this.activeSeatObj?.id || null;

    rows.forEach((rowObj, rIdx) => {
      const backDist = (rIdx - midRow) * rowPitch;
      const stepY = baseY + rIdx * rowRise;
      const rowSeats = rowObj.seats;
      const rowOffset = (rowSeats.length - 1) / 2;

      rowSeats.forEach((seatNum, cIdx) => {
        const side = (cIdx - rowOffset) * seatPitch;
        const sx = ax - dirToTgt.x * backDist + rightVec.x * side;
        const sz = az - dirToTgt.z * backDist + rightVec.z * side;
        const seatId = `${activeZone.zoneId}:${rowObj.row}-${seatNum}`;
        const seatLabel = `${rowObj.row}-${seatNum}`;

        const isActive = seatId === activeId;
        const isSel = selIds.has(seatId);
        const col = isActive ? 0xfacc15 : (isSel ? 0x22c55e : 0xdc2626);
        const sMat = new THREE.MeshStandardMaterial({ color: col, roughness: 0.42, metalness: 0.1 });

        const sg = new THREE.Group();
        sg.position.set(sx, stepY, sz);
        sg.lookAt(tgtPos.x, stepY, tgtPos.z);

        const pan = new THREE.Mesh(seatBaseGeo, sMat);
        pan.position.set(0, 0.34, 0.04);
        const back = new THREE.Mesh(seatBackGeo, sMat);
        back.position.set(0, 0.56, -0.17);
        back.rotation.x = -0.12;
        const armL = new THREE.Mesh(armGeo, sMat);
        armL.position.set(-0.22, 0.44, 0.02);
        const armR = new THREE.Mesh(armGeo, sMat);
        armR.position.set(0.22, 0.44, 0.02);
        const leg = new THREE.Mesh(legGeo, railPostMat);
        leg.position.set(0, 0.17, 0);

        sg.add(pan, back, armL, armR, leg);

        const seatRecord = {
          id: seatId,
          zoneId: activeZone.zoneId,
          label: seatLabel,
          row: rowObj.row,
          seatNum,
          rowIdx: rIdx,
          colIdx: cIdx,
          // Place spectator eye slightly ahead of own backrest & high above front row's backrest
          x: sx + dirToTgt.x * 0.22,
          y: stepY,
          eyeY: stepY + 1.52,
          z: sz + dirToTgt.z * 0.22,
          mat: sMat,
        };
        pan.userData.seatRecord = seatRecord;
        back.userData.seatRecord = seatRecord;
        this.activeStandPickables.push(pan, back);
        seatObjects.push(seatRecord);
        this.activeStandSeatsGroup.add(sg);
      });
    });

    this.zoneSeatsMap.set(activeZone.zoneId, { rows, seatObjects });

    // Compute default preview camera from an upper-middle row of this stand (so initial Seat POV is never blocked)
    if (seatObjects.length > 0) {
      const upperRowIdx = Math.max(0, Math.min(rows.length - 1, rows.length - 2));
      const rowGroup = seatObjects.filter((s) => s.rowIdx === upperRowIdx);
      const previewSeat = rowGroup.length > 0
        ? rowGroup[Math.floor(rowGroup.length / 2)]
        : seatObjects[Math.floor(seatObjects.length * 0.7)];
      this.defaultStandCam = { x: previewSeat.x, y: previewSeat.eyeY, z: previewSeat.z };
      if (!this.activeSeatObj && this.selectedZoneId) {
        this.activeSeatObj = previewSeat;
        this.selectedSeatObjs = [previewSeat];
      }
    } else {
      this.defaultStandCam = null;
    }
  }

  _refreshZoneMaterials() {
    for (const [zid, item] of this.zoneMeshes.entries()) {
      const { mat, zone } = item;
      const isSelected = zid === this.selectedZoneId;
      let col = 0x1e293b;
      let op = zone.isAvailable ? 0.56 : 0.08;
      if (this.heatmapMode && zone.pov) {
        col = zone.isAvailable ? scoreColorHex(zone.pov.score) : 0x1e293b;
      } else if (zone.isAvailable) {
        col = 0x16a34a;
      }
      if (isSelected) {
        col = 0xf24c4c;
        op = 0.72;
      } else if (this.clearView && this.selectedZoneId) {
        op = zone.isAvailable ? 0.22 : 0.05;
      }
      mat.color.setHex(col);
      mat.opacity = op;
    }

    const activeData = this.selectedZoneId ? this.zoneSeatsMap.get(this.selectedZoneId) : null;
    if (activeData) {
      const selIds = new Set(this.selectedSeatObjs.map((s) => s.id));
      const activeId = this.activeSeatObj?.id || null;
      activeData.seatObjects.forEach((s) => {
        const col = s.id === activeId ? 0xfacc15 : (selIds.has(s.id) ? 0x22c55e : 0xdc2626);
        s.mat.color.setHex(col);
      });
    }
  }

  _refreshSightline() {
    const THREE = this.THREE;
    this._clearGroup(this.sightlineGroup);
    if (!this.clearView) return;
    const s = this.activeSeatObj;
    const z = this.selectedZoneId ? this.zoneMap.get(this.selectedZoneId) : null;
    const tgt = this.data?.layout?.arena?.target || { x: 0, y: 0.5, z: 0 };
    const src = s || z;
    if (!src) return;

    const p1 = new THREE.Vector3(src.x, (src.eyeY || 5) - 0.1, src.z);
    const p2 = new THREE.Vector3(tgt.x, tgt.y, tgt.z);
    const geo = new THREE.BufferGeometry().setFromPoints([p1, p2]);
    this.sightlineGroup.add(new THREE.Line(geo, new THREE.LineBasicMaterial({ color: 0x38bdf8 })));
  }

  _updateCameraGoals() {
    const arena = this.data?.layout?.arena || { target: { x: 0, y: 0.5, z: 0 }, mode: "stadium" };
    const tgt = arena.target || { x: 0, y: 0.5, z: 0 };

    if (this.viewMode === "pov") {
      const sObj = this.activeSeatObj;
      const zObj = this.selectedZoneId ? this.zoneMap.get(this.selectedZoneId) : null;
      let sx = 0, sy = arena.mode === "stadium" ? 8.2 : 7.5, sz = arena.mode === "stadium" ? 45 : 22;
      if (sObj) {
        sx = sObj.x;
        sy = sObj.eyeY;
        sz = sObj.z;
      } else if (zObj) {
        if (arena.mode === "stadium") {
          const anc = this._stadiumStandAnchor(zObj);
          sx = anc.ax;
          sy = anc.baseY + 3.2;
          sz = anc.az;
        } else {
          sx = zObj.x;
          sy = Math.max(zObj.eyeY + 1.2, zObj.y + 3.2);
          sz = zObj.z;
        }
      } else if (this.defaultStandCam) {
        sx = this.defaultStandCam.x;
        sy = this.defaultStandCam.y;
        sz = this.defaultStandCam.z;
      }

      // Frame slightly above ground center so bottom shows terrace rows & glass barrier, middle shows pitch, top shows stands + roof truss
      const lookGoalY = arena.mode === "stadium" ? 3.2 : (tgt.y || 3.5);
      this.goalPos = { x: sx, y: sy, z: sz };
      const dx = tgt.x - sx;
      const dy = lookGoalY - sy;
      const dz = tgt.z - sz;
      const horiz = Math.max(1, Math.sqrt(dx * dx + dz * dz));
      const baseYaw = Math.atan2(dx, -dz);
      const basePitch = Math.atan2(dy, horiz);

      const yaw = baseYaw + this.yawOffset;
      const pitch = basePitch + this.pitchOffset;
      const dist = Math.max(14, horiz);

      this.goalTarget = {
        x: sx + Math.sin(yaw) * Math.cos(pitch) * dist,
        y: sy + Math.sin(pitch) * dist,
        z: sz - Math.cos(yaw) * Math.cos(pitch) * dist,
      };
    } else {
      this.goalTarget = { x: tgt.x * 0.4, y: 2.0, z: tgt.z * 0.4 };
      const r = this.orbitDist;
      this.goalPos = {
        x: Math.sin(this.orbitAz) * Math.cos(this.orbitEl) * r,
        y: 2.0 + Math.sin(this.orbitEl) * r,
        z: Math.cos(this.orbitAz) * Math.cos(this.orbitEl) * r,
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
    const dt = Math.min(0.05, Math.max(0.001, (now - this._lastTs) / 1000));
    this._lastTs = now;

    if (!this.isDragging && (Math.abs(this.yawVel) > 0.0002 || Math.abs(this.pitchVel) > 0.0002)) {
      if (this.viewMode === "pov") {
        this.yawOffset = Math.max(-1.6, Math.min(1.6, this.yawOffset + this.yawVel));
        this.pitchOffset = Math.max(-0.7, Math.min(0.6, this.pitchOffset + this.pitchVel));
      } else {
        this.orbitAz += this.yawVel;
        this.orbitEl = Math.max(0.22, Math.min(1.32, this.orbitEl + this.pitchVel));
      }
      const damp = Math.exp(-9.0 * dt);
      this.yawVel *= damp;
      this.pitchVel *= damp;
      this._updateCameraGoals();
    }

    const lerp = 1 - Math.exp(-9.0 * dt);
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

  _pickZoneAtEvent(e) {
    if (!this.raycaster || !this.camera || this.zonePickables.length === 0) return null;
    const rect = this.canvas.getBoundingClientRect();
    this.pointerNDC.x = ((e.clientX - rect.left) / rect.width) * 2 - 1;
    this.pointerNDC.y = -((e.clientY - rect.top) / rect.height) * 2 + 1;
    this.raycaster.setFromCamera(this.pointerNDC, this.camera);
    const hits = this.raycaster.intersectObjects(this.zonePickables, false);
    if (hits.length > 0) {
      const zid = hits[0].object.userData?.zoneId;
      if (zid) return { zone: this.zoneMap.get(zid), x: e.clientX - rect.left, y: e.clientY - rect.top };
    }
    return null;
  }

  _pickActiveSeatAtEvent(e) {
    if (!this.raycaster || !this.camera || this.activeStandPickables.length === 0) return null;
    const rect = this.canvas.getBoundingClientRect();
    this.pointerNDC.x = ((e.clientX - rect.left) / rect.width) * 2 - 1;
    this.pointerNDC.y = -((e.clientY - rect.top) / rect.height) * 2 + 1;
    this.raycaster.setFromCamera(this.pointerNDC, this.camera);
    const hits = this.raycaster.intersectObjects(this.activeStandPickables, false);
    if (hits.length > 0) {
      const rec = hits[0].object.userData?.seatRecord;
      if (rec) return { seat: rec, x: e.clientX - rect.left, y: e.clientY - rect.top };
    }
    return null;
  }

  _handleHover(e) {
    if (this.viewMode === "pov") {
      const sHit = this._pickActiveSeatAtEvent(e);
      if (sHit && sHit.seat) {
        const z = this.zoneMap.get(sHit.seat.zoneId);
        this.tooltipEl.innerHTML = `<strong>Seat ${sHit.seat.label}</strong> · ${z?.name || ""} · POV ${z?.pov?.score || 0}/100`;
        this.tooltipEl.style.left = `${sHit.x}px`;
        this.tooltipEl.style.top = `${sHit.y}px`;
        this.tooltipEl.style.display = "flex";
        this.canvas.style.cursor = "pointer";
        return;
      }
    }
    const hit = this._pickZoneAtEvent(e);
    if (!hit || !hit.zone) {
      this.tooltipEl.style.display = "none";
      this.canvas.style.cursor = this.isDragging ? "grabbing" : "grab";
      return;
    }
    const z = hit.zone;
    const tag = z.isAvailable ? `₹${z.price}` : "Sold Out";
    this.tooltipEl.innerHTML = `<strong>${z.name}</strong> · ${z.pov?.label || ""} (${z.pov?.score || 0}) · ${tag}`;
    this.tooltipEl.style.left = `${hit.x}px`;
    this.tooltipEl.style.top = `${hit.y}px`;
    this.tooltipEl.style.display = "flex";
    this.canvas.style.cursor = this.viewMode === "aerial" && z.isAvailable ? "pointer" : "grab";
  }

  _selectZone(zoneId, switchToPov = false) {
    const z = this.zoneMap.get(zoneId);
    if (!z || !z.isAvailable) return;
    this.selectedZoneId = zoneId;
    this.selectedSeatObjs = [];
    this.activeSeatObj = null;

    if (switchToPov && this.viewMode === "aerial") {
      this.viewMode = "pov";
      this.rootEl.querySelector("#abtn-mode-pov").classList.add("active");
      this.rootEl.querySelector("#abtn-mode-aerial").classList.remove("active");
      if (this.zonesGroup) this.zonesGroup.visible = false;
      this.goalFov = 66;
    }
    this._buildActiveStandSeats();
    this.yawOffset = 0;
    this.pitchOffset = 0;
    this._updateCameraGoals();
    this._refreshZoneMaterials();
    this._renderStandSeatDrawer();
    this._refresh2DStates();
    this._updateHud();
    this._refreshSightline();

    this._emitSelection();
  }

  _selectIndividualSeat(seatRecord) {
    if (!seatRecord) return;
    const standData = this.zoneSeatsMap.get(seatRecord.zoneId);
    if (!standData) return;

    const targetQty = Math.max(1, Math.min(10, Number(this.data?.qty || 2)));
    const rowSeats = standData.seatObjects.filter((s) => s.row === seatRecord.row);
    const clickPos = Math.max(0, rowSeats.findIndex((s) => s.id === seatRecord.id));

    let picked = [];
    if (clickPos + targetQty <= rowSeats.length) {
      picked = rowSeats.slice(clickPos, clickPos + targetQty);
    } else if (rowSeats.length >= targetQty) {
      picked = rowSeats.slice(rowSeats.length - targetQty);
    } else {
      picked = rowSeats;
    }

    this.selectedSeatObjs = picked;
    this.activeSeatObj = seatRecord;
    this.yawOffset = 0;
    this.pitchOffset = 0;
    this._updateCameraGoals();
    this._refreshZoneMaterials();
    this._renderStandSeatDrawer();
    this._updateHud();
    this._refreshSightline();
    this._emitSelection();
  }

  _emitSelection() {
    this.component.setStateValue("selection", {
      selectedZoneId: this.selectedZoneId,
      selectedSeats: this.selectedSeatObjs.map((s) => s.label),
      activeSeatLabel: this.activeSeatObj?.label || "",
      syncVersion: this._lastSyncVer,
    });
  }

  _updateHud() {
    const z = this.selectedZoneId ? this.zoneMap.get(this.selectedZoneId) : null;
    if (!z) {
      this.badgeEl.textContent = "Select an available stand / zone below";
      this.telemetryEl.innerHTML = "";
    } else {
      const seatTxt = this.activeSeatObj ? ` · Seat ${this.activeSeatObj.label}` : "";
      this.badgeEl.textContent = `👁 ${z.name}${seatTxt} · ₹${z.price}`;
      const p = z.pov || {};
      this.telemetryEl.innerHTML = `
        <span class="atel-pill"><strong>${p.score}/100</strong> ${p.label}</span>
        <span class="atel-pill">Dist <strong>${p.distanceM}m</strong></span>
        <span class="atel-pill">Deck <strong>Tier ${p.tierLevel}</strong></span>
        <span class="atel-pill">Angle <strong>${p.elevAngleDeg}°</strong></span>
      `;
    }
    this._updateCaption();
  }

  _updateCaption() {
    if (this.viewMode === "aerial") {
      this.captionEl.textContent = "Aerial 3D Overview · drag to orbit, scroll to zoom, click any green stand";
      return;
    }
    const z = this.selectedZoneId ? this.zoneMap.get(this.selectedZoneId) : null;
    const seatTxt = this.activeSeatObj ? ` · Seat ${this.activeSeatObj.label}` : "";
    this.captionEl.textContent = z
      ? `Your view from ${z.name}${seatTxt} · click any 3D seat or seat below to move POV`
      : "Pick any available stand or zone below to preview its 3D POV";
  }

  _renderStandSeatDrawer() {
    if (!this.selectedZoneId) {
      this.seatDrawerEl.style.display = "none";
      return;
    }
    const z = this.zoneMap.get(this.selectedZoneId);
    const standData = this.zoneSeatsMap.get(this.selectedZoneId);
    if (!z || !standData) {
      this.seatDrawerEl.style.display = "none";
      return;
    }

    this.seatDrawerEl.style.display = "block";
    const targetQty = Math.max(1, Math.min(10, Number(this.data?.qty || 2)));
    this.seatDrawerTitleEl.textContent = `${z.name} — Interactive Seats (Pick ${targetQty})`;

    const selIds = new Set(this.selectedSeatObjs.map((s) => s.id));
    const activeId = this.activeSeatObj?.id || null;

    this.seatDrawerGridEl.innerHTML = "";
    standData.rows.forEach((rObj) => {
      const rowEl = document.createElement("div");
      rowEl.className = "st-seat-row";
      const lbl = document.createElement("span");
      lbl.className = "st-row-lbl";
      lbl.textContent = rObj.row;
      rowEl.appendChild(lbl);

      rObj.seats.forEach((sNum) => {
        const sid = `${z.zoneId}:${rObj.row}-${sNum}`;
        const seatRec = standData.seatObjects.find((x) => x.id === sid);
        const btn = document.createElement("button");
        btn.className = "st-seat-btn";
        if (selIds.has(sid)) btn.classList.add("selected");
        if (sid === activeId) btn.classList.add("active-pov");
        btn.textContent = sNum;
        btn.title = `${z.name} · Seat ${rObj.row}-${sNum}`;
        btn.onclick = () => this._selectIndividualSeat(seatRec);
        rowEl.appendChild(btn);
      });

      this.seatDrawerGridEl.appendChild(rowEl);
    });
  }

  _render2DMaps() {
    const layout = this.data?.layout || {};
    const arena = layout.arena || {};
    const zones = layout.zones || [];

    this.svgWrap.style.display = "flex";
    if (arena.hasAerialMap) {
      const bw = arena.canvasWidth || 800;
      const bh = arena.canvasHeight || 530;
      let pathsHtml = "";
      zones.forEach((z) => {
        (z.polygons2d || []).forEach((ring) => {
          if (ring.length < 3) return;
          const ptsAttr = ring.map(([x, y]) => `${x},${y}`).join(" ");
          const cls = "svg-zone" + (z.isAvailable ? "" : " sold");
          pathsHtml += `<polygon class="${cls}" data-zid="${z.zoneId}" points="${ptsAttr}" fill="${z.isAvailable ? "#16a34a" : "#2b3040"}" stroke="#090a10" stroke-width="1.2"><title>${z.name} · ₹${z.price} · POV ${z.pov?.score || 0}/100${z.isAvailable ? "" : " (Sold Out)"}</title></polygon>`;
        });
      });

      const cx = bw / 2;
      const cy = bh / 2;
      const centerShape = arena.mode === "stadium"
        ? `<ellipse cx="${cx}" cy="${cy}" rx="${bw * 0.22}" ry="${bh * 0.22}" fill="#14532d" stroke="#86efac" stroke-width="1.5" opacity="0.85"/><rect x="${cx - 6}" y="${cy - 18}" width="12" height="36" fill="#d6c096"/><text x="${cx}" y="${cy + 34}" text-anchor="middle" fill="#bbf7d0" font-size="13" font-weight="700">PITCH</text>`
        : `<rect x="${cx - 75}" y="${(arena.target?.z || 0) > 0 ? bh - 45 : 15}" width="150" height="28" rx="6" fill="#312e81" stroke="#818cf8"/><text x="${cx}" y="${(arena.target?.z || 0) > 0 ? bh - 27 : 33}" text-anchor="middle" fill="#e0e7ff" font-size="12" font-weight="700">STAGE</text>`;

      this.svgWrap.innerHTML = `<svg viewBox="0 0 ${bw} ${bh}">${centerShape}${pathsHtml}</svg>`;
    } else {
      const rowsNeeded = Math.max(1, Math.ceil(zones.length / 3));
      const bw = 640;
      const bh = 110 + rowsNeeded * 64;
      let shapesHtml = `<rect x="170" y="16" width="300" height="44" rx="10" fill="#1e1b4b" stroke="#818cf8" stroke-width="2"/><text x="320" y="43" text-anchor="middle" fill="#e0e7ff" font-size="15" font-weight="800" letter-spacing="2">MAIN STAGE</text>`;
      zones.forEach((z, idx) => {
        const r = Math.floor(idx / 3);
        const c = idx % 3;
        const w = 176;
        const h = 48;
        const x = 36 + c * 196;
        const y = 84 + r * 62;
        const cls = "svg-zone" + (z.isAvailable ? "" : " sold");
        const shortName = z.name.length > 20 ? z.name.slice(0, 19) + "…" : z.name;
        shapesHtml += `<g class="${cls}" data-zid="${z.zoneId}"><rect class="svg-zone-rect" data-zid="${z.zoneId}" x="${x}" y="${y}" width="${w}" height="${h}" rx="10" fill="${z.isAvailable ? "#16a34a" : "#2b3040"}" stroke="#090a10" stroke-width="1.5"/><text x="${x + w / 2}" y="${y + 21}" text-anchor="middle" fill="#ffffff" font-size="11.5" font-weight="700">${shortName}</text><text x="${x + w / 2}" y="${y + 37}" text-anchor="middle" fill="#e2e8f0" font-size="10.5" font-weight="600">${z.isAvailable ? "₹" + z.price : "Sold Out"}</text><title>${z.name} · ₹${z.price} · POV ${z.pov?.score || 0}/100</title></g>`;
      });
      this.svgWrap.innerHTML = `<svg viewBox="0 0 ${bw} ${bh}">${shapesHtml}</svg>`;
    }

    this.svgWrap.querySelectorAll(".svg-zone").forEach((el) => {
      el.onclick = () => this._selectZone(el.dataset.zid, true);
    });

    this.zonesListEl.innerHTML = "";
    const ordered = [...zones].sort((a, b) => (b.isAvailable - a.isAvailable) || (b.pov?.score || 0) - (a.pov?.score || 0));
    ordered.forEach((z) => {
      const btn = document.createElement("button");
      btn.className = "zone-card" + (z.isAvailable ? "" : " sold");
      btn.dataset.zid = z.zoneId;
      const sub = z.isAvailable
        ? `POV ${z.pov?.score || 0}/100 (${z.pov?.label || ""}) · Tier ${z.tierLevel}`
        : `Sold Out · POV ${z.pov?.score || 0}/100`;
      btn.innerHTML = `
        <div>
          <div class="zone-name">${z.name}</div>
          <div class="zone-meta">${sub}</div>
        </div>
        <div class="zone-price">${z.isAvailable ? "₹" + z.price : "Sold Out"}</div>
      `;
      if (z.isAvailable) {
        btn.onclick = () => this._selectZone(z.zoneId, true);
      }
      this.zonesListEl.appendChild(btn);
    });

    this._renderStandSeatDrawer();
    this._refresh2DStates();
  }

  _refresh2DStates() {
    this.svgWrap.querySelectorAll("polygon.svg-zone, rect.svg-zone-rect").forEach((el) => {
      const zid = el.dataset.zid;
      const z = this.zoneMap.get(zid);
      if (!z) return;
      if (zid === this.selectedZoneId) el.setAttribute("fill", "#f24c4c");
      else if (z.isAvailable) el.setAttribute("fill", "#16a34a");
      else el.setAttribute("fill", "#2b3040");
    });

    this.zonesListEl.querySelectorAll(".zone-card").forEach((el) => {
      el.classList.toggle("active", el.dataset.zid === this.selectedZoneId);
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
  if (!parentElement.__arenaEngine) {
    const engine = new PovArenaEngine(parentElement, component);
    parentElement.__arenaEngine = engine;
    engine.init();
  } else {
    parentElement.__arenaEngine.component = component;
    parentElement.__arenaEngine.updateData(component.data || {}, false);
  }
  return () => {
    setTimeout(() => {
      if (!parentElement.isConnected && parentElement.__arenaEngine) {
        parentElement.__arenaEngine.dispose();
        delete parentElement.__arenaEngine;
      }
    }, 150);
  };
}
"""


def _get_arena_component():
    return st.components.v2.component(
        "pov_arena_3d",
        html=_HTML,
        css=_CSS,
        js=_JS,
        isolate_styles=True,
    )


def render_pov_arena(
    *,
    key: str,
    layout: dict,
    event: dict,
    banner_data_uri: str,
    selected_zone_id: str | None,
    layout_signature: str,
    qty: int = 2,
    python_sync_version: int = 0,
    on_selection_change=None,
):
    """Mount or update the bidirectional 3D Stadium & Event Venue POV component."""
    payload = {
        "layout": layout,
        "event": event,
        "bannerDataUri": banner_data_uri,
        "selectedZoneId": selected_zone_id,
        "layoutSignature": layout_signature,
        "qty": qty,
        "pythonSyncVersion": python_sync_version,
    }
    comp = _get_arena_component()
    return comp(
        key=key,
        data=payload,
        default={"selection": {"selectedZoneId": selected_zone_id, "selectedSeats": [], "syncVersion": python_sync_version}},
        on_selection_change=on_selection_change or (lambda: None),
        width="stretch",
        height="content",
    )
