# ZonePulse — Project Proposal

**Project Name:** ZonePulse — Smart Crowd & Microclimate Radar for Museums and Heritage Sites  
**Team Name:** ZonePulse  
**Event:** Benha University — Smart Tourism & Cultural Heritage Hackathon 2027  
**Track:** Location-Based Services *(Secondary alignment: Tourism Data Analytics)*  
**Repository:** [https://github.com/eng-mostafa-allam/ZonePulse](https://github.com/eng-mostafa-allam/ZonePulse)

---

## 1. Executive Summary

ZonePulse is a low-cost, non-invasive IoT and web platform that monitors room-level crowd density and indoor microclimate across museums, tombs, and heritage buildings. Compact wireless nodes (`ESP32 + DHT22`, ~500–650 EGP per node) estimate visitor load through passive BLE/Wi-Fi signal scanning while reading temperature and relative humidity. Each node hashes device signals briefly in RAM for deduplication and transmits only anonymous aggregate counts—zero cameras, zero stored MAC addresses, and zero drilling on historic walls.

A Python `FastAPI` backend evaluates every zone against its physical capacity, artifact-specific safe humidity limits, and dew-point condensation risk. Those live signals drive two browser-based tools with no app installation required:
1. **Operator Operations Dashboard (`/admin`):** live floorplan heatmap, conservation risk alerts, trend charts, and load-balanced multi-path rerouting for site managers and tour guides.
2. **Tourist Mobile QR Guide (`/tourist`):** bilingual (English / Arabic) web guide opened from a ticket or entrance QR code that steers visitors toward cooler, quieter galleries.

---

## 2. Problem Statement & Egyptian Heritage Context

Egypt welcomed a record ~19 million tourists in 2025, with projections around ~20 million in 2026 and a national Vision 2030 target of 30 million annual visitors. Major archaeological hubs such as Luxor handle more than 5.9 million site visits per year while summer daytime temperatures reach 41.4°C in July.

This surge creates three linked operational problems across enclosed and semi-enclosed heritage sites:

1. **Visitor Fatigue and Bottlenecks:** Large tour groups cluster inside marquee chambers (such as Tutankhamun galleries or narrow tombs) while nearby rooms stay half-empty. Visitors have no real-time visibility before stepping into a crowded, stifling space.
2. **Microclimate-Driven Artifact Decay:** Dense crowds inside enclosed chambers quickly raise temperature, relative humidity, and exhaled moisture. High humidity and narrowing temperature-to-dew-point margins accelerate pigment flaking, wood warping, papyrus degradation, and salt crystallization on ancient stone.
3. **Affordability & Preservation Gap:** Megaprojects like the Grand Egyptian Museum (GEM) can afford enterprise building management systems and multi-million-pound CCTV arrays. Most of Egypt's hundreds of historic mosques, tombs, palaces, and regional museums cannot—and archaeological conservation rules forbid drilling power and Ethernet cabling into ancient walls.

---

## 3. Proposed Solution

ZonePulse turns low-cost environmental and proximity sensing into immediate location-based action for both visitors and operators:

### A. Tourist Web Guide (Zero App Download)
- **Instant Ticket QR Access:** Visitors scan a QR code printed on the entry ticket or displayed in the lobby—no store download, account registration, or Bluetooth pairing.
- **Load-Balanced Recommendations:** The backend assigns each session a lightweight rotation slot so concurrent visitors are distributed across the best calm galleries rather than creating a secondary bottleneck.
- **Bilingual Live Map:** Instant English / Arabic (`RTL`) switching showing an interactive gallery map, active crowd/heat warnings to avoid, and all rooms sorted from quietest to busiest.

### B. Operator Operations Dashboard
- **Real-Time Canvas Heatmap:** Architectural gallery floorplan rendered in HTML5 Canvas with continuous stress coloring (`Normal`, `Busy`, `Alert`, `Stale`).
- **Conservation-Aware Monitoring:** Each gallery has tailored humidity limits based on its artifact material (e.g., `≤ 58% RH` for Royal Mummies & Papyrus, `≤ 62% RH` for Gilded/Cedar Wood, `≤ 70% RH` for Open Stone) alongside live **Dew Point** condensation alerts.
- **Multi-Path Rerouting:** When one or more halls reach alert status, the dashboard calculates distinct rerouting paths along the central concourse, factoring in projected crowd redistribution and walking distance.
- **Hardware Resilience:** Automatic `SIM` → `LIVE` handoff whenever a real ESP32 reports, plus a 60-second `STALE` watchdog so disconnected nodes are immediately flagged.

---

## 4. Technical Architecture

ZonePulse is implemented as a three-layer pipeline:

### Layer 1: Edge Sensor Node (`ESP32 + DHT22`)
- **Two-Phase Duty Cycle:** Because the ESP32 shares a single 2.4 GHz radio, each node operates in a repeating ~15-second cycle: passive BLE/Wi-Fi scanning (10–12 s) → brief Wi-Fi uplink of a small JSON payload (2 s) → RAM wipe.
- **Room-Boundary Filtering:** Uses an empirically calibrated RSSI threshold (e.g., `-68 dBm`) alongside natural attenuation from thick stone walls to ignore devices outside the target room.
- **Privacy by Design:** MAC identifiers are temporarily hashed in volatile RAM within a short sliding window purely to avoid double-counting during one cycle, then discarded immediately. No personal data is collected, stored, or transmitted—aligning with Egypt's Personal Data Protection Law No. 151 of 2020.

### Layer 2: Backend Analytics Engine (`Python FastAPI`)
- **Telemetry Ingestion:** `POST /api/telemetry` receives anonymous aggregate packets:
  ```json
  { "node_id": "node_01", "crowd_count": 14, "temperature": 26.2, "humidity": 54.0 }
  ```
- **Composite Stress Formula:**
  $$\text{Stress} = \min\!\left(1.0,\; 0.58 \cdot \frac{\text{crowd}}{\text{capacity}} + 0.22 \cdot \max\!\left(0, \frac{T - 22}{13}\right) + 0.20 \cdot \max\!\left(0, \frac{RH - 42}{\max(10, RH_{\text{limit}} - 42)}\right)\right)$$
- **Dew Point Approximation (Magnus-Tetens):** Computes $T_d$ on every update and raises a conservation flag whenever $RH \ge RH_{\text{limit}}$ or $(T - T_d) \le 5.5^\circ\text{C}$.
- **Multi-Path Routing & Anti-Herd-Effect Slots:** `GET /api/state?slot=N` and `GET /api/tourist-slot` coordinate both operator reroutes (using virtual redirected load + corridor distance penalty) and round-robin tourist suggestions across calm halls.

### Layer 3: Browser Frontend (`HTML5 Canvas + Vanilla JS`)
- Zero heavy framework overhead—each client page is lightweight (< 150 KB) and works over standard mobile data or local museum Wi-Fi.
- Polls `/api/state` every ~2 seconds and supports an offline local simulation mode for reliable demonstrations even without network connectivity.

---

## 5. Practical Engineering Constraints & Mitigations

Rather than ignoring real-world IoT challenges, ZonePulse accounts for them directly:

| Challenge | How ZonePulse Handles It |
| :--- | :--- |
| **Smartphone MAC Randomization** | We treat RF scan counts as a **relative crowd density index** calibrated per room (`k` factor), prioritizing BLE advertisements over Wi-Fi probes within a 12-second window. For sites needing exact headcounts, an optional `HC-SR04` ultrasonic or IR doorway counter can calibrate the node. |
| **No Wi-Fi Inside Deep Tombs / Pyramids** | In production deployments inside subterranean chambers, battery/solar nodes relay lightweight packets via **ESP-NOW** or **LoRa** to a single internet-connected gateway at the site entrance. |
| **Herd Effect from Recommendations** | Round-robin tourist slot assignment spreads incoming QR visitors across multiple calm galleries, and operator reroutes model projected crowd transfer before picking destinations. |
| **Sensor Dropouts / Dead Batteries** | Any `LIVE` node that stops posting for > 60 seconds automatically flips to `STALE` on the dashboard so staff never mistake frozen telemetry for normal conditions. |

---

## 6. Comparison with Existing Solutions

| Criteria | Enterprise IoT & AI CCTV (e.g., GEM) | Google Maps Popular Times | ZonePulse |
| :--- | :--- | :--- | :--- |
| **Cost per Zone** | High (multi-million EGP contracts) | Free (no operator control) | ~500–650 EGP core hardware / node |
| **Site Preservation** | Requires drilling, cabling & fixed power | N/A | 100% non-invasive (portable battery/solar) |
| **Indoor Granularity** | High (room level) | Building-level only | Room-by-room floorplan |
| **Microclimate & Conservation** | Separate HVAC/BMS contract | None | Built-in Temp, RH, Dew Point & artifact limits |
| **Visitor Privacy** | Video recording / optical tracking | Cloud location history | 100% anonymous passive sensing, zero cameras |
| **Tourist-Facing Guidance** | Back-office security only | Passive check only | Live ticket-QR web map with smart rerouting |

---

## 7. Prototype Hardware BOM & Live Judging Demo Plan

### MVP Hardware Bill of Materials (Locally Sourced in Cairo)
- **2x ESP32 DevKit Boards** (representing two live gallery zones)
- **2x DHT22 Digital Temperature & Humidity Sensors**
- **2x Portable USB Power Banks** (cable-free, non-invasive placement)
- **Breadboards, jumper wires & compact enclosures**
- **Core Node Cost:** ~500–650 EGP per node (~1,100–1,300 EGP total for a complete portable 2-node demo kit with power banks)
- **Optional Future Sensor Upgrades:** `HC-SR04` / IR doorway counter for headcount calibration; `MQ-135` or `SCD40` sensor module for direct indoor CO2 monitoring.

### 3-Step Judging Table Demo
1. **Live Telemetry Handoff:** Power on Node A (`node_01`). It scans nearby phones in the judging room, reads live temperature/humidity, and posts to `/api/telemetry`—flipping Tutankhamun Gallery from `SIM` to `LIVE`.
2. **Threshold Trigger (`Table Cap: 5` Mode):** Enabling `Table Cap: 5` lowers the room threshold for table-scale testing. Gently warming the DHT22 sensor or bringing devices nearby pushes the room stress score into `Alert` (red heatmap + conservation RH/dew-point warning).
3. **Dual-View Coordinated Response:** The Operator Dashboard draws an animated reroute path along the central concourse to a calm gallery, while any judge scanning the Tourist QR link immediately sees the crowded room flagged in red and a cooler gallery recommended on their own phone.

---

## 8. Business Model, Scalability & Vision 2030 Alignment

### Revenue Model (B2G / B2B)
- **Starter Hardware Kit:** Low-cost non-invasive sensor kits with protective enclosures and battery/solar packs, lowering procurement friction for public heritage sites.
- **Monthly SaaS Subscription:** Managed operations dashboard, conservation threshold alerting, and historical peak-hour analytics for site operators and tour planners.
- **Target Clients:** Ministry of Tourism & Antiquities, Supreme Council of Antiquities sites, national and regional museums, historic districts, and private cultural venues.

### Phased Rollout
- **Phase 1 (Heritage Pilot):** High-footfall enclosed and historic sites (Luxor tombs/temples, Giza, Al-Muizz Street, Khan el-Khalili landmarks).
- **Phase 2 (National Cultural Network):** Regional museums, archaeological parks, and Nile cruise docking hubs.
- **Phase 3 (Broader Smart-Venue Expansion):** Cultural festivals, exhibitions, theme parks, and transit hubs.

### Alignment with Egypt Vision 2030
ZonePulse directly supports Egypt's digital transformation and sustainable tourism goals—helping heritage sites handle growth toward **30 million annual tourists** without degrading visitor comfort or endangering irreplaceable monuments.

---

## 9. Team — ZonePulse

| Member | Role |
| :--- | :--- |
| **Youssef Mohamed Megahed** | Team Leader |
| **Mostafa Mohamed Dawood** | Team Member |
| **Youssef Sayed Mohamed** | Team Member |
| **Mohamed Saeed Sobhy** | Team Member |

**Source Code & Live Prototype:** [https://github.com/eng-mostafa-allam/ZonePulse](https://github.com/eng-mostafa-allam/ZonePulse)
