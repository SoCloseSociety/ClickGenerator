"""Schemas Pydantic : entree/sortie du moteur (decouples des modeles ORM)."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class RunRequest(BaseModel):
    """Demande de mesure d'une URL."""

    url: str
    browser: str | None = None          # surcharge le defaut de la config
    headless: bool | None = None
    proxy_url: str | None = None        # Phase 2 (multi-region)
    screenshot: bool = True
    repeats: int = Field(default=1, ge=1, le=20)


class RunMetrics(BaseModel):
    """Resultat brut d'une execution du runner (avant persistance)."""

    url: str
    ok: bool
    http_status: int | None = None
    error: str | None = None

    # Performance (ms sauf cls)
    ttfb_ms: float | None = None
    fcp_ms: float | None = None
    lcp_ms: float | None = None
    cls: float | None = None
    inp_ms: float | None = None
    dom_content_loaded_ms: float | None = None
    load_ms: float | None = None
    transfer_bytes: int | None = None
    requests_count: int | None = None

    # Diagnostics
    console_errors: list[str] = Field(default_factory=list)
    outbound_ip: str | None = None
    screenshot_path: str | None = None

    samples: int = 1  # nombre de passes agregees (mediane)

    started_at: datetime | None = None
    finished_at: datetime | None = None

    @property
    def duration_ms(self) -> float | None:
        if self.started_at and self.finished_at:
            return (self.finished_at - self.started_at).total_seconds() * 1000
        return None


class RegionIn(BaseModel):
    """Creation/maj d'une region d'execution (proxy associe)."""

    name: str
    code: str
    proxy_url: str | None = None
    enabled: bool = True


class RegionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    code: str
    proxy_url: str | None
    enabled: bool


class MultiRegionRequest(BaseModel):
    """Mesure d'une URL depuis plusieurs regions, pour comparaison."""

    url: str
    region_codes: list[str] = Field(default_factory=list)  # vide = toutes actives
    repeats: int = Field(default=1, ge=1, le=20)
    screenshot: bool = False


class RegionResult(BaseModel):
    region_code: str
    region_name: str
    run_id: int
    ok: bool
    outbound_ip: str | None = None
    http_status: int | None = None
    ttfb_ms: float | None = None
    lcp_ms: float | None = None
    cls: float | None = None
    score: int | None = None
    error: str | None = None


class MultiRegionResult(BaseModel):
    url: str
    regions: list[RegionResult]
    # synthese comparative
    fastest_region: str | None = None
    slowest_region: str | None = None
    lcp_spread_ms: float | None = None  # ecart max-min de LCP entre regions


# --------------------------- SEO & accessibilite ---------------------------


class MetaInfo(BaseModel):
    title: str | None = None
    title_length: int = 0
    meta_description: str | None = None
    description_length: int = 0
    canonical: str | None = None
    meta_robots: str | None = None
    viewport: str | None = None
    lang: str | None = None
    h1_count: int = 0
    h1_text: str | None = None
    images_total: int = 0
    images_without_alt: int = 0


class StructuredData(BaseModel):
    formats_present: list[str] = Field(default_factory=list)  # json-ld, microdata...
    json_ld_types: list[str] = Field(default_factory=list)    # Article, Product...
    open_graph: dict = Field(default_factory=dict)
    twitter: dict = Field(default_factory=dict)


class RobotsInfo(BaseModel):
    fetched: bool = False
    can_fetch_homepage: bool | None = None
    sitemaps: list[str] = Field(default_factory=list)


class LinksReport(BaseModel):
    total: int = 0
    internal: int = 0
    external: int = 0
    checked: int = 0
    broken: list[dict] = Field(default_factory=list)  # {url, status}


class A11yViolation(BaseModel):
    id: str
    impact: str | None = None
    help: str
    nodes: int


class A11yReport(BaseModel):
    available: bool = True
    violations_total: int = 0
    by_impact: dict = Field(default_factory=dict)  # critical/serious/moderate/minor
    top: list[A11yViolation] = Field(default_factory=list)


class SeoReport(BaseModel):
    url: str
    meta: MetaInfo
    structured_data: StructuredData
    hreflang: list[str] = Field(default_factory=list)
    robots: RobotsInfo
    links: LinksReport
    issues: list[str] = Field(default_factory=list)
    score: int | None = None  # 0-100 (heuristique SEO on-page)


class FullAudit(BaseModel):
    url: str
    ok: bool
    perf: RunMetrics
    perf_rating: dict
    seo: SeoReport | None = None
    a11y: A11yReport | None = None


class AuditRequest(BaseModel):
    url: str
    check_links: bool = True
    max_links: int = Field(default=25, ge=0, le=200)
    a11y: bool = True


# --------------------------- Load testing ---------------------------


class LoadTestRequest(BaseModel):
    url: str
    concurrency: int = Field(default=10, ge=1, le=200)
    requests: int = Field(default=100, ge=1, le=100_000)
    duration_s: int = Field(default=0, ge=0, le=300)  # >0 = mode duree (prioritaire)
    method: str = "GET"


class LoadTestResult(BaseModel):
    url: str
    method: str
    concurrency: int
    total_requests: int
    successful: int
    failed: int
    errors: int
    duration_s: float
    throughput_rps: float
    success_rate: float
    latency_min_ms: float | None = None
    latency_p50_ms: float | None = None
    latency_p95_ms: float | None = None
    latency_p99_ms: float | None = None
    latency_max_ms: float | None = None
    latency_mean_ms: float | None = None
    status_distribution: dict = Field(default_factory=dict)


# --------------------------- Scan serveur ---------------------------


class TlsInfo(BaseModel):
    https: bool = False
    valid: bool | None = None
    issuer: str | None = None
    days_until_expiry: int | None = None
    expires_at: str | None = None


class ServerScanResult(BaseModel):
    url: str
    final_url: str | None = None
    ok: bool = False
    status: int | None = None
    error: str | None = None
    http_version: str | None = None
    server: str | None = None
    powered_by: str | None = None
    content_encoding: str | None = None
    compressed: bool = False
    response_bytes: int | None = None
    response_time_ms: float | None = None       # mediane sur N echantillons
    redirects: int = 0
    redirect_chain: list[str] = Field(default_factory=list)
    tls: TlsInfo = Field(default_factory=TlsInfo)
    security_headers: dict = Field(default_factory=dict)  # header -> bool present
    security_score: int = 0                     # 0-100 sur les en-tetes
    score: int | None = None                    # score serveur global 0-100
    issues: list[str] = Field(default_factory=list)


# --------------------------- Bulk (operations en masse) ---------------------------


class BulkRequest(BaseModel):
    urls: list[str] = Field(default_factory=list)
    project_id: int | None = None   # ou toutes les cibles d'un projet
    client_id: int | None = None    # ou toutes les cibles d'un client
    kind: str = "audit"             # audit | server | perf
    concurrency: int | None = Field(default=None, ge=1, le=32)


class BulkItemResult(BaseModel):
    url: str
    ok: bool
    score: int | None = None        # perf (audit/perf) ou serveur (server)
    seo_score: int | None = None    # seulement pour kind=audit
    error: str | None = None


class BulkResult(BaseModel):
    kind: str
    total: int
    ok: int
    failed: int
    avg_score: float | None = None
    items: list[BulkItemResult] = Field(default_factory=list)


# --------------------------- Audit sécurité (défense) ---------------------------


class SecurityFinding(BaseModel):
    id: str
    severity: str          # critical | high | medium | low | info
    message: str
    detail: str | None = None


class CookieFlags(BaseModel):
    name: str
    secure: bool
    http_only: bool
    same_site: str | None = None


class SecurityScanResult(BaseModel):
    url: str
    final_url: str | None = None
    ok: bool = False
    error: str | None = None
    grade: str | None = None           # A | B | C | D | E | F
    score: int | None = None           # 0-100
    # TLS
    tls_version: str | None = None
    weak_tls_supported: bool | None = None
    cert_issuer: str | None = None
    cert_days_left: int | None = None
    # En-tetes
    headers_present: dict = Field(default_factory=dict)   # header -> bool
    hsts_max_age: int | None = None
    hsts_preload: bool = False
    csp_unsafe: bool | None = None
    server_banner: str | None = None
    powered_by: str | None = None
    # Cookies / divers
    cookies: list[CookieFlags] = Field(default_factory=list)
    has_security_txt: bool = False
    exposed_paths: list[str] = Field(default_factory=list)
    findings: list[SecurityFinding] = Field(default_factory=list)


# --------------------------- Catalogue (clients) ---------------------------


class ClientIn(BaseModel):
    name: str
    slug: str | None = None


class ClientOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    slug: str


class ProjectIn(BaseModel):
    client_id: int
    name: str
    base_url: str | None = None


class ProjectOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    client_id: int
    name: str
    base_url: str | None


class TargetIn(BaseModel):
    project_id: int
    url: str
    label: str | None = None


class TargetOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    project_id: int
    url: str
    label: str | None


# --------------------------- Audits persistes ---------------------------


class AuditOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    target_id: int | None
    run_id: int | None
    url: str
    ok: bool
    perf_score: int | None
    seo_score: int | None
    a11y_violations: int | None
    broken_links: int | None
    issues_count: int | None
    created_at: datetime


# --------------------------- Planification ---------------------------


class ScheduleIn(BaseModel):
    url: str
    target_id: int | None = None
    kind: str = "audit"  # audit | perf | site
    interval_minutes: int = Field(default=1440, ge=5, le=43200)
    enabled: bool = True


class ScheduleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    target_id: int | None
    url: str
    kind: str
    interval_minutes: int
    enabled: bool
    last_run_at: datetime | None
    next_run_at: datetime | None


# --------------------------- Charge progressive (asymetrique) ---------------------------


class RampRequest(BaseModel):
    url: str
    concurrency_steps: list[int] = Field(default_factory=list)  # vide = defaut
    requests_per_step: int = Field(default=0, ge=0, le=5000)    # 0 = auto
    method: str = "GET"


class RampStep(BaseModel):
    concurrency: int
    requests: int
    throughput_rps: float
    success_rate: float
    latency_p50_ms: float | None = None
    latency_p95_ms: float | None = None
    latency_p99_ms: float | None = None
    latency_mean_ms: float | None = None
    degradation_x: float | None = None  # p95 du palier / p95 baseline


class RampResult(BaseModel):
    url: str
    method: str
    steps: list[RampStep] = Field(default_factory=list)
    baseline_p95_ms: float | None = None
    max_throughput_rps: float | None = None
    knee_concurrency: int | None = None     # palier ou la perf casse (asymetrie)
    asymmetry_ratio: float | None = None     # p95 max / p95 baseline
    defense_detected: bool = False          # le serveur se protege (429/403/503) ?
    defense_signal: str | None = None
    verdict: str = ""


class RunOut(BaseModel):
    """Run persiste, renvoye par l'API."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    url: str
    status: str
    http_status: int | None
    ttfb_ms: float | None
    fcp_ms: float | None
    lcp_ms: float | None
    cls: float | None
    load_ms: float | None
    requests_count: int | None
    samples: int
    error: str | None
    created_at: datetime
