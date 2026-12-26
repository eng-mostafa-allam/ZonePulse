from pathlib import Path
import math
import random
import time
from typing import Optional

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel

BASE_DIR = Path(__file__).resolve().parent
STALE_TIMEOUT_SEC = 60.0

app = FastAPI(title="ZonePulse — Smart Crowd & Microclimate Radar")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# 6 museum galleries along a central concourse (realistic heritage wing layout)
# Each gallery has its own safe capacity and conservation RH limit based on artifact sensitivity.
ZONES = [
    {
        "id": "node_01",
        "name": "Tutankhamun Gallery",
        "name_ar": "قاعة توت عنخ آمون",
        "material": "Gilded Wood & Pigments",
        "material_ar": "خشب مذهب وأصباغ",
        "rh_limit": 62.0,
        "x": 42, "y": 36, "w": 224, "h": 150, "door": "bottom",
        "default_cap": 45, "cap": 45, "crowd": 19, "temp": 24.8, "hum": 50.0,
    },
    {
        "id": "node_02",
        "name": "Royal Mummies Annex",
        "name_ar": "جناح المومياوات الملكية",
        "material": "Organic / Strict Climate",
        "material_ar": "مواد عضوية حساسة",
        "rh_limit": 58.0,
        "x": 288, "y": 36, "w": 224, "h": 150, "door": "bottom",
        "default_cap": 35, "cap": 35, "crowd": 16, "temp": 23.4, "hum": 47.0,
    },
    {
        "id": "node_03",
        "name": "Papyrus & Textiles Hall",
        "name_ar": "قاعة البردي والمنسوجات",
        "material": "Fragile Fibers",
        "material_ar": "بردي ومنسوجات",
        "rh_limit": 58.0,
        "x": 534, "y": 36, "w": 224, "h": 150, "door": "bottom",
        "default_cap": 40, "cap": 40, "crowd": 12, "temp": 22.6, "hum": 44.0,
    },
    {
        "id": "node_04",
        "name": "Khufu Boat Pavilion",
        "name_ar": "جناح مركب خوفو",
        "material": "Cedar Wood",
        "material_ar": "خشب الأرز",
        "rh_limit": 62.0,
        "x": 42, "y": 244, "w": 224, "h": 150, "door": "top",
        "default_cap": 60, "cap": 60, "crowd": 22, "temp": 24.1, "hum": 48.0,
    },
    {
        "id": "node_05",
        "name": "Grand Atrium",
        "name_ar": "الفناء الرئيسي",
        "material": "Open Stone Hall",
        "material_ar": "بهو حجري مفتوح",
        "rh_limit": 70.0,
        "x": 288, "y": 244, "w": 224, "h": 150, "door": "top",
        "default_cap": 85, "cap": 85, "crowd": 31, "temp": 24.5, "hum": 46.0,
    },
    {
        "id": "node_06",
        "name": "Old Kingdom Statuary",
        "name_ar": "قاعة تماثيل الدولة القديمة",
        "material": "Limestone & Granite",
        "material_ar": "حجر جيري وجرانيت",
        "rh_limit": 68.0,
        "x": 534, "y": 244, "w": 224, "h": 150, "door": "top",
        "default_cap": 55, "cap": 55, "crowd": 10, "temp": 22.2, "hum": 42.0,
    },
]

for z in ZONES:
    z["source"] = "SIM"  # Auto-switches to "LIVE" when a real ESP32 posts to /api/telemetry
    z["last_seen"] = time.time()
    z["history"] = [
        {
            "crowd": max(2, round(z["crowd"] + random.uniform(-3, 3))),
            "temp": round(z["temp"] + random.uniform(-0.4, 0.4), 1),
        }
        for _ in range(20)
    ]

demo_cap_enabled = False
last_sim_tick = time.time()
tourist_rr_counter = 0


def compute_dew_point(temp_c: float, rh: float) -> float:
    """Magnus-Tetens approximation for dew point (°C) — flags condensation risk on stone/pigments."""
    rh_clamped = max(1.0, min(100.0, rh))
    a, b = 17.625, 243.04
    gamma = math.log(rh_clamped / 100.0) + (a * temp_c) / (b + temp_c)
    return round((b * gamma) / (a - gamma), 1)


def evaluate_zone(z: dict, now: float) -> dict:
    stale = z["source"] == "LIVE" and (now - z["last_seen"] > STALE_TIMEOUT_SEC)
    occ_ratio = z["crowd"] / max(1, z["cap"])
    rh_limit = z.get("rh_limit", 65.0)
    temp_stress = max(0.0, (z["temp"] - 22.0) / 13.0)
    hum_stress = max(0.0, (z["hum"] - 42.0) / max(10.0, (rh_limit - 42.0)))
    score = min(1.0, occ_ratio * 0.58 + temp_stress * 0.22 + hum_stress * 0.20)
    dew_point = compute_dew_point(z["temp"], z["hum"])

    conservation_flag = z["hum"] >= rh_limit or (z["temp"] - dew_point) <= 5.5

    if stale:
        level = "Stale"
    elif score >= 0.72 or occ_ratio >= 0.80 or z["temp"] >= 31.0 or z["hum"] >= rh_limit + 5.0:
        level = "Alert"
    elif score >= 0.46 or z["temp"] >= 27.5 or conservation_flag:
        level = "Busy"
    else:
        level = "Normal"

    return {
        "score": round(score, 3),
        "load_pct": round(occ_ratio * 100),
        "dew_point": dew_point,
        "conservation_risk": conservation_flag,
        "level": level,
        "stale": stale,
    }


def compute_routes(evaluated: list) -> list:
    alerts = sorted(
        [e for e in evaluated if e["level"] == "Alert"],
        key=lambda item: item["score"],
        reverse=True,
    )
    if not alerts:
        return []

    candidates = [e for e in evaluated if e["level"] in ("Normal", "Busy")]
    if not candidates:
        return []

    # Track virtual redirected load so multiple congested rooms balance across distinct calm rooms
    virtual_crowd = {c["id"]: c["crowd"] for c in candidates}
    routes = []

    for src in alerts:
        best = None
        best_cost = float("inf")
        for cand in candidates:
            if cand["id"] == src["id"]:
                continue
            proj_occ = virtual_crowd[cand["id"]] / max(1, cand["cap"])
            temp_s = max(0.0, (cand["temp"] - 22.0) / 13.0)
            hum_s = max(0.0, (cand["hum"] - 42.0) / max(10.0, cand["rh_limit"] - 42.0))
            proj_score = proj_occ * 0.58 + temp_s * 0.22 + hum_s * 0.20
            dist_penalty = abs(cand["x"] - src["x"]) / 800.0 * 0.12
            cost = proj_score + dist_penalty
            if cost < best_cost:
                best_cost = cost
                best = cand

        if best:
            routes.append({
                "from_id": src["id"],
                "from_name": src["name"],
                "from_name_ar": src["name_ar"],
                "to_id": best["id"],
                "to_name": best["name"],
                "to_name_ar": best["name_ar"],
            })
            virtual_crowd[best["id"]] += max(10, int(src["crowd"] * 0.35))

    return routes


def advance_simulation_if_needed():
    global last_sim_tick
    now = time.time()
    if now - last_sim_tick < 2.0:
        return
    last_sim_tick = now

    for z in ZONES:
        if z["source"] != "SIM":
            continue
        delta = round(random.uniform(-1.4, 1.5))
        z["crowd"] = max(2, min(z["cap"] + 10, z["crowd"] + delta))
        target_t = 21.8 + (z["crowd"] / max(1, z["cap"])) * 8.5
        z["temp"] = round(z["temp"] + (target_t - z["temp"]) * 0.1 + random.uniform(-0.2, 0.2), 1)
        target_h = 41.0 + (z["crowd"] / max(1, z["cap"])) * 24.0
        z["hum"] = round(max(30.0, min(85.0, z["hum"] + (target_h - z["hum"]) * 0.1 + random.uniform(-0.4, 0.4))), 1)
        z["last_seen"] = now
        z["history"].append({"crowd": z["crowd"], "temp": z["temp"]})
        if len(z["history"]) > 24:
            z["history"].pop(0)


def build_state(tourist_slot: Optional[int] = None) -> dict:
    advance_simulation_if_needed()
    now = time.time()
    enriched = []
    for z in ZONES:
        ev = evaluate_zone(z, now)
        enriched.append({
            **z,
            **ev,
            "seconds_ago": max(0, int(now - z["last_seen"])),
        })

    routes = compute_routes(enriched)
    active_sorted = sorted(
        [e for e in enriched if not e["stale"]],
        key=lambda x: x["score"],
    )

    # Anti-herd-effect recommendation pool: pick among top calm rooms with free capacity
    calm_pool = [e for e in active_sorted if e["level"] == "Normal"][:3]
    if not calm_pool:
        calm_pool = active_sorted[:2] if active_sorted else [enriched[0]]

    idx = (tourist_slot or 0) % len(calm_pool)
    recommended = calm_pool[idx]
    alternatives = [c["id"] for c in calm_pool if c["id"] != recommended["id"]]

    return {
        "timestamp": int(now),
        "demo_cap_enabled": demo_cap_enabled,
        "nodes": enriched,
        "routes": routes,
        "recommended_id": recommended["id"],
        "alternative_ids": alternatives,
    }


class TelemetryPacket(BaseModel):
    node_id: str
    crowd_count: int
    temperature: float
    humidity: float


class OverridePacket(BaseModel):
    node_id: str
    crowd_count: int
    temperature: float
    humidity: float


class SpikeRequest(BaseModel):
    node_id: Optional[str] = None


# ---- Web Pages ----
@app.get("/")
@app.get("/pitch")
def serve_pitch():
    return FileResponse(BASE_DIR / "pitch.html")


@app.get("/admin")
def serve_admin():
    return FileResponse(BASE_DIR / "admin.html")


@app.get("/tourist")
def serve_tourist():
    return FileResponse(BASE_DIR / "tourist.html")


# ---- API Endpoints ----
@app.get("/api/state")
def get_state(slot: Optional[int] = None):
    return build_state(tourist_slot=slot)


@app.get("/api/tourist-slot")
def assign_tourist_slot():
    """Assigns a lightweight session slot so concurrent QR visitors distribute across calm halls."""
    global tourist_rr_counter
    slot = tourist_rr_counter
    tourist_rr_counter += 1
    return {"slot": slot}


@app.post("/api/telemetry")
def receive_esp32_telemetry(pkt: TelemetryPacket):
    """Receives aggregate anonymous packets from physical ESP32 + DHT22 nodes."""
    now = time.time()
    target = next((z for z in ZONES if z["id"] == pkt.node_id), None)
    if not target:
        return {"status": "unknown_node", "node_id": pkt.node_id}

    target["source"] = "LIVE"
    target["crowd"] = max(0, pkt.crowd_count)
    target["temp"] = round(pkt.temperature, 1)
    target["hum"] = round(pkt.humidity, 1)
    target["last_seen"] = now
    target["history"].append({"crowd": target["crowd"], "temp": target["temp"]})
    if len(target["history"]) > 24:
        target["history"].pop(0)

    ev = evaluate_zone(target, now)
    return {
        "status": "ok",
        "node_id": target["id"],
        "level": ev["level"],
        "dew_point": ev["dew_point"],
        "conservation_risk": ev["conservation_risk"],
        "reroute_alert": ev["level"] == "Alert",
    }


@app.post("/api/admin/override")
def admin_override(pkt: OverridePacket):
    now = time.time()
    target = next((z for z in ZONES if z["id"] == pkt.node_id), None)
    if not target:
        return {"status": "not_found"}
    target["crowd"] = max(0, pkt.crowd_count)
    target["temp"] = round(pkt.temperature, 1)
    target["hum"] = round(pkt.humidity, 1)
    target["last_seen"] = now
    target["history"].append({"crowd": target["crowd"], "temp": target["temp"]})
    if len(target["history"]) > 24:
        target["history"].pop(0)
    return {"status": "ok"}


@app.post("/api/admin/spike")
def admin_spike(req: SpikeRequest = SpikeRequest()):
    """First click spikes Tutankhamun Gallery; second click spikes Royal Mummies to show Multi-Path."""
    now = time.time()
    if req.node_id:
        target = next((z for z in ZONES if z["id"] == req.node_id), ZONES[0])
    else:
        ev0 = evaluate_zone(ZONES[0], now)
        target = ZONES[1] if ev0["level"] == "Alert" else ZONES[0]

    target["crowd"] = max(target["cap"], int(target["cap"] * 1.05))
    target["temp"] = 32.4
    target["hum"] = 71.0
    target["last_seen"] = now
    target["history"].append({"crowd": target["crowd"], "temp": target["temp"]})
    if len(target["history"]) > 24:
        target["history"].pop(0)
    return {"status": "ok", "spiked": target["id"]}


@app.post("/api/admin/reset")
def admin_reset():
    now = time.time()
    defaults = [
        (19, 24.8, 50.0), (16, 23.4, 47.0), (12, 22.6, 44.0),
        (22, 24.1, 48.0), (31, 24.5, 46.0), (10, 22.2, 42.0),
    ]
    for z, (c, t, h) in zip(ZONES, defaults):
        z["source"] = "SIM"
        z["crowd"], z["temp"], z["hum"] = c, t, h
        z["last_seen"] = now
        z["history"].append({"crowd": c, "temp": t})
        if len(z["history"]) > 24:
            z["history"].pop(0)
    return {"status": "ok"}


@app.post("/api/admin/demo-cap")
def toggle_demo_cap():
    """Switches node_01 safe capacity to 5 devices for live pitch-table ESP32 demos."""
    global demo_cap_enabled
    demo_cap_enabled = not demo_cap_enabled
    ZONES[0]["cap"] = 5 if demo_cap_enabled else ZONES[0]["default_cap"]
    return {"status": "ok", "demo_cap_enabled": demo_cap_enabled, "node_01_cap": ZONES[0]["cap"]}
