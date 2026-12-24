from sqlalchemy import Column, Integer, Float, String, DateTime, ForeignKey, Text, Boolean, UniqueConstraint
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from sqlalchemy.ext.declarative import declarative_base

# Initialize the Base class
Base = declarative_base()

class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(50), unique=True, index=True, nullable=False)
    email = Column(String(100), unique=True, index=True, nullable=False)
    password_hash = Column(String(255), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), nullable=False, default=func.now(), onupdate=func.now(), server_default=func.now())

    # Relationships
    scans = relationship("Scan", back_populates="user")
    reports = relationship("Report", back_populates="user")
    lab_completions = relationship("LabCompletion", back_populates="user")


class Lab(Base):
    __tablename__ = "labs"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)
    description = Column(Text)
    external_url = Column(String(255), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now(), nullable=True)

    # Relationships
    scans = relationship("Scan", back_populates="lab")
    completions = relationship("LabCompletion", back_populates="lab")


class LabCompletion(Base):
    __tablename__ = "lab_completions"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    lab_id = Column(Integer, ForeignKey("labs.id"), nullable=False, index=True)
    completed_at = Column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (UniqueConstraint("user_id", "lab_id", name="uq_user_lab_completion"),)

    user = relationship("User", back_populates="lab_completions")
    lab = relationship("Lab", back_populates="completions")


class Scan(Base):
    __tablename__ = "scans"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    lab_id = Column(Integer, ForeignKey("labs.id"), nullable=False)
    attack_type = Column(String(100), nullable=False)
    status = Column(String(20), default="pending")  # pending, running, completed, failed
    started_at = Column(DateTime(timezone=True))
    completed_at = Column(DateTime(timezone=True))
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # Relationships
    user = relationship("User", back_populates="scans")
    lab = relationship("Lab", back_populates="scans")
    logs = relationship("Log", back_populates="scan")
    steps = relationship("AgentStep", back_populates="scan", order_by="AgentStep.step_number")
    report = relationship("Report", uselist=False, back_populates="scan")


class AgentStep(Base):
    __tablename__ = "agent_steps"

    id = Column(Integer, primary_key=True, index=True)
    scan_id = Column(Integer, ForeignKey("scans.id"), nullable=False, index=True)
    step_number = Column(Integer, nullable=False)
    role = Column(String(20), nullable=False)  # assistant, user, tool, finding
    phase = Column(String(30), nullable=False)  # recon, hypothesis, test, observe, interact, complete
    thought = Column(Text)
    action_name = Column(String(50))
    action_input = Column(Text)  # JSON string
    observation = Column(Text)
    log_id = Column(Integer, ForeignKey("logs.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    scan = relationship("Scan", back_populates="steps")
    log = relationship("Log")


class Log(Base):
    __tablename__ = "logs"

    id = Column(Integer, primary_key=True, index=True)
    scan_id = Column(Integer, ForeignKey("scans.id"), nullable=False)
    timestamp = Column(DateTime(timezone=True), server_default=func.now())
    request = Column(Text)
    response = Column(Text)
    payload = Column(Text)
    result = Column(String(50))  # success, failure, vulnerability_detected
    severity = Column(String(20))  # low, medium, high, critical
    extra_data = Column(Text)  # JSON string for additional data

    # Relationships
    scan = relationship("Scan", back_populates="logs")


class Report(Base):
    __tablename__ = "reports"

    id = Column(Integer, primary_key=True, index=True)
    scan_id = Column(Integer, ForeignKey("scans.id"), unique=True, nullable=False)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    content = Column(Text)
    format = Column(String(20), default="html")  # html, markdown, pdf
    generated_at = Column(DateTime(timezone=True), server_default=func.now())
    status = Column(String(20), default="pending")  # pending, generated, error

    # Relationships
    scan = relationship("Scan", back_populates="report")
    user = relationship("User", back_populates="reports")


class Payload(Base):
    __tablename__ = "payloads"

    id = Column(Integer, primary_key=True, index=True)
    category = Column(String(50), nullable=False)  # sqli, xss, idor, auth-bypass, dir-traversal, file-upload
    payload = Column(Text, nullable=False)
    description = Column(Text)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    is_active = Column(Boolean, default=True)


class RevokedToken(Base):
    __tablename__ = "revoked_tokens"

    id = Column(Integer, primary_key=True, index=True)
    jti = Column(String(64), unique=True, index=True, nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    revoked_at = Column(DateTime(timezone=True), server_default=func.now())


class WebScan(Base):
    """A security/functional scan against any website URL or an uploaded archive."""

    __tablename__ = "web_scans"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    target_type = Column(String(20), nullable=False)  # website, upload
    target_url = Column(String(2048), nullable=True)
    source_name = Column(String(255), nullable=True)
    status = Column(String(20), default="queued", nullable=False)  # queued, running, completed, failed, cancelled
    progress = Column(Integer, default=0, nullable=False)
    testing_modules = Column(Text, default='{"security": true, "functional": true}')
    scan_config = Column(Text, default="{}")
    pages_discovered = Column(Integer, default=0, nullable=False)
    pages_tested = Column(Integer, default=0, nullable=False)
    pages_skipped = Column(Integer, default=0, nullable=False)
    total_issues = Column(Integer, default=0, nullable=False)
    error_message = Column(Text, nullable=True)
    started_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    user = relationship("User")
    pages = relationship(
        "WebScanPage",
        back_populates="scan",
        cascade="all, delete-orphan",
        order_by="WebScanPage.id",
    )
    findings = relationship(
        "WebFinding",
        back_populates="scan",
        cascade="all, delete-orphan",
        order_by="WebFinding.id",
    )


class WebScanPage(Base):
    """A single crawled page or uploaded source file belonging to a web scan."""

    __tablename__ = "web_scan_pages"

    id = Column(Integer, primary_key=True, index=True)
    scan_id = Column(Integer, ForeignKey("web_scans.id", ondelete="CASCADE"), nullable=False, index=True)
    page_url = Column(String(2048), nullable=False)
    page_title = Column(String(512), nullable=True)
    http_status = Column(Integer, nullable=True)
    status = Column(String(20), default="pending", nullable=False)  # tested, failed, skipped
    load_time_ms = Column(Integer, nullable=True)
    issues_count = Column(Integer, default=0, nullable=False)
    tested_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    scan = relationship("WebScan", back_populates="pages")
    findings = relationship("WebFinding", back_populates="page")


class WebFinding(Base):
    """A security or functional finding discovered by a web scan."""

    __tablename__ = "web_findings"

    id = Column(Integer, primary_key=True, index=True)
    scan_id = Column(Integer, ForeignKey("web_scans.id", ondelete="CASCADE"), nullable=False, index=True)
    page_id = Column(Integer, ForeignKey("web_scan_pages.id", ondelete="SET NULL"), nullable=True, index=True)
    category = Column(String(30), nullable=False)  # security, functional
    severity = Column(String(20), nullable=False)  # critical, high, medium, low, info
    title = Column(String(512), nullable=False)
    description = Column(Text, nullable=False)
    affected_url = Column(String(2048), nullable=True)
    element_selector = Column(String(512), nullable=True)
    confidence = Column(Float, nullable=True)
    detection_source = Column(String(50), default="deterministic", nullable=True)
    probable_cause = Column(Text, nullable=True)
    impact = Column(Text, nullable=True)
    recommended_solution = Column(Text, nullable=True)
    suggested_repair = Column(Text, nullable=True)
    evidence = Column(Text, nullable=True)
    status = Column(String(20), default="open", nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    scan = relationship("WebScan", back_populates="findings")
    page = relationship("WebScanPage", back_populates="findings")
