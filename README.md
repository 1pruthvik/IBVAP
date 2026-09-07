# IBVAP — Intelligent Border Video Analytics Platform

[![Team](https://img.shields.io/badge/Team-Infinite%20Horizons-blue.svg)](https://github.com/1pruthvik/IBVAP)
[![SIH](https://img.shields.io/badge/SIH%202026-PS%2026187-green.svg)](https://github.com/1pruthvik/IBVAP)
[![License](https://img.shields.io/badge/License-MIT-purple.svg)](LICENSE)

IBVAP is a software-defined AI video analytics layer designed to operate seamlessly on top of existing IP CCTV infrastructure for border surveillance and threat detection.

---

## 🚀 Core Architecture Flow

```text
EXISTING CCTV / RTSP / MP4
       ↓
IBVAP VIDEO INGESTION & QUALITY PIPELINE
       ↓
AI DETECTION (YOLO / Specialized Models)
       ↓
MULTI-OBJECT TRACKING (ByteTrack)
       ↓
CONTEXT ANALYSIS (Zones, Night, Direction, Loitering)
       ↓
CROSS-CAMERA INTELLIGENCE & RE-ID
       ↓
VIRTUAL FENCE & TIME-TO-FENCE (TTF)
       ↓
THREAT FUSION & EXPLAINABLE THREAT SCORING (0-100)
       ↓
BEST EVIDENCE SELECTION & CIRCULAR BUFFER
       ↓
EVENT STORAGE & REAL-TIME WEBSOCKET ALERTS
       ↓
COMMAND DASHBOARD FOR OPERATOR
```

---

## 👥 Team Structure & Branch Ownership

| Member | Main Role | Dedicated Branch | Primary Module Area |
|---|---|---|---|
| **Pruthvik** | Team Lead + System Architect + Threat Intelligence + Integration | `feature/pruthvik-core` | `apps/inference/threat/`, `docs/`, System Flow |
| **Sravani** | Computer Vision Detection Support | `feature/sravani-detection` | `apps/inference/detector/` |
| **Ujwal** | Video Pipeline + Edge Deployment | `feature/ujwal-video-edge` | `apps/inference/pipeline/`, Edge Runtime, Buffer |
| **Nivish** | Backend + Database + Evidence | `feature/nivish-backend` | `apps/backend/`, Storage, WebSockets |
| **Sanjana** | Research + Documentation + PPT | `feature/sanjana-research` | `docs/`, Research, Presentation |
| **Siri** | Dashboard + UI/UX + PPT Visuals | `feature/siri-ui` | `apps/dashboard/`, UI components |

---

## 📁 Repository Structure

```text
IBVAP/
├── apps/
│   ├── inference/          # AI & Computer Vision pipeline
│   │   ├── detector/       # Object detection (YOLO)
│   │   ├── tracker/        # ByteTrack tracking & Track IDs
│   │   ├── face/           # Face detection / specialist AI
│   │   ├── reid/           # Cross-camera Re-ID & association
│   │   ├── anpr/           # Automatic Number Plate Recognition
│   │   ├── context/        # Spatial & temporal context
│   │   ├── threat/         # Threat fusion & scoring engine
│   │   ├── evidence/       # Best evidence selection
│   │   └── pipeline/       # Video ingestion, RTSP & circular buffer
│   ├── backend/            # FastAPI backend service
│   │   ├── api/            # API endpoints & WebSocket
│   │   ├── database/       # DB session & connections
│   │   ├── models/         # ORM models (PostgreSQL)
│   │   ├── schemas/        # Pydantic schemas
│   │   ├── services/       # Business logic & evidence management
│   │   └── main.py         # Backend entry point
│   └── dashboard/          # React / Modern UI frontend
│       ├── src/
│       ├── components/
│       ├── pages/
│       ├── services/
│       └── types/
├── configs/                # System configuration files
│   ├── cameras.yaml        # Camera stream configurations
│   ├── zones.yaml          # Restricted zones & virtual fences
│   ├── threat_rules.yaml   # Configurable threat weights & thresholds
│   └── system.yaml         # Edge runtime & engine parameters
├── models/                 # Model weight checkpoints (.gitkeep)
├── data/                   # Video inputs and evidence clips
│   ├── videos/             # Source/Test videos
│   ├── test/               # Test datasets
│   └── evidence/           # Saved evidence snapshots & clips
├── docs/                   # Architecture & documentation
├── scripts/                # Utility & execution scripts
├── tests/                  # Unit and integration tests
├── docker/                 # Container definitions
├── docker-compose.yml      # Infrastructure setup
├── requirements.txt        # Python dependencies
└── README.md
```

---

## ⚡ Quick Start

### 1. Clone & Branch Setup
```bash
git clone https://github.com/1pruthvik/IBVAP.git
cd IBVAP

# Checkout the shared dev branch
git checkout dev

# Create your feature branch from dev
git checkout -b feature/<your-branch-name>
```

### 2. Python Environment Setup
```bash
python -m venv venv
# On Windows
.\venv\Scripts\activate
# On Linux/macOS
source venv/bin/activate

pip install -r requirements.txt
cp .env.example .env
```

### 3. Launch Services (Docker)
```bash
docker-compose up -d
```

### 4. Run Backend API
```bash
uvicorn apps.backend.main:app --reload --port 8000
```

---

## 🛡️ Git Workflow Rules
1. Never push directly to `main` or `dev`.
2. Work on your dedicated feature branch (`feature/<name>-<topic>`).
3. Keep your branch synced with `dev` regularly.
4. Submit clean Pull Requests into `dev` with test verification.
5. Refer to [IBVAP_FULL_TEAM_EXECUTION_README.md](IBVAP_FULL_TEAM_EXECUTION_README.md) for detailed specifications.
