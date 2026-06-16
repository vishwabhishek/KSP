# KSP Sentinel — Intelligent Conversational AI & Crime Analytics Platform
### State-of-the-Art Decision Support & Predictive Policing Suite for Karnataka State Police

---

## 🌟 Overview
**KSP Sentinel** is an AI-powered copilot and analytics suite designed for modern law enforcement, investigators, policy strategists, and analysts. By combining semantic Retrieval-Augmented Generation (RAG), graph relational analytics, machine learning risk profiling, and predictive time-series forecasting, KSP Sentinel assists officers in emerging pattern detection, repeat offender identification, and automated compliance auditing.

---

## 🏛️ System Architecture
```mermaid
graph TD
    User([User Client]) <-->|Next.js App Router| Frontend[Frontend Next.js Portal]
    Frontend <-->|REST Requests + JWT| Backend[FastAPI Server]
    
    subgraph Storage & Indices
        Backend <-->|SQL Queries| SQLite[(SQLite DB - crime.db)]
        Backend <-->|Cypher Queries| Neo4j[(Neo4j Graph Database)]
        Backend <-->|Vector Searches| Qdrant[(Qdrant Vector DB)]
        Backend <-->|Memory Cache| Redis[(Redis Key-Value Store)]
    end

    subgraph Intelligence Engine
        Backend <-->|Semantic Context| Gemini[Gemini API Copilot]
        Backend <-->|Local Embeddings| MiniLM[Sentence-Transformers]
        Backend <-->|Time-Series Forecasting| StatsModels[Statsmodels ARIMA/Linear Trend]
        Backend <-->|Classification| XGBoost[XGBoost Offender Risk Model]
    end
    
    Backend -->|Cryptographic Audit| SQLite
```

---

## 🛡️ Governance & Access Controls (RBAC Matrix)
Designed in compliance with the **Digital Personal Data Protection (DPDP) Act 2023** and law enforcement accountability guidelines, KSP Sentinel implements strict role-based access rules:

| Interface Page | Route | policymaker | investigator | analyst | supervisor | admin |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| **Overview Dashboard** | `/` | ✅ | ✅ | ✅ | ✅ | ✅ |
| **AI Investigator Chat**| `/chat` | ❌ | ✅ | ✅ | ✅ | ✅ |
| **Crime Analytics** | `/analytics`| ✅ | ✅ | ✅ | ✅ | ✅ |
| **Criminal Networks** | `/network` | ❌ | ✅ | ✅ | ✅ | ✅ |
| **Offender Profiling** | `/profiling`| ❌ | ✅ | ✅ | ✅ | ✅ |
| **Crime Forecasting** | `/forecast` | ✅ | ❌ | ✅ | ✅ | ✅ |
| **Case Browser** | `/cases` | ❌ | ✅ | ✅ | ✅ | ✅ |
| **Terminal Audit Logs** | `/analytics`| ❌ | ❌ | ❌ | ✅ | ✅ |

*   **Access Shield Overlay**: Users attempting to access a route restricted for their role are automatically blocked by the frontend auth wrapper showing an `Access Restricted` compliance screen.
*   **API Enforcement**: Restricted routes return `403 Forbidden` status codes on the backend.

---

## ✨ Core Product Pillars

### 1. AI Investigator Chat Desk (Bi-lingual RAG)
- **Natural Language Copilot**: Ask questions in English or Kannada regarding suspects, case files, or repeat offender activities.
- **Multilingual Localization**: Automatic query translation and translation of AI responses.
- **Voice Input & Output**: Bi-lingual Speech-to-Text inputs and Text-to-Speech stream generation.
- **Document Exporter**: Export RAG search histories into customized PDFs with cryptographic compliance seals.

### 2. Explainable AI & Transparency Timeline
- **Reasoning Trails**: The Chat interface reveals the exact reasoning chain (e.g. NL→SQL Translation, Qdrant Node Searches, Relational Schema Lookup).
- **Qdrant Vector Scores**: View vector correlation scores for cited case records.
- **Digital Seals**: Every generated RAG turn produces a sealed checksum containing system status and prompt parameters for legal audit trails.

### 3. Crime Forecasting & Early Warning System
- **Emerging Pattern Warnings**: Algorithms analyze month-over-month crime rates and surface warning banners for repeat offenses, cyber fraud surges, or theft trends.
- **District Risk Categorizations**: Uses DB-driven statistics to map hotspots and predict upcoming risk levels.

### 4. Criminal Link Network (Graph Visualizer)
- **Interactive Graphs**: Visualizes connections between suspects, co-accused accomplices, and victims using Vis.js.
- **Gang Activity Mapping**: Highlights clusters and cross-district connections.

### 5. Secure Governance Auditing
- **Cryptographic Audit Logs**: Every system action, endpoint query, request method, user identity, and response latency is logged to a secure SQLite audit table.
- **Auditor Dashboard**: Supervisors and admins can view real-time log records to trace all operator activities.

---

## 🛠️ Technology Stack

### Backend
- **Framework**: FastAPI (Python 3.10+)
- **ORM / Database**: SQLite (Relational SQL), SQLAlchemy, Qdrant (Vector Embeddings), Neo4j (Graph representation)
- **Caching**: Redis (Session memory tracking)
- **Data Science**: Pandas, NumPy, XGBoost, Scikit-learn
- **PDF Generation**: ReportLab engine

### Frontend
- **Framework**: Next.js 16 (React, TypeScript)
- **Styling**: Tailwind CSS & Custom CSS variables
- **Visualizations**: Vis.js (Graph networks), Recharts (Analytics dashboards)
- **Iconography**: Lucide React

---

## 🚀 Quick Start (Production Setup)

### System Requirements
Make sure Python 3.10+, Node.js 18+, Redis, Qdrant, and Neo4j are running locally.

### Start Script
Run the automated initialization and launch script:
```bash
chmod +x start.sh
./start.sh
```

### Manual Backend Setup
1. Create a virtual environment and install dependencies:
   ```bash
   python3 -m venv venv
   source venv/bin/activate
   pip install -r backend/requirements.txt
   ```
2. Populate environment credentials in `.env`:
   ```env
   GEMINI_API_KEY=your_key_here
   GEMINI_MODEL=gemini-2.5-flash-lite
   DATABASE_URL=sqlite:///./data/crime.db
   CHROMA_PATH=./data/chroma_db
   ```
3. Seed the databases:
   ```bash
   python3 data/generate_synthetic_data.py
   python3 data/seed_db.py
   ```
4. Spin up the FastAPI service:
   ```bash
   uvicorn backend.main:app --host 0.0.0.0 --port 8000 --reload
   ```

### Manual Frontend Setup
1. Navigate to the frontend directory and install dependencies:
   ```bash
   cd frontend
   npm install
   ```
2. Build and launch:
   ```bash
   npm run dev
   # Server launches at http://localhost:3000
   ```

---

## 🧪 Verification & Integration Tests
KSP Sentinel contains a comprehensive end-to-end integration test runner:
```bash
./venv/bin/python test_pipeline.py
```
This verifies role restrictions, register workflows, voice processing endpoints, PDF builders, and audit database logging checks automatically.
