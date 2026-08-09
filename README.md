# D-SWar — Food Waste Reduction Prototype

D-SWar (Data-Driven Software System for Food Waste Reduction) is a GitHub-ready Flask prototype for institutional kitchens. It demonstrates a closed loop: **forecast demand → record actual consumption → audit waste → apply a correction factor to the next forecast**.

It is deliberately scoped for a student project: easy local setup, SQLite persistence, realistic demo data, and honest AI messaging.

## Features

- Demo login with Administrator and Kitchen Staff roles
- Modern responsive dashboard, dark/light mode, toasts, upload previews, and charts
- Interpretable MLR-style demand forecast (weekday, meal, historical average, attendance/season proxy, feedback factor)
- Daily predicted vs actual service recording
- Waste-audit flow with optional photo upload, category, and manually measured kg
- Safe mock vision layer: it suggests a visual category only; it never claims to estimate weight or use a real CNN
- Closed-loop feedback factor stored with daily operations
- Menu catalog, stock/reorder tracking, analytics charts, and seeded records

## Architecture

```text
Browser → Flask routes/templates → SQLite
                         ├─ modules/prediction.py (transparent forecast + feedback)
                         └─ modules/vision.py (safe visual-category demo)
```

## Quick start

### Windows

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python app.py
```

### macOS / Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

Open `http://127.0.0.1:5000`. The SQLite database is created and seeded automatically on first launch.

Demo credentials: `admin@dswar.local` / `demo123` (Administrator) or `kitchen@dswar.local` / `demo123` (Kitchen Staff).

To configure a secret, copy `.env.example` to `.env` and set `SECRET_KEY`. Do not commit `.env`.

## Project structure

```text
app.py                    Flask application, models, routes, seed data
modules/prediction.py     Forecast and closed-loop correction logic
modules/vision.py         Explicitly non-CNN image demo
templates/                Jinja HTML pages
static/css/style.css      Responsive visual design
static/js/app.js          Theme, preview, dynamic forecast UI
static/uploads/           Runtime image uploads (ignored by Git)
requirements.txt          Python dependencies
```

## Routes

| Route | Purpose |
|---|---|
| `/login` | Demo authentication |
| `/` | Dashboard |
| `/operations` | Record predicted and actual servings |
| `/waste` | Manual waste audit and optional image upload |
| `/menu` / `/inventory` | Kitchen planning records |
| `/analytics` | Demand and waste charts |
| `/api/predict` | JSON forecast used by the operations page |

## ML and feedback explanation

The forecast is **MLR-style**, meaning it combines interpretable input effects rather than loading a trained statistical model. The code uses a historical average and adjusts it for day of week, meal, attendance proxy, season proxy, and the latest correction factor.

After a service is entered, D-SWar calculates a bounded correction factor (0.85–1.15) from predicted vs actual consumption, with a small downward signal from same-day waste. This factor is used for future forecasts. It demonstrates the data loop but is not a validated production forecasting model.

## Image-upload behavior

Photos are saved locally in `static/uploads/` and are ignored by Git. The demo inspects basic image color/brightness and returns a suggested category and confidence. **The user must weigh waste using a scale and enter kilograms manually.** No CNN, object detection, mass estimation, or food-safety decision is claimed.

## Limitations and future improvements

- Replace SQLite with PostgreSQL and add migrations for deployment.
- Train/evaluate demand forecasts on real attendance, weather, menu, holidays, and event data.
- Integrate a properly trained, tested vision model only with an annotated dataset; use calibrated hardware for any mass measurement.
- Add permissions enforcement per role, recipe/inventory consumption, CSV import/export, audit editing, tests, and production deployment settings.
- Change the default demo credentials and set a strong secret before sharing publicly.

## GitHub upload

Keep `.gitignore` as supplied, then initialize and push this directory to a new GitHub repository. The database and uploaded photos remain local, so collaborators start with the same clean seeded demo experience.
