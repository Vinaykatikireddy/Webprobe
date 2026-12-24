from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from database import get_db
from models import base
from schemas import scan as scan_schemas
from core import security
from services import web_scan_store as web_store

router = APIRouter()

@router.get("/dashboard", response_model=dict)
def get_dashboard(current_user: base.User = Depends(security.get_current_active_user), db: Session = Depends(get_db)):
    # Get user statistics
    total_scans = db.query(base.Scan).filter(base.Scan.user_id == current_user.id).count()
    completed_scans = db.query(base.Scan).filter(
        base.Scan.user_id == current_user.id,
        base.Scan.status == "completed"
    ).count()
    completed_labs = db.query(base.LabCompletion).filter(
        base.LabCompletion.user_id == current_user.id
    ).count()

    # Get active labs (all external labs are active)
    active_labs = db.query(base.Lab).all()

    # Get recent scans
    recent_scans = db.query(base.Scan).filter(
        base.Scan.user_id == current_user.id
    ).order_by(base.Scan.created_at.desc()).limit(5).all()

    # Get AI reports
    recent_reports = db.query(base.Report).join(base.Scan).filter(
        base.Scan.user_id == current_user.id
    ).order_by(base.Report.generated_at.desc()).limit(5).all()

    # Website/source scans (security + functional testing)
    total_web_scans = db.query(base.WebScan).filter(
        base.WebScan.user_id == current_user.id
    ).count()
    completed_web_scans = db.query(base.WebScan).filter(
        base.WebScan.user_id == current_user.id,
        base.WebScan.status == "completed",
    ).count()
    web_findings_count = db.query(base.WebFinding).join(
        base.WebScan, base.WebFinding.scan_id == base.WebScan.id
    ).filter(base.WebScan.user_id == current_user.id).count()
    recent_web_scans = db.query(base.WebScan).filter(
        base.WebScan.user_id == current_user.id
    ).order_by(base.WebScan.created_at.desc(), base.WebScan.id.desc()).limit(5).all()

    return {
        "user_id": current_user.id,
        "username": current_user.username,
        "total_scans": total_scans,
        "completed_scans": completed_scans,
        "completed_labs": completed_labs,
        "active_labs": len(active_labs),
        "total_web_scans": total_web_scans,
        "completed_web_scans": completed_web_scans,
        "web_findings_count": web_findings_count,
        "recent_web_scans": [web_store.serialize_web_scan(scan) for scan in recent_web_scans],
        "recent_scans": [
            {
                "id": scan.id,
                "lab_id": scan.lab_id,
                "lab_name": scan.lab.name,
                "attack_type": scan.attack_type,
                "status": scan.status,
                "created_at": scan.created_at.isoformat()
            } for scan in recent_scans
        ],
        "recent_reports": [
            {
                "id": report.id,
                "scan_id": report.scan_id,
                "format": report.format,
                "generated_at": report.generated_at.isoformat(),
                "status": report.status
            } for report in recent_reports
        ]
    }


@router.get("/scans/history", response_model=list[scan_schemas.ScanOut])
def get_scan_history(current_user: base.User = Depends(security.get_current_active_user), db: Session = Depends(get_db)):
    scans = db.query(base.Scan).filter(base.Scan.user_id == current_user.id).order_by(base.Scan.created_at.desc()).all()
    return scans
