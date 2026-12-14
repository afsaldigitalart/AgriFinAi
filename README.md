# AgriFinAI – Smart Farming

**Direct Farm Marketplace & Intelligence Platform for Kerala (Flask + SQLite)**

AgriFinAI connects Kerala farmers directly with buyers to eliminate unnecessary intermediaries, compare farm-gate prices, coordinate shared transportation with proportional cost sharing, discover nearby farms on interactive maps, rate sellers, and trade in **English and മലയാളം (Malayalam)** — fully mobile-friendly and accessible for every age group.

---

## Quick Start: How to Run on Another Machine (SQLite — No MySQL Needed)

You only need **Python 3.10+** installed. No external database server (no MySQL) is required — the app runs cleanly on a local **SQLite** database (`backend/instance/dev.db`).

### 1. Prerequisites
- **Python 3.10+** ([python.org](https://www.python.org/downloads/) — on Windows, check **"Add Python to PATH"** during installation)
- **Git** (optional, or just copy/unzip the project folder onto the new machine)

### 2. Open a Terminal in the Project Root
Navigate into the `agrifinai` folder (the folder containing `backend/`, `database/`, `frontend/`, and `README.md`):
```powershell
cd path\to\agrifinai
```

### 3. Create Virtual Environment & Install Dependencies

**Windows (PowerShell):**
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r backend\requirements.txt
```
*(If PowerShell blocks `Activate.ps1`, run `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` first, or use `.\.venv\Scripts\python.exe` directly without activating.)*

**macOS / Linux:**
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r backend/requirements.txt
```

### 4. Configure `.env` for SQLite
Copy `.env.example` to `.env` (it already defaults to `DATABASE_URL=sqlite:///dev.db`):

**Windows (PowerShell):**
```powershell
Copy-Item .env.example .env
```

**macOS / Linux:**
```bash
cp .env.example .env
```

Verify `.env` contains `DATABASE_URL=sqlite:///dev.db` and set a random `SECRET_KEY` if deploying beyond local testing.

### 5. Initialize Database & Seed Demo Data
Run the seed script once from the project root. It automatically applies all Alembic database migrations into `backend/instance/dev.db` and inserts demo farmers, buyers, admin, crops, historical prices, transport groups, enquiries, orders, and sample seller ratings:

**Windows (PowerShell):**
```powershell
python database\seed.py
```

**macOS / Linux:**
```bash
python3 database/seed.py
```

Useful database commands:
```powershell
# Safe to re-run anytime (skips existing records, no duplicates)
python database\seed.py

# Wipe and rebuild the local SQLite database from scratch
python database\seed.py --reset
```

### 6. Start the Application

**Windows (PowerShell):**
```powershell
cd backend
python run.py
```

**macOS / Linux:**
```bash
cd backend
python3 run.py
```

Open **`http://127.0.0.1:5000`** in your browser.

#### Testing on Your Mobile Phone (Same Wi-Fi)
To open the app from a phone on the same Wi-Fi network, run Flask bound to all interfaces from the `backend/` folder:
```powershell
flask --app run:app run --host=0.0.0.0 --port=5000
```
Then check your computer's local IP (e.g., `ipconfig` on Windows -> `192.168.x.x`) and open `http://192.168.x.x:5000` on your phone browser.

---

## Demo Accounts (Local Demonstration Only)

| Role | Email | Password |
|---|---|---|
| **Farmer (Seller)** | `farmer@agrifinai.demo` | `demo123` |
| **Buyer** | `buyer@agrifinai.demo` | `demo123` |
| **Administrator** | `admin@agrifinai.demo` | `demo123` |

*(One-click Demo Sign-In buttons are also available on `/login`.)*

---

## How to Use AgriFinAI

### For Buyers
1. **Sign In / Register:** Log in as a Buyer (each buyer login assigns a fun random fruit/vegetable emoji cursor on desktop!).
2. **Browse & Search Marketplace (`/marketplace`):** Filter crops by name (or tap the **Mic** button to speak), category, Kerala district, price range, quality grade, radius (km), or sort by **Highest Rated Sellers**, lowest price, or nearest distance. Switch between **Grid View** and **Map View**.
3. **Compare Prices & Find Nearby Farms:** Visit **Price Insights** (`/price-insights`) to compare farmer prices, historical trends, and ML price estimates, or **Nearby Farmers** (`/nearby-farmers`) to discover farms within a radius.
4. **Enquire & Track Orders:** Open any product page (`/products/<id>`) to submit a purchase enquiry, bookmark items, or call the farmer once an order is accepted.
5. **Rate Sellers:** Leave a **1–5 star rating** and comment (with quick feedback chips) either directly on a seller's product page (`Rate This Seller`) or on any completed order in **Buyer Dashboard → Orders**.

### For Farmers (Sellers) — Practical & Elder-Friendly Dashboard
The Farmer Dashboard uses **Practical Mode** (minimal animations, high-contrast solid buttons, and plain labels) designed for farmers and less-tech-savvy users:
1. **Large Text Mode (`Large Text` button):** Available in the top bar and Farmer mobile header to enlarge text, buttons, and inputs site-wide.
2. **Today's Farm Desk:** Shows pending buyer requests, active listings, seller rating, and a **Listen** button that reads your daily summary aloud (English or Malayalam).
3. **Add a Crop in 3 Simple Steps:** Tap a quick crop chip (`Tomato`, `Banana`, `Coconut`, etc.) or tap the **Mic** icon to dictate crop name, pickup location, or description, and verify the live **Estimated Total Harvest Value**.
4. **Quick Stock Updates:** Adjust stock right on your product cards using **`−10` / `+10`** buttons without opening a form.
5. **Handle Buyer Requests & Orders:** Tap **Listen** to hear an enquiry read aloud, **Accept / Reject** enquiries, tap **Call Buyer** directly on mobile, and mark orders **Processing → Ready → Complete**.
6. **Shared Transportation:** Create a transport request and match with nearby farmers heading to the same market to split estimated transport costs fairly by load.

### For Platform Administrators
- Sign in as Admin to monitor district/category analytics, activate/deactivate user accounts, moderate listings, inspect transport groups, and resolve or dismiss product reports.

---

## Architecture & Technology Stack

```
USER (Mobile-Friendly HTML5 + Bootstrap 5 + Chart.js + Leaflet.js)
  │
  ▼
FLASK REST API & PAGE ROUTES (backend/app/routes/)
  ├── auth.py          – Registration, login, buyer cursor emoji, profile, EN/ML switcher
  ├── products.py      – Product CRUD, image uploads, bookmarks, reports
  ├── marketplace.py   – Search, filters, rating/distance sorting, nearby farmers
  ├── orders.py        – Purchase enquiries, order lifecycle, seller & order reviews
  ├── transport.py     – Transport requests, matching, shared groups
  ├── analytics.py     – Farmer, buyer, market & demand analytics, ML API
  ├── admin.py         – Platform oversight, user/listing/report moderation
  ├── notifications.py – Persistent in-app notifications
  └── pages.py         – Server-rendered templates & secure /uploads serving
  │
  ▼
SERVICE & ML LAYER (backend/app/services/ & backend/app/ml/)
  ├── order_service.py       – Transactional stock checks, order lifecycle & seller ratings
  ├── transport_matching.py  – Haversine route/date/capacity compatibility scorer
  ├── transport_service.py   – Transactional group join/leave & capacity guards
  ├── cost_allocation.py     – Exact proportional cost allocation (paise rounding)
  ├── analytics_service.py   – Dynamic DB metrics & farmer recommendations
  └── price_predictor.py     – Scikit-learn Random Forest & Linear Regression
  │
  ▼
SQLITE DATABASE (backend/instance/dev.db + Flask-Migrate Alembic migrations)
```

- **Frontend:** HTML5, CSS3, Vanilla JavaScript, Bootstrap 5.3, Bootstrap Icons, Chart.js 4, Leaflet.js + OpenStreetMap
- **Backend:** Python 3, Flask 3, Flask-SQLAlchemy, Flask-Migrate, Flask-Login, Flask-WTF (CSRF), Werkzeug Security, Pillow
- **Database:** SQLite (`backend/instance/dev.db` via `DATABASE_URL=sqlite:///dev.db`; optional MySQL 8 supported via `PyMySQL`)
- **Machine Learning:** Pandas, NumPy, Scikit-learn (`RandomForestRegressor`, `LinearRegression`)
- **Testing:** Pytest (`backend/tests/`)

---

## Running Automated Tests

From the project root:
```powershell
python -m pytest backend\tests -v
```

Tests run against an isolated in-memory SQLite database via `TestingConfig` (`backend/tests/conftest.py`) and verify authentication, product CRUD, marketplace filtering/sorting, enquiries/orders & overselling prevention, seller ratings & UI modes, shared transport matching/cost allocation, admin moderation, and ML analytics.

---

## REST API Summary

### Authentication & Localization
- `POST /api/auth/register` – Register as `farmer` or `buyer`
- `POST /api/auth/login` – Sign in (Flask-Login session; assigns random buyer cursor emoji)
- `POST /api/auth/logout` – Sign out
- `GET /api/auth/me` – Current user profile & unread notification count
- `PUT /api/auth/profile` – Update profile, farm/business info, image, or password
- `PUT /api/auth/language` – Switch UI language (`en` / `ml`)
- `GET /api/i18n` – Fetch centralized translation dictionary

### Products & Marketplace
- `GET /api/products`, `POST /api/products` – Farmer's listings & creation (JSON or `multipart/form-data`)
- `GET/PUT/DELETE /api/products/<id>` – Detail, edit (owner/admin), delete/archive
- `POST/DELETE /api/products/<id>/images[/<image_id>]` – Manage product photos
- `POST/DELETE /api/products/<id>/save`, `GET /api/products/saved` – Buyer bookmarks
- `POST /api/products/<id>/report` – Report inappropriate listing
- `GET /api/marketplace`, `GET /api/marketplace/search` – Paginated search, filters, rating & Haversine distance sorting
- `GET /api/marketplace/compare` – Crop price comparison & market insights
- `GET /api/marketplace/nearby-farmers` – Radius-based nearby farmer discovery

### Enquiries, Orders, Ratings & Notifications
- `POST/GET /api/enquiries` – Submit & list purchase enquiries
- `PUT /api/enquiries/<id>/status` – `accepted`, `rejected`, or `cancelled` (transactional stock deduction)
- `GET /api/orders`, `PUT /api/orders/<id>/status` – Order progress (`processing`, `ready_for_pickup`, `completed`, `cancelled`)
- `POST /api/orders/<id>/review` – Buyer rating & review on a completed order
- `GET/POST /api/farmers/<id>/reviews` – View seller rating summary/reviews or submit/update direct seller rating
- `GET /api/notifications`, `PUT /api/notifications/<id>/read`, `PUT /api/notifications/read-all`

### Shared Transportation, Analytics & Admin
- `POST/GET /api/transport/requests`, `DELETE /api/transport/requests/<id>`
- `GET /api/transport/matches` – Haversine & capacity-aware compatibility matches
- `GET/POST /api/transport/groups`, `GET /api/transport/groups/<id>`
- `POST /api/transport/groups/<id>/join`, `/leave`, `/confirm` – Transactional group membership & proportional cost allocation
- `GET /api/analytics/farmer`, `GET /api/analytics/buyer`, `GET /api/analytics/market`, `GET /api/analytics/predict`
- `GET /api/admin/dashboard`, `/users`, `/products`, `/enquiries`, `/transport-groups`, `/reports`
- `PUT /api/admin/users/<id>/status`, `DELETE /api/admin/products/<id>`, `PUT /api/admin/reports/<id>`

---

## Known Prototype Limitations
- **Synthetic Market Prices:** Historical prices in `price_history` and ML predictions generated from them are **synthetic demo data** for demonstration — they are not verified official government or mandi prices.
- **Transport Coordination Estimates:** Shared transport costs and capacities are **coordination estimates only** — not a live vehicle booking or dispatch service.
- **No Payment Gateway:** Order management tracks quantities, agreed prices, and fulfillment status without online payment processing.
- **Local File Storage:** Uploaded product/profile images are stored on the local filesystem (`backend/uploads/`).
