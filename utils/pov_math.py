"""Optical geometry and 3D physical coordinate mapping for BookMyShow seat layouts.

Maps BookMyShow's exact decrypted 2D row/column grid (including aisles, empty
spacer rows, and price tiers) into real-world cinema hall 3D coordinates (meters)
and computes an optical Point-of-View (POV) View Score (0-100) for every seat.
"""

from __future__ import annotations

import math
from typing import Any


# Physical cinema constants (in meters)
SEAT_WIDTH_M = 0.56
ROW_PITCH_M = 1.05
ROW_RAKE_M = 0.24          # Vertical rise per row (stadium seating)
TIER_STEP_M = 0.35         # Extra vertical rise between distinct price tiers
EYE_HEIGHT_ABOVE_FLOOR = 1.18
FRONT_ROW_OFFSET_M = 4.2   # Distance from screen to closest row
SCREEN_BASE_ELEVATION_M = 1.55


def _clamp(val: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, val))


def _quality_label(score: int, horiz_deg: float, dist_ratio: float) -> str:
    if score >= 90:
        return "Prime view"
    if score >= 78:
        return "Great view"
    if score >= 66:
        return "Good view"
    if dist_ratio < 0.72:
        return "Very close"
    if horiz_deg > 28:
        return "Side angle"
    if score >= 50:
        return "Okay view"
    return "Off-axis view"


def compute_hall_dimensions(
    total_cols: int,
    total_rows: int,
    format_label: str = "2D",
) -> dict[str, float]:
    """Compute realistic auditorium & screen dimensions proportional to grid."""
    fmt = (format_label or "").upper()
    cols = max(total_cols, 10)
    rows = max(total_rows, 6)

    seating_span_w = cols * SEAT_WIDTH_M
    # Screen spans ~82-92% of auditorium width (wider for IMAX / Infinity Vision)
    width_factor = 0.94 if ("IMAX" in fmt or "INFINITY" in fmt or "LASER" in fmt) else 0.84
    screen_w = round(_clamp(seating_span_w * width_factor, 8.5, 22.0), 2)
    aspect = 1.90 if "IMAX" in fmt else 2.25  # Scope/cinema aspect ratio
    screen_h = round(screen_w / aspect, 2)

    hall_w = round(max(seating_span_w + 2.8, screen_w + 2.4), 2)
    hall_d = round(FRONT_ROW_OFFSET_M + rows * ROW_PITCH_M + 2.5, 2)
    max_elevation = rows * ROW_RAKE_M + 2.2
    hall_h = round(max(screen_h + SCREEN_BASE_ELEVATION_M + 2.4, max_elevation + 3.2), 2)

    screen_center_y = round(SCREEN_BASE_ELEVATION_M + screen_h / 2.0, 2)
    return {
        "screenWidth": screen_w,
        "screenHeight": screen_h,
        "screenCenterY": screen_center_y,
        "screenBaseY": SCREEN_BASE_ELEVATION_M,
        "hallWidth": hall_w,
        "hallDepth": hall_d,
        "hallHeight": hall_h,
        "seatWidth": SEAT_WIDTH_M,
        "rowPitch": ROW_PITCH_M,
        "rowRake": ROW_RAKE_M,
    }


def enrich_layout_with_pov(
    parsed_layout: dict[str, Any],
    format_label: str = "2D",
) -> dict[str, Any]:
    """Attach exact 3D coordinates (x, y, z) and optical POV scores to all seats.

    In BookMyShow's decrypted layout:
    - Row index 0 is at the TOP of the 2D chart (farthest from screen, highest tier).
    - Row index N-1 is at the BOTTOM of the 2D chart (closest to screen, lowest tier).
    Therefore, screen sits at z = 0, facing +z toward the audience:
    - row_idx = N - 1 -> smallest z (FRONT_ROW_OFFSET_M) and lowest floor y.
    - row_idx = 0     -> largest z and highest stadium-raked floor y.
    """
    rows: list[dict[str, Any]] = parsed_layout.get("rows", [])
    if not rows:
        parsed_layout["hall"] = compute_hall_dimensions(16, 10, format_label)
        return parsed_layout

    # Compute max column count across all rows for symmetric centering
    max_cols = max((len(r.get("cells", [])) for r in rows), default=16)
    total_rows = len(rows)

    hall = compute_hall_dimensions(max_cols, total_rows, format_label)
    screen_w = hall["screenWidth"]
    screen_h = hall["screenHeight"]
    screen_cy = hall["screenCenterY"]

    # Walk from front (last row) to back (row 0) so elevation & tier steps accumulate naturally
    prev_area_id = None
    tier_step_accum = 0.0
    non_empty_row_counter = 0
    row_z_y: dict[int, tuple[float, float]] = {}

    for idx in range(total_rows - 1, -1, -1):
        row = rows[idx]
        is_spacer = row.get("isSpacer", False)
        area_id = row.get("areaId", "")
        if not is_spacer:
            if prev_area_id is not None and area_id != prev_area_id:
                tier_step_accum += TIER_STEP_M
            prev_area_id = area_id
            z = round(FRONT_ROW_OFFSET_M + (total_rows - 1 - idx) * ROW_PITCH_M, 3)
            floor_y = round(non_empty_row_counter * ROW_RAKE_M + tier_step_accum, 3)
            non_empty_row_counter += 1
        else:
            z = round(FRONT_ROW_OFFSET_M + (total_rows - 1 - idx) * ROW_PITCH_M, 3)
            floor_y = round(non_empty_row_counter * ROW_RAKE_M + tier_step_accum, 3)
        row_z_y[idx] = (z, floor_y)

    # Ideal viewing distance per SMPTE / THX: ~1.28 * screen_width
    ideal_dist = screen_w * 1.28

    for idx, row in enumerate(rows):
        cells = row.get("cells", [])
        z, floor_y = row_z_y[idx]
        eye_y = round(floor_y + EYE_HEIGHT_ABOVE_FLOOR, 3)

        # Preserve exact BookMyShow left-to-right column index alignment across all rows
        col_offset = (max_cols - 1) / 2.0

        row["z"] = z
        row["floorY"] = floor_y
        row["eyeY"] = eye_y

        for c_idx, cell in enumerate(cells):
            x = round((c_idx - col_offset) * SEAT_WIDTH_M, 3)
            cell["x"] = x
            cell["y"] = floor_y
            cell["eyeY"] = eye_y
            cell["z"] = z

            if cell.get("kind") != "seat":
                continue

            # Optical calculations relative to screen center (0, screen_cy, 0)
            dz = max(z, 0.5)
            dx = abs(x)
            dy = screen_cy - eye_y  # Positive = looking upward at screen center

            dist_3d = math.sqrt(dx * dx + dy * dy + dz * dz)
            horiz_angle = math.degrees(math.atan2(dx, dz))
            vert_tilt = math.degrees(math.atan2(dy, dz))
            dist_ratio = dz / max(screen_w, 1.0)

            # Horizontal FOV subtended by screen from this seat
            left_ang = math.atan2(-screen_w / 2.0 - x, dz)
            right_ang = math.atan2(screen_w / 2.0 - x, dz)
            hfov_deg = math.degrees(abs(right_ang - left_ang))

            # Score components (0 - 100)
            # 1. Center alignment (up to 38 pts): ideal <= 6 deg, drops sharply > 28 deg
            center_score = 38.0 * math.exp(-((horiz_angle / 24.0) ** 2))

            # 2. Viewing distance (up to 34 pts): ideal ratio ~1.25x screen width
            dist_err = (dz - ideal_dist) / max(ideal_dist * 0.62, 1.0)
            # Slight extra penalty for ultra-front rows (<0.7x screen width)
            if dist_ratio < 0.72:
                dist_err *= 1.35
            dist_score = 34.0 * math.exp(-(dist_err ** 2))

            # 3. Neck comfort / vertical tilt (up to 18 pts): ideal slight tilt -3 to +9 deg
            ideal_tilt = 3.0
            tilt_diff = abs(vert_tilt - ideal_tilt)
            tilt_score = 18.0 * math.exp(-((tilt_diff / 14.0) ** 2))

            # 4. Immersion & sightline bonus (up to 10 pts): 34-48 deg HFOV ideal
            hfov_err = (hfov_deg - 40.0) / 22.0
            immersion_score = 10.0 * math.exp(-(hfov_err ** 2))

            total_score = int(round(_clamp(center_score + dist_score + tilt_score + immersion_score, 18, 99)))
            label = _quality_label(total_score, horiz_angle, dist_ratio)

            cell["pov"] = {
                "score": total_score,
                "label": label,
                "distanceM": round(dist_3d, 1),
                "horizAngleDeg": round(horiz_angle, 1),
                "vertTiltDeg": round(vert_tilt, 1),
                "hfovDeg": round(hfov_deg, 1),
                "screenFillPct": int(round(_clamp((hfov_deg / 52.0) * 100.0, 22, 100))),
            }

    # Update hall height if top rows exceed initial estimate
    max_eye_y = max((r.get("eyeY", 2.0) for r in rows), default=3.0)
    hall["hallHeight"] = round(max(hall["hallHeight"], max_eye_y + 2.8), 2)
    hall["maxCols"] = max_cols
    parsed_layout["hall"] = hall
    return parsed_layout


def recommend_best_seats(
    parsed_layout: dict[str, Any],
    count: int = 2,
) -> list[str]:
    """Pick the highest-scoring contiguous available seats for the requested count."""
    count = max(1, min(int(count), 10))
    rows = parsed_layout.get("rows", [])
    best_group: list[str] = []
    best_score = -1.0

    for row in rows:
        if row.get("isSpacer"):
            continue
        cells = row.get("cells", [])
        # Collect contiguous runs of bookable seats (status available/bestseller)
        run: list[dict[str, Any]] = []
        for cell in cells:
            if cell.get("kind") == "seat" and cell.get("status") in ("available", "bestseller"):
                run.append(cell)
            else:
                if len(run) >= count:
                    for i in range(len(run) - count + 1):
                        window = run[i : i + count]
                        avg = sum(s["pov"]["score"] for s in window) / count
                        if avg > best_score:
                            best_score = avg
                            best_group = [s["seatKey"] for s in window]
                run = []
        if len(run) >= count:
            for i in range(len(run) - count + 1):
                window = run[i : i + count]
                avg = sum(s["pov"]["score"] for s in window) / count
                if avg > best_score:
                    best_score = avg
                    best_group = [s["seatKey"] for s in window]

    # Fallback: pick top individual available seats if no contiguous block of `count` exists
    if not best_group:
        avail = [
            c
            for r in rows
            for c in r.get("cells", [])
            if c.get("kind") == "seat" and c.get("status") in ("available", "bestseller")
        ]
        avail.sort(key=lambda c: c["pov"]["score"], reverse=True)
        best_group = [c["seatKey"] for c in avail[:count]]

    return best_group
