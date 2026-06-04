"""CLI ClickGenerator (Phase 1).

Exemples :
    python -m app.cli init-db
    python -m app.cli test https://example.com
    python -m app.cli test https://example.com --browser firefox --no-headless
"""

from __future__ import annotations

import asyncio

import typer
from loguru import logger

from app.config import settings
from app.database import init_db as _init_db
from app.rating import rate_metrics
from app.schemas import RunMetrics
from app.service import run_measurement

_RATING_ICON = {"good": "🟢", "needs-improvement": "🟠", "poor": "🔴"}


def _badge(rating: str | None) -> str:
    if rating is None:
        return ""
    return f"  {_RATING_ICON.get(rating, '')} {rating}"

app = typer.Typer(
    add_completion=False,
    help="ClickGenerator — moteur de mesure de performance web.",
)


def _fmt(value: float | None, unit: str = "ms", digits: int = 0) -> str:
    if value is None:
        return "—"
    return f"{value:.{digits}f} {unit}"


def _print_report(run_id: int, m: RunMetrics) -> None:
    status = "✅ OK" if m.ok else "❌ ÉCHEC"
    r = rate_metrics(m)
    rm = r["metrics"]
    typer.echo("")
    samples_txt = f"  (médiane de {m.samples} passes)" if m.samples > 1 else ""
    typer.echo(f"  Run #{run_id} — {status}   {m.url}{samples_txt}")
    typer.echo(f"  {'-' * 56}")
    if m.error:
        typer.echo(f"  Erreur            : {m.error}")
    typer.echo(f"  HTTP status       : {m.http_status if m.http_status else '—'}")
    typer.echo(f"  TTFB              : {_fmt(m.ttfb_ms):>9}{_badge(rm['ttfb'])}")
    typer.echo(f"  FCP               : {_fmt(m.fcp_ms):>9}{_badge(rm['fcp'])}")
    typer.echo(f"  LCP               : {_fmt(m.lcp_ms):>9}{_badge(rm['lcp'])}")
    typer.echo(f"  INP               : {_fmt(m.inp_ms):>9}{_badge(rm['inp'])}")
    typer.echo(f"  CLS               : {_fmt(m.cls, unit='', digits=3):>9}{_badge(rm['cls'])}")
    typer.echo(f"  DOMContentLoaded  : {_fmt(m.dom_content_loaded_ms)}")
    typer.echo(f"  Load              : {_fmt(m.load_ms)}")
    typer.echo(f"  Poids transfere   : {_fmt((m.transfer_bytes or 0) / 1024, unit='KB', digits=1) if m.transfer_bytes else '—'}")
    typer.echo(f"  Requetes          : {m.requests_count if m.requests_count else '—'}")
    typer.echo(f"  Erreurs console   : {len(m.console_errors)}")
    if m.outbound_ip:
        typer.echo(f"  IP sortante       : {m.outbound_ip}")
    if m.screenshot_path:
        typer.echo(f"  Screenshot        : {m.screenshot_path}")
    if r["score"] is not None:
        typer.echo(f"  {'-' * 56}")
        typer.echo(
            f"  SCORE PERF        : {r['score']}/100  "
            f"{_RATING_ICON.get(r['overall'], '')} {r['overall']}"
        )
    typer.echo("")


@app.command("init-db")
def init_db_cmd() -> None:
    """Cree les tables en base."""
    asyncio.run(_init_db())
    typer.echo(f"Base initialisee : {settings.database_url}")


@app.command("purge-screenshots")
def purge_cmd(
    days: int = typer.Option(None, help="Supprimer les screenshots plus vieux que N jours"),
) -> None:
    """Purge les anciens screenshots (rétention configurable)."""
    from app.maintenance import purge_screenshots

    deleted, remaining = purge_screenshots(days)
    typer.echo(f"Supprimés : {deleted}   Conservés : {remaining}")


@app.command("region-add")
def region_add_cmd(
    code: str = typer.Argument(..., help="Code court, ex: eu-west"),
    name: str = typer.Argument(..., help="Nom lisible, ex: Europe Ouest"),
    proxy: str = typer.Option(None, help="Proxy de la region (http://host:port)"),
) -> None:
    """Ajoute (ou met a jour) une region d'execution."""
    from app.catalog import upsert_region
    from app.database import session_scope

    async def _go() -> None:
        await _init_db()
        async with session_scope() as session:
            r = await upsert_region(session, name=name, code=code, proxy_url=proxy)
            typer.echo(f"Region '{r.code}' ({r.name}) — proxy: {r.proxy_url or '—'}")

    asyncio.run(_go())


@app.command("regions")
def regions_cmd() -> None:
    """Liste les regions configurees."""
    from app.catalog import list_regions
    from app.database import session_scope

    async def _go() -> None:
        await _init_db()
        async with session_scope() as session:
            regions = await list_regions(session)
        if not regions:
            typer.echo("Aucune region. Ajoute-en avec : region-add <code> <nom> --proxy ...")
            return
        for r in regions:
            etat = "✅" if r.enabled else "⏸️"
            typer.echo(f"  {etat} {r.code:<12} {r.name:<22} {r.proxy_url or '(direct)'}")

    asyncio.run(_go())


@app.command("compare")
def compare_cmd(
    url: str = typer.Argument(..., help="URL a comparer entre regions"),
    regions: str = typer.Option(None, help="Codes separes par virgule (vide=toutes)"),
    runs: int = typer.Option(1, min=1, max=20, help="Passes par region (mediane)"),
) -> None:
    """Mesure une URL depuis plusieurs regions et compare."""
    from app.service import run_multi_region

    codes = [c.strip() for c in regions.split(",")] if regions else []

    async def _go() -> None:
        await _init_db()
        res = await run_multi_region(url, region_codes=codes, repeats=runs)
        if not res.regions:
            typer.echo("Aucune region configuree. Voir 'region-add'.")
            return
        typer.echo(f"\n  Comparaison multi-region — {res.url}")
        typer.echo(f"  {'-' * 64}")
        typer.echo(f"  {'REGION':<12}{'IP':<17}{'HTTP':<6}{'TTFB':>8}{'LCP':>9}{'SCORE':>7}")
        for r in res.regions:
            ip = (r.outbound_ip or "—")[:15]
            status = "ERR" if not r.ok else str(r.http_status or "—")
            typer.echo(
                f"  {r.region_code:<12}{ip:<17}{status:<6}"
                f"{_fmt(r.ttfb_ms):>8}{_fmt(r.lcp_ms):>9}"
                f"{(str(r.score) if r.score is not None else '—'):>7}"
            )
        typer.echo(f"  {'-' * 64}")
        typer.echo(f"  ⚡ Plus rapide : {res.fastest_region or '—'}   "
                   f"🐌 Plus lent : {res.slowest_region or '—'}   "
                   f"écart LCP : {_fmt(res.lcp_spread_ms)}\n")

    logger.remove()
    logger.add(lambda msg: typer.echo(msg, err=True), level=settings.log_level)
    asyncio.run(_go())


@app.command("security-scan")
def security_scan_cmd(
    url: str = typer.Argument(..., help="URL (cible AUTORISÉE) — audit sécurité défensif"),
) -> None:
    """Audit sécurité défensif : TLS, en-têtes, cookies, fichiers exposés, grade A-F."""
    from app.security_scan import scan_security

    _SEV = {"critical": "🔴", "high": "🟠", "medium": "🟡", "low": "🔵", "info": "⚪"}

    async def _go() -> None:
        r = await scan_security(url)
        typer.echo(f"\n  ╔══ AUDIT SÉCURITÉ — {r.url}")
        if r.error:
            typer.echo(f"  ║ ❌ {r.error}")
        else:
            typer.echo(f"  ║ GRADE : {r.grade}  ({r.score}/100)")
            typer.echo(f"  ║ TLS : {r.tls_version or '—'}   faible(<=1.1): "
                       f"{'OUI ⚠️' if r.weak_tls_supported else 'non'}   "
                       f"cert: {r.cert_days_left}j ({r.cert_issuer or '—'})")
            present = sum(1 for v in r.headers_present.values() if v)
            typer.echo(f"  ║ En-têtes sécu : {present}/{len(r.headers_present)}   "
                       f"security.txt: {'oui' if r.has_security_txt else 'non'}")
            if r.exposed_paths:
                typer.echo(f"  ║ ⚠️  FICHIERS EXPOSÉS : {', '.join(r.exposed_paths)}")
            typer.echo(f"  ╠══ {len(r.findings)} constat(s) :")
            for f in r.findings:
                typer.echo(f"  ║   {_SEV.get(f.severity, '•')} [{f.severity}] {f.message}")
        typer.echo("  ╚════════════════════════════════════════════\n")

    logger.remove()
    logger.add(lambda m: typer.echo(m, err=True), level=settings.log_level)
    asyncio.run(_go())


@app.command("test")
def test_cmd(
    url: str = typer.Argument(..., help="URL a mesurer"),
    browser: str = typer.Option(None, help="chromium | firefox | webkit"),
    headless: bool = typer.Option(True, help="Mode headless"),
    proxy: str = typer.Option(None, help="Proxy (ex: http://host:port) — Phase 2"),
    screenshot: bool = typer.Option(True, help="Capture d'ecran"),
    runs: int = typer.Option(1, min=1, max=20, help="Nb de passes (médiane)"),
) -> None:
    """Mesure une URL et enregistre le resultat."""

    async def _go() -> None:
        await _init_db()  # idempotent : garantit que les tables existent
        run_id, metrics = await run_measurement(
            url,
            browser_name=browser,
            headless=headless,
            proxy_url=proxy,
            screenshot=screenshot,
            repeats=runs,
        )
        _print_report(run_id, metrics)

    logger.remove()
    logger.add(lambda msg: typer.echo(msg, err=True), level=settings.log_level)
    asyncio.run(_go())


@app.command("site-audit")
def site_audit_cmd(
    url: str = typer.Argument(..., help="URL de départ (site AUTORISÉ)"),
    pages: int = typer.Option(5, min=1, max=50, help="Nb max de pages auditées"),
    max_links: int = typer.Option(25, help="Liens vérifiés par page"),
    a11y: bool = typer.Option(True, help="Audit accessibilité"),
    report: str = typer.Option(None, help="Chemin du rapport HTML à générer"),
    pdf: str = typer.Option(None, help="Chemin du rapport PDF à générer"),
) -> None:
    """Audit multi-pages d'un site + rapport HTML/PDF optionnel."""
    from datetime import datetime

    from app.report import render_site_report
    from app.site_audit import run_site_audit

    async def _go() -> None:
        await _init_db()
        res = await run_site_audit(url, max_pages=pages, max_links=max_links, a11y=a11y)
        s = res.summary
        typer.echo(f"\n  ══ AUDIT SITE — {s.start_url}")
        typer.echo(f"  Pages auditées      : {s.pages_audited}")
        typer.echo(f"  Score perf moyen    : {s.avg_perf_score}")
        typer.echo(f"  Score SEO moyen     : {s.avg_seo_score}")
        typer.echo(f"  Violations a11y     : {s.total_a11y_violations}")
        typer.echo(f"  Liens cassés totaux : {s.total_broken_links}")
        for p in res.pages:
            ps = p.perf_rating.get("score")
            ss = p.seo.score if p.seo else None
            typer.echo(f"    • {p.url[:60]:<60} perf={ps} seo={ss}")
        if report:
            now = datetime.now().strftime("%Y-%m-%d %H:%M")
            with open(report, "w", encoding="utf-8") as f:
                f.write(render_site_report(res, generated_at=now))
            typer.echo(f"\n  📄 Rapport HTML : {report}")
        if pdf:
            from app.report_pdf import site_report_pdf
            await site_report_pdf(res, pdf)
            typer.echo(f"  📑 Rapport PDF  : {pdf}")
        typer.echo("")

    logger.remove()
    logger.add(lambda msg: typer.echo(msg, err=True), level=settings.log_level)
    asyncio.run(_go())


@app.command("server-scan")
def server_scan_cmd(
    url: str = typer.Argument(..., help="URL à scanner (couche serveur)"),
) -> None:
    """Scan serveur : TLS, en-têtes sécurité, compression, HTTP/2, redirections."""
    from app.server_scan import scan_server

    async def _go() -> None:
        r = await scan_server(url)
        typer.echo(f"\n  ╔══ SCAN SERVEUR — {r.url}")
        if r.error:
            typer.echo(f"  ║ ❌ {r.error}")
        else:
            typer.echo(f"  ║ HTTP {r.status} · {r.http_version} · {r.redirects} redirection(s)")
            typer.echo(f"  ║ Serveur : {r.server or '—'}   compression : {r.content_encoding or 'NON'}")
            typer.echo(f"  ║ Temps réponse (médian) : {r.response_time_ms} ms   poids : {r.response_bytes} o")
            t = r.tls
            tls_txt = (f"valide, expire dans {t.days_until_expiry}j ({t.issuer})"
                       if t.https and t.valid else "absent/invalide")
            typer.echo(f"  ║ TLS : {tls_txt}")
            present = [k for k, v in r.security_headers.items() if v]
            typer.echo(f"  ║ En-têtes sécurité : {len(present)}/{len(r.security_headers)} ({r.security_score}/100)")
            typer.echo(f"  ╠══ Score serveur : {r.score}/100")
            for i in r.issues:
                typer.echo(f"  ║   • {i}")
        typer.echo("  ╚════════════════════════════════════════════\n")

    logger.remove()
    logger.add(lambda m: typer.echo(m, err=True), level=settings.log_level)
    asyncio.run(_go())


@app.command("bulk")
def bulk_cmd(
    urls: list[str] = typer.Argument(None, help="URLs (ou --project/--client)"),
    kind: str = typer.Option("audit", help="audit | server | perf"),
    project: int = typer.Option(None, help="ID projet (toutes ses cibles)"),
    client: int = typer.Option(None, help="ID client (toutes ses cibles)"),
    concurrency: int = typer.Option(None, help="Tâches simultanées"),
) -> None:
    """Opérations en masse sur un lot d'URLs (ou les cibles d'un projet/client)."""
    from app.bulk import run_bulk

    async def _go() -> None:
        await _init_db()
        res = await run_bulk(
            urls=list(urls or []), project_id=project, client_id=client,
            kind=kind, concurrency=concurrency,
        )
        typer.echo(f"\n  ══ BULK {res.kind.upper()} — {res.total} URL(s)")
        typer.echo(f"  OK : {res.ok}   échecs : {res.failed}   score moyen : {res.avg_score}")
        for i in res.items:
            extra = f" seo={i.seo_score}" if i.seo_score is not None else ""
            state = "✅" if i.ok else "❌"
            typer.echo(f"    {state} {i.url[:58]:<58} score={i.score}{extra}{(' ' + i.error) if i.error else ''}")
        typer.echo("")

    logger.remove()
    logger.add(lambda m: typer.echo(m, err=True), level=settings.log_level)
    asyncio.run(_go())


@app.command("loadtest")
def loadtest_cmd(
    url: str = typer.Argument(..., help="URL à charger (cible AUTORISÉE uniquement)"),
    concurrency: int = typer.Option(10, "-c", min=1, max=200, help="Requêtes simultanées"),
    requests: int = typer.Option(100, "-n", min=1, help="Nb total de requêtes"),
    duration: int = typer.Option(0, "-d", min=0, max=300, help="Durée en s (>0 prioritaire)"),
    method: str = typer.Option("GET", help="Méthode HTTP"),
) -> None:
    """Test de charge HTTP : throughput + percentiles p50/p95/p99."""
    from app.loadtest import run_load_test

    async def _go() -> None:
        res = await run_load_test(
            url, concurrency=concurrency, requests=requests,
            duration_s=duration, method=method,
        )
        typer.echo(f"\n  ╔══ LOAD TEST — {res.method} {res.url}")
        typer.echo(f"  ║ concurrence {res.concurrency} · {res.total_requests} requêtes "
                   f"en {res.duration_s}s")
        typer.echo(f"  ╠══ Débit       : {res.throughput_rps} req/s")
        typer.echo(f"  ║ Succès        : {res.successful}/{res.total_requests} "
                   f"({res.success_rate * 100:.1f}%)   erreurs réseau : {res.errors}")
        typer.echo("  ╠══ Latence (ms)")
        typer.echo(f"  ║   min {res.latency_min_ms}  p50 {res.latency_p50_ms}  "
                   f"p95 {res.latency_p95_ms}  p99 {res.latency_p99_ms}  max {res.latency_max_ms}")
        typer.echo(f"  ║   moyenne : {res.latency_mean_ms} ms")
        typer.echo(f"  ╠══ Statuts HTTP : {res.status_distribution}")
        typer.echo("  ╚════════════════════════════════════════════\n")

    logger.remove()
    logger.add(lambda msg: typer.echo(msg, err=True), level=settings.log_level)
    asyncio.run(_go())


@app.command("ramp")
def ramp_cmd(
    url: str = typer.Argument(..., help="URL (cible AUTORISÉE) — charge progressive"),
    steps: str = typer.Option(None, help="Paliers de concurrence, ex: 1,5,10,25,50"),
    n: int = typer.Option(0, help="Requêtes par palier (0 = auto)"),
) -> None:
    """Test de charge progressif : révèle l'asymétrie charge → latence (genou)."""
    from app.ramp import run_ramp_test

    levels = [int(x) for x in steps.split(",")] if steps else None

    async def _go() -> None:
        r = await run_ramp_test(url, concurrency_steps=levels, requests_per_step=n)
        typer.echo(f"\n  ╔══ CHARGE PROGRESSIVE — {r.url}")
        typer.echo(f"  ║ {'CONCUR':>7}{'REQ':>6}{'RPS':>9}{'p50':>8}{'p95':>9}{'p99':>9}{'SUCC':>7}{'DEGR':>7}")
        for s in r.steps:
            typer.echo(
                f"  ║ {s.concurrency:>7}{s.requests:>6}{s.throughput_rps:>9.1f}"
                f"{_fmt(s.latency_p50_ms):>8}{_fmt(s.latency_p95_ms):>9}{_fmt(s.latency_p99_ms):>9}"
                f"{s.success_rate * 100:>6.0f}%{(str(s.degradation_x) + 'x') if s.degradation_x else '—':>7}"
            )
        typer.echo(f"  ╠══ Débit max : {r.max_throughput_rps} req/s   "
                   f"asymétrie (p95 max/min) : {r.asymmetry_ratio}x")
        if r.knee_concurrency:
            typer.echo(f"  ║ ⚠️  Genou détecté à ~{r.knee_concurrency} requêtes simultanées")
        typer.echo(f"  ║ ➜ {r.verdict}")
        typer.echo("  ╚════════════════════════════════════════════\n")

    logger.remove()
    logger.add(lambda m: typer.echo(m, err=True), level=settings.log_level)
    asyncio.run(_go())


@app.command("audit")
def audit_cmd(
    url: str = typer.Argument(..., help="URL a auditer (perf + SEO + a11y)"),
    links: bool = typer.Option(True, help="Verifier les liens cassés"),
    max_links: int = typer.Option(25, help="Nb max de liens vérifiés"),
    a11y: bool = typer.Option(True, help="Audit accessibilité (axe-core)"),
) -> None:
    """Audit complet d'une URL : performance, SEO on-page et accessibilité."""
    from app.audit_service import run_full_audit

    async def _go() -> None:
        await _init_db()
        res = await run_full_audit(
            url, check_links_flag=links, max_links=max_links, a11y=a11y
        )
        _print_audit(res)

    logger.remove()
    logger.add(lambda msg: typer.echo(msg, err=True), level=settings.log_level)
    asyncio.run(_go())


def _print_audit(res) -> None:
    m, r = res.perf, res.perf_rating
    rm = r["metrics"]
    typer.echo(f"\n  ╔══ AUDIT COMPLET — {res.url}")
    typer.echo(f"  ║ HTTP {m.http_status or '—'}   {'✅' if res.ok else '❌'}")
    typer.echo("  ╠══ PERFORMANCE (Core Web Vitals)")
    typer.echo(f"  ║   LCP {_fmt(m.lcp_ms):>8}{_badge(rm['lcp'])}   "
               f"INP {_fmt(m.inp_ms):>8}{_badge(rm['inp'])}")
    typer.echo(f"  ║   CLS {_fmt(m.cls, unit='', digits=3):>8}{_badge(rm['cls'])}   "
               f"TTFB {_fmt(m.ttfb_ms):>7}{_badge(rm['ttfb'])}")
    if r["score"] is not None:
        typer.echo(f"  ║   ➜ Score perf : {r['score']}/100 "
                   f"{_RATING_ICON.get(r['overall'], '')}")

    if res.seo:
        s = res.seo
        typer.echo("  ╠══ SEO on-page")
        typer.echo(f"  ║   Title       : {(s.meta.title or '—')[:50]} ({s.meta.title_length}c)")
        typer.echo(f"  ║   Description : {s.meta.description_length}c   "
                   f"Canonical: {'oui' if s.meta.canonical else 'NON'}   "
                   f"H1: {s.meta.h1_count}   lang: {s.meta.lang or '—'}")
        typer.echo(f"  ║   Structured  : {', '.join(s.structured_data.json_ld_types) or 'aucune'}")
        typer.echo(f"  ║   OpenGraph   : {len(s.structured_data.open_graph)} balises   "
                   f"hreflang: {len(s.hreflang)}")
        typer.echo(f"  ║   Robots.txt  : {'trouvé' if s.robots.fetched else 'absent'}   "
                   f"sitemaps: {len(s.robots.sitemaps)}")
        typer.echo(f"  ║   Liens       : {s.links.total} ({s.links.internal} int) "
                   f"— vérifiés {s.links.checked}, cassés {len(s.links.broken)}")
        typer.echo(f"  ║   ➜ Score SEO : {s.score}/100")
        if s.issues:
            typer.echo("  ║   Problèmes SEO :")
            for issue in s.issues:
                typer.echo(f"  ║     • {issue}")

    if res.a11y and res.a11y.available:
        a = res.a11y
        typer.echo("  ╠══ ACCESSIBILITÉ (axe-core / WCAG)")
        impacts = ", ".join(f"{k}:{v}" for k, v in a.by_impact.items()) or "aucune"
        typer.echo(f"  ║   Violations  : {a.violations_total} nœuds ({impacts})")
        for v in a.top[:5]:
            typer.echo(f"  ║     • [{v.impact}] {v.id} ({v.nodes}) — {v.help[:48]}")
    typer.echo("  ╚════════════════════════════════════════════\n")


if __name__ == "__main__":
    app()
