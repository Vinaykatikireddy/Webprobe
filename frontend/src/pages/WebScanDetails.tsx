import React, { useCallback, useEffect, useRef, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import axios from 'axios'
import { errorHandler } from '../utils/errorHandler'

const API_BASE_URL = import.meta.env.VITE_AWVS_BASE_URL
const TERMINAL_STATUSES = new Set(['completed', 'failed', 'cancelled'])

interface WebScanDetail {
  id: number
  target_type: 'website' | 'upload'
  target_url: string | null
  source_name: string | null
  status: string
  progress: number
  testing_modules: { security?: boolean; functional?: boolean }
  pages_discovered: number
  pages_tested: number
  pages_skipped: number
  total_issues: number
  error_message: string | null
  started_at: string | null
  completed_at: string | null
  created_at: string | null
}

interface WebScanPageItem {
  id: number
  page_url: string
  page_title: string | null
  http_status: number | null
  status: string
  load_time_ms: number | null
  issues_count: number
}

interface WebFindingItem {
  id: number
  category: string
  severity: string
  title: string
  description: string
  affected_url: string | null
  element_selector: string | null
  confidence: number | null
  detection_source: string | null
  probable_cause: string | null
  impact: string | null
  recommended_solution: string | null
}

interface FeedEntry {
  key: string
  type: string
  message: string
  timestamp: string
}

function severityBadgeClass(severity: string): string {
  const s = severity.toLowerCase()
  if (s === 'critical' || s === 'high') return 'badge-danger'
  if (s === 'medium') return 'badge-warning'
  if (s === 'low') return 'badge-info'
  return 'badge-neutral'
}

const WebScanDetails: React.FC = () => {
  const { id } = useParams<{ id: string }>()
  const navigate = useNavigate()
  const [scan, setScan] = useState<WebScanDetail | null>(null)
  const [pages, setPages] = useState<WebScanPageItem[]>([])
  const [findings, setFindings] = useState<WebFindingItem[]>([])
  const [events, setEvents] = useState<FeedEntry[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [categoryFilter, setCategoryFilter] = useState<'all' | 'security' | 'functional'>('all')
  const [severityFilter, setSeverityFilter] = useState<string>('all')
  const [busyAction, setBusyAction] = useState(false)
  const seenEventKeys = useRef<Set<string>>(new Set())

  const authHeaders = () => ({
    Authorization: `Bearer ${localStorage.getItem('auth')}`,
  })

  const loadSnapshot = useCallback(async () => {
    if (!id) return
    try {
      const [scanRes, pagesRes, findingsRes] = await Promise.all([
        axios.get(`${API_BASE_URL}/web-scans/${id}`, { headers: authHeaders() }),
        axios.get(`${API_BASE_URL}/web-scans/${id}/pages`, { headers: authHeaders() }),
        axios.get(`${API_BASE_URL}/web-scans/${id}/findings`, { headers: authHeaders() }),
      ])
      setScan(scanRes.data)
      setPages(Array.isArray(pagesRes.data) ? pagesRes.data : [])
      setFindings(Array.isArray(findingsRes.data) ? findingsRes.data : [])
      setError('')
    } catch (err: any) {
      setError(errorHandler(err))
    } finally {
      setLoading(false)
    }
  }, [id])

  useEffect(() => {
    seenEventKeys.current.clear()
    setEvents([])
    setLoading(true)
    loadSnapshot()
  }, [loadSnapshot])

  useEffect(() => {
    if (!id || !scan || TERMINAL_STATUSES.has(scan.status)) return

    const controller = new AbortController()
    const token = localStorage.getItem('auth')

    const pushEvent = (key: string, type: string, message: string, timestamp: string) => {
      if (!message || seenEventKeys.current.has(key)) return
      seenEventKeys.current.add(key)
      setEvents((prev) => [{ key, type, message, timestamp }, ...prev].slice(0, 60))
    }

    const connectStream = async () => {
      try {
        const res = await fetch(`${API_BASE_URL}/web-scans/${id}/events`, {
          headers: token ? { Authorization: `Bearer ${token}` } : {},
          signal: controller.signal,
        })
        if (!res.ok || !res.body) return
        const reader = res.body.getReader()
        const decoder = new TextDecoder()
        let buffer = ''

        while (true) {
          const { done, value } = await reader.read()
          if (done) break
          buffer += decoder.decode(value, { stream: true })
          const blocks = buffer.split('\n\n')
          buffer = blocks.pop() ?? ''

          for (const block of blocks) {
            const dataLine = block
              .split('\n')
              .find((line) => line.startsWith('data:'))
            if (!dataLine) continue
            try {
              const evt = JSON.parse(dataLine.slice(5).trim())
              const data = evt.data ?? {}
              const key = `sse-${evt.id ?? Math.random()}`
              const ts = evt.timestamp ?? new Date().toISOString()

              if (evt.type === 'scan_started') {
                pushEvent(key, evt.type, `Scan started (${data.website_url || data.source_name || 'target'})`, ts)
              } else if (evt.type === 'scan_status') {
                pushEvent(key, evt.type, String(data.message || data.stage || 'Scanning...'), ts)
              } else if (evt.type === 'scan_progress') {
                setScan((prev) =>
                  prev
                    ? {
                        ...prev,
                        progress: typeof data.progress === 'number' ? data.progress : prev.progress,
                        pages_tested: typeof data.pages_tested === 'number' ? data.pages_tested : prev.pages_tested,
                        pages_discovered:
                          typeof data.pages_discovered === 'number'
                            ? data.pages_discovered
                            : prev.pages_discovered,
                        pages_skipped:
                          typeof data.pages_skipped === 'number' ? data.pages_skipped : prev.pages_skipped,
                        total_issues: typeof data.total_issues === 'number' ? data.total_issues : prev.total_issues,
                      }
                    : prev
                )
                if (data.message) {
                  pushEvent(key, evt.type, String(data.message), ts)
                }
              } else if (evt.type === 'finding_detected') {
                pushEvent(
                  key,
                  evt.type,
                  `[${String(data.severity || 'info').toUpperCase()}] ${data.title || 'Finding detected'}`,
                  ts
                )
                loadSnapshot()
              } else if (
                evt.type === 'scan_completed' ||
                evt.type === 'scan_failed' ||
                evt.type === 'scan_cancelled'
              ) {
                pushEvent(
                  key,
                  evt.type,
                  String(data.message || data.error_message || evt.type.replace('_', ' ')),
                  ts
                )
                await loadSnapshot()
                return
              }
            } catch {
              // Ignore malformed SSE frame
            }
          }
        }
      } catch {
        // Fallback polling below handles reconnects/errors
      }
    }

    connectStream()
    const poll = window.setInterval(loadSnapshot, 3500)
    return () => {
      controller.abort()
      window.clearInterval(poll)
    }
  }, [id, scan?.status, loadSnapshot])

  const handleCancel = async () => {
    if (!id) return
    setBusyAction(true)
    try {
      await axios.post(`${API_BASE_URL}/web-scans/${id}/cancel`, {}, { headers: authHeaders() })
      await loadSnapshot()
    } catch (err: any) {
      setError(errorHandler(err))
    } finally {
      setBusyAction(false)
    }
  }

  const handleDelete = async () => {
    if (!id) return
    setBusyAction(true)
    try {
      await axios.delete(`${API_BASE_URL}/web-scans/${id}`, { headers: authHeaders() })
      navigate('/scanner')
    } catch (err: any) {
      setError(errorHandler(err))
      setBusyAction(false)
    }
  }

  const handleDownloadReport = async (format: 'html' | 'markdown' | 'json') => {
    if (!id) return
    try {
      const res = await axios.get(`${API_BASE_URL}/web-scans/${id}/report?format=${format}`, {
        headers: authHeaders(),
        responseType: 'blob',
      })
      const ext = format === 'markdown' ? 'md' : format
      const url = URL.createObjectURL(res.data)
      const link = document.createElement('a')
      link.href = url
      link.download = `webprobe-scan-${id}.${ext}`
      document.body.appendChild(link)
      link.click()
      link.remove()
      URL.revokeObjectURL(url)
    } catch (err: any) {
      setError(errorHandler(err))
    }
  }

  if (loading) {
    return (
      <div className="page-loading">
        <div className="loading-spinner-wrap">
          <svg className="loading-spinner" viewBox="0 0 24 24">
            <circle className="spinner-circle"></circle>
            <path className="spinner-path"></path>
          </svg>
          <p className="loading-text">Loading scan details...</p>
        </div>
      </div>
    )
  }

  if (error && !scan) {
    return (
      <div className="alert alert-error">
        <div className="alert-content">
          <strong className="alert-title">Error: </strong>
          <span className="alert-message">{error}</span>
        </div>
        <button type="button" onClick={() => navigate('/scanner')} className="btn btn-sm btn-outline">
          Back to Scanner
        </button>
      </div>
    )
  }

  if (!scan) return null

  const isActive = scan.status === 'running' || scan.status === 'queued'
  const filteredFindings = findings.filter((item) => {
    if (categoryFilter !== 'all' && item.category !== categoryFilter) return false
    if (severityFilter !== 'all' && item.severity !== severityFilter) return false
    return true
  })

  return (
    <div className="dashboard-page">
      <div className="dashboard-container">
        <div className="dashboard-content">
          <div className="page-header-row" style={{ flexWrap: 'wrap', gap: '1rem' }}>
            <div>
              <h1 className="page-title">
                Scan #{scan.id} — {scan.target_url || scan.source_name || 'Upload'}
              </h1>
              <p className="page-subtitle">
                Type: <strong style={{ textTransform: 'capitalize' }}>{scan.target_type}</strong> · Modules:{' '}
                {[
                  scan.testing_modules?.security ? 'Security' : null,
                  scan.testing_modules?.functional ? 'Functional' : null,
                ]
                  .filter(Boolean)
                  .join(', ') || 'None'}
              </p>
            </div>
            <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap' }}>
              {isActive && (
                <button
                  type="button"
                  onClick={handleCancel}
                  disabled={busyAction}
                  className="btn btn-danger btn-sm"
                >
                  Cancel Scan
                </button>
              )}
              <button
                type="button"
                onClick={() => handleDownloadReport('html')}
                className="btn btn-outline btn-sm"
              >
                Export HTML
              </button>
              <button
                type="button"
                onClick={() => handleDownloadReport('markdown')}
                className="btn btn-outline btn-sm"
              >
                Export MD
              </button>
              <button
                type="button"
                onClick={() => handleDownloadReport('json')}
                className="btn btn-outline btn-sm"
              >
                Export JSON
              </button>
              <button
                type="button"
                onClick={handleDelete}
                disabled={busyAction}
                className="btn btn-outline btn-sm"
              >
                Delete
              </button>
              <button
                type="button"
                onClick={() => navigate('/scanner')}
                className="btn btn-primary btn-sm"
              >
                New Scan
              </button>
            </div>
          </div>

          {error && (
            <div className="alert alert-error" style={{ marginBottom: '1rem' }}>
              <div className="alert-content">
                <strong className="alert-title">Error: </strong>
                <span className="alert-message">{error}</span>
              </div>
            </div>
          )}

          {scan.error_message && (
            <div className="alert alert-error" style={{ marginBottom: '1rem' }}>
              <div className="alert-content">
                <strong className="alert-title">Scan failed: </strong>
                <span className="alert-message">{scan.error_message}</span>
              </div>
            </div>
          )}

          <div className="stats-grid" style={{ marginBottom: '1.5rem' }}>
            <div className="stat-card">
              <div className="stat-card-inner">
                <div className="stat-info">
                  <p className="stat-label">Status</p>
                  <p className="stat-value" style={{ textTransform: 'capitalize', fontSize: '1.25rem' }}>
                    {scan.status} ({scan.progress}%)
                  </p>
                </div>
              </div>
            </div>
            <div className="stat-card">
              <div className="stat-card-inner">
                <div className="stat-info">
                  <p className="stat-label">Pages / Files Tested</p>
                  <p className="stat-value">
                    {scan.pages_tested} / {scan.pages_discovered}
                  </p>
                </div>
              </div>
            </div>
            <div className="stat-card">
              <div className="stat-card-inner">
                <div className="stat-info">
                  <p className="stat-label">Total Findings</p>
                  <p className="stat-value">{scan.total_issues}</p>
                </div>
              </div>
            </div>
          </div>

          {events.length > 0 && (
            <div className="card" style={{ marginBottom: '1.5rem' }}>
              <div className="card-header">
                <h2 className="card-title">Live Activity</h2>
              </div>
              <div className="card-body" style={{ maxHeight: '220px', overflowY: 'auto' }}>
                <ul style={{ listStyle: 'none', padding: 0, margin: 0, display: 'grid', gap: '0.45rem' }}>
                  {events.map((evt) => (
                    <li key={evt.key} className="activity-subtitle" style={{ fontFamily: 'var(--font-mono)', fontSize: '0.82rem' }}>
                      [{new Date(evt.timestamp).toLocaleTimeString()}] {evt.message}
                    </li>
                  ))}
                </ul>
              </div>
            </div>
          )}

          <div className="card" style={{ marginBottom: '1.5rem' }}>
            <div className="card-header" style={{ display: 'flex', justifyContent: 'space-between', flexWrap: 'wrap', gap: '0.75rem' }}>
              <h2 className="card-title">Findings ({filteredFindings.length})</h2>
              <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap' }}>
                <select
                  className="form-input"
                  style={{ width: 'auto', padding: '0.35rem 0.65rem' }}
                  value={categoryFilter}
                  onChange={(e) => setCategoryFilter(e.target.value as 'all' | 'security' | 'functional')}
                >
                  <option value="all">All Categories</option>
                  <option value="security">Security</option>
                  <option value="functional">Functional</option>
                </select>
                <select
                  className="form-input"
                  style={{ width: 'auto', padding: '0.35rem 0.65rem' }}
                  value={severityFilter}
                  onChange={(e) => setSeverityFilter(e.target.value)}
                >
                  <option value="all">All Severities</option>
                  <option value="critical">Critical</option>
                  <option value="high">High</option>
                  <option value="medium">Medium</option>
                  <option value="low">Low</option>
                  <option value="info">Info</option>
                </select>
              </div>
            </div>
            <div className="card-body">
              {filteredFindings.length === 0 ? (
                <p className="activity-subtitle">
                  {isActive ? 'Scanning in progress...' : 'No findings match the selected filters.'}
                </p>
              ) : (
                <div style={{ display: 'grid', gap: '1rem' }}>
                  {filteredFindings.map((finding) => (
                    <div
                      key={finding.id}
                      style={{
                        border: '1px solid var(--border-color)',
                        borderRadius: 'var(--radius-md)',
                        padding: '1rem',
                        background: 'var(--bg-subtle)',
                      }}
                    >
                      <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', flexWrap: 'wrap', marginBottom: '0.5rem' }}>
                        <span className={`badge ${severityBadgeClass(finding.severity)}`}>
                          {finding.severity.toUpperCase()}
                        </span>
                        <span className="badge badge-neutral" style={{ textTransform: 'capitalize' }}>
                          {finding.category}
                        </span>
                        <strong>{finding.title}</strong>
                      </div>
                      {finding.affected_url && (
                        <p className="activity-subtitle" style={{ fontFamily: 'var(--font-mono)', fontSize: '0.8rem', marginBottom: '0.4rem' }}>
                          {finding.affected_url}
                        </p>
                      )}
                      <p style={{ marginBottom: '0.5rem' }}>{finding.description}</p>
                      {finding.probable_cause && (
                        <p className="activity-subtitle" style={{ marginBottom: '0.25rem' }}>
                          <strong>Probable cause:</strong> {finding.probable_cause}
                        </p>
                      )}
                      {finding.impact && (
                        <p className="activity-subtitle" style={{ marginBottom: '0.25rem' }}>
                          <strong>Impact:</strong> {finding.impact}
                        </p>
                      )}
                      {finding.recommended_solution && (
                        <p className="activity-subtitle" style={{ marginBottom: 0 }}>
                          <strong>Recommended fix:</strong> {finding.recommended_solution}
                        </p>
                      )}
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>

          <div className="card">
            <div className="card-header">
              <h2 className="card-title">Tested Pages &amp; Files ({pages.length})</h2>
            </div>
            <div className="card-body" style={{ padding: 0 }}>
              <div className="table-wrapper">
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>URL / Path</th>
                      <th>HTTP</th>
                      <th>Status</th>
                      <th>Load (ms)</th>
                      <th>Issues</th>
                    </tr>
                  </thead>
                  <tbody>
                    {pages.length === 0 ? (
                      <tr>
                        <td colSpan={5} className="table-empty">
                          No pages or files recorded yet.
                        </td>
                      </tr>
                    ) : (
                      pages.map((page) => (
                        <tr key={page.id}>
                          <td className="font-mono" style={{ fontSize: '0.82rem' }}>{page.page_url}</td>
                          <td>{page.http_status ?? '—'}</td>
                          <td>{page.status}</td>
                          <td>{page.load_time_ms ?? '—'}</td>
                          <td>{page.issues_count}</td>
                        </tr>
                      ))
                    )}
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}

export default WebScanDetails
