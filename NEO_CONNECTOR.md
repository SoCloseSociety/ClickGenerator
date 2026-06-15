# NEO_CONNECTOR -- ClickGenerator
- service: clickgenerator
- base_url_prod: UNKNOWN -- self-host only (no deployed prod host found). Local: `http://localhost:8000` (Docker / uvicorn) or `http://localhost:8200` (`engine/run-dashboard.sh`, auto-picks a free port). No `*.soclose.co` host wired -- verify deployment / Caddyfile / DNS if/when deployed.
- auth: **none** -- the HTTP API ships NO authentication (no API key, no Bearer, no cookie, no header). The only access control is an `AUTH_ALLOWLIST` host gate (403) applied to intrusive endpoints (loadtest, ramp, server-scan, security-scan, bulk). header: n/a ; env_var: n/a (AUTH_ALLOWLIST gates targets, it is not a caller credential).
- env_required: [DATABASE_URL, STORAGE_DIR, BROWSER, HEADLESS, NAV_TIMEOUT_MS, NAV_RETRIES, MAX_CONCURRENT_BROWSERS, SCREENSHOT_RETENTION_DAYS, SCHEDULER_ENABLED, BULK_CONCURRENCY, SERVER_SCAN_SAMPLES, AUTH_ALLOWLIST, ALERT_PERF_MIN, ALERT_SEO_MIN, ALERT_A11Y_MAX, ALERT_BROKEN_LINKS_MAX, LOG_LEVEL]
- generated_at:

> Framework: **FastAPI** (Python 3.13, uvicorn + Playwright + SQLAlchemy async). App in `engine/app/main.py`; routers in `engine/app/routes/*.py`. Settings: `engine/app/config.py` (pydantic-settings, read from `engine/.env`).
> **No auth layer** -- expose only on a trusted/loopback network or behind a reverse proxy that adds auth. Every env var above has a safe default (config.py); only `DATABASE_URL` (Postgres in prod) and `AUTH_ALLOWLIST` (mandate guard) really matter operationally.
> **Intrusive endpoints are host-gated**: `/loadtest`, `/loadtest/ramp`, `/server-scan`, `/security-scan`, `/bulk` call `is_authorized(url)` (`engine/app/authz.py`). If `AUTH_ALLOWLIST` is set, only listed hosts (and subdomains) pass; empty allowlist = no enforcement (dev/agency mode).
> Most measurement endpoints are **synchronous-blocking** (drive a real browser / run the load test inline, then return the full result). They are long-latency but NOT a generate->poll job pattern. The only generate->poll-ish surfaces are schedules (recurring, in-process scheduler) -- see ## Flows.

## Endpoints

### GET /health
- auth: no
- async: false
- input: none
- output: `{status:"ok", version, browser}`
- errors: none
- example_curl: `curl http://localhost:8000/health`

### GET /config
- auth: no
- async: false
- input: none
- output: effective settings (NO secrets; DB url reduced to scheme only): `{version, browser, headless, nav_timeout_ms, nav_retries, max_concurrent_browsers, bulk_concurrency, server_scan_samples, screenshot_retention_days, scheduler_enabled, database, log_level}`
- errors: none
- example_curl: `curl http://localhost:8000/config`

### POST /runs
- auth: no
- async: false (synchronous browser measurement; long-latency, drives Playwright)
- input:

  | param | type | required | description |
  |---|---|---|---|
  | url | string | yes | URL to measure |
  | browser | string\|null | no | chromium\|firefox\|webkit (overrides config default) |
  | headless | bool\|null | no | override headless mode |
  | proxy_url | string\|null | no | proxy for the browser session (multi-region) |
  | screenshot | bool | no | default true |
  | repeats | int | no | passes to aggregate (median), 1..20, default 1 |

- output: `RunOut {id, url, status, http_status, ttfb_ms, fcp_ms, lcp_ms, cls, load_ms, requests_count, samples, error, created_at}`
- errors: none documented (returns the persisted Run)
- example_curl: `curl -X POST http://localhost:8000/runs -H 'Content-Type: application/json' -d '{"url":"https://example.com","repeats":3}'`

### GET /runs
- auth: no ; async: false
- input: query `limit?` (default 50)
- output: `[RunOut]` (most recent first)
- errors: none

### GET /runs/{run_id}
- auth: no ; async: false
- input: path `run_id` (int)
- output: RunOut
- errors: 404 run introuvable
- example_curl: `curl http://localhost:8000/runs/1`

### GET /runs/export.csv
- auth: no ; async: false
- input: query `limit?` (default 1000)
- output: `text/csv` attachment `clickgen-runs.csv` (columns: id,url,status,http_status,ttfb_ms,fcp_ms,lcp_ms,cls,inp_ms,load_ms,requests_count,samples,created_at)
- errors: none
- example_curl: `curl -OJ http://localhost:8000/runs/export.csv`

### POST /regions
- auth: no ; async: false
- input: RegionIn `{name (required), code (required), proxy_url?, enabled=true}` (upsert by code)
- output: RegionOut `{id, name, code, proxy_url, enabled}`
- errors: none

### GET /regions
- auth: no ; async: false
- input: query `only_enabled?` (bool, default false)
- output: `[RegionOut]`
- errors: none

### POST /runs/multi-region
- auth: no ; async: false (synchronous; runs the URL from each region's proxy, then compares)
- input: MultiRegionRequest `{url (required), region_codes:[str] (empty = all enabled), repeats=1 (1..20), screenshot=false}`
- output: MultiRegionResult `{url, regions:[RegionResult{region_code,region_name,run_id,ok,outbound_ip,http_status,ttfb_ms,lcp_ms,cls,score,error}], fastest_region, slowest_region, lcp_spread_ms}`
- errors: none documented
- example_curl: `curl -X POST http://localhost:8000/runs/multi-region -d '{"url":"https://example.com","region_codes":["eu","us"]}'`

### POST /audit
- auth: no ; async: false (synchronous full audit: perf + SEO + a11y; drives a browser)
- input: AuditRequest `{url (required), check_links=true, max_links=25 (0..200), a11y=true}`
- output: FullAudit `{url, ok, perf:RunMetrics, perf_rating:dict, seo:SeoReport|null, a11y:A11yReport|null}` (SeoReport = meta/structured_data/hreflang/robots/links/issues/score; A11yReport = axe-core violations)
- errors: none documented
- example_curl: `curl -X POST http://localhost:8000/audit -d '{"url":"https://example.com"}'`

### POST /loadtest
- auth: no, but **host-gated** (403 if url host not in AUTH_ALLOWLIST when set)
- async: false (runs the load test inline; long-latency)
- input: LoadTestRequest `{url (required), concurrency=10 (1..200), requests=100 (1..100000), duration_s=0 (0..300; >0 = duration mode, takes priority), method="GET"}`
- output: LoadTestResult `{url, method, concurrency, total_requests, successful, failed, errors, duration_s, throughput_rps, success_rate, latency_min/p50/p95/p99/max/mean_ms, status_distribution}`
- errors: 403 host not authorized
- example_curl: `curl -X POST http://localhost:8000/loadtest -d '{"url":"https://staging.mysite.com","concurrency":20,"requests":500}'`

### POST /loadtest/ramp
- auth: no, **host-gated** (403)
- async: false (runs progressive concurrency steps inline; long-latency)
- input: RampRequest `{url (required), concurrency_steps:[int] (empty = default ladder), requests_per_step=0 (0=auto, ..5000), method="GET"}`
- output: RampResult `{url, method, steps:[RampStep{concurrency,requests,throughput_rps,success_rate,latency_p50/p95/p99/mean_ms,degradation_x}], baseline_p95_ms, max_throughput_rps, knee_concurrency, asymmetry_ratio, defense_detected, defense_signal, verdict}`
- errors: 403 host not authorized

### POST /site-audit
- auth: no ; async: false (synchronous multi-page crawl + audit; long-latency)
- input: SiteAuditRequest `{url (required), max_pages=5 (1..50), max_links=25 (0..200), a11y=true}`
- output: SiteAudit (aggregate over discovered pages) -- shape defined in `engine/app/site_audit.py` `SiteAudit` model (see Gaps)
- errors: none documented
- example_curl: `curl -X POST http://localhost:8000/site-audit -d '{"url":"https://example.com","max_pages":10}'`

### POST /site-audit/pdf
- auth: no ; async: false (runs the site audit then renders a PDF)
- input: SiteAuditRequest (same as /site-audit)
- output: `application/pdf` attachment `clickgen-report.pdf`
- errors: none documented
- example_curl: `curl -OJ -X POST http://localhost:8000/site-audit/pdf -d '{"url":"https://example.com"}'`

### POST /server-scan
- auth: no, **host-gated** (403)
- async: false (synchronous; samples TTFB N times)
- input: ServerScanRequest `{url (required), samples?:int|null (default from SERVER_SCAN_SAMPLES)}`
- output: ServerScanResult `{url, final_url, ok, status, error, http_version, server, powered_by, content_encoding, compressed, response_bytes, response_time_ms, redirects, redirect_chain, tls:TlsInfo, security_headers, security_score, score, issues}`
- errors: 403 host not authorized
- example_curl: `curl -X POST http://localhost:8000/server-scan -d '{"url":"https://mysite.com"}'`

### POST /security-scan
- auth: no, **host-gated** (403)
- async: false (synchronous defensive posture scan)
- input: UrlRequest `{url (required)}`
- output: SecurityScanResult `{url, final_url, ok, error, grade(A..F), score, tls_version, weak_tls_supported, cert_issuer, cert_days_left, headers_present, hsts_max_age, hsts_preload, csp_unsafe, server_banner, powered_by, cookies:[CookieFlags], has_security_txt, exposed_paths, findings:[SecurityFinding{id,severity,message,detail}]}`
- errors: 403 host not authorized
- example_curl: `curl -X POST http://localhost:8000/security-scan -d '{"url":"https://mysite.com"}'`

### POST /bulk
- auth: no, **host-gated** (403 -- every url in the batch is checked)
- async: false (runs the batch inline with bounded concurrency; long-latency)
- input: BulkRequest `{urls:[str] (or resolved from project/client), project_id?:int (all targets of a project), client_id?:int (all targets of a client), kind="audit" (audit|server|perf), concurrency?:int|null (1..32)}`
- output: BulkResult `{kind, total, ok, failed, avg_score, items:[BulkItemResult{url,ok,score,seo_score,error}]}`
- errors: 403 any host not authorized
- example_curl: `curl -X POST http://localhost:8000/bulk -d '{"urls":["https://a.com","https://b.com"],"kind":"audit"}'`

### GET /clients
- auth: no ; async: false
- input: none
- output: `[ClientOut {id, name, slug}]`
- errors: none

### POST /clients
- auth: no ; async: false
- input: ClientIn `{name (required), slug?}`
- output: ClientOut
- errors: none

### GET /projects
- auth: no ; async: false
- input: query `client_id?` (int)
- output: `[ProjectOut {id, client_id, name, base_url}]`
- errors: none

### POST /projects
- auth: no ; async: false
- input: ProjectIn `{client_id (required), name (required), base_url?}`
- output: ProjectOut
- errors: 404 client introuvable

### GET /targets
- auth: no ; async: false
- input: query `project_id?` (int)
- output: `[TargetOut {id, project_id, url, label}]`
- errors: none

### POST /targets
- auth: no ; async: false
- input: TargetIn `{project_id (required), url (required), label?}`
- output: TargetOut
- errors: 404 projet introuvable

### GET /audits
- auth: no ; async: false
- input: query `target_id?` (int), `limit?` (default 50)
- output: `[AuditOut {id, target_id, run_id, url, ok, perf_score, seo_score, a11y_violations, broken_links, issues_count, created_at}]`
- errors: none

### GET /alerts
- auth: no ; async: false
- input: query `limit?` (default 100)
- output: `[dict]` recent threshold-breach alerts (shape from `engine/app/alerting.py recent_alerts` -- see Gaps)
- errors: none

### POST /schedules
- auth: no ; async: false
- input: ScheduleIn `{url (required), target_id?, kind="audit" (audit|perf|site), interval_minutes=1440 (5..43200), enabled=true}`
- output: ScheduleOut `{id, target_id, url, kind, interval_minutes, enabled, last_run_at, next_run_at}`
- errors: none (kind validated at create only via _parse_kind on update path)

### GET /schedules
- auth: no ; async: false
- input: none
- output: `[ScheduleOut]`
- errors: none

### DELETE /schedules/{schedule_id}
- auth: no ; async: false
- input: path `schedule_id` (int)
- output: `{deleted: schedule_id}`
- errors: 404 schedule introuvable

### POST /schedules/{schedule_id}/toggle
- auth: no ; async: false
- input: path `schedule_id` (int)
- output: ScheduleOut (enabled flipped)
- errors: 404 schedule introuvable

### POST /schedules/{schedule_id}/run-now
- auth: no ; async: false (forces immediate execution of the scheduled audit inline)
- input: path `schedule_id` (int)
- output: `{ran: schedule_id, url}`
- errors: 404 schedule introuvable

### GET /
- auth: no ; serves the dashboard `engine/app/static/index.html` (not in OpenAPI schema)

### GET /static/*
- auth: no ; static asset mount (favicon, etc.) from `engine/app/static/`

## Flows

1. **One-off measurement**: `POST /runs {url, repeats}` -> RunOut (synchronous, returns the full measured Run). History via `GET /runs`, `GET /runs/{id}`, export via `GET /runs/export.csv`.

2. **Full single-page audit**: `POST /audit {url}` -> FullAudit (perf + SEO + a11y in one synchronous call).

3. **Multi-page site audit + report**: `POST /site-audit {url, max_pages}` -> SiteAudit. For a client-ready PDF: `POST /site-audit/pdf {url}` -> PDF bytes.

4. **Multi-region compare**: `POST /regions {name,code,proxy_url}` (register proxies) -> `POST /runs/multi-region {url, region_codes}` -> MultiRegionResult (fastest/slowest/LCP spread).

5. **Load / resilience (host-gated)**: ensure target host is in `AUTH_ALLOWLIST` -> `POST /loadtest {url,concurrency,requests}` (flat) or `POST /loadtest/ramp {url}` (progressive, finds the knee + defense detection).

6. **Defensive scan (host-gated)**: `POST /server-scan {url}` (TLS/headers/HTTP version/score) and/or `POST /security-scan {url}` (A-F grade, exposed paths, cookies, findings).

7. **Catalog + bulk**: `POST /clients` -> `POST /projects {client_id}` -> `POST /targets {project_id, url}`. Then `POST /bulk {project_id|client_id|urls, kind}` to audit/scan all in one batch. Persisted results via `GET /audits`.

8. **Recurring monitoring (in-process scheduler)**: `POST /schedules {url, kind, interval_minutes}` (requires `SCHEDULER_ENABLED=true`, the in-process loop runs them) -> `GET /schedules` to list, `POST /schedules/{id}/toggle` to pause/resume, `POST /schedules/{id}/run-now` to force, `GET /alerts` to read threshold breaches. This is the only generate->poll-style surface (create schedule -> poll /audits + /alerts for results); there is no per-job status endpoint.

## Gaps

- **No auth at all on the HTTP API** -- confirmed across `engine/app/main.py` + every router: no dependency injects an API key / token / cookie. If NeoBot ever calls a non-loopback instance, it must go through a reverse proxy that adds auth, or rely entirely on `AUTH_ALLOWLIST` (which only gates *targets*, not *callers*). Verify there is no auth middleware added at deploy time (Caddyfile / reverse proxy config -- not in this repo).
- **No prod base URL found** -- README, Dockerfile, and docs only mention `localhost:8000` (Docker) / `localhost:8200` (`run-dashboard.sh`). No `*.soclose.co` host, no compose with a domain, no deploy manifest in-repo. Verify DNS / Caddyfile if a public instance exists. `engine/run-dashboard.sh` was referenced in README but not read here -- verify the exact default port.
- **SiteAudit response shape** -- `POST /site-audit` returns the `SiteAudit` Pydantic model defined in `engine/app/site_audit.py` (not in schemas.py). Concrete fields not enumerated here; verify in that file.
- **/alerts item shape** -- `GET /alerts` returns `list[dict]` from `engine/app/alerting.py recent_alerts`; exact keys not typed by a schema. Verify in `engine/app/alerting.py`.
- **perf_rating / by_impact dicts** -- `FullAudit.perf_rating` and `A11yReport.by_impact` are untyped `dict`; concrete keys produced by `engine/app/rating.py` and the a11y service. Verify there.
- **OpenAPI availability** -- FastAPI default `/docs`, `/redoc`, `/openapi.json` are not explicitly disabled in `main.py`, so they should be live; not independently confirmed against a running instance.
- **kind validation asymmetry (schedules)** -- `ScheduleIn.kind` accepts a free string at create (`POST /schedules` stores `_parse_kind` only in the update/coerce path shown); invalid kinds may only fail later. Verify `engine/app/models.py ScheduleKind` enforcement on create.

## Not part of the HTTP API (do NOT wire as Neo HTTP tools)

- **`engine/app/cli.py`** -- a Typer CLI (`python -m app.cli audit|security-scan|ramp|site-audit ...`) that calls the same services directly. Same capabilities as the API; if NeoBot wants these, prefer the HTTP endpoints above, not the CLI.
- **`click.py` (repo root) + `autoclicker/`** -- a standalone local desktop autoclicker for idle/clicker games (pyautogui/pynput, F6/F8 hotkeys). Completely independent of the monitoring engine. No API, no server. Not a Neo tool surface.
- **`web/`** -- a Next.js dashboard scaffold (multi-tenant, work-in-progress per README). No production API routes audited here; verify `web/src/app/**/route.ts` before treating it as a callable surface.

---

Recap: **30 HTTP surfaces** = 28 JSON/file REST endpoints + the dashboard `GET /` + the `/static/*` mount. No WebSocket, no SSE, **no inbound webhook**, **no auth** (only an `AUTH_ALLOWLIST` host gate on the 5 intrusive endpoints: loadtest, ramp, server-scan, security-scan, bulk). All measurement endpoints are synchronous-blocking (long-latency, not generate->poll); the only recurring/async surface is the in-process scheduler (`/schedules*` + `/alerts`). ~17 env vars (all with safe defaults; only `DATABASE_URL` + `AUTH_ALLOWLIST` operationally significant). Coverage vs NeoBot `bot/integrations.py`: ClickGenerator is **NOT yet wired** -> treat all endpoints as NEW. Caveat for wiring: because there is no auth and no public prod host, Neo should call it only on a trusted/loopback instance (or behind an auth-adding proxy) -- do not expose it as a public tool blindly.
