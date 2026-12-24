"""Persistence helpers for website/source security & functional scans."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from sqlalchemy.orm import Session

from database import SessionLocal
from models import base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _iso(value: datetime | None) -> str | None:
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.isoformat()


def _loads(value: str | None, default: Any) -> Any:
    if not value:
        return default
    try:
        return json.loads(value)
    except (TypeError, ValueError):
        return default


def serialize_web_scan(scan: base.WebScan) -> dict[str, Any]:
    config = _loads(scan.scan_config, {})
    if isinstance(config, dict):
        config.pop("archive_bytes", None)
    return {
        "id": scan.id,
        "user_id": scan.user_id,
        "target_type": scan.target_type,
        "target_url": scan.target_url,
        "source_name": scan.source_name,
        "status": scan.status,
        "progress": scan.progress or 0,
        "testing_modules": _loads(
            scan.testing_modules, {"security": True, "functional": True}
        ),
        "scan_config": config if isinstance(config, dict) else {},
        "pages_discovered": scan.pages_discovered or 0,
        "pages_tested": scan.pages_tested or 0,
        "pages_skipped": scan.pages_skipped or 0,
        "total_issues": scan.total_issues or 0,
        "error_message": scan.error_message,
        "started_at": _iso(scan.started_at),
        "completed_at": _iso(scan.completed_at),
        "created_at": _iso(scan.created_at),
    }


def serialize_web_page(page: base.WebScanPage) -> dict[str, Any]:
    return {
        "id": page.id,
        "scan_id": page.scan_id,
        "page_url": page.page_url,
        "page_title": page.page_title,
        "http_status": page.http_status,
        "status": page.status,
        "load_time_ms": page.load_time_ms,
        "issues_count": page.issues_count or 0,
        "tested_at": _iso(page.tested_at),
        "created_at": _iso(page.created_at),
    }


def serialize_web_finding(finding: base.WebFinding) -> dict[str, Any]:
    return {
        "id": finding.id,
        "scan_id": finding.scan_id,
        "page_id": finding.page_id,
        "category": finding.category,
        "severity": finding.severity,
        "title": finding.title,
        "description": finding.description,
        "affected_url": finding.affected_url,
        "element_selector": finding.element_selector,
        "confidence": finding.confidence,
        "detection_source": finding.detection_source or "deterministic",
        "probable_cause": finding.probable_cause,
        "impact": finding.impact,
        "recommended_solution": finding.recommended_solution,
        "suggested_repair": finding.suggested_repair,
        "evidence": _loads(finding.evidence, None),
        "status": finding.status or "open",
        "created_at": _iso(finding.created_at),
    }


def create_web_scan(
    db: Session,
    *,
    user_id: int,
    target_type: str,
    target_url: str | None,
    source_name: str | None,
    testing_modules: dict[str, bool],
    scan_config: dict[str, Any],
) -> base.WebScan:
    scan = base.WebScan(
        user_id=user_id,
        target_type=target_type,
        target_url=target_url,
        source_name=source_name,
        status="queued",
        progress=0,
        testing_modules=json.dumps(testing_modules),
        scan_config=json.dumps(scan_config),
        pages_discovered=0,
        pages_tested=0,
        pages_skipped=0,
        total_issues=0,
    )
    db.add(scan)
    db.commit()
    db.refresh(scan)
    return scan


def get_web_scan(db: Session, scan_id: int, user_id: int | None = None) -> base.WebScan | None:
    query = db.query(base.WebScan).filter(base.WebScan.id == scan_id)
    if user_id is not None:
        query = query.filter(base.WebScan.user_id == user_id)
    return query.first()


def list_web_scans(db: Session, user_id: int, limit: int = 100) -> list[base.WebScan]:
    return (
        db.query(base.WebScan)
        .filter(base.WebScan.user_id == user_id)
        .order_by(base.WebScan.created_at.desc(), base.WebScan.id.desc())
        .limit(limit)
        .all()
    )


def update_web_scan(db: Session, scan_id: int, updates: dict[str, Any]) -> base.WebScan | None:
    scan = db.query(base.WebScan).filter(base.WebScan.id == scan_id).first()
    if not scan:
        return None
    for key, value in updates.items():
        if key == "testing_modules" and isinstance(value, dict):
            value = json.dumps(value)
        elif key == "scan_config" and isinstance(value, dict):
            value = json.dumps(value)
        if hasattr(scan, key) and key not in {"id", "user_id"}:
            setattr(scan, key, value)
    db.commit()
    db.refresh(scan)
    return scan


def delete_web_scan(db: Session, scan: base.WebScan) -> None:
    db.delete(scan)
    db.commit()


def upsert_web_scan_page(
    db: Session,
    *,
    scan_id: int,
    page_url: str,
    page_title: str | None,
    http_status: int | None,
    status: str,
    load_time_ms: int | None,
    issues_count: int,
    tested_at: datetime | None,
) -> base.WebScanPage:
    page = (
        db.query(base.WebScanPage)
        .filter(base.WebScanPage.scan_id == scan_id, base.WebScanPage.page_url == page_url)
        .first()
    )
    if page is None:
        page = base.WebScanPage(scan_id=scan_id, page_url=page_url)
        db.add(page)
    page.page_title = page_title
    page.http_status = http_status
    page.status = status
    page.load_time_ms = load_time_ms
    page.issues_count = issues_count
    page.tested_at = tested_at
    db.commit()
    db.refresh(page)
    return page


def insert_web_finding(
    db: Session,
    *,
    scan_id: int,
    page_id: int | None,
    category: str,
    severity: str,
    title: str,
    description: str,
    affected_url: str | None,
    element_selector: str | None = None,
    confidence: float | None = None,
    detection_source: str | None = "deterministic",
    probable_cause: str | None = None,
    impact: str | None = None,
    recommended_solution: str | None = None,
    suggested_repair: str | None = None,
    evidence: dict[str, Any] | None = None,
) -> base.WebFinding:
    finding = base.WebFinding(
        scan_id=scan_id,
        page_id=page_id,
        category=category,
        severity=severity,
        title=title,
        description=description,
        affected_url=affected_url,
        element_selector=element_selector,
        confidence=confidence,
        detection_source=detection_source,
        probable_cause=probable_cause,
        impact=impact,
        recommended_solution=recommended_solution,
        suggested_repair=suggested_repair,
        evidence=json.dumps(evidence) if isinstance(evidence, dict) else None,
    )
    db.add(finding)
    db.commit()
    db.refresh(finding)
    return finding


def list_web_scan_pages(db: Session, scan_id: int) -> list[base.WebScanPage]:
    return (
        db.query(base.WebScanPage)
        .filter(base.WebScanPage.scan_id == scan_id)
        .order_by(base.WebScanPage.id.asc())
        .all()
    )


def list_web_scan_findings(db: Session, scan_id: int) -> list[base.WebFinding]:
    return (
        db.query(base.WebFinding)
        .filter(base.WebFinding.scan_id == scan_id)
        .order_by(base.WebFinding.id.asc())
        .all()
    )


def get_web_scan_for_worker(scan_id: int) -> base.WebScan | None:
    db = SessionLocal()
    try:
        return get_web_scan(db, scan_id)
    finally:
        db.close()
