"""Static source analysis for uploaded archives (security + functional checks)."""

from __future__ import annotations

import io
import re
import stat
import zipfile
from html.parser import HTMLParser
from pathlib import PurePosixPath
from urllib.parse import urljoin, urlparse

from source_redaction import _SECRET_PATTERNS

MAX_ARCHIVE_BYTES = 50 * 1024 * 1024
MAX_EXPANDED_BYTES = 150 * 1024 * 1024
MAX_ARCHIVE_ENTRIES = 10_000
MAX_SOURCE_FILE_BYTES = 5 * 1024 * 1024

_SOURCE_EXTENSIONS = {
    ".c", ".cc", ".cfg", ".conf", ".cpp", ".cs", ".css", ".dart", ".ex", ".exs",
    ".go", ".gradle", ".h", ".hpp", ".htm", ".html", ".java", ".js", ".json",
    ".jsx", ".kt", ".md", ".mjs", ".php", ".properties", ".py", ".rb", ".rs",
    ".sass", ".scss", ".sh", ".sql", ".svelte", ".swift", ".tf", ".toml", ".ts",
    ".tsx", ".txt", ".vue", ".xml", ".yaml", ".yml",
}
_SOURCE_FILENAMES = {"dockerfile", "makefile", "procfile"}

_UNSAFE_SOURCE_PATTERNS = (
    (
        "Dynamic code evaluation",
        re.compile(r"\beval\s*\(|\bnew\s+Function\s*\("),
        "Review dynamic code evaluation; it can execute attacker-controlled input.",
        "Replace dynamic evaluation with explicit, validated operations.",
    ),
    (
        "Unsafe HTML injection",
        re.compile(r"\b(?:innerHTML|outerHTML)\s*="),
        "Review HTML injection sinks and ensure untrusted values are sanitized.",
        "Prefer textContent or a framework-safe rendering path for untrusted values.",
    ),
)

_ADDITIONAL_SECURITY_PATTERNS = (
    (
        "TLS certificate verification disabled",
        re.compile(
            r"""(?i)(?:\bverify\s*=\s*False\b|"""
            r"""\brejectUnauthorized\s*:\s*false\b|"""
            r"""\bNODE_TLS_REJECT_UNAUTHORIZED\s*=\s*['"]?0\b)"""
        ),
        "high",
        "TLS certificate verification is disabled, allowing an intermediary to impersonate the server.",
        "Enable certificate verification and remove any NODE_TLS_REJECT_UNAUTHORIZED override.",
    ),
    (
        "Potential unsafe shell command execution",
        re.compile(
            r"""(?i)(?:\bos\.system\s*\(|"""
            r"""\bsubprocess\.(?:run|Popen|call|check_output)\s*\([^)]*\bshell\s*=\s*True)"""
        ),
        "high",
        "Shell command execution can become exploitable when command arguments contain untrusted input.",
        "Use argument arrays with shell=False and validate any values passed to process execution.",
    ),
    (
        "Potential unsafe deserialization",
        re.compile(r"""\bpickle\.loads?\s*\(|\byaml\.load\s*\([^,)]*\)"""),
        "high",
        "Deserializing untrusted data with this API can execute code or construct unsafe objects.",
        "Use a safe data format or a safe loader, and never deserialize data from untrusted sources.",
    ),
    (
        "Permissive cross-origin resource sharing",
        re.compile(
            r"""(?i)(?:Access-Control-Allow-Origin["']?\s*[:=]\s*["']\*|"""
            r"""\ballow_origins\s*=\s*\[[^\]]*["']\*)"""
        ),
        "medium",
        "A wildcard CORS origin may expose authenticated responses to untrusted websites.",
        "Restrict allowed origins to the specific trusted websites that need access.",
    ),
    (
        "Unsafe framework HTML rendering",
        re.compile(r"\bdangerouslySetInnerHTML\s*="),
        "medium",
        "Review this HTML rendering sink and ensure its value is sanitized before insertion.",
        "Prefer framework-safe text rendering, or sanitize trusted HTML with a maintained sanitizer.",
    ),
)


class PageAnalyzer(HTMLParser):
    """Lightweight HTML parser to extract links, title, and functional/security signals."""

    def __init__(self, base_url: str) -> None:
        super().__init__()
        self.base_url = base_url
        self.base_host = urlparse(base_url).netloc
        self.has_title = False
        self.in_title = False
        self.title_text = ""
        self.html_lang: str | None = None
        self.insecure_forms: list[str] = []
        self.insecure_resources: set[str] = set()
        self.anchors_missing_href = 0
        self.source_assets: set[str] = set()
        self.internal_links: set[str] = set()

    def _add_source_asset(self, source: str | None) -> None:
        if not source:
            return
        resolved = urljoin(self.base_url, source)
        parsed = urlparse(resolved)
        base = urlparse(self.base_url)
        if parsed.scheme == base.scheme and parsed.netloc == base.netloc:
            self.source_assets.add(resolved)

    def _record_insecure_resource(self, source: str | None) -> None:
        if not source or urlparse(self.base_url).scheme != "https":
            return
        resolved = urljoin(self.base_url, source)
        if urlparse(resolved).scheme == "http":
            self.insecure_resources.add(resolved)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr_map = {k.lower(): v for k, v in attrs}

        if tag == "html":
            self.html_lang = attr_map.get("lang")
        elif tag == "script":
            self._add_source_asset(attr_map.get("src"))
            self._record_insecure_resource(attr_map.get("src"))
        elif tag == "link" and "stylesheet" in (
            (attr_map.get("rel") or "").lower().split()
        ):
            self._add_source_asset(attr_map.get("href"))
            self._record_insecure_resource(attr_map.get("href"))
        elif tag == "title":
            self.in_title = True
        elif tag == "img":
            self._record_insecure_resource(attr_map.get("src"))
        elif tag in {"audio", "iframe", "source", "video"}:
            self._record_insecure_resource(attr_map.get("src"))
        elif tag == "form":
            action = attr_map.get("action") or ""
            if action.startswith("http://") and self.base_url.startswith("https://"):
                self.insecure_forms.append(action)
        elif tag == "a":
            href = attr_map.get("href")
            if not href:
                self.anchors_missing_href += 1
                return
            if href.startswith(("#", "mailto:", "tel:", "javascript:")):
                return
            resolved = urljoin(self.base_url, href)
            parsed = urlparse(resolved)
            if parsed.scheme in ("http", "https") and parsed.netloc == self.base_host:
                normalized = f"{parsed.scheme}://{parsed.netloc}{parsed.path or '/'}"
                if parsed.query:
                    normalized = f"{normalized}?{parsed.query}"
                self.internal_links.add(normalized)

    def handle_endtag(self, tag: str) -> None:
        if tag == "title":
            self.in_title = False

    def handle_data(self, data: str) -> None:
        if self.in_title:
            self.title_text += data
            if self.title_text.strip():
                self.has_title = True


def _make_finding(
    *,
    category: str,
    severity: str,
    title: str,
    description: str,
    recommended_solution: str,
    element_selector: str | None = None,
) -> dict[str, object]:
    return {
        "category": category,
        "severity": severity,
        "title": title,
        "description": description,
        "element_selector": element_selector,
        "confidence": 90.0,
        "detection_source": "deterministic",
        "probable_cause": "A static source inspection identified a pattern that may need review.",
        "impact": description,
        "recommended_solution": recommended_solution,
        "suggested_repair": recommended_solution,
        "evidence": {"scanner": "builtin_source_analysis"},
    }


def analyze_source(
    *,
    source_path: str,
    content: str,
    page_url: str,
    testing_modules: dict[str, bool],
) -> tuple[str | None, list[dict[str, object]]]:
    """Run security and functional checks against a single source file or HTML page."""
    findings: list[dict[str, object]] = []
    page_title: str | None = source_path
    extension = PurePosixPath(source_path).suffix.lower()
    analyzer: PageAnalyzer | None = None

    if extension in {".html", ".htm", ".xhtml"}:
        analyzer = PageAnalyzer(page_url)
        try:
            analyzer.feed(content)
        except Exception:
            pass
        page_title = analyzer.title_text.strip() or source_path

        if testing_modules.get("functional", True) and analyzer.anchors_missing_href:
            findings.append(
                _make_finding(
                    category="functional",
                    severity="medium",
                    title="Anchor element missing href",
                    description=(
                        f"{source_path} contains {analyzer.anchors_missing_href} "
                        "anchor element(s) without an href."
                    ),
                    element_selector="a:not([href])",
                    recommended_solution="Add a valid href or use a button for non-navigation actions.",
                )
            )

    if testing_modules.get("security", True):
        for secret_name, pattern in _SECRET_PATTERNS:
            match = pattern.search(content)
            if match:
                captured_value = match.group(1) if match.lastindex else ""
                if captured_value.lower().startswith(
                    ("your_", "change", "replace", "example", "placeholder")
                ):
                    continue
                findings.append(
                    _make_finding(
                        category="security",
                        severity="critical",
                        title=f"Possible hard-coded {secret_name}",
                        description=(
                            f"A credential-like value was detected in {source_path}. "
                            "The value is not included in this report."
                        ),
                        recommended_solution=(
                            "Remove the credential from source history, rotate it, and load it "
                            "from a server-side secret manager."
                        ),
                    )
                )

        if analyzer and analyzer.insecure_forms:
            findings.append(
                _make_finding(
                    category="security",
                    severity="high",
                    title="Form submits over unencrypted HTTP",
                    description=f"{source_path} submits form data to an HTTP endpoint.",
                    element_selector="form[action^='http://']",
                    recommended_solution="Use HTTPS for every form action that can receive user data.",
                )
            )

        if analyzer and analyzer.insecure_resources:
            findings.append(
                _make_finding(
                    category="security",
                    severity="medium",
                    title="Mixed-content resource on HTTPS page",
                    description=(
                        f"{source_path} loads {len(analyzer.insecure_resources)} resource(s) "
                        "over unencrypted HTTP."
                    ),
                    element_selector="[src^='http://'], link[href^='http://']",
                    recommended_solution=(
                        "Serve page resources over HTTPS to prevent interception or modification."
                    ),
                )
            )

        for title, pattern, description, recommendation in _UNSAFE_SOURCE_PATTERNS:
            if pattern.search(content):
                findings.append(
                    _make_finding(
                        category="security",
                        severity="high" if title == "Dynamic code evaluation" else "medium",
                        title=title,
                        description=f"{description} Pattern found in {source_path}.",
                        recommended_solution=recommendation,
                    )
                )

        for title, pattern, severity, description, recommendation in _ADDITIONAL_SECURITY_PATTERNS:
            if pattern.search(content):
                findings.append(
                    _make_finding(
                        category="security",
                        severity=severity,
                        title=title,
                        description=f"{description} Pattern found in {source_path}.",
                        recommended_solution=recommendation,
                    )
                )

    return page_title, findings


def source_entries(archive_bytes: bytes) -> list[zipfile.ZipInfo]:
    """Validate an uploaded ZIP archive and return the scannable source entries."""
    if len(archive_bytes) > MAX_ARCHIVE_BYTES:
        raise ValueError("The ZIP archive exceeds the 50 MB upload limit.")
    if not zipfile.is_zipfile(io.BytesIO(archive_bytes)):
        raise ValueError("The upload is not a valid ZIP archive.")

    entries: list[zipfile.ZipInfo] = []
    seen_paths: set[str] = set()
    expanded_size = 0
    with zipfile.ZipFile(io.BytesIO(archive_bytes)) as archive:
        archive_infos = archive.infolist()
        if len(archive_infos) > MAX_ARCHIVE_ENTRIES:
            raise ValueError("The ZIP archive contains too many entries.")

        for info in archive_infos:
            normalized_name = info.filename.replace("\\", "/")
            source_path = PurePosixPath(normalized_name)
            if (
                not normalized_name
                or source_path.is_absolute()
                or re.match(r"^[A-Za-z]:", normalized_name) is not None
                or any(part in {"", ".", ".."} for part in source_path.parts)
            ):
                raise ValueError("The ZIP archive contains an unsafe file path.")
            if info.is_dir():
                continue
            if info.flag_bits & 0x1:
                raise ValueError("Encrypted ZIP archives are not supported.")

            mode = info.external_attr >> 16
            if stat.S_ISLNK(mode):
                raise ValueError("ZIP archives containing symbolic links are not supported.")

            expanded_size += info.file_size
            if expanded_size > MAX_EXPANDED_BYTES:
                raise ValueError("The ZIP archive expands beyond the 150 MB processing limit.")

            canonical_path = source_path.as_posix()
            if canonical_path in seen_paths:
                raise ValueError("The ZIP archive contains duplicate file paths.")
            seen_paths.add(canonical_path)

            is_source_file = (
                source_path.suffix.lower() in _SOURCE_EXTENSIONS
                or source_path.name.lower() in _SOURCE_FILENAMES
                or source_path.name.lower().startswith(".env.")
                or source_path.name.lower() == ".env"
            )
            if is_source_file and info.file_size > MAX_SOURCE_FILE_BYTES:
                raise ValueError(
                    "A source file exceeds the 5 MB per-file processing limit."
                )
            if is_source_file:
                entries.append(info)

    if not entries:
        raise ValueError("The ZIP archive contains no supported source or text files.")
    return sorted(entries, key=lambda item: item.filename.lower())


def validate_source_archive(archive_bytes: bytes) -> int:
    """Validate an archive before accepting it and return its scannable file count."""
    return len(source_entries(archive_bytes))
