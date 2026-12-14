# AgriFinAI – Smart Farming

**Direct Farm Marketplace & Intelligence Platform for Kerala (Flask + MySQL)**

AgriFinAI connects Kerala farmers directly with buyers to eliminate unnecessary intermediaries, compare farm-gate prices, coordinate shared transportation with proportional cost sharing, discover nearby farms on interactive maps, and explore agricultural market & demand insights in **English and മലയാളം (Malayalam)**.

---

## Architecture

AgriFinAI follows a **modular monolithic architecture** with clean separation of concerns:

```
USER (Responsive HTML5 + Bootstrap 5 + Chart.js + Leaflet.js)
  │
  ▼
FLASK REST API & PAGE ROUTES (backend/app/routes/)
  ├── auth.py          – Registration, login, profile, language switcher
  ├── products.py      – Product CRUD, image uploads, bookmarks, reports
  ├── marketplace.py   – Search, filters, sorting, pagination, nearby farmers
  ├── orders.py        – Purchase enquiries, order lifecycle, reviews
  ├── transport.py     – Transport requests, matching, shared groups
  ├── analytics.py     – Farmer, buyer, market & demand analytics, ML API
  ├── admin.py         – Platform oversight, user/listing/report moderation
  ├── notifications.py – Persistent in-app notifications
  └── pages.py         – Server-rendered templates & secure /uploads serving
  │
  ▼
SERVICE & ML LAYER (backend/app/services/ & backend/app/ml/)
  ├── order_service.py       – Transactional stock checks & order state machine
  ├── transport_matching.py  – Haversine route/date/capacity compatibility scorer
  ├── transport_service.py   – Transactional group join/leave & capacity guards
  ├── cost_allocation.py     – Exact proportional cost allocation (paise rounding)
  ├── analytics_service.py   – Dynamic DB metrics & farmer recommendations
  └── price_predictor.py     – Scikit-learn Random Forest & Linear Regression
  │
  ▼
MYSQL 8 DATABASE (backend/app/models/ + Flask-Migrate Alembic migrations)
```

---

## Technology Stack

- **Frontend:** HTML5, CSS3, Vanilla JavaScript, Bootstrap 5.3, Bootstrap Icons, Chart.js 4, Leaflet.js + OpenStreetMap
- **Backend:** Python 3, Flask 3, Flask-SQLAlchemy, Flask-Migrate, Flask-Login, Flask-WTF (CSRF), Werkzeug Security, Pillow
- **Database:** MySQL 8 (`PyMySQL` driver; SQLite fallback supported for quick local/CI runs via `DATABASE_URL`)
- **Machine Learning:** Pandas, NumPy, Scikit-learn (`RandomForestRegressor`, `LinearRegression`)
- **Testing & Deployment:** Pytest, Gunicorn, python-dotenv

---

## Setup Instructions

### 1. Prerequisites
- Python 3.10+
- MySQL 8.0+ (or SQLite for quick local testing via `DATABASE_URL`)

### 2. Python Virtual Environment & Dependencies

**Windows (PowerShell):**
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r backend\requirements.txt
```

**Linux / macOS:**
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r backend/requirements.txt
```

### 3. MySQL Database Creation
```sql
CREATE DATABASE agrifinai_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'agrifinai'@'localhost' IDENTIFIED BY 'your-password';
GRANT ALL PRIVILEGES ON agrifinai_db.* TO 'agrifinai'@'localhost';
FLUSH PRIVILEGES;
```

### 4. Environment Configuration
Copy `.env.example` to `.env` and update `SECRET_KEY` and `DB_PASSWORD`:

**Windows (PowerShell):**
```powershell
Copy-Item .env.example .env
```

**Linux / macOS:**
```bash
cp .env.example .env
```

> **Quick local check without MySQL:** Set `DATABASE_URL=sqlite:///dev.db` in `.env`. Production and college project demos should use MySQL 8 (`agrifinai_db`).

### 5. Database Migration & Demo Data Seeding
`database/seed.py` automatically runs Alembic migrations (`flask_migrate.upgrade`) and seeds repeatable demo data (8 farmers, 5 buyers, 1 admin, 25 products, 10 transport requests, 4 shared groups, 10 enquiries, orders, 864 historical price rows, and notifications):

```powershell
# Safe to run repeatedly (idempotent, no duplicates)
python database\seed.py

# Reset database (drops all tables, re-migrates, re-seeds)
python database\seed.py --reset
```

### 6. Start the Application

**Development (Windows / Linux):**
```powershell
cd backend
python run.py
```

**Production (Gunicorn on Linux):**
```bash
cd backend
gunicorn -w 4 -b 0.0.0.0:5000 run:app
```

Open `http://127.0.0.1:5000` in your browser.

---

## Demo Accounts (Local Demonstration Only)

| Role | Email | Password |
|---|---|---|
| Farmer | `farmer@agrifinai.demo` | `demo123` |
| Buyer | `buyer@agrifinai.demo` | `demo123` |
| Administrator | `admin@agrifinai.demo` | `demo123` |

*(Quick demo sign-in buttons are also available on `/login`.)*

---

## Running Automated Tests

```powershell
python -m pytest backend\tests -v
```

Tests run against an isolated in-memory SQLite database via `TestingConfig` (`backend/tests/conftest.py`) and verify:
- Authentication, password hashing, role restrictions, and Malayalam localization
- Product CRUD, image upload validation, ownership, and automatic `sold_out` stock transitions
- Marketplace search, multi-criteria filters, sorting, pagination, and Haversine nearby farmer discovery
- Enquiries, transactional order acceptance, overselling prevention, and notifications
- Shared transport matching (destination, pickup radius, pickup date, capacity), group join/leave, duplicate prevention, and exact proportional cost allocation
- Admin access control, user/listing/report moderation, market analytics, and Scikit-learn MAE/RMSE evaluation

---

## REST API Summary

### Authentication & Localization
- `POST /api/auth/register` – Register as `farmer` or `buyer`
- `POST /api/auth/login` – Sign in (Flask-Login session)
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
- `GET /api/marketplace`, `GET /api/marketplace/search` – Paginated search, filters, Haversine distance sorting
- `GET /api/marketplace/compare` – Crop price comparison & market insights
- `GET /api/marketplace/nearby-farmers` – Radius-based nearby farmer discovery

### Enquiries, Orders & Notifications
- `POST/GET /api/enquiries` – Submit & list purchase enquiries
- `PUT /api/enquiries/<id>/status` – `accepted`, `rejected`, or `cancelled` (transactional stock deduction)
- `GET /api/orders`, `PUT /api/orders/<id>/status` – Order progress (`processing`, `ready_for_pickup`, `completed`, `cancelled`)
- `POST /api/orders/<id>/review` – Buyer rating & review after completion
- `GET /api/notifications`, `PUT /api/notifications/<id>/read`, `PUT /api/notifications/read-all`

### Shared Transportation
- `POST/GET /api/transport/requests`, `DELETE /api/transport/requests/<id>`
- `GET /api/transport/matches` – Haversine & capacity-aware compatibility matches
- `GET/POST /api/transport/groups`, `GET /api/transport/groups/<id>`
- `POST /api/transport/groups/<id>/join`, `/leave`, `/confirm` – Transactional group membership & proportional cost allocation

### Analytics, ML & Admin
- `GET /api/analytics/farmer`, `GET /api/analytics/buyer`, `GET /api/analytics/market`, `GET /api/analytics/predict`
- `GET /api/admin/dashboard`, `/users`, `/products`, `/enquiries`, `/transport-groups`, `/reports`
- `PUT /api/admin/users/<id>/status`, `DELETE /api/admin/products/<id>`, `PUT /api/admin/reports/<id>`

---

## Known Prototype Limitations
- **Synthetic Market Prices:** Historical prices in `price_history` and ML predictions generated from them are **synthetic demo data** for academic demonstration — they are not verified official government or mandi prices.
- **Transport Coordination Estimates:** Shared transport costs and capacities are **coordination estimates only**. AgriFinAI helps farmers coordinate shared trips and split estimated costs proportionally; it is not a live vehicle booking or dispatch service.
- **No Payment Gateway:** Order management tracks quantities, agreed prices, and fulfillment status without online payment processing.
- **Local File Storage:** Uploaded product/profile images are stored on the local filesystem (`backend/uploads/`).
