# MediStock AI

**The Last-Mile Healthcare Crisis: Preventing Essential Medicine Stockouts Before They Happen.**

MediStock AI is an enterprise healthcare supply-chain intelligence platform that unites predictive stockout forecasting, batch-level FEFO expiry monitoring, smart inter-facility redistribution, intelligent procurement planning, and AI decision explanations.

---

## Core Capabilities

1. **Predictive Stockout Intelligence** — Computes Average Daily Consumption (Moving Average, Weighted Moving Average, Exponential Smoothing, and Scikit-learn Linear Regression trend), Reorder Points, and configurable Risk Categories (`CRITICAL <= 3d`, `HIGH <= 7d`, `MEDIUM <= 14d`, `LOW > 14d`) with zero-consumption protection and insufficient-history warnings.
2. **Medicine Expiry Intelligence** — Tracks expiry at the individual batch level (`Expired`, `<= 7d`, `<= 30d`, `<= 90d`, `Safe`), calculates estimated consumption before expiry and `At-Risk Quantity`, prioritizes FEFO allocation, flags expired batches for quarantine/disposal, and never permits expired stock transfers.
3. **Smart Resource Redistribution** — Matches shortage facilities with peer surplus using:
   `Transferable Surplus = Available Stock - Safety Stock - (Source ADC × Transport Days)`
   Validates batch expiry, reserved stock (`Available = Physical - Reserved`), Haversine transit time, and atomic double-deduction prevention.
4. **Intelligent Procurement Planning** — Compares timely redistribution feasibility and cost against external supplier lead times, open purchase orders, and cycle demand.
5. **AI Decision Intelligence & What-If Simulation** — Generates grounded natural-language clinical explanations referencing exact calculated values and simulates 4 supply scenarios (`No Action`, `Redistribution`, `Procurement`, `Redistribution + Procurement`) without mutating live stock.

---

## Architecture

- **Frontend (`frontend/`)**: React 18, Vite, Tailwind CSS (Clinical Emerald light theme), React Router, Recharts, Lucide React, Axios, date-fns.
- **Backend (`backend/`)**: Python 3.11, FastAPI, Pydantic, Pandas, NumPy, Scikit-learn, Uvicorn.
- **Database (`supabase/`)**: Complete PostgreSQL schema (`001_initial_schema.sql`) across 16 relational tables and Role/Facility Row Level Security policies (`002_rls_policies.sql`).

---

## Demo Credentials & Role Access

MediStock AI includes seeded role-based accounts for evaluation and testing. A password is **required** for every account. All seeded user profiles and demo passwords are configured in `backend/app/database/seed_data.py` inside `build_seed_data()` (under `profiles`) and persisted in `backend/data/db_state.json`.

### Seeded Accounts

1. **Admin**
   - **Email:** `admin@medistock.demo`
   - **Password:** `Admin@123`
   - **Access:** Full network access across all facilities, transfer approvals, procurement approvals, system settings, demo reset, and User Management.

2. **Facility A Manager**
   - **Email:** `manager.a@medistock.demo`
   - **Password:** `ManagerA@123`
   - **Facility:** Facility A — Government General Hospital (`fac-a`)
   - **Access:** Facility A inventory, stock updates, consumption recording, local predictions, and transfer requests.
   - **Demo scenario:** Medicine X shortage (`5 Packs` available vs `1.67/day` consumption, ~3 days remaining — `CRITICAL`).

3. **Facility B Manager**
   - **Email:** `manager.b@medistock.demo`
   - **Password:** `ManagerB@123`
   - **Facility:** Facility B — District Medical Centre (`fac-b`)
   - **Access:** Facility B inventory, stock management, and incoming/outgoing transfer workflows.
   - **Demo scenario:** Medicine X surplus holder (`100 Packs` available, `80` safety stock, `5.0/day` ADC, `1.0d` transit -> `15` eligible transferable units).

4. **Procurement Officer**
   - **Email:** `procurement@medistock.demo`
   - **Password:** `Procure@123`
   - **Access:** Procurement recommendations, stockout forecasts, purchase order creation, approvals, ordering, and receiving.

*(Additional seeded facility account: Facility C Manager — `manager.c@medistock.demo` / `ManagerC@123` for Facility C — Primary Healthcare Centre.)*

### How to Log In & Access Each Role

1. Start both the backend (`http://127.0.0.1:8000`) and frontend (`http://localhost:5173`).
2. Open `http://localhost:5173/login` in your browser.
3. Enter the **Email** and **Password** for any role listed above and click **Sign In**.
4. To switch roles, click the **Sign out** icon in the top-right header and sign in with another account. Navigation links and backend API permissions automatically enforce that role's scope (e.g., **User Management** appears only for `ADMIN`; Facility Managers are scoped to their assigned facility for stock mutations).

### Demonstrating the Medicine X Shortage & Redistribution Scenario

1. **Inspect Shortage as Admin or Facility A Manager:** Sign in as `admin@medistock.demo` (`Admin@123`). On the **Dashboard**, note the **AI Recommendations** card highlighting **Facility A**'s critical shortage of **Medicine X** (`5` units remaining, ~3 days) and recommending a `15`-unit transfer from **Facility B**.
2. **Verify Forecast & AI Explanation:** Open **Predictions** and **AI Decision Centre** (`Facility A` + `Medicine X`) to inspect the exact ADC, reorder point, and why only `15` of Facility B's `100` units are eligible (`100 - 80 safety stock - 5 transit demand = 15`).
3. **Run What-If Simulation:** In the **AI Decision Centre**, review the 4-scenario **What-If Simulation** comparing `No Action` (`5` units, stockout) against `Redistribution Only` (`5 -> 20` units at Facility A; Facility B remains at `85 >= 80` safety stock).
4. **Submit Transfer as Facility A Manager:** Sign out and sign in as `manager.a@medistock.demo` (`ManagerA@123`). Go to **Redistribution** and click **Recommend Transfer** on the `Medicine X (FAC-B -> FAC-A, 15 Packs)` card. It moves to `Pending Approval` and reserves `15` units at Facility B.
5. **Approve & Complete as Admin:** Sign out and sign in as `admin@medistock.demo` (`Admin@123`). Open **Redistribution**, click **Approve** on the pending `Medicine X` transfer, then click **Complete**.
6. **Verify Updated State:** Check **Inventory** and **Dashboard** — Facility A increases from `5` to `20` Packs, Facility B decreases from `100` to `85` Packs, immutable `TRANSFER_OUT` and `TRANSFER_IN` ledger entries are recorded, and **Reports** reflects the completed redistribution. (Admins can restore the baseline dataset anytime via **Settings → Reset Demo Data**.)

---

## Local Setup & Running

### 1. Backend (FastAPI)

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

- Swagger API Docs: `http://127.0.0.1:8000/docs`
- Health Check: `http://127.0.0.1:8000/health`

### 2. Frontend (React + Vite)

```powershell
cd frontend
npm install
Copy-Item .env.example .env
npm run dev
```

- Web App: `http://localhost:5173`

---

## Environment Variables & External Integrations

- **Backend (`backend/.env`)**:
  - `DATA_MODE`: `mock` (default local JSON persistence) or `supabase`.
  - `SUPABASE_URL`, `SUPABASE_ANON_KEY`, `SUPABASE_SERVICE_ROLE_KEY`: Required only when switching from simulated mode to live Supabase PostgreSQL + RLS.
  - `LLM_API_KEY`, `LLM_BASE_URL`, `LLM_MODEL`: Optional OpenAI-compatible API credentials for natural-language polishing in the AI Decision Centre. When unset, the deterministic clinical explanation engine runs automatically.
  - `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`: Optional for future email alert dispatch.
- **Frontend (`frontend/.env`)**:
  - `VITE_API_BASE_URL`: Leave blank in development to use Vite's same-origin proxy (`/api` -> `http://127.0.0.1:8000`).
  - `VITE_SUPABASE_URL`, `VITE_SUPABASE_ANON_KEY`: Required only for production Supabase Auth integration.
