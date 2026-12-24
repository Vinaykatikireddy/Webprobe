"""API routes for website and uploaded-source security/functional scans."""

from __future__ import annotations

import asyncio
import html as html_lib
import io
import json
import zipfile
from contextlib import suppress
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from typing import Any, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Response, UploadFile
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from core import security
from database import SessionLocal, get_db
from models import base
from scan_events import scan_event_bus
from schemas import web_scan as web_scan_schemas
from services import web_scan_store as store
from services.web_scanner import (
    MAX_ARCHIVE_BYTES,
    active_task_for,
    is_supported_upload_filename,
    run_upload_scan_job,
    run_website_scan_job,
    schedule_scan_task,
    upload_archive_extension,
    validate_scan_target_url,
    validate_source_archive,
)

router = APIRouter()

TERMINAL_STATUSES = {"completed", "failed", "cancelled"}
_SEVERITY_ORDER = {"critical": 0, "high": 1, "medium": 2, "low": 3, "info": 4}


def _owned_scan(db: Session, scan_id: int, user: base.User) -> base.WebScan:
    scan = store.get_web_scan(db, scan_id, user_id=user.id)
    if not scan:
        raise HTTPException(status_code=404, detail="Scan not found")
    return scan


def _parse_testing_modules(security_enabled: bool, functional_enabled: bool) -> dict[str, bool]:
    modules = {
        "security": bool(security_enabled),
        "functional": bool(functional_enabled),
    }
    if not any(modules.values()):
        raise HTTPException(
            status_code=400,
            detail="Select at least one testing module (security or functional).",
        )
    return modules


async def _read_upload_limited(upload: UploadFile, limit: int) -> bytes:
    chunks: list[bytes] = []
    total = 0
    while True:
        chunk = await upload.read(1024 * 1024)
        if not chunk:
            break
        total += len(chunk)
        if total > limit:
            raise HTTPException(
                status_code=413,
                detail="The uploaded file exceeds the 50 MB upload limit.",
            )
        chunks.append(chunk)
    return b"".join(chunks)


def _wrap_single_file_as_zip(filename: str, raw_bytes: bytes) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(filename, raw_bytes)
    return buffer.getvalue()


@router.post("/web-scans")
async def create_website_scan(
    payload: web_scan_schemas.WebScanCreate,
    current_user: base.User = Depends(security.get_current_active_user),
    db: Session = Depends(get_db),
):
    if not payload.authorized:
        raise HTTPException(
            status_code=400,
            detail="You must confirm you are authorized to test this website.",
        )
    modules = _parse_testing_modules(
        payload.testing_modules.security,
        payload.testing_modules.functional,
    )
    try:
        normalized_url = validate_scan_target_url(payload.website_url)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    scan = store.create_web_scan(
        db,
        user_id=current_user.id,
        target_type="website",
        target_url=normalized_url,
        source_name=None,
        testing_modules=modules,
        scan_config={
            "page_limit": payload.page_limit,
            "crawl_depth": payload.crawl_depth,
        },
    )
    schedule_scan_task(
        scan.id,
        run_website_scan_job(
            scan.id,
            normalized_url,
            payload.page_limit,
            payload.crawl_depth,
            modules,
        ),
    )
    return store.serialize_web_scan(scan)


@router.post("/web-scans/upload")
async def create_upload_scan(
    file: UploadFile = File(...),
    authorized: bool = Form(default=False),
    page_limit: int = Form(default=25, ge=1, le=100),
    crawl_depth: int = Form(default=2, ge=0, le=5),
    security_enabled: bool = Form(default=True),
    functional_enabled: bool = Form(default=True),
    current_user: base.User = Depends(security.get_current_active_user),
    db: Session = Depends(get_db),
):
    if not authorized:
        raise HTTPException(
            status_code=400,
            detail="You must confirm you are authorized to test this source code.",
        )
    modules = _parse_testing_modules(security_enabled, functional_enabled)

    raw_filename = (file.filename or "").replace("\\", "/")
    safe_name = Path(raw_filename).name
    if not safe_name:
        raise HTTPException(status_code=400, detail="An upload filename is required.")
    if not is_supported_upload_filename(safe_name):
        raise HTTPException(status_code=400, detail="Executable uploads are not supported.")

    raw_bytes = await _read_upload_limited(file, MAX_ARCHIVE_BYTES)
    if not raw_bytes:
        raise HTTPException(status_code=400, detail="The uploaded file is empty.")

    if upload_archive_extension(safe_name) == ".zip":
        archive_bytes = raw_bytes
    else:
        archive_bytes = _wrap_single_file_as_zip(safe_name, raw_bytes)

    try:
        validate_source_archive(archive_bytes)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    scan = store.create_web_scan(
        db,
        user_id=current_user.id,
        target_type="upload",
        target_url=None,
        source_name=safe_name,
        testing_modules=modules,
        scan_config={
            "page_limit": page_limit,
            "crawl_depth": crawl_depth,
            "archive_name": safe_name,
        },
    )
    schedule_scan_task(
        scan.id,
        run_upload_scan_job(scan.id, archive_bytes, safe_name, modules),
    )
    return store.serialize_web_scan(scan)


@router.get("/web-scans")
def list_web_scans(
    status: Optional[str] = Query(default=None),
    limit: int = Query(default=100, ge=1, le=250),
    current_user: base.User = Depends(security.get_current_active_user),
    db: Session = Depends(get_db),
):
    scans = store.list_web_scans(db, current_user.id, limit=limit)
    if status:
        scans = [scan for scan in scans if scan.status == status]
    return [store.serialize_web_scan(scan) for scan in scans]


@router.get("/web-scans/{scan_id}")
def get_web_scan(
    scan_id: int,
    current_user: base.User = Depends(security.get_current_active_user),
    db: Session = Depends(get_db),
):
    scan = _owned_scan(db, scan_id, current_user)
    return store.serialize_web_scan(scan)


@router.get("/web-scans/{scan_id}/pages")
def get_web_scan_pages(
    scan_id: int,
    current_user: base.User = Depends(security.get_current_active_user),
    db: Session = Depends(get_db),
):
    _owned_scan(db, scan_id, current_user)
    pages = store.list_web_scan_pages(db, scan_id)
    return [store.serialize_web_page(page) for page in pages]


@router.get("/web-scans/{scan_id}/findings")
def get_web_scan_findings(
    scan_id: int,
    category: Optional[str] = Query(default=None),
    severity: Optional[str] = Query(default=None),
    current_user: base.User = Depends(security.get_current_active_user),
    db: Session = Depends(get_db),
):
    _owned_scan(db, scan_id, current_user)
    findings = store.list_web_scan_findings(db, scan_id)
    if category:
        findings = [item for item in findings if item.category == category]
    if severity:
        findings = [item for item in findings if item.severity == severity]
    return [store.serialize_web_finding(item) for item in findings]


@router.post("/web-scans/{scan_id}/cancel")
async def cancel_web_scan(
    scan_id: int,
    current_user: base.User = Depends(security.get_current_active_user),
    db: Session = Depends(get_db),
):
    scan = _owned_scan(db, scan_id, current_user)
    if scan.status in TERMINAL_STATUSES:
        return store.serialize_web_scan(scan)

    updated = store.update_web_scan(
        db,
        scan_id,
        {"status": "cancelled", "completed_at": datetime.now(timezone.utc)},
    )
    scan_event_bus.publish(
        str(scan_id),
        "scan_cancelled",
        {"scan_id": scan_id, "message": "Scan cancelled by user."},
    )
    return store.serialize_web_scan(updated or scan)


@router.delete("/web-scans/{scan_id}")
async def delete_web_scan(
    scan_id: int,
    current_user: base.User = Depends(security.get_current_active_user),
    db: Session = Depends(get_db),
):
    scan = _owned_scan(db, scan_id, current_user)
    task = active_task_for(scan_id)
    if task is not None:
        task.cancel()
        with suppress(asyncio.CancelledError, Exception):
            await task
        db.expire_all()
        scan = _owned_scan(db, scan_id, current_user)
    store.delete_web_scan(db, scan)
    scan_event_bus.clear_scan(str(scan_id))
    return {"message": "Scan deleted", "id": scan_id}


@router.get("/web-scans/{scan_id}/events")
async def stream_web_scan_events(
    scan_id: int,
    current_user: base.User = Depends(security.get_current_active_user),
    db: Session = Depends(get_db),
):
    scan = _owned_scan(db, scan_id, current_user)
    channel_id = str(scan_id)
    snapshot, queue, is_terminal, unsubscribe = scan_event_bus.subscribe(channel_id)

    def _format_sse(event: dict[str, Any]) -> str:
        return (
            f"id: {event.get('id', '')}\n"
            f"event: {event.get('type', 'message')}\n"
            f"data: {json.dumps(event)}\n\n"
        )

    terminal_event_map = {
        "completed": "scan_completed",
        "failed": "scan_failed",
        "cancelled": "scan_cancelled",
    }

    async def event_stream():
        try:
            if snapshot:
                for event in snapshot:
                    yield _format_sse(event)
                if is_terminal:
                    return

            if not snapshot and scan.status in terminal_event_map:
                yield _format_sse(
                    {
                        "id": 0,
                        "type": terminal_event_map[scan.status],
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                        "data": {
                            "scan_id": scan_id,
                            "status": scan.status,
                            "error_message": scan.error_message,
                        },
                    }
                )
                return

            while True:
                try:
                    event = await asyncio.wait_for(queue.get(), timeout=15.0)
                except asyncio.TimeoutError:
                    yield ": keep-alive\n\n"
                    db_check = SessionLocal()
                    try:
                        row = store.get_web_scan(db_check, scan_id)
                        if row is None or row.status in TERMINAL_STATUSES:
                            break
                    finally:
                        db_check.close()
                    continue
                yield _format_sse(event)
                if event.get("type") in {"scan_completed", "scan_failed", "scan_cancelled"}:
                    break
        finally:
            unsubscribe()

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


def _download_headers(scan_id: int, extension: str) -> dict[str, str]:
    return {
        "Content-Disposition": (
            f'attachment; filename="webprobe-scan-{scan_id}.{extension}"'
        )
    }


def _render_markdown_parts(scan_dict: dict[str, Any], findings: list[dict[str, Any]]) -> str:
    lines: list[str] = []
    title_target = scan_dict.get("target_url") or scan_dict.get("source_name") or f"Scan #{scan_dict['id']}"
    lines.append(f"# Webprobe ai Scan Report — {title_target}")
    lines.append("")
    lines.append(f"- **Scan ID:** {scan_dict['id']}")
    lines.append(f"- **Target type:** {scan_dict['target_type']}")
    lines.append(f"- **Status:** {scan_dict['status']}")
    lines.append(f"- **Pages/files tested:** {scan_dict.get('pages_tested', 0)}")
    lines.append(f"- **Findings:** {scan_dict.get('total_issues', 0)}")
    lines.append(f"- **Created:** {scan_dict.get('created_at') or ''}")
    if scan_dict.get("completed_at"):
        lines.append(f"- **Completed:** {scan_dict['completed_at']}")
    modules = scan_dict.get("testing_modules") or {}
    enabled = [name for name, value in modules.items() if value]
    lines.append(f"- **Enabled modules:** {', '.join(enabled) or 'none'}")
    lines.append("")

    for category in ("security", "functional"):
        category_findings = sorted(
            [f for f in findings if f.get("category") == category],
            key=lambda f: (_SEVERITY_ORDER.get(str(f.get("severity")), 9), f.get("id", 0)),
        )
        lines.append(f"## {category.capitalize()} findings ({len(category_findings)})")
        lines.append("")
        if not category_findings:
            lines.append("No issues detected in this category.")
            lines.append("")
            continue
        for finding in category_findings:
            lines.append(
                f"### [{str(finding.get('severity', 'info')).upper()}] {finding.get('title')}"
            )
            lines.append("")
            lines.append(f"- **Affected URL:** {finding.get('affected_url') or 'N/A'}")
            if finding.get("element_selector"):
                lines.append(f"- **Element:** `{finding['element_selector']}`")
            lines.append(f"- **Confidence:** {finding.get('confidence')}")
            lines.append("")
            lines.append(str(finding.get("description") or ""))
            lines.append("")
            for label, key in (
                ("Probable cause", "probable_cause"),
                ("Impact", "impact"),
                ("Recommended solution", "recommended_solution"),
            ):
                value = finding.get(key)
                if value:
                    lines.append(f"**{label}:** {value}")
                    lines.append("")
    return "\n".join(lines)


def _render_html_report(scan_dict: dict[str, Any], findings: list[dict[str, Any]]) -> str:
    esc = html_lib.escape
    title_target = scan_dict.get("target_url") or scan_dict.get("source_name") or f"Scan #{scan_dict['id']}"
    sections: list[str] = []
    for category in ("security", "functional"):
        category_findings = sorted(
            [f for f in findings if f.get("category") == category],
            key=lambda f: (_SEVERITY_ORDER.get(str(f.get("severity")), 9), f.get("id", 0)),
        )
        cards: list[str] = []
        if not category_findings:
            cards.append("<p class='muted'>No issues detected in this category.</p>")
        for finding in category_findings:
            severity = str(finding.get("severity", "info")).lower()
            cards.append(
                f"""
                <article class="finding {esc(severity)}">
                  <div class="finding-head">
                    <span class="sev {esc(severity)}">{esc(severity.upper())}</span>
                    <h3>{esc(str(finding.get('title') or 'Finding'))}</h3>
                  </div>
                  <p class="meta">URL: {esc(str(finding.get('affected_url') or 'N/A'))}</p>
                  <p>{esc(str(finding.get('description') or ''))}</p>
                  {f"<p><strong>Probable cause:</strong> {esc(str(finding.get('probable_cause')))}</p>" if finding.get("probable_cause") else ""}
                  {f"<p><strong>Impact:</strong> {esc(str(finding.get('impact')))}</p>" if finding.get("impact") else ""}
                  {f"<p><strong>Recommended solution:</strong> {esc(str(finding.get('recommended_solution')))}</p>" if finding.get("recommended_solution") else ""}
                </article>
                """
            )
        sections.append(
            f"<section><h2>{esc(category.capitalize())} findings ({len(category_findings)})</h2>{''.join(cards)}</section>"
        )

    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Webprobe ai Scan Report #{scan_dict['id']}</title>
  <style>
    body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif; margin: 0; background: #f5f8f9; color: #172522; }}
    main {{ max-width: 960px; margin: 0 auto; padding: 32px 20px 64px; }}
    header {{ background: #ffffff; border: 1px solid #dbe7e4; border-radius: 16px; padding: 24px; margin-bottom: 24px; }}
    h1 {{ margin: 0 0 8px; font-size: 26px; }}
    h2 {{ margin: 28px 0 12px; font-size: 20px; }}
    h3 {{ margin: 0; font-size: 16px; }}
    .summary {{ display: flex; flex-wrap: wrap; gap: 12px 24px; margin-top: 14px; color: #52635f; font-size: 14px; }}
    .finding {{ background: #fff; border: 1px solid #dbe7e4; border-left: 5px solid #8ba3a0; border-radius: 12px; padding: 16px; margin-bottom: 12px; }}
    .finding.critical {{ border-left-color: #9f1239; }}
    .finding.high {{ border-left-color: #dc2626; }}
    .finding.medium {{ border-left-color: #d97706; }}
    .finding.low {{ border-left-color: #2563eb; }}
    .finding-head {{ display: flex; align-items: center; gap: 10px; margin-bottom: 8px; }}
    .sev {{ font-size: 11px; font-weight: 700; padding: 3px 8px; border-radius: 999px; background: #e5efec; }}
    .sev.critical, .sev.high {{ background: #fee2e2; color: #991b1b; }}
    .sev.medium {{ background: #fef3c7; color: #92400e; }}
    .sev.low {{ background: #dbeafe; color: #1e40af; }}
    .meta, .muted {{ color: #61736f; font-size: 13px; }}
    p {{ line-height: 1.55; font-size: 14px; }}
  </style>
</head>
<body>
  <main>
    <header>
      <h1>Webprobe ai Scan Report</h1>
      <p>{esc(str(title_target))}</p>
      <div class="summary">
        <span>Scan #{scan_dict['id']}</span>
        <span>Type: {esc(str(scan_dict['target_type']))}</span>
        <span>Status: {esc(str(scan_dict['status']))}</span>
        <span>Pages tested: {scan_dict.get('pages_tested', 0)}</span>
        <span>Findings: {scan_dict.get('total_issues', 0)}</span>
        <span>Created: {esc(str(scan_dict.get('created_at') or ''))}</span>
      </div>
    </header>
    {''.join(sections)}
  </main>
</body>
</html>"""


@router.get("/web-scans/{scan_id}/report")
def download_web_scan_report(
    scan_id: int,
    format: str = Query(default="html"),
    current_user: base.User = Depends(security.get_current_active_user),
    db: Session = Depends(get_db),
):
    scan = _owned_scan(db, scan_id, current_user)
    scan_dict = store.serialize_web_scan(scan)
    findings = [store.serialize_web_finding(item) for item in store.list_web_scan_findings(db, scan_id)]

    normalized = (format or "html").lower()
    if normalized == "md":
        normalized = "markdown"
    if normalized == "json":
        body = json.dumps(
            {"scan": scan_dict, "findings": findings}, indent=2, default=str
        )
        return Response(
            content=body,
            media_type="application/json",
            headers=_download_headers(scan_id, "json"),
        )
    if normalized == "markdown":
        return Response(
            content=_render_markdown_parts(scan_dict, findings),
            media_type="text/markdown; charset=utf-8",
            headers=_download_headers(scan_id, "md"),
        )
    if normalized == "html":
        return Response(
            content=_render_html_report(scan_dict, findings),
            media_type="text/html; charset=utf-8",
            headers=_download_headers(scan_id, "html"),
        )
    raise HTTPException(
        status_code=400,
        detail="Invalid format. Valid formats: html, markdown, json",
    )
