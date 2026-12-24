"""Shared UI shell for the Webprobe ai training targets.

Each lab is deployed as its own Docker image, so this file is copied into each
lab directory instead of being imported from a shared package.
"""

import html


BASE_CSS = r"""
:root {
  --ink: #101828;
  --muted: #667085;
  --line: #e4e7ec;
  --line-strong: #d0d5dd;
  --bg: #f6f7f9;
  --surface: #ffffff;
  --soft: #f2f4f7;
  --danger: #b42318;
  --danger-bg: #fef3f2;
  --success: #067647;
  --success-bg: #ecfdf3;
  --warn: #b54708;
  --warn-bg: #fffaeb;
  --radius: 10px;
  --shadow: 0 1px 2px rgba(16, 24, 40, 0.05);
  --font: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Oxygen, Ubuntu, Cantarell, "Helvetica Neue", Arial, sans-serif;
  --mono: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, "Liberation Mono", monospace;
}

* { box-sizing: border-box; }

html {
  background: var(--bg);
  color: var(--ink);
  font-family: var(--font);
  line-height: 1.55;
  -webkit-font-smoothing: antialiased;
  -moz-osx-font-smoothing: grayscale;
}

body {
  margin: 0;
  min-height: 100vh;
  background: var(--bg);
}

img, svg { display: block; max-width: 100%; }

h1, h2, h3, h4, p { margin: 0; }

a { color: var(--accent); text-decoration: none; }
a:hover { text-decoration: underline; }

button, input, textarea, select { font: inherit; color: inherit; }

code {
  font-family: var(--mono);
  font-size: 0.9em;
  background: var(--soft);
  border-radius: 4px;
  padding: 1px 4px;
}

.wrap {
  width: 100%;
  max-width: 1120px;
  margin: 0 auto;
  padding: 0 24px;
}

/* Header ------------------------------------------------------------------ */
.site-header {
  position: sticky;
  top: 0;
  z-index: 30;
  background: rgba(255, 255, 255, 0.92);
  border-bottom: 1px solid var(--line);
  backdrop-filter: blur(12px);
  -webkit-backdrop-filter: blur(12px);
}

.header-inner {
  display: flex;
  align-items: center;
  gap: 22px;
  min-height: 64px;
}

.brand {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-shrink: 0;
  color: var(--ink);
  text-decoration: none;
}
.brand:hover { text-decoration: none; }

.brand-mark {
  display: grid;
  place-items: center;
  width: 34px;
  height: 34px;
  border-radius: 9px;
  background: var(--accent);
  color: #ffffff;
  font-size: 15px;
  font-weight: 700;
  letter-spacing: -0.02em;
  box-shadow: inset 0 -1px 0 rgba(0, 0, 0, 0.14);
}

.brand strong {
  display: block;
  font-size: 14px;
  line-height: 1.25;
  letter-spacing: -0.01em;
}

.brand small {
  display: block;
  color: var(--muted);
  font-size: 11px;
  line-height: 1.3;
}

.site-nav {
  display: flex;
  align-items: center;
  gap: 3px;
  margin-left: auto;
}

.site-nav a {
  padding: 7px 10px;
  border-radius: 7px;
  color: var(--muted);
  font-size: 13.5px;
  font-weight: 500;
  text-decoration: none;
  white-space: nowrap;
}
.site-nav a:hover { background: var(--soft); color: var(--ink); }
.site-nav a.active { background: var(--soft); color: var(--ink); font-weight: 600; }

.header-actions {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-shrink: 0;
}

.user-chip {
  padding: 5px 9px;
  border: 1px solid var(--line);
  border-radius: 999px;
  background: var(--surface);
  color: var(--muted);
  font-size: 11.5px;
  white-space: nowrap;
}

.training-pill {
  padding: 4px 8px;
  border: 1px solid #fedf89;
  border-radius: 999px;
  background: var(--warn-bg);
  color: var(--warn);
  font-size: 10.5px;
  font-weight: 600;
  white-space: nowrap;
}

/* Page -------------------------------------------------------------------- */
.page {
  max-width: 1120px;
  margin: 0 auto;
  padding: 32px 24px 80px;
}

.page.narrow { max-width: 780px; }

.page-head {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 20px;
  flex-wrap: wrap;
  margin-bottom: 24px;
}

.page-head h1 {
  margin: 8px 0 6px;
  font-size: 30px;
  line-height: 1.15;
  letter-spacing: -0.03em;
}

.lead {
  max-width: 64ch;
  color: var(--muted);
  font-size: 15px;
  line-height: 1.65;
}

.muted { color: var(--muted); }
.small { font-size: 12.5px; }
.mono { font-family: var(--mono); }

.hero {
  display: grid;
  grid-template-columns: 1.08fr 0.92fr;
  align-items: center;
  gap: 40px;
  padding: 22px 0 42px;
}

.hero h1 {
  margin: 12px 0 16px;
  font-size: clamp(2.1rem, 4.5vw, 3.35rem);
  line-height: 1.06;
  letter-spacing: -0.045em;
}

.hero .lead { font-size: 16px; }

.section { margin-top: 36px; }

.section-head {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 16px;
  flex-wrap: wrap;
  margin-bottom: 16px;
}

.section-head h2 {
  font-size: 20px;
  letter-spacing: -0.025em;
}

.section-head p {
  margin-top: 4px;
  color: var(--muted);
  font-size: 13.5px;
}

/* Buttons ----------------------------------------------------------------- */
.btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  padding: 9px 14px;
  border: 1px solid var(--line-strong);
  border-radius: 8px;
  background: var(--surface);
  color: var(--ink);
  font-size: 13.5px;
  font-weight: 600;
  line-height: 1.2;
  text-align: center;
  text-decoration: none;
  white-space: nowrap;
  cursor: pointer;
  transition: background-color 140ms ease, border-color 140ms ease, color 140ms ease, filter 140ms ease;
}
.btn:hover { background: var(--soft); text-decoration: none; }
.btn:disabled { opacity: 0.55; cursor: not-allowed; }

.btn-primary {
  border-color: var(--accent);
  background: var(--accent);
  color: #ffffff;
}
.btn-primary:hover { background: var(--accent); filter: brightness(0.93); }

.btn-ghost {
  border-color: transparent;
  background: transparent;
  color: var(--muted);
}
.btn-ghost:hover { background: var(--soft); color: var(--ink); }

.btn-danger {
  border-color: var(--danger);
  background: var(--danger);
  color: #ffffff;
}
.btn-danger:hover { filter: brightness(0.94); }

.btn-sm { padding: 6px 10px; font-size: 12.5px; }
.btn-block { width: 100%; }

/* Cards ------------------------------------------------------------------- */
.card {
  background: var(--surface);
  border: 1px solid var(--line);
  border-radius: var(--radius);
  box-shadow: var(--shadow);
}

.card-pad { padding: 22px; }

.card-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 14px;
  flex-wrap: wrap;
  padding: 16px 20px;
  border-bottom: 1px solid var(--line);
}

.card-head h2, .card-head h3 {
  font-size: 15px;
  letter-spacing: -0.01em;
}

.card-body { padding: 20px; }

.grid { display: grid; gap: 18px; }
.grid-2 { grid-template-columns: repeat(2, minmax(0, 1fr)); }
.grid-3 { grid-template-columns: repeat(3, minmax(0, 1fr)); }

.split {
  display: grid;
  grid-template-columns: minmax(0, 1.45fr) minmax(300px, 0.8fr);
  align-items: start;
  gap: 20px;
}

.stack { display: flex; flex-direction: column; gap: 14px; }

/* Pills, alerts, tags ------------------------------------------------------ */
.pill {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 4px 8px;
  border: 1px solid var(--line);
  border-radius: 999px;
  background: var(--soft);
  color: var(--muted);
  font-size: 11.5px;
  font-weight: 600;
}

.pill-accent {
  border-color: color-mix(in srgb, var(--accent) 24%, white);
  background: color-mix(in srgb, var(--accent) 9%, white);
  color: var(--accent);
}
.pill-success { border-color: #abefc6; background: var(--success-bg); color: var(--success); }
.pill-danger { border-color: #fecdca; background: var(--danger-bg); color: var(--danger); }
.pill-warn { border-color: #fedf89; background: var(--warn-bg); color: var(--warn); }

.alert {
  padding: 11px 13px;
  border: 1px solid var(--line);
  border-radius: 8px;
  background: var(--soft);
  color: var(--ink);
  font-size: 13px;
  line-height: 1.55;
}
.alert-danger { border-color: #fecdca; background: var(--danger-bg); color: var(--danger); }
.alert-success { border-color: #abefc6; background: var(--success-bg); color: var(--success); }
.alert-warn { border-color: #fedf89; background: var(--warn-bg); color: var(--warn); }
.alert strong { font-weight: 600; }

.lab-banner {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  flex-wrap: wrap;
  margin-bottom: 24px;
  padding: 14px 16px;
  border: 1px solid var(--line);
  border-left: 3px solid var(--accent);
  border-radius: 9px;
  background: var(--surface);
}

.lab-banner-copy strong {
  display: block;
  margin: 5px 0 2px;
  font-size: 13.5px;
  letter-spacing: -0.01em;
}

.lab-banner-copy p {
  color: var(--muted);
  font-size: 12.5px;
  line-height: 1.5;
}

/* Forms ------------------------------------------------------------------- */
.field {
  display: flex;
  flex-direction: column;
  gap: 6px;
  margin-bottom: 15px;
}
.field:last-child { margin-bottom: 0; }

.field label {
  font-size: 12.5px;
  font-weight: 600;
  color: var(--ink);
}

.field .hint { color: var(--muted); font-size: 11.5px; }

.input, .select, .textarea {
  width: 100%;
  padding: 10px 12px;
  border: 1px solid var(--line-strong);
  border-radius: 8px;
  background: var(--surface);
  color: var(--ink);
  font-size: 14px;
  outline: none;
  transition: border-color 140ms ease, box-shadow 140ms ease;
}

.input::placeholder, .textarea::placeholder { color: #98a2b3; }

.input:focus, .select:focus, .textarea:focus {
  border-color: var(--accent);
  box-shadow: 0 0 0 3px color-mix(in srgb, var(--accent) 18%, transparent);
}

.textarea { min-height: 130px; resize: vertical; }

.searchbar {
  display: flex;
  align-items: center;
  gap: 8px;
  width: 100%;
}
.searchbar .input { flex: 1; }

.inline-form { display: inline; }

/* Tables ------------------------------------------------------------------ */
.table-wrap { overflow-x: auto; }

table {
  width: 100%;
  border-collapse: collapse;
  font-size: 13.5px;
}

th {
  padding: 9px 12px;
  border-bottom: 1px solid var(--line);
  background: var(--soft);
  color: var(--muted);
  font-size: 10.5px;
  font-weight: 600;
  letter-spacing: 0.045em;
  text-align: left;
  text-transform: uppercase;
  white-space: nowrap;
}

td {
  padding: 11px 12px;
  border-bottom: 1px solid var(--line);
  vertical-align: top;
}

tr:last-child td { border-bottom: 0; }
tbody tr:hover td { background: #fcfcfd; }

.empty {
  padding: 34px 20px;
  color: var(--muted);
  font-size: 13.5px;
  text-align: center;
}

/* Metrics ----------------------------------------------------------------- */
.metrics {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 14px;
}

.metric {
  padding: 16px 18px;
  border: 1px solid var(--line);
  border-radius: 9px;
  background: var(--surface);
}

.metric span {
  display: block;
  color: var(--muted);
  font-size: 11.5px;
  font-weight: 600;
  letter-spacing: 0.02em;
}

.metric strong {
  display: block;
  margin-top: 3px;
  font-size: 26px;
  font-weight: 650;
  letter-spacing: -0.035em;
  line-height: 1.15;
}

/* Footer ------------------------------------------------------------------ */
.site-footer {
  border-top: 1px solid var(--line);
  background: var(--surface);
}

.footer-inner {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
  padding-top: 18px;
  padding-bottom: 18px;
  color: var(--muted);
  font-size: 11.5px;
}

/* Tutor drawer ------------------------------------------------------------ */
.tutor-toggle {
  position: fixed;
  right: 20px;
  bottom: 20px;
  z-index: 80;
  display: inline-flex;
  align-items: center;
  gap: 8px;
  padding: 10px 14px;
  border: 1px solid #101828;
  border-radius: 999px;
  background: #101828;
  color: #ffffff;
  font-size: 12.5px;
  font-weight: 600;
  cursor: pointer;
  box-shadow: 0 10px 30px rgba(16, 24, 40, 0.2);
}

.tutor-toggle:hover { background: #1d2939; }

.tutor-toggle-dot {
  display: grid;
  place-items: center;
  width: 18px;
  height: 18px;
  border-radius: 50%;
  background: var(--accent);
  color: #ffffff;
  font-size: 11px;
  font-weight: 700;
}

.tutor-backdrop {
  position: fixed;
  inset: 0;
  z-index: 90;
  background: rgba(16, 24, 40, 0.38);
  opacity: 0;
  pointer-events: none;
  transition: opacity 200ms ease;
  backdrop-filter: blur(2px);
  -webkit-backdrop-filter: blur(2px);
}

.tutor {
  position: fixed;
  top: 0;
  right: 0;
  bottom: 0;
  z-index: 100;
  display: flex;
  flex-direction: column;
  width: min(438px, 100%);
  border-left: 1px solid var(--line);
  background: var(--surface);
  box-shadow: -24px 0 60px rgba(16, 24, 40, 0.16);
  transform: translateX(102%);
  transition: transform 220ms ease;
}

body.tutor-open { overflow: hidden; }
body.tutor-open .tutor { transform: none; }
body.tutor-open .tutor-backdrop { opacity: 1; pointer-events: auto; }

.tutor-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
  padding: 18px 20px;
  border-bottom: 1px solid var(--line);
}

.tutor-head h2 {
  margin-top: 6px;
  font-size: 19px;
  letter-spacing: -0.025em;
}

.tutor-close {
  display: grid;
  place-items: center;
  width: 30px;
  height: 30px;
  border: 1px solid var(--line);
  border-radius: 7px;
  background: var(--surface);
  color: var(--muted);
  font-size: 18px;
  line-height: 1;
  cursor: pointer;
}
.tutor-close:hover { background: var(--soft); color: var(--ink); }

.tutor-scroll {
  overflow-y: auto;
  padding: 20px;
  display: flex;
  flex-direction: column;
  gap: 18px;
}

.tutor-intro {
  color: var(--muted);
  font-size: 13.5px;
  line-height: 1.65;
}

.tutor-focus {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding: 10px 12px;
  border: 1px solid var(--line);
  border-radius: 8px;
  background: var(--soft);
  font-size: 12.5px;
}
.tutor-focus span { color: var(--muted); }
.tutor-focus strong { text-align: right; }

.tutor-label {
  color: var(--muted);
  font-size: 10.5px;
  font-weight: 700;
  letter-spacing: 0.06em;
  text-transform: uppercase;
}

.mission {
  list-style: none;
  padding: 14px;
  border: 1px solid var(--line);
  border-radius: 9px;
  background: #fcfcfd;
}
.mission + .mission { margin-top: 10px; }

.mission-top {
  display: flex;
  align-items: center;
  gap: 9px;
  margin-bottom: 6px;
}

.mission-num {
  display: grid;
  place-items: center;
  width: 22px;
  height: 22px;
  flex-shrink: 0;
  border-radius: 50%;
  background: color-mix(in srgb, var(--accent) 12%, white);
  color: var(--accent);
  font-size: 11px;
  font-weight: 700;
}

.mission h4 {
  font-size: 13.5px;
  letter-spacing: -0.01em;
}

.mission p {
  color: var(--muted);
  font-size: 12.5px;
  line-height: 1.6;
}
.mission p + p { margin-top: 6px; }

.mission-steps {
  margin: 8px 0 0;
  padding-left: 18px;
  color: var(--ink);
  font-size: 12.5px;
  line-height: 1.6;
}
.mission-steps li + li { margin-top: 3px; }

.payload {
  margin: 9px 0 6px;
  overflow: hidden;
  border-radius: 7px;
  background: #101828;
}

.payload-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 5px 8px 5px 10px;
  border-bottom: 1px solid #1d2939;
  color: #98a2b3;
  font-size: 9.5px;
  font-weight: 600;
  letter-spacing: 0.06em;
  text-transform: uppercase;
}

.payload code {
  display: block;
  padding: 10px;
  background: transparent;
  color: #d1e9ff;
  font-family: var(--mono);
  font-size: 11.5px;
  line-height: 1.6;
  white-space: pre-wrap;
  word-break: break-all;
}

.copy-btn {
  padding: 3px 7px;
  border: 1px solid #344054;
  border-radius: 5px;
  background: #1d2939;
  color: #d0d5dd;
  font-size: 10px;
  font-weight: 600;
  cursor: pointer;
}
.copy-btn:hover { background: #344054; }

.observe {
  margin-top: 8px !important;
  padding: 8px 10px;
  border-left: 2px solid var(--accent);
  background: var(--soft);
  color: var(--ink) !important;
  font-size: 12px !important;
}

.tutor-section h3 {
  margin-bottom: 5px;
  font-size: 13.5px;
  letter-spacing: -0.01em;
}

.tutor-section p {
  color: var(--muted);
  font-size: 12.5px;
  line-height: 1.65;
}

.tutor-safety {
  padding: 12px;
  border: 1px solid #fedf89;
  border-radius: 8px;
  background: var(--warn-bg);
  color: #7a2e0e;
  font-size: 12px;
  line-height: 1.6;
}

.reset-form { margin-top: 2px; }

.reset-btn {
  width: 100%;
  padding: 9px 12px;
  border: 1px solid var(--line-strong);
  border-radius: 8px;
  background: var(--surface);
  color: var(--danger);
  font-size: 12.5px;
  font-weight: 600;
  cursor: pointer;
}
.reset-btn:hover { background: var(--danger-bg); border-color: #fecdca; }

@media (max-width: 900px) {
  .hero { grid-template-columns: 1fr; gap: 26px; }
  .split { grid-template-columns: 1fr; }
  .grid-3 { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}

@media (max-width: 760px) {
  .wrap { padding: 0 16px; }
  .page { padding: 24px 16px 64px; }
  .header-inner {
    flex-wrap: wrap;
    gap: 10px;
    min-height: 58px;
    padding-top: 10px;
    padding-bottom: 10px;
  }
  .site-nav {
    order: 3;
    width: 100%;
    margin-left: 0;
    overflow-x: auto;
    padding-bottom: 2px;
  }
  .header-actions { margin-left: auto; }
  .training-pill { display: none; }
  .page-head { align-items: flex-start; }
  .page-head h1 { font-size: 26px; }
  .metrics, .grid-2, .grid-3 { grid-template-columns: 1fr; }
  .tutor-toggle { right: 14px; bottom: 14px; }
  .footer-inner { flex-direction: column; align-items: flex-start; }
}

@media (max-width: 480px) {
  .brand small { display: none; }
  .user-chip { display: none; }
  .hero h1 { font-size: 2rem; }
  .searchbar { flex-wrap: wrap; }
  .searchbar .input { flex: 1 1 100%; }
  .searchbar .btn { width: 100%; }
}

@media (prefers-reduced-motion: reduce) {
  *, *::before, *::after {
    transition-duration: 0.01ms !important;
    animation-duration: 0.01ms !important;
    scroll-behavior: auto !important;
  }
}
"""


BASE_JS = r"""
(function () {
  var panel = document.getElementById('tutorPanel');
  var backdrop = document.querySelector('.tutor-backdrop');

  function openGuide() {
    if (!panel) return;
    document.body.classList.add('tutor-open');
    panel.setAttribute('aria-hidden', 'false');
    var toggle = document.querySelector('.tutor-toggle');
    if (toggle) toggle.setAttribute('aria-expanded', 'true');
  }

  function closeGuide() {
    if (!panel) return;
    document.body.classList.remove('tutor-open');
    panel.setAttribute('aria-hidden', 'true');
    var toggle = document.querySelector('.tutor-toggle');
    if (toggle) toggle.setAttribute('aria-expanded', 'false');
  }

  document.querySelectorAll('[data-open-guide]').forEach(function (el) {
    el.addEventListener('click', function (event) {
      event.preventDefault();
      openGuide();
    });
  });

  document.querySelectorAll('[data-close-guide]').forEach(function (el) {
    el.addEventListener('click', closeGuide);
  });

  document.addEventListener('keydown', function (event) {
    if (event.key === 'Escape') closeGuide();
  });

  document.querySelectorAll('[data-copy]').forEach(function (button) {
    button.addEventListener('click', function () {
      var text = button.getAttribute('data-copy') || '';
      var original = button.textContent;
      function done() {
        button.textContent = 'Copied';
        window.setTimeout(function () { button.textContent = original; }, 1200);
      }
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(text).then(done).catch(function () {});
      } else {
        var area = document.createElement('textarea');
        area.value = text;
        document.body.appendChild(area);
        area.select();
        try { document.execCommand('copy'); done(); } catch (e) {}
        document.body.removeChild(area);
      }
    });
  });
})();
"""


def _escape(value):
    return html.escape(str(value), quote=True)


def _nav_html(nav, active):
    items = []
    for label, href in nav:
        classes = ' class="active"' if href == active else ''
        items.append(f'<a href="{_escape(href)}"{classes}>{_escape(label)}</a>')
    return ''.join(items)


def _steps_html(steps):
    if not steps:
        return ''
    items = ''.join(f'<li>{_escape(step)}</li>' for step in steps)
    return f'<ul class="mission-steps">{items}</ul>'


def _payload_html(payload):
    if not payload:
        return ''
    safe = _escape(payload)
    return (
        '<div class="payload">'
        '<div class="payload-head"><span>Try this</span>'
        f'<button class="copy-btn" type="button" data-copy="{safe}">Copy</button></div>'
        f'<code>{safe}</code>'
        '</div>'
    )


def _missions_html(missions):
    rendered = []
    for index, mission in enumerate(missions, start=1):
        parts = [
            '<li class="mission">',
            '<div class="mission-top">',
            f'<span class="mission-num">{index}</span>',
            f'<h4>{_escape(mission.get("title", "Mission"))}</h4>',
            '</div>',
        ]
        if mission.get('goal'):
            parts.append(f'<p>{_escape(mission["goal"])}</p>')
        parts.append(_steps_html(mission.get('steps')))
        parts.append(_payload_html(mission.get('payload')))
        if mission.get('observe'):
            parts.append(f'<p class="observe"><strong>Look for:</strong> {_escape(mission["observe"])}</p>')
        parts.append('</li>')
        rendered.append(''.join(parts))
    return ''.join(rendered)


def _guide_html(guide):
    missions = _missions_html(guide.get('missions', []))
    focus = guide.get('focus', '')
    fix = guide.get('fix', '')
    safety = guide.get(
        'safety',
        'Use only the dummy data in this training target. The lab is reset whenever the container restarts.',
    )
    focus_html = (
        f'<div class="tutor-focus"><span>Focus</span><strong>{_escape(focus)}</strong></div>'
        if focus else ''
    )
    fix_html = (
        f'<section class="tutor-section"><h3>What good looks like</h3><p>{_escape(fix)}</p></section>'
        if fix else ''
    )
    return f"""
<div class="tutor-backdrop" data-close-guide></div>
<aside class="tutor" id="tutorPanel" aria-hidden="true" aria-label="Lab guide">
  <div class="tutor-head">
    <div>
      <span class="tutor-label">Guided lab</span>
      <h2>{_escape(guide.get('title', 'Lab guide'))}</h2>
    </div>
    <button class="tutor-close" type="button" data-close-guide aria-label="Close lab guide">&times;</button>
  </div>
  <div class="tutor-scroll">
    <p class="tutor-intro">{_escape(guide.get('intro', ''))}</p>
    {focus_html}
    <div>
      <span class="tutor-label" style="display:block;margin-bottom:8px;">Missions</span>
      <ol class="missions">{missions}</ol>
    </div>
    {fix_html}
    <div class="tutor-safety"><strong>Stay inside the lab.</strong> {_escape(safety)}</div>
    <form class="reset-form" method="post" action="/reset">
      <button class="reset-btn" type="submit">Reset lab data</button>
    </form>
  </div>
</aside>
<button class="tutor-toggle" type="button" data-open-guide aria-expanded="false" aria-controls="tutorPanel">
  <span class="tutor-toggle-dot">?</span> Lab guide
</button>
"""


def page(*, title, brand, tagline, nav, active, body, guide, accent, extra_css='', user_chip=''):
    nav_html = _nav_html(nav, active)
    chip_html = f'<span class="user-chip">{_escape(user_chip)}</span>' if user_chip else ''
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{_escape(title)}</title>
  <style>:root {{ --accent: {accent}; }}</style>
  <style>{BASE_CSS}{extra_css}</style>
</head>
<body>
  <header class="site-header">
    <div class="wrap header-inner">
      <a class="brand" href="/">
        <span class="brand-mark">{_escape(brand[:1])}</span>
        <span>
          <strong>{_escape(brand)}</strong>
          <small>{_escape(tagline)}</small>
        </span>
      </a>
      <nav class="site-nav" aria-label="Main navigation">{nav_html}</nav>
      <div class="header-actions">
        {chip_html}
        <span class="training-pill">Training lab</span>
        <a class="btn btn-sm btn-ghost" href="/api/lab" aria-label="Lab API">API</a>
        <button class="btn btn-sm btn-ghost" type="button" data-open-guide>Lab guide</button>
      </div>
    </div>
  </header>

  <main class="page">
    {body}
  </main>

  <footer class="site-footer">
    <div class="wrap footer-inner">
      <span>{_escape(brand)} &middot; isolated training target</span>
      <span>Dummy data only. Nothing here is a real customer or account.</span>
      <a href="/api/lab">Lab API</a>
    </div>
  </footer>

  {_guide_html(guide)}
  <script>{BASE_JS}</script>
</body>
</html>
"""


def banner(title, text, label='Guided lab'):
    return f"""
<div class="lab-banner">
  <div class="lab-banner-copy">
    <span class="pill pill-accent">{_escape(label)}</span>
    <strong>{_escape(title)}</strong>
    <p>{_escape(text)}</p>
  </div>
  <button class="btn btn-sm" type="button" data-open-guide>Open lab guide</button>
</div>
"""
