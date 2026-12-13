# EduPath AI — AI-Powered Education & Career Intelligence Platform

EduPath AI is a modular AI/ML student intelligence platform built with HTML5/CSS3/Vanilla JS + Chart.js on the frontend and a Python Flask REST API foundation on the backend.

## Current Status
- **Frontend (`frontend/`)**: Complete interactive 7-page SaaS dashboard with Chart.js visualizations and persistent demo state.
- **Backend (`backend/` + `run.py`)**: Flask application factory, `python-dotenv` configuration, `Flask-CORS`, centralized JSON error handling, modular API blueprints, and `GET /api/health`.
- **ML / Database**: Planned for upcoming phases (ML models not yet implemented).

## Setup & Running the Backend

1. **Create `.env` from template**
   ```powershell
   Copy-Item .env.example .env
   ```
   Fill in `SECRET_KEY`, `GEMINI_API_KEY`, and your local MySQL credentials (`MYSQL_HOST`, `MYSQL_PORT`, `MYSQL_USER`, `MYSQL_PASSWORD`, `MYSQL_DATABASE`) in `.env`.

2. **Initialize the MySQL Database (`database/schema.sql` & `database/seed.sql`)**
   - **Using MySQL Workbench**:
     1. Connect to your local MySQL instance (`localhost:3306`).
     2. Open `database/schema.sql` (`File -> Open SQL Script...`) and execute it (`Ctrl+Shift+Enter`) to create the `edupath_ai` database and all 8 tables.
     3. Open `database/seed.sql` and execute it to populate sample career roles, required skills, and the demo student profile.
   - **Or via MySQL CLI**:
     ```powershell
     mysql -u root -p < database/schema.sql
     mysql -u root -p < database/seed.sql
     ```

3. **Install dependencies**
   ```powershell
   pip install -r requirements.txt
   ```

4. **Start the Flask server**
   ```powershell
   python run.py
   ```
   The API starts at `http://127.0.0.1:5000` by default.

5. **Test the Health & Database Health APIs**
   ```powershell
   curl http://127.0.0.1:5000/api/health
   curl http://127.0.0.1:5000/api/db/health
   ```

## Running Tests
```powershell
python -m pytest -v
```

## Production Deployment Configuration (Waitress WSGI)

1. **Install dependencies (including Waitress)**
   ```powershell
   pip install -r requirements.txt
   ```

2. **Set strict production environment variables** (never commit `.env` to Git):
   - `FLASK_ENV=production`
   - `FLASK_DEBUG=false`
   - `SECRET_KEY` (unique random string, at least 24 characters)
   - `JWT_SECRET_KEY` (unique random string, at least 32 characters)
   - `CORS_ORIGINS` (explicit comma-separated frontend URLs, e.g. `https://app.yourdomain.com`; wildcard `*` is rejected in production)
   - `GEMINI_API_KEY` & `GEMINI_MODEL=gemini-3.5-flash-lite`
   - `MYSQL_HOST`, `MYSQL_PORT`, `MYSQL_USER`, `MYSQL_PASSWORD`, `MYSQL_DATABASE`, `MYSQL_POOL_SIZE=8`
   - `WAITRESS_HOST=127.0.0.1`, `WAITRESS_PORT=8000`, `WAITRESS_THREADS=8`

3. **Start the production Waitress server**
   ```powershell
   python wsgi.py
   ```
   Or using Waitress CLI directly:
   ```powershell
   waitress-serve --host=127.0.0.1 --port=8000 --threads=8 --call wsgi:create_production_app
   ```

4. **HTTPS / TLS Termination Requirements**
   - Always terminate HTTPS/TLS at a reverse proxy (Nginx, Caddy, Cloudflare, or cloud load balancer) listening on ports `443`/`80` and forwarding to Waitress on `127.0.0.1:8000`.
   - Set `TRUSTED_PROXY_COUNT=1` when behind one reverse proxy so `ProxyFix` resolves `X-Forwarded-For` and `X-Forwarded-Proto` safely.
   - Add `Strict-Transport-Security: max-age=31536000; includeSubDomains` at the TLS proxy layer.

5. **Multi-Worker Scaling Note (Rate Limiting & JWT Revocation)**
   - Running a single Waitress process with multiple threads (`WAITRESS_THREADS=8`) shares the thread-safe in-memory rate-limit buckets (`backend/utils/rate_limiter.py`) and JWT logout revocation registry (`backend/utils/auth_helpers.py`) across all threads.
   - Before scaling across multiple OS processes or multiple server instances behind a load balancer, replace the in-memory stores with a shared Redis or MySQL table so rate limits and logged-out JWT tokens propagate globally.

## Cloud Deployment on Render (`render.yaml`)

1. **Services Defined in `render.yaml`**
   - **`edupath-ai-api` (Python Web Service)**:
     - Build Command: `pip install -r requirements.txt && python -m spacy download en_core_web_sm`
     - Start Command: `python wsgi.py` (automatically binds `0.0.0.0:$PORT` via Waitress)
     - Health Check Path: `/api/health`
     - Persistent Disk: Mounted at `/var/data` (`UPLOAD_DIR=/var/data/uploads/resumes`) so uploaded PDF/DOCX resumes survive container restarts and deploys.
   - **`edupath-ai-web` (Static Site)**:
     - Publish Directory: `./frontend`
     - Rewrites `/api/*` to `https://<your-backend-service>.onrender.com/api/*` (or set `window.EDUPATH_CONFIG.API_BASE_URL` in `frontend/js/config.js`).
     - Non-localhost hosts automatically target `${window.location.origin}/api` in `frontend/js/utils/auth.js`, while local development (`127.0.0.1` / `localhost`) continues to use `http://127.0.0.1:5000/api`.

2. **Migrating Local MySQL (`edupath_ai`) to Cloud MySQL (Aiven, AWS RDS, Railway, DigitalOcean)**
   - **Step 1 — Export local schema and data** (or initialize fresh schema + seed):
     ```powershell
     mysqldump -u edupath_app1 -p --databases edupath_ai --single-transaction --routines --triggers > edupath_backup.sql
     ```
     *(Never commit `edupath_backup.sql` to Git.)*
   - **Step 2 — Provision Cloud MySQL 8.0+ database** (`edupath_ai`) and enable TLS/SSL (download provider CA cert if required, e.g. upload to Render Secret Files at `/etc/secrets/mysql-ca.pem`).
   - **Step 3 — Import schema & seed (or full dump) to Cloud MySQL**:
     ```powershell
     mysql --host=<cloud-mysql-host> --port=<cloud-port> -u <cloud-user> -p --ssl-mode=REQUIRED edupath_ai < database/schema.sql
     mysql --host=<cloud-mysql-host> --port=<cloud-port> -u <cloud-user> -p --ssl-mode=REQUIRED edupath_ai < database/seed.sql
     ```
     *(Or import `edupath_backup.sql` to preserve existing local records.)*
   - **Step 4 — Configure Cloud MySQL env vars in Render Dashboard** (`MYSQL_HOST`, `MYSQL_PORT`, `MYSQL_USER`, `MYSQL_PASSWORD`, `MYSQL_DATABASE`, `MYSQL_SSL_MODE=REQUIRED`, optional `MYSQL_SSL_CA=/etc/secrets/mysql-ca.pem`).
   - **Step 5 — Verify live health after deploy**:
     - `GET https://<your-api>.onrender.com/api/health`
     - `GET https://<your-api>.onrender.com/api/db/health` (`connected: true`, `schema_ready: true`)
