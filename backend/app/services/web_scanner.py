"""Asynchronous website and uploaded-source scanners.

Testing modules are intentionally limited to:
  * security   - passive HTTP checks, optional OWASP ZAP passive scan, and
                 static source analysis for common dangerous patterns/secrets
  * functional - crawl/HTTP failures, slow responses, linked asset failures,
                 and broken HTML navigation elements
"""

from __future__ import annotations

import asyncio
import errno
import io
import time
import zipfile
from collections import deque
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from typing import Any, Awaitable, Callable, TypeVar
from urllib.parse import quote, urljoin, urlparse

import httpx

from config import get_zap_settings
from database import SessionLocal
from scan_events import scan_event_bus
from services import web_scan_store as store
from services.source_analysis import (
    MAX_ARCHIVE_BYTES,
    PageAnalyzer,
    analyze_source,
    source_entries,
    validate_source_archive,
)
from zap_service import (
    ZapIntegrationError,
    analyze_response_passive_security,
    run_zap_passive_scan,
)

T = TypeVar("T")
_NETWORK_ATTEMPTS = 3
_ACTIVE_TASKS: dict[int, asyncio.Task[Any]] = {}

FORBIDDEN_UPLOAD_EXTENSIONS = {".exe", ".dll", ".bat", ".cmd", ".com", ".scr", ".msi"}


def _is_transient_would_block(error: BaseException) -> bool:
    current: BaseException | None = error
    eagain_values = {errno.EAGAIN, getattr(errno, "EWOULDBLOCK", errno.EAGAIN)}
    while current is not None:
        if getattr(current, "winerror", None) == 10035:
            return True
        if getattr(current, "errno", None) in eagain_values:
            return True
        if isinstance(current, OSError) and current.args and current.args[0] == 10035:
            return True
        if "resource temporarily unavailable" in str(current).lower():
            return True
        current = current.__cause__ or current.__context__
    return False


async def _with_network_retries(operation: Callable[[], Awaitable[T]]) -> T:
    for attempt in range(_NETWORK_ATTEMPTS):
        try:
            return await operation()
        except (httpx.TransportError, OSError) as exc:
            retryable = isinstance(exc, httpx.TimeoutException) or _is_transient_would_block(exc)
            if not retryable or attempt == _NETWORK_ATTEMPTS - 1:
                raise
            await asyncio.sleep(0.2 * (2**attempt))
    raise RuntimeError("Network retry loop exited unexpectedly.")


def _format_scan_failure_message(exc: BaseException) -> str:
    raw = str(exc).strip() or type(exc).__name__
    if _is_transient_would_block(exc):
        return (
            "Temporary connection or resource limit encountered while auditing "
            f"({raw}). Please retry the scan."
        )
    return raw


def validate_scan_target_url(url: str) -> str:
    """Validate and normalize a website URL for passive/functional testing."""
    candidate = (url or "").strip()
    if not candidate:
        raise ValueError("A website URL is required.")
    if "://" not in candidate:
        candidate = f"https://{candidate}"
    parsed = urlparse(candidate)
    if parsed.scheme not in {"http", "https"}:
        raise ValueError("Only http:// and https:// website URLs are supported.")
    if not parsed.hostname:
        raise ValueError("Enter a valid website URL including a hostname.")
    return candidate


def upload_archive_extension(filename: str) -> str:
    return Path(filename or "").suffix.lower()


def is_supported_upload_filename(filename: str) -> bool:
    """Return True for ZIP archives or non-executable files that may be zipped."""
    extension = upload_archive_extension(filename)
    if extension in FORBIDDEN_UPLOAD_EXTENSIONS:
        return False
    return True


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


async def _run_db(func: Callable[..., T], *args: Any, **kwargs: Any) -> T:
    def _call() -> T:
        db = SessionLocal()
        try:
            return func(db, *args, **kwargs)
        finally:
            db.close()

    return await asyncio.to_thread(_call)


async def _update_scan(scan_id: int, **updates: Any) -> None:
    await _run_db(store.update_web_scan, scan_id, updates)


async def _get_scan_status(scan_id: int) -> str | None:
    def _read() -> str | None:
        db = SessionLocal()
        try:
            row = store.get_web_scan(db, scan_id)
            return row.status if row else None
        finally:
            db.close()

    return await asyncio.to_thread(_read)


async def _save_page_and_findings(
    scan_id: int,
    page_data: dict[str, Any],
    findings: list[dict[str, Any]],
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    def _work() -> tuple[dict[str, Any], list[dict[str, Any]]]:
        db = SessionLocal()
        try:
            page = store.upsert_web_scan_page(db, scan_id=scan_id, **page_data)
            saved: list[dict[str, Any]] = []
            for item in findings:
                finding = store.insert_web_finding(
                    db,
                    scan_id=scan_id,
                    page_id=page.id,
                    category=str(item.get("category") or "security"),
                    severity=str(item.get("severity") or "info"),
                    title=str(item.get("title") or "Finding"),
                    description=str(item.get("description") or ""),
                    affected_url=str(item.get("affected_url") or page_data["page_url"]),
                    element_selector=item.get("element_selector"),
                    confidence=(
                        float(item["confidence"])
                        if item.get("confidence") is not None
                        else None
                    ),
                    detection_source=str(item.get("detection_source") or "deterministic"),
                    probable_cause=item.get("probable_cause"),
                    impact=item.get("impact"),
                    recommended_solution=item.get("recommended_solution"),
                    suggested_repair=item.get("suggested_repair"),
                    evidence=item.get("evidence") if isinstance(item.get("evidence"), dict) else None,
                )
                saved.append(store.serialize_web_finding(finding))
            return store.serialize_web_page(page), saved
        finally:
            db.close()

    return await asyncio.to_thread(_work)


async def _save_standalone_finding(
    scan_id: int,
    page_id: int | None,
    item: dict[str, Any],
    default_url: str,
) -> dict[str, Any]:
    def _work() -> dict[str, Any]:
        db = SessionLocal()
        try:
            finding = store.insert_web_finding(
                db,
                scan_id=scan_id,
                page_id=page_id,
                category=str(item.get("category") or "security"),
                severity=str(item.get("severity") or "info"),
                title=str(item.get("title") or "Finding"),
                description=str(item.get("description") or ""),
                affected_url=str(item.get("affected_url") or default_url),
                element_selector=item.get("element_selector"),
                confidence=(
                    float(item["confidence"])
                    if item.get("confidence") is not None
                    else None
                ),
                detection_source=str(item.get("detection_source") or "deterministic"),
                probable_cause=item.get("probable_cause"),
                impact=item.get("impact"),
                recommended_solution=item.get("recommended_solution"),
                suggested_repair=item.get("suggested_repair"),
                evidence=item.get("evidence") if isinstance(item.get("evidence"), dict) else None,
            )
            return store.serialize_web_finding(finding)
        finally:
            db.close()

    return await asyncio.to_thread(_work)


def _dedupe_findings(
    findings: list[dict[str, Any]], default_url: str
) -> list[dict[str, Any]]:
    deduped: list[dict[str, Any]] = []
    seen: set[tuple[str, str, str, str]] = set()
    for item in findings:
        category = str(item.get("category") or "security")
        severity = str(item.get("severity") or "info")
        title = str(item.get("title") or "Finding")
        affected = str(item.get("affected_url") or default_url)
        selector = str(item.get("element_selector") or "")
        key = (category, title, affected, selector)
        if key in seen:
            continue
        seen.add(key)
        normalized = dict(item)
        normalized["category"] = category
        normalized["severity"] = severity
        normalized["title"] = title
        normalized["description"] = str(item.get("description") or "")
        normalized["affected_url"] = affected
        normalized.setdefault("element_selector", None)
        normalized.setdefault("confidence", 90.0)
        normalized.setdefault("detection_source", "deterministic")
        normalized.setdefault("probable_cause", "")
        normalized.setdefault("impact", "")
        normalized.setdefault(
            "recommended_solution", item.get("suggested_repair") or ""
        )
        normalized.setdefault("suggested_repair", normalized["recommended_solution"])
        deduped.append(normalized)
    return deduped


async def _analyze_linked_assets(
    client: httpx.AsyncClient,
    analyzer: PageAnalyzer,
    *,
    testing_modules: dict[str, bool],
) -> list[dict[str, Any]]:
    supported_extensions = {".cjs", ".css", ".js", ".mjs", ".scss"}
    asset_semaphore = asyncio.Semaphore(4)

    async def analyze_asset(asset_url: str) -> list[dict[str, Any]]:
        path = urlparse(asset_url).path
        if PurePosixPath(path).suffix.lower() not in supported_extensions:
            return []

        async def fetch_asset() -> tuple[int, bytes | None]:
            async with client.stream(
                "GET",
                asset_url,
                follow_redirects=False,
                timeout=5.0,
            ) as response:
                if not response.is_success:
                    return response.status_code, None
                content_length = response.headers.get("content-length", "")
                if content_length.isdigit() and int(content_length) > 1024 * 1024:
                    return response.status_code, None
                chunks: list[bytes] = []
                content_size = 0
                async for chunk in response.aiter_bytes():
                    content_size += len(chunk)
                    if content_size > 1024 * 1024:
                        return response.status_code, None
                    chunks.append(chunk)
                return response.status_code, b"".join(chunks)

        try:
            async with asset_semaphore:
                status_code, body = await _with_network_retries(fetch_asset)
        except (httpx.HTTPError, OSError) as exc:
            if testing_modules.get("functional", True):
                return [
                    {
                        "category": "functional",
                        "severity": "medium",
                        "title": "Linked source file could not be fetched",
                        "description": (
                            "A same-origin source asset could not be fetched "
                            f"({type(exc).__name__}): {asset_url}"
                        ),
                        "element_selector": None,
                        "confidence": 90.0,
                        "probable_cause": "The asset endpoint is unreachable or timed out.",
                        "impact": "The page may behave incorrectly without this asset.",
                        "recommended_solution": "Verify the asset path and ensure the file is deployed.",
                        "affected_url": asset_url,
                    }
                ]
            return []

        if not 200 <= status_code < 300:
            if testing_modules.get("functional", True):
                return [
                    {
                        "category": "functional",
                        "severity": "medium",
                        "title": f"Linked source file returned HTTP {status_code}",
                        "description": (
                            "A same-origin source asset referenced by the page returned "
                            f"HTTP {status_code}: {asset_url}"
                        ),
                        "element_selector": None,
                        "confidence": 95.0,
                        "probable_cause": "A script or stylesheet URL is broken or unavailable.",
                        "impact": "The page may behave incorrectly without this asset.",
                        "recommended_solution": "Verify the asset path and ensure the file is deployed.",
                        "affected_url": asset_url,
                    }
                ]
            return []
        if not body:
            return []
        content = body.decode("utf-8-sig", errors="replace")
        _, asset_findings = analyze_source(
            source_path=PurePosixPath(path).name or path,
            content=content,
            page_url=asset_url,
            testing_modules=testing_modules,
        )
        for finding in asset_findings:
            finding["affected_url"] = asset_url
        return asset_findings

    asset_results = await asyncio.gather(
        *(analyze_asset(asset_url) for asset_url in sorted(analyzer.source_assets)[:10])
    )
    return [finding for asset_findings in asset_results for finding in asset_findings]


def _publish_findings(scan_id: int, findings: list[dict[str, Any]]) -> None:
    for finding in findings:
        scan_event_bus.publish(
            scan_id,
            "finding_detected",
            {
                "id": finding.get("id"),
                "category": finding.get("category"),
                "severity": finding.get("severity"),
                "title": finding.get("title"),
                "affected_url": finding.get("affected_url"),
                "element_selector": finding.get("element_selector"),
                "detection_source": finding.get("detection_source") or "deterministic",
            },
        )


async def run_website_scan_job(
    scan_id: int,
    start_url: str,
    page_limit: int,
    crawl_depth: int,
    testing_modules: dict[str, bool],
) -> None:
    started_at = _utcnow()
    await _update_scan(
        scan_id,
        status="running",
        progress=5,
        started_at=started_at,
        pages_discovered=1,
    )

    visited: set[str] = set()
    discovered: set[str] = {start_url}
    queue: deque[tuple[str, int]] = deque([(start_url, 0)])
    pages_tested = 0
    total_issues = 0
    page_id_by_url: dict[str, int] = {}

    run_functional = testing_modules.get("functional", True)
    run_security = testing_modules.get("security", True)
    zap_settings = get_zap_settings()
    use_zap = bool(run_security and zap_settings.is_configured)

    scan_event_bus.publish(
        scan_id,
        "scan_started",
        {
            "scan_id": scan_id,
            "website_url": start_url,
            "progress": 5,
            "testing_modules": testing_modules,
            "zap_enabled": use_zap,
        },
    )

    try:
        start_url = validate_scan_target_url(start_url)
        async with httpx.AsyncClient(
            follow_redirects=True,
            timeout=10.0,
            headers={"User-Agent": "Webprobe-ai-Scanner/1.0"},
        ) as client:
            while queue and pages_tested < page_limit:
                current_status = await _get_scan_status(scan_id)
                if current_status == "cancelled":
                    await _update_scan(scan_id, completed_at=_utcnow())
                    scan_event_bus.publish(
                        scan_id,
                        "scan_cancelled",
                        {"scan_id": scan_id, "message": "Scan cancelled before page audit."},
                    )
                    return

                url, depth = queue.popleft()
                if url in visited:
                    continue
                visited.add(url)

                scan_event_bus.publish(
                    scan_id,
                    "scan_status",
                    {"stage": "fetching", "page_url": url, "message": f"Fetching {url}"},
                )

                started_clock = time.perf_counter()
                now = _utcnow()
                try:
                    response = await _with_network_retries(lambda: client.get(url))
                    duration_ms = int((time.perf_counter() - started_clock) * 1000)
                except (httpx.HTTPError, OSError) as exc:
                    duration_ms = int((time.perf_counter() - started_clock) * 1000)
                    pages_tested += 1
                    failure_findings: list[dict[str, Any]] = []
                    if run_functional:
                        failure_findings.append(
                            {
                                "category": "functional",
                                "severity": "critical",
                                "title": f"Request failed for {url}",
                                "description": f"HTTP client raised {type(exc).__name__}: {exc}",
                                "affected_url": url,
                                "element_selector": None,
                                "confidence": 100.0,
                                "probable_cause": "Target endpoint is unreachable, timed out, or refused connection.",
                                "impact": "Users cannot load this page.",
                                "recommended_solution": "Verify server availability, DNS, TLS certificate, and firewall rules.",
                            }
                        )
                    page_data = {
                        "page_url": url,
                        "page_title": None,
                        "http_status": None,
                        "status": "failed",
                        "load_time_ms": duration_ms,
                        "issues_count": len(failure_findings),
                        "tested_at": now,
                    }
                    page, saved = await _save_page_and_findings(scan_id, page_data, failure_findings)
                    page_id_by_url[url] = page["id"]
                    total_issues += len(saved)
                    _publish_findings(scan_id, saved)

                    progress = min(95, max(10, int((pages_tested / max(1, page_limit)) * 100)))
                    await _update_scan(
                        scan_id,
                        progress=progress,
                        pages_tested=pages_tested,
                        pages_discovered=len(discovered),
                        total_issues=total_issues,
                    )
                    scan_event_bus.publish(
                        scan_id,
                        "scan_progress",
                        {
                            "progress": progress,
                            "pages_tested": pages_tested,
                            "pages_discovered": len(discovered),
                            "pages_skipped": max(0, len(discovered) - pages_tested - len(queue)),
                            "total_issues": total_issues,
                            "message": f"Failed request recorded for {url}",
                        },
                    )
                    continue

                pages_tested += 1
                pending_findings: list[dict[str, Any]] = []
                page_title: str | None = None
                effective_url = str(response.url)
                headers_lower = {k.lower(): v for k, v in response.headers.items()}
                content_type = headers_lower.get("content-type", "")
                is_html = "text/html" in content_type
                effective_html = response.text if is_html else ""

                # 1. Functional HTTP checks
                if run_functional:
                    if response.status_code >= 400:
                        severity = "critical" if response.status_code >= 500 else "high"
                        pending_findings.append(
                            {
                                "category": "functional",
                                "severity": severity,
                                "title": f"HTTP {response.status_code} error on {url}",
                                "description": f"GET {url} returned HTTP {response.status_code} in {duration_ms}ms.",
                                "affected_url": effective_url,
                                "element_selector": None,
                                "confidence": 100.0,
                                "probable_cause": "Broken route, missing resource, or unhandled server exception.",
                                "impact": "Visitors encounter an error page or broken navigation.",
                                "recommended_solution": "Inspect server route handlers and fix broken internal links.",
                            }
                        )
                    elif response.status_code < 200:
                        pending_findings.append(
                            {
                                "category": "functional",
                                "severity": "medium",
                                "title": f"Unexpected HTTP {response.status_code} response on {url}",
                                "description": f"GET {url} returned a non-success HTTP {response.status_code} in {duration_ms}ms.",
                                "affected_url": effective_url,
                                "element_selector": None,
                                "confidence": 95.0,
                                "probable_cause": "Endpoint returned an unexpected informational/redirect status after following redirects.",
                                "impact": "Visitors may not reach the expected page content.",
                                "recommended_solution": "Verify the route returns a successful 2xx response or redirects to the expected destination.",
                            }
                        )
                    elif duration_ms > 3000:
                        pending_findings.append(
                            {
                                "category": "functional",
                                "severity": "medium",
                                "title": f"Slow page response ({duration_ms}ms)",
                                "description": f"GET {url} took {duration_ms}ms, exceeding the 3000ms threshold.",
                                "affected_url": effective_url,
                                "element_selector": None,
                                "confidence": 95.0,
                                "probable_cause": "Uncached query, heavy server rendering, or upstream latency.",
                                "impact": "Degraded user experience and slower page interactions.",
                                "recommended_solution": "Profile endpoint latency and enable caching or compression.",
                            }
                        )

                # 2. HTML analysis (functional source checks + security source checks)
                analyzer: PageAnalyzer | None = None
                if is_html:
                    analyzer = PageAnalyzer(effective_url)
                    try:
                        analyzer.feed(response.text)
                    except Exception:
                        pass
                    page_title = analyzer.title_text.strip() or None
                    _, source_findings = analyze_source(
                        source_path=PurePosixPath(urlparse(effective_url).path).name
                        or "index.html",
                        content=response.text,
                        page_url=effective_url,
                        testing_modules=testing_modules,
                    )
                    pending_findings.extend(source_findings)
                    pending_findings.extend(
                        await _analyze_linked_assets(
                            client,
                            analyzer,
                            testing_modules=testing_modules,
                        )
                    )
                    if depth < crawl_depth:
                        for link in sorted(analyzer.internal_links):
                            if link not in discovered:
                                discovered.add(link)
                                queue.append((link, depth + 1))
                elif run_security and PurePosixPath(urlparse(effective_url).path).suffix.lower() in {
                    ".js", ".mjs", ".css", ".json",
                }:
                    _, asset_findings = analyze_source(
                        source_path=PurePosixPath(urlparse(effective_url).path).name or "asset",
                        content=response.text,
                        page_url=effective_url,
                        testing_modules=testing_modules,
                    )
                    pending_findings.extend(asset_findings)

                # 3. Built-in passive security checks (used whenever ZAP is not configured)
                if run_security and not use_zap:
                    pending_findings.extend(
                        analyze_response_passive_security(
                            page_url=effective_url,
                            headers=response.headers,
                            set_cookie_headers=response.headers.get_list("set-cookie"),
                            html_body=effective_html,
                            content_type=content_type,
                        )
                    )

                pending_findings = _dedupe_findings(pending_findings, effective_url)

                page_data = {
                    "page_url": url,
                    "page_title": page_title,
                    "http_status": response.status_code,
                    "status": "tested",
                    "load_time_ms": duration_ms,
                    "issues_count": len(pending_findings),
                    "tested_at": now,
                }
                page, saved = await _save_page_and_findings(scan_id, page_data, pending_findings)
                page_id_by_url[url] = page["id"]
                page_id_by_url[effective_url] = page["id"]
                total_issues += len(saved)
                _publish_findings(scan_id, saved)

                progress = min(95, max(10, int((pages_tested / max(1, page_limit)) * 100)))
                await _update_scan(
                    scan_id,
                    progress=progress,
                    pages_tested=pages_tested,
                    pages_discovered=len(discovered),
                    pages_skipped=max(0, len(discovered) - pages_tested - len(queue)),
                    total_issues=total_issues,
                )
                scan_event_bus.publish(
                    scan_id,
                    "scan_progress",
                    {
                        "progress": progress,
                        "pages_tested": pages_tested,
                        "pages_discovered": len(discovered),
                        "pages_skipped": max(0, len(discovered) - pages_tested - len(queue)),
                        "total_issues": total_issues,
                        "message": f"Completed audit for {effective_url}",
                    },
                )

        # Optional OWASP ZAP passive security audit (Spider + Passive Alerts)
        if use_zap:
            async def _emit_zap_status(stage: str, message: str) -> None:
                scan_event_bus.publish(
                    scan_id,
                    "scan_status",
                    {
                        "stage": stage,
                        "page_url": start_url,
                        "message": message,
                    },
                )

            async def _check_zap_cancelled() -> bool:
                return await _get_scan_status(scan_id) == "cancelled"

            await _update_scan(scan_id, progress=95)
            try:
                await _emit_zap_status(
                    "zap_starting",
                    "Running optional OWASP ZAP passive security scan...",
                )
                zap_findings = await run_zap_passive_scan(
                    start_url,
                    settings=zap_settings,
                    on_status=_emit_zap_status,
                    is_cancelled=_check_zap_cancelled,
                )
                fallback_page_id = page_id_by_url.get(start_url) or next(
                    iter(page_id_by_url.values()), None
                )
                for z_item in zap_findings:
                    z_url = str(z_item.get("affected_url") or start_url)
                    z_page_id = page_id_by_url.get(z_url) or fallback_page_id
                    if z_page_id is None:
                        continue
                    saved_finding = await _save_standalone_finding(
                        scan_id,
                        z_page_id,
                        z_item,
                        start_url,
                    )
                    total_issues += 1
                    _publish_findings(scan_id, [saved_finding])
            except ZapIntegrationError as zap_exc:
                scan_event_bus.publish(
                    scan_id,
                    "scan_status",
                    {
                        "stage": "zap_warning",
                        "page_url": start_url,
                        "message": f"OWASP ZAP passive scan skipped: {zap_exc}",
                    },
                )

        if await _get_scan_status(scan_id) == "cancelled":
            await _update_scan(scan_id, completed_at=_utcnow())
            scan_event_bus.publish(
                scan_id,
                "scan_cancelled",
                {"scan_id": scan_id, "message": "Scan cancelled."},
            )
            return

        # Record any remaining queued URLs beyond page_limit as skipped
        skipped_count = 0
        while queue:
            skipped_url, _ = queue.popleft()
            if skipped_url in visited:
                continue
            skipped_count += 1
            await _save_page_and_findings(
                scan_id,
                {
                    "page_url": skipped_url,
                    "page_title": None,
                    "http_status": None,
                    "status": "skipped",
                    "load_time_ms": None,
                    "issues_count": 0,
                    "tested_at": None,
                },
                [],
            )

        completed_at = _utcnow()
        await _update_scan(
            scan_id,
            status="completed",
            progress=100,
            pages_tested=pages_tested,
            pages_discovered=len(discovered),
            pages_skipped=skipped_count,
            total_issues=total_issues,
            completed_at=completed_at,
        )
        scan_event_bus.publish(
            scan_id,
            "scan_completed",
            {
                "scan_id": scan_id,
                "status": "completed",
                "progress": 100,
                "pages_tested": pages_tested,
                "pages_discovered": len(discovered),
                "pages_skipped": skipped_count,
                "total_issues": total_issues,
            },
        )
    except Exception as exc:
        err_msg = _format_scan_failure_message(exc)
        scan_event_bus.publish(
            scan_id,
            "scan_failed",
            {"scan_id": scan_id, "status": "failed", "error_message": err_msg},
        )
        try:
            await _update_scan(
                scan_id,
                status="failed",
                error_message=err_msg,
                completed_at=_utcnow(),
            )
        except Exception:
            pass


async def run_upload_scan_job(
    scan_id: int,
    archive_bytes: bytes,
    source_name: str,
    testing_modules: dict[str, bool],
) -> None:
    try:
        entries = source_entries(archive_bytes)
        started_at = _utcnow()
        await _update_scan(
            scan_id,
            status="running",
            progress=5,
            started_at=started_at,
            pages_discovered=len(entries),
        )
        scan_event_bus.publish(
            scan_id,
            "scan_started",
            {
                "scan_id": scan_id,
                "source_name": source_name,
                "progress": 5,
                "pages_discovered": len(entries),
                "testing_modules": testing_modules,
            },
        )

        total_issues = 0
        with zipfile.ZipFile(io.BytesIO(archive_bytes)) as archive:
            for index, info in enumerate(entries, start=1):
                current_status = await _get_scan_status(scan_id)
                if current_status == "cancelled":
                    await _update_scan(scan_id, completed_at=_utcnow())
                    scan_event_bus.publish(
                        scan_id,
                        "scan_cancelled",
                        {"scan_id": scan_id, "message": "Source scan cancelled."},
                    )
                    return

                source_path = info.filename.replace("\\", "/")
                raw_content = archive.read(info)
                content = raw_content.decode("utf-8-sig", errors="replace")
                encoded_path = quote(source_path, safe="/")
                page_url = (
                    f"https://source.local/{quote(source_name, safe='')}/{encoded_path}"
                )

                page_title, findings = analyze_source(
                    source_path=source_path,
                    content=content,
                    page_url=page_url,
                    testing_modules=testing_modules,
                )
                findings = _dedupe_findings(findings, page_url)

                scan_event_bus.publish(
                    scan_id,
                    "scan_status",
                    {
                        "stage": "analyzing_source",
                        "page_url": page_url,
                        "message": f"Analyzing {source_path}",
                    },
                )
                page_data = {
                    "page_url": page_url,
                    "page_title": page_title,
                    "http_status": None,
                    "status": "tested",
                    "load_time_ms": None,
                    "issues_count": len(findings),
                    "tested_at": _utcnow(),
                }
                _, saved = await _save_page_and_findings(scan_id, page_data, findings)
                total_issues += len(saved)
                _publish_findings(scan_id, saved)

                progress = min(95, max(10, int(index / max(1, len(entries)) * 100)))
                await _update_scan(
                    scan_id,
                    progress=progress,
                    pages_tested=index,
                    pages_discovered=len(entries),
                    pages_skipped=0,
                    total_issues=total_issues,
                )
                scan_event_bus.publish(
                    scan_id,
                    "scan_progress",
                    {
                        "progress": progress,
                        "pages_tested": index,
                        "pages_discovered": len(entries),
                        "pages_skipped": 0,
                        "total_issues": total_issues,
                        "message": f"Completed source analysis for {source_path}",
                    },
                )

        if await _get_scan_status(scan_id) == "cancelled":
            await _update_scan(scan_id, completed_at=_utcnow())
            scan_event_bus.publish(
                scan_id,
                "scan_cancelled",
                {"scan_id": scan_id, "message": "Source scan cancelled."},
            )
            return

        completed_at = _utcnow()
        await _update_scan(
            scan_id,
            status="completed",
            progress=100,
            pages_tested=len(entries),
            pages_discovered=len(entries),
            pages_skipped=0,
            total_issues=total_issues,
            completed_at=completed_at,
        )
        scan_event_bus.publish(
            scan_id,
            "scan_completed",
            {
                "scan_id": scan_id,
                "status": "completed",
                "progress": 100,
                "pages_tested": len(entries),
                "pages_discovered": len(entries),
                "pages_skipped": 0,
                "total_issues": total_issues,
            },
        )
    except Exception as exc:
        err_msg = _format_scan_failure_message(exc)
        scan_event_bus.publish(
            scan_id,
            "scan_failed",
            {"scan_id": scan_id, "status": "failed", "error_message": err_msg},
        )
        try:
            await _update_scan(
                scan_id,
                status="failed",
                error_message=err_msg,
                completed_at=_utcnow(),
            )
        except Exception:
            pass


def schedule_scan_task(scan_id: int, coro: Awaitable[Any]) -> asyncio.Task[Any]:
    task = asyncio.create_task(coro)
    _ACTIVE_TASKS[scan_id] = task

    def _cleanup(_: asyncio.Task[Any]) -> None:
        _ACTIVE_TASKS.pop(scan_id, None)

    task.add_done_callback(_cleanup)
    return task


def active_task_for(scan_id: int) -> asyncio.Task[Any] | None:
    task = _ACTIVE_TASKS.get(scan_id)
    if task is not None and not task.done():
        return task
    return None
