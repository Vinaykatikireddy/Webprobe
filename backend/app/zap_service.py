"""Optional OWASP ZAP passive security scanning client (Spider + Passive Alerts)."""

from __future__ import annotations

import asyncio
import re
import time
from typing import Any, Awaitable, Callable, Mapping, Sequence
from urllib.parse import urlparse

import httpx

from config import ZapSettings, get_zap_settings

_TAG_RE = re.compile(r"<[^>]+>")

_ZAP_RISK_TO_SEVERITY: dict[str, str] = {
    "high": "high",
    "medium": "medium",
    "low": "low",
    "informational": "info",
    "info": "info",
}

_ZAP_CONFIDENCE_SCORE: dict[str, float] = {
    "confirmed": 98.0,
    "high": 95.0,
    "medium": 80.0,
    "low": 60.0,
    "false positive": 25.0,
}


class ZapIntegrationError(RuntimeError):
    """Raised when the configured OWASP ZAP daemon is unreachable or returns an error."""


def _strip_html(text: str | None) -> str:
    if not text:
        return ""
    cleaned = _TAG_RE.sub(" ", text)
    return " ".join(cleaned.split())


def _zap_headers(settings: ZapSettings) -> dict[str, str]:
    headers = {"Accept": "application/json"}
    if settings.api_key:
        headers["X-ZAP-API-Key"] = settings.api_key
    return headers


def _zap_params(settings: ZapSettings, extra: dict[str, Any] | None = None) -> dict[str, Any]:
    params: dict[str, Any] = dict(extra or {})
    if settings.api_key:
        params["apikey"] = settings.api_key
    return params


def map_zap_alert_to_finding(alert: dict[str, Any], fallback_url: str) -> dict[str, Any]:
    """Convert an OWASP ZAP alert object into a WebProbe finding payload."""
    risk_raw = str(alert.get("risk") or "Informational").strip().lower()
    severity = _ZAP_RISK_TO_SEVERITY.get(risk_raw, "info")

    conf_raw = str(alert.get("confidence") or "Medium").strip().lower()
    confidence = _ZAP_CONFIDENCE_SCORE.get(conf_raw, 75.0)

    name = str(alert.get("name") or alert.get("alert") or "OWASP ZAP Security Alert").strip()
    desc = _strip_html(str(alert.get("description") or "")) or f"OWASP ZAP passive scan detected: {name}."
    solution = _strip_html(str(alert.get("solution") or "")) or (
        "Review the affected endpoint and apply the recommended OWASP hardening guidance."
    )
    affected_url = str(alert.get("url") or fallback_url).strip() or fallback_url
    param = str(alert.get("param") or "").strip()
    evidence_str = str(alert.get("evidence") or "").strip()

    element_selector = f"param:{param}" if param else None

    return {
        "category": "security",
        "severity": severity,
        "title": f"[OWASP ZAP] {name}",
        "description": desc,
        "affected_url": affected_url,
        "element_selector": element_selector,
        "confidence": confidence,
        "detection_source": "deterministic",
        "probable_cause": (
            f"Passive security inspection flagged {name} "
            f"(CWE-{alert.get('cweid') or 'N/A'}, WASC-{alert.get('wascid') or 'N/A'})."
        ),
        "impact": f"Risk level reported by OWASP ZAP: {alert.get('risk') or severity}.",
        "recommended_solution": solution,
        "suggested_repair": solution,
        "evidence": {
            "scanner": "owasp_zap_passive",
            "plugin_id": str(alert.get("pluginId") or ""),
            "alert_ref": str(alert.get("alertRef") or ""),
            "cwe_id": str(alert.get("cweid") or ""),
            "wasc_id": str(alert.get("wascid") or ""),
            "method": str(alert.get("method") or ""),
            "param": param,
            "evidence_snippet": evidence_str[:400],
            "reference": _strip_html(str(alert.get("reference") or ""))[:500],
        },
    }


async def run_zap_passive_scan(
    target_url: str,
    *,
    settings: ZapSettings | None = None,
    on_status: Callable[[str, str], Awaitable[None]] | None = None,
    is_cancelled: Callable[[], Awaitable[bool]] | None = None,
    poll_interval_seconds: float = 1.0,
) -> list[dict[str, Any]]:
    """Run a non-destructive OWASP ZAP Spider + Passive Scan against `target_url`."""
    cfg = settings or get_zap_settings()
    if not cfg.is_configured or not cfg.api_url:
        return []

    base_api = cfg.api_url.rstrip("/")
    headers = _zap_headers(cfg)
    deadline = time.monotonic() + cfg.timeout_seconds

    async with httpx.AsyncClient(timeout=15.0, headers=headers) as client:
        # 1. Verify ZAP daemon is reachable
        try:
            ver_resp = await client.get(
                f"{base_api}/JSON/core/view/version/",
                params=_zap_params(cfg),
            )
            ver_resp.raise_for_status()
            version_data = ver_resp.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise ZapIntegrationError(
                f"OWASP ZAP daemon at {base_api} is unreachable: {type(exc).__name__}"
            ) from exc

        zap_version = str(version_data.get("version") or "unknown")
        if on_status:
            await on_status(
                "zap_spider",
                f"Connected to OWASP ZAP v{zap_version}. Spidering {target_url} for passive audit...",
            )

        # 2. Start ZAP Spider (read-only discovery)
        try:
            spider_resp = await client.get(
                f"{base_api}/JSON/spider/action/scan/",
                params=_zap_params(
                    cfg,
                    {
                        "url": target_url,
                        "maxChildren": str(cfg.max_children),
                        "recurse": "true",
                        "subtreeOnly": "true",
                    },
                ),
            )
            spider_resp.raise_for_status()
            spider_scan_id = str(spider_resp.json().get("scan") or "0")
        except (httpx.HTTPError, ValueError) as exc:
            raise ZapIntegrationError(
                f"Failed to start OWASP ZAP spider: {type(exc).__name__}"
            ) from exc

        # 3. Poll Spider completion
        while time.monotonic() < deadline:
            if is_cancelled and await is_cancelled():
                await _stop_spider_safely(client, base_api, cfg, spider_scan_id)
                return []
            try:
                status_resp = await client.get(
                    f"{base_api}/JSON/spider/view/status/",
                    params=_zap_params(cfg, {"scanId": spider_scan_id}),
                )
                status_resp.raise_for_status()
                pct = int(status_resp.json().get("status") or 0)
            except (httpx.HTTPError, ValueError):
                break
            if pct >= 100:
                break
            await asyncio.sleep(poll_interval_seconds)
        else:
            await _stop_spider_safely(client, base_api, cfg, spider_scan_id)

        if on_status:
            await on_status(
                "zap_passive",
                f"Waiting for OWASP ZAP passive scanner to finish analyzing {target_url}...",
            )

        # 4. Wait for passive scanner queue to drain
        while time.monotonic() < deadline:
            if is_cancelled and await is_cancelled():
                return []
            try:
                pscan_resp = await client.get(
                    f"{base_api}/JSON/pscan/view/recordsToScan/",
                    params=_zap_params(cfg),
                )
                pscan_resp.raise_for_status()
                remaining = int(pscan_resp.json().get("recordsToScan") or 0)
            except (httpx.HTTPError, ValueError):
                break
            if remaining <= 0:
                break
            await asyncio.sleep(poll_interval_seconds)

        # 5. Fetch passive alerts for target_url
        try:
            alerts_resp = await client.get(
                f"{base_api}/JSON/core/view/alerts/",
                params=_zap_params(
                    cfg,
                    {
                        "baseurl": target_url,
                        "start": "0",
                        "count": "200",
                    },
                ),
            )
            alerts_resp.raise_for_status()
            raw_alerts = alerts_resp.json().get("alerts") or []
        except (httpx.HTTPError, ValueError) as exc:
            raise ZapIntegrationError(
                f"Failed to retrieve OWASP ZAP alerts: {type(exc).__name__}"
            ) from exc

    findings: list[dict[str, Any]] = []
    seen_keys: set[tuple[str, str, str]] = set()
    for alert in raw_alerts:
        if not isinstance(alert, dict):
            continue
        dedupe_key = (
            str(alert.get("alertRef") or alert.get("pluginId") or alert.get("name") or ""),
            str(alert.get("url") or target_url),
            str(alert.get("param") or ""),
        )
        if dedupe_key in seen_keys:
            continue
        seen_keys.add(dedupe_key)
        findings.append(map_zap_alert_to_finding(alert, target_url))

    return findings


async def _stop_spider_safely(
    client: httpx.AsyncClient,
    base_api: str,
    cfg: ZapSettings,
    spider_scan_id: str,
) -> None:
    try:
        await client.get(
            f"{base_api}/JSON/spider/action/stop/",
            params=_zap_params(cfg, {"scanId": spider_scan_id}),
        )
    except httpx.HTTPError:
        pass


_MIXED_CONTENT_RE = re.compile(
    r"""<(?:script|iframe|link)\b[^>]*(?:src|href)\s*=\s*["']http://[^"']+["']""",
    re.IGNORECASE,
)
_INSECURE_FORM_RE = re.compile(
    r"""<form\b[^>]*action\s*=\s*["']http://[^"']+["']""",
    re.IGNORECASE,
)
_VERSION_IN_HEADER_RE = re.compile(r"/\d+\.\d+")


def analyze_response_passive_security(
    *,
    page_url: str,
    headers: Mapping[str, str],
    set_cookie_headers: Sequence[str] = (),
    html_body: str = "",
    content_type: str = "",
) -> list[dict[str, Any]]:
    """Built-in OWASP-aligned passive security checks that work without an external ZAP daemon."""
    lowered = {k.lower(): v for k, v in headers.items()}
    parsed = urlparse(page_url)
    is_https = parsed.scheme.lower() == "https"
    is_html = "text/html" in (content_type or lowered.get("content-type", "")).lower()
    findings: list[dict[str, Any]] = []

    def _add(
        *,
        severity: str,
        title: str,
        description: str,
        probable_cause: str,
        impact: str,
        solution: str,
        cwe_id: str,
        element_selector: str | None = None,
        confidence: float = 90.0,
    ) -> None:
        findings.append(
            {
                "category": "security",
                "severity": severity,
                "title": title,
                "description": description,
                "affected_url": page_url,
                "element_selector": element_selector,
                "confidence": confidence,
                "detection_source": "deterministic",
                "probable_cause": probable_cause,
                "impact": impact,
                "recommended_solution": solution,
                "suggested_repair": solution,
                "evidence": {
                    "scanner": "builtin_owasp_passive",
                    "cwe_id": cwe_id,
                },
            }
        )

    if is_html and "content-security-policy" not in lowered:
        _add(
            severity="medium",
            title="Missing Content-Security-Policy (CSP) header",
            description=f"Response for {page_url} does not include a Content-Security-Policy header.",
            probable_cause="Web server or application framework does not emit a CSP response header.",
            impact="Increases exposure to Cross-Site Scripting (XSS) and unauthorized script injection.",
            solution="Configure a strict Content-Security-Policy header restricting script-src, object-src, and frame-ancestors.",
            cwe_id="693",
        )

    csp_val = lowered.get("content-security-policy", "").lower()
    if is_html and "x-frame-options" not in lowered and "frame-ancestors" not in csp_val:
        _add(
            severity="medium",
            title="Missing clickjacking protection (X-Frame-Options / frame-ancestors)",
            description=f"Response for {page_url} lacks both X-Frame-Options and CSP frame-ancestors.",
            probable_cause="No framing restriction header is configured for HTML responses.",
            impact="Attackers may embed the page in a hidden iframe to perform clickjacking attacks.",
            solution="Set X-Frame-Options: DENY (or SAMEORIGIN) and include frame-ancestors in Content-Security-Policy.",
            cwe_id="1021",
        )

    if lowered.get("x-content-type-options", "").strip().lower() != "nosniff":
        _add(
            severity="low",
            title="Missing X-Content-Type-Options: nosniff header",
            description=f"Response for {page_url} does not set X-Content-Type-Options to nosniff.",
            probable_cause="MIME-sniffing protection header is omitted by the server.",
            impact="Browsers may MIME-sniff responses away from the declared Content-Type.",
            solution="Add the HTTP response header: X-Content-Type-Options: nosniff.",
            cwe_id="693",
        )

    if is_https and "strict-transport-security" not in lowered:
        _add(
            severity="medium",
            title="Missing Strict-Transport-Security (HSTS) header",
            description=f"HTTPS response for {page_url} does not include a Strict-Transport-Security header.",
            probable_cause="HSTS is not enabled on the TLS/reverse-proxy layer.",
            impact="Users may be vulnerable to protocol downgrade or cookie hijacking over plain HTTP.",
            solution="Set Strict-Transport-Security: max-age=31536000; includeSubDomains on HTTPS responses.",
            cwe_id="319",
        )

    if is_html and "referrer-policy" not in lowered:
        _add(
            severity="low",
            title="Missing Referrer-Policy header",
            description=f"Response for {page_url} does not specify a Referrer-Policy header.",
            probable_cause="No explicit Referrer-Policy header is configured.",
            impact="Sensitive URL paths or query parameters may leak in the Referer header to third-party origins.",
            solution="Add Referrer-Policy: strict-origin-when-cross-origin (or no-referrer).",
            cwe_id="200",
        )

    acao = lowered.get("access-control-allow-origin", "").strip()
    acac = lowered.get("access-control-allow-credentials", "").strip().lower()
    if acao == "*" and acac == "true":
        _add(
            severity="high",
            title="Insecure CORS configuration (wildcard origin with credentials)",
            description=f"{page_url} returns Access-Control-Allow-Origin: * alongside Access-Control-Allow-Credentials: true.",
            probable_cause="Overly permissive CORS middleware configuration.",
            impact="Cross-origin attackers could read authenticated responses.",
            solution="Restrict Access-Control-Allow-Origin to an explicit allowlist of trusted origins.",
            cwe_id="942",
        )

    for header_name in ("server", "x-powered-by"):
        val = lowered.get(header_name, "").strip()
        if val and _VERSION_IN_HEADER_RE.search(val):
            _add(
                severity="info",
                title=f"Server technology version disclosed in {header_name} header",
                description=f"{page_url} exposes '{header_name}: {val}'.",
                probable_cause="Default server banner or framework header is not suppressed.",
                impact="Reveals exact software versions that aid targeted reconnaissance.",
                solution=f"Strip or generalize the {header_name} response header at the server or proxy.",
                cwe_id="200",
            )

    for cookie in set_cookie_headers:
        cookie_name = cookie.split("=", 1)[0].strip() or "cookie"
        cookie_lower = cookie.lower()
        missing_flags: list[str] = []
        if "httponly" not in cookie_lower:
            missing_flags.append("HttpOnly")
        if is_https and "secure" not in cookie_lower:
            missing_flags.append("Secure")
        if "samesite" not in cookie_lower:
            missing_flags.append("SameSite")
        if missing_flags:
            _add(
                severity="medium",
                title=f"Cookie '{cookie_name}' missing security attributes ({', '.join(missing_flags)})",
                description=f"Set-Cookie for '{cookie_name}' on {page_url} is missing: {', '.join(missing_flags)}.",
                probable_cause="Cookie was issued without full defensive flags.",
                impact="Cookies without HttpOnly/Secure/SameSite are more exposed to XSS theft, interception, or CSRF.",
                solution=f"Set {', '.join(missing_flags)} attributes when issuing '{cookie_name}'.",
                cwe_id="614",
                element_selector=f"cookie:{cookie_name}",
            )

    if is_https and is_html and html_body:
        if _MIXED_CONTENT_RE.search(html_body):
            _add(
                severity="medium",
                title="Mixed content: insecure http:// subresource referenced on HTTPS page",
                description=f"{page_url} references an active subresource (script, iframe, or stylesheet) over plain http://.",
                probable_cause="Hardcoded http:// URL in HTML template or asset configuration.",
                impact="Active mixed content can be tampered with in transit or blocked by browsers.",
                solution="Update all subresource URLs to https:// or protocol-relative paths.",
                cwe_id="319",
            )
        if _INSECURE_FORM_RE.search(html_body):
            _add(
                severity="high",
                title="Insecure form submission target (http:// action on HTTPS page)",
                description=f"{page_url} contains a <form> whose action attribute submits over plain http://.",
                probable_cause="Form action URL uses http:// instead of https://.",
                impact="Form data entered by users may be transmitted unencrypted.",
                solution="Update the form action attribute to use https://.",
                cwe_id="319",
                element_selector="form[action^='http://']",
            )

    return findings
