# APITestPro

**APITestPro** is a full-stack API testing and data analytics platform built for data analysts and QA engineers. Send HTTP requests, define automated assertions, run batch test suites, visualize performance trends, detect anomalies, and export reports — all from a single Flask dashboard.

---

## Project Overview

APITestPro combines a Postman-style API client with analyst-focused reporting: response-time trends, pass/fail breakdowns, status-code distributions, 7-day historical trends, CSV/PDF exports, and anomaly detection (endpoints slower than 2× the global average).

The built-in **mock REST API** provides 17+ endpoints (users, products, orders, auth, errors, slow responses) so you can demo and practice without external dependencies.

---

## Tech Stack

| Layer | Technology |
|--------|------------|
| Backend | Python 3.9+, Flask 3 |
| Database | SQLite (`database/apitestpro.db`) |
| HTTP Client | `requests` |
| PDF Reports | ReportLab |
| Frontend | HTML5, CSS3, Bootstrap 5, Chart.js 4 |
| Fonts | Syne, JetBrains Mono (Google Fonts) |

---

## Features

- Responsive dashboard navigation and layouts for desktop, tablet, and phone widths

### API Testing
- Request builder: **GET, POST, PUT, DELETE, PATCH** (plus HEAD for metadata-only checks)
- Body support for POST, PUT, and PATCH (JSON or raw)
- Headers, query params, JSON/raw body
- Syntax-highlighted JSON responses
- Save requests and attach **6 assertion types** (+ connection check)

### Assertion Engine
| Type | Description |
|------|-------------|
| `status_eq` | Exact HTTP status code |
| `status_in` | Status in comma-separated list |
| `response_time_lt` | Response time under threshold (ms) |
| `body_contains_key` | JSON key present (dot notation) |
| `body_contains_text` | Text in body |
| `body_value_eq` | Nested key equals value |
| `no_error` | No connection/timeout error |

### Automation
- Batch runner with selectable test cases
- A failed test case is recorded and does not stop later cases in the batch
- Demo seed loads requests, test cases, and runs tests automatically

### Analytics & Visualization
- Response time trend (last **50** runs)
- Pass vs fail pie chart (aggregated by endpoint)
- Status code bar chart (200, 201, 400, 404, 500)
- Average response time per endpoint (anomalies highlighted in red)
- 7-day performance trend
- Summary panel: totals, averages, success/pass rates, fastest/slowest endpoint
- **Auto-refresh every 30 seconds** on Dashboard and Analytics

### Reporting
- **CSV export**: timestamp, endpoint, method, status code, response time (ms), assertion result, error message
- **PDF export**: one-click summary with tables (ReportLab)

### Data Quality
- Server-side input validation before database writes
- Graceful handling of empty bodies, timeouts, malformed JSON, null values
- Clear error toasts and API error messages

---

## Project Structure

```
APITestPro/
├── main.py                 # App entry point
├── analytics.py            # Analytics & anomaly logic
├── validators.py           # Input validation
├── pdf_report.py           # PDF generation
├── utils.py                # URL/body helpers
├── api/request_engine.py   # HTTP client
├── automation/batch_runner.py
├── dashboard/routes.py     # Flask routes
├── dashboard/templates/index.html
├── database/db.py          # SQLite CRUD
├── mock_server/routes.py   # Mock API
└── test_engine/assertions.py
```

---

## How to Run Locally

### Prerequisites
- Python 3.9 or newer
- `pip`

### Install & start

```bash
cd APITestPro
pip install -r requirements.txt
python main.py
```

Open **http://localhost:5000**

Click **Load Demo** to seed sample requests, test cases, and run the demo suite.

### Run the automated tests

```bash
pip install -r requirements-dev.txt
python -m pytest -q
```

The suite uses a temporary SQLite database and does not alter the local demo database.

### Mock API

Base path: `http://localhost:5000/mock/`

| Method | Endpoint | Notes |
|--------|----------|--------|
| GET | `/mock/health` | Health check |
| POST | `/mock/reset` | Restore in-memory sample users, products, and orders |
| GET/POST | `/mock/users` | List / create users |
| GET/PUT/DELETE | `/mock/users/:id` | CRUD by id |
| POST | `/mock/login` | `rohan@example.com` / `password123` |
| GET/POST | `/mock/products` | Products catalog |
| GET/PATCH | `/mock/products/:id` | Get or partial-update product |
| GET/POST | `/mock/orders` | Orders |
| GET | `/mock/orders/:id` | Order by id |
| GET | `/mock/error/400,401,403,404,500` | Error simulation |
| GET | `/mock/slow?delay=2` | Delayed response (max 5s) |

---

## Screenshots

Screenshots are not included in this source package. The live demo is available at <https://apitestpro-demo.onrender.com> when deployed.

---

## Use Cases for Data Analysts

1. **API regression monitoring** — Track response times and pass rates over time; spot degradations via 7-day trends.
2. **SLA validation** — Assert `response_time_lt` and status codes on critical endpoints before releases.
3. **Error-rate analysis** — Status distribution charts show 4xx/5xx concentration.
4. **Anomaly triage** — Red-highlighted endpoints exceeding 2× average latency guide investigation.
5. **Stakeholder reporting** — Export CSV for Excel/BI tools or PDF summaries for standups.
6. **Sandbox analytics** — Mock API generates consistent data for pipeline and dashboard demos.

---

## API Endpoints (Dashboard)

| Method | Path | Description |
|--------|------|-------------|
| GET | `/` | Web UI |
| POST | `/api/send` | Send HTTP request |
| GET | `/api/analytics` | Full analytics JSON |
| GET | `/api/history` | Request history |
| GET | `/api/export/csv` | Download CSV |
| GET | `/api/export/pdf` | Download PDF report |
| POST | `/api/batch-run` | Run test suite |
| POST | `/api/seed-demo` | Load demo data |

---

## Future Improvements

- OAuth2 / API key vault for authenticated endpoints
- Scheduled cron batch runs with email alerts
- PostgreSQL option for multi-user deployments
- Webhook notifications on test failure
- OpenAPI/Swagger import for auto-generated test cases
- Role-based access and team workspaces
- Embedded screenshot capture in PDF reports

---

## License

MIT — use freely for learning, portfolios, and internal tooling.


## Public Demo Deployment

For deployment instructions and the public-demo safety configuration, see [DEPLOYMENT.md](DEPLOYMENT.md). The included `render.yaml` is configured for Render. Public demo write routes use per-client and aggregate rate limits, and batch runs are capped at 10 cases per request. SQLite uses the host filesystem by default; set `APITESTPRO_DB_PATH` to choose a different file. Free hosting may reset local data after rebuilds or restarts. Stored HTTP response bodies are capped at 2 MB. Do not enter real credentials or private data in a public demo.

