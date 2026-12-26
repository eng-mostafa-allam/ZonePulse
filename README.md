# ZonePulse

**Smart Crowd & Microclimate Radar for Museums and Heritage Sites**

Submitted to **Benha University — Smart Tourism & Cultural Heritage Hackathon 2027**  
**Track:** Location-Based Services *(supporting Tourism Data Analytics)*

ZonePulse is a low-cost, privacy-preserving IoT and web analytics system built for enclosed museum galleries, tombs, and historic landmarks. Small wireless nodes (`ESP32 + DHT22`) estimate room-level crowd density through passive BLE/Wi-Fi signal scanning while tracking temperature, relative humidity, and dew point. Only anonymous aggregate counts leave each sensor node—no cameras, no stored device identifiers, and no wall drilling.

The backend scores each gallery against its capacity and artifact-specific humidity limits, feeding two browser-based interfaces: an **Operator Operations Dashboard** with live heatmaps and multi-path rerouting, and a lightweight bilingual **Tourist Web Guide** opened from a ticket QR code with zero app installation.

---

## Why We Built This

Most historic sites in Egypt cannot install multi-million-pound CCTV networks or drill cabling into 3,000-year-old walls. At the same time:

- **Tourists walk blindly into bottlenecks:** tour groups bunch up in famous rooms (such as Tutankhamun's gallery or enclosed tomb chambers) while nearby galleries stay quiet and cool.
- **Crowds accelerate artifact decay:** body heat and respiration rapidly spike temperature and relative humidity inside enclosed chambers, raising condensation risk on painted reliefs, gilded wood, papyrus, and organic remains.
- **Outdoor tools do not see indoors:** services like Google Maps Popular Times only estimate building-level activity from outside, with no room-by-room breakdown or microclimate visibility.

---

## Live Prototype Preview

### Operator Operations Dashboard (`/admin`)
Real-time HTML5 Canvas floorplan heatmap showing crowd & microclimate stress, multi-path load-balanced rerouting across the central concourse, artifact-specific RH limits, dew-point monitoring, and live/simulated node status.

![ZonePulse Operator Operations Dashboard](docs/screenshots/admin-multipath.png)

### Tourist Mobile QR Guide (`/tourist`)
Mobile-first bilingual (**English / Arabic**) web page opened by scanning a ticket or lobby QR code. Displays a load-balanced recommended next gallery, active crowd warnings, an interactive floorplan, and galleries sorted from quietest to busiest.

<p align="center">
  <img src="docs/screenshots/tourist-view.png" alt="ZonePulse Tourist QR Guide" width="340" />
</p>

---

## System Architecture

```text
[ ESP32 + DHT22 Node ]  --(HTTP POST /api/telemetry, 15s)-->  [ FastAPI Server (server.py) ]
  • Passive BLE/Wi-Fi scan                                      • Stress score & Dew Point
  • RSSI room-boundary filter                                   • Artifact RH limits
  • Ephemeral RAM-only hash                                     • Multi-path rerouting
  • Zero MACs stored or sent                                    • Anti-herd-effect slots
                                                                        |
                                           +----------------------------+----------------------------+
                                           v                                                         v
                               [ Operator Dashboard (/admin) ]                           [ Tourist QR App (/tourist) ]
                                 • HTML5 Canvas floorplan                                  • Zero app download
                                 • Animated reroute lanes                                  • Bilingual EN / AR
                                 • Dew-point & RH inspector                                • Quietest-first list
```

### Key Technical Details (What Is Actually Built)

- **Composite Room Stress Score (`server.py`):** combines occupancy ratio (`58%`), temperature stress above 22°C (`22%`), and humidity stress relative to each gallery's material-specific safe RH limit (`20%`).
- **Dew Point & Conservation Risk:** calculates dew point using the Magnus-Tetens approximation and triggers conservation warnings whenever `RH >= gallery_limit` or `Temp - DewPoint <= 5.5°C`. Each gallery carries its own threshold (`58%` for Royal Mummies & Papyrus, `62%` for Gilded/Cedar Wood, up to `70%` for Open Stone).
- **Multi-Path Load-Balanced Rerouting:** when multiple galleries hit `Alert`, the routing engine simulates virtual redirected crowd load plus corridor walking distance so operators do not push every group into the same alternative room.
- **Anti-Herd-Effect Tourist Guidance:** each QR visitor gets a lightweight round-robin session slot (`/api/tourist-slot`), distributing concurrent tourists across the top calm galleries instead of sending everyone to one hall.
- **Hardware-Ready Live Handoff & Watchdog:** every gallery runs in `SIM` mode by default and automatically switches to `LIVE` the moment a physical ESP32 posts to `POST /api/telemetry`. If a live node stops reporting for more than `60 seconds`, it is flagged `STALE` so frozen values never look healthy.
- **Judging-Table Demo Controls:** includes a one-click `Table Cap: 5` toggle (`/api/admin/demo-cap`) that lowers `node_01`'s threshold to 5 nearby devices so a real ESP32 triggers live alerts right on the judging table.

---

## Quick Start

### Requirements
- Python 3.9+
- `fastapi` and `uvicorn` (listed in `requirements.txt`)

### Run Locally

```bash
# 1. Clone the repository
git clone https://github.com/eng-mostafa-allam/ZonePulse.git
cd ZonePulse

# 2. Create and activate a virtual environment
python -m venv .venv
# Windows (PowerShell):
.\.venv\Scripts\Activate.ps1
# Linux / macOS:
source .venv/bin/activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Start the FastAPI server
uvicorn server:app --reload --port 8000
```

Open in your browser:
- **Admin Operations Dashboard:** `http://localhost:8000/admin`
- **Tourist Mobile QR View:** `http://localhost:8000/tourist`
- **Team Pitch & Side-by-Side Demo Hub:** `http://localhost:8000/`

> All three HTML pages (`admin.html`, `tourist.html`, `pitch.html`) also include a built-in client-side fallback simulation if opened directly as local files without running the backend.

---

## API Reference

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/state?slot=N` | Returns all 6 galleries with stress scores, dew point, conservation flags, active reroute paths, and load-balanced tourist recommendations. |
| `GET` | `/api/tourist-slot` | Assigns a sequential round-robin slot ID to balance concurrent tourist QR sessions. |
| `POST` | `/api/telemetry` | Receives anonymous aggregate JSON from physical `ESP32 + DHT22` nodes and switches the target gallery from `SIM` to `LIVE`. |
| `POST` | `/api/admin/spike` | Simulates a crowd/climate spike (1st call spikes `node_01`; 2nd call spikes `node_02` to demonstrate multi-path rerouting). |
| `POST` | `/api/admin/override` | Manually sets crowd count, temperature, and humidity for a gallery during demos. |
| `POST` | `/api/admin/demo-cap` | Toggles `node_01` safe capacity between `45` and `5` devices for live table demos. |
| `POST` | `/api/admin/reset` | Resets all galleries back to baseline simulated readings. |

### ESP32 Telemetry Payload Example

Physical nodes post aggregate data every ~15 seconds:

```bash
curl -X POST http://localhost:8000/api/telemetry \
  -H "Content-Type: application/json" \
  -d '{"node_id": "node_01", "crowd_count": 14, "temperature": 26.2, "humidity": 54.0}'
```

---

## Project Files

```text
ZonePulse/
├── server.py                              # FastAPI backend, scoring, dew-point & routing logic
├── admin.html                             # Operator dashboard (HTML5 Canvas floorplan & inspector)
├── tourist.html                           # Mobile-first bilingual (EN/AR) QR visitor guide
├── pitch.html                             # Side-by-side interactive demo hub
├── firmware/
│   └── zonepulse_node/
│       └── zonepulse_node.ino             # ESP32 + DHT22 passive BLE scan & telemetry sketch
├── requirements.txt                       # Python dependencies
├── PROPOSAL.md                            # Full hackathon project proposal
├── ZonePulse_Hackathon_Submission.pptx    # Submission pitch deck
└── docs/
    └── screenshots/                       # Real screenshots from the running prototype
```

---

## Documentation

- **Full Project Proposal:** [PROPOSAL.md](PROPOSAL.md)
- **Pitch Deck:** [ZonePulse_Hackathon_Submission.pptx](ZonePulse_Hackathon_Submission.pptx)

---

## Team — ZonePulse

- **Youssef Mohamed Megahed** — Team Leader
- **Mostafa Mohamed Dawood**
- **Youssef Sayed Mohamed**
- **Mohamed Saeed Sobhy**
