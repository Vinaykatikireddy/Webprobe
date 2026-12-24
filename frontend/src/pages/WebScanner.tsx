import React, { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import axios from 'axios'
import { errorHandler } from '../utils/errorHandler'
import { buildZipFromFolderFiles } from '../utils/zipBuilder'

const API_BASE_URL = import.meta.env.VITE_AWVS_BASE_URL
const MAX_ARCHIVE_BYTES = 50 * 1024 * 1024
const MAX_FOLDER_BYTES = 150 * 1024 * 1024

type TargetType = 'website' | 'upload'

type UploadChoice =
  | { kind: 'file'; file: File }
  | { kind: 'folder'; files: File[]; folderName: string }
  | null

interface WebScanSummary {
  id: number
  target_type: 'website' | 'upload'
  target_url: string | null
  source_name: string | null
  status: string
  progress: number
  pages_tested: number
  pages_discovered: number
  total_issues: number
  created_at: string | null
}

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`
}

const WebScanner: React.FC = () => {
  const navigate = useNavigate()
  const [targetType, setTargetType] = useState<TargetType>('website')
  const [websiteUrl, setWebsiteUrl] = useState('')
  const [pageLimit, setPageLimit] = useState(25)
  const [crawlDepth, setCrawlDepth] = useState(2)
  const [uploadChoice, setUploadChoice] = useState<UploadChoice>(null)
  const [securityEnabled, setSecurityEnabled] = useState(true)
  const [functionalEnabled, setFunctionalEnabled] = useState(true)
  const [authorized, setAuthorized] = useState(false)
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState('')
  const [recentScans, setRecentScans] = useState<WebScanSummary[]>([])
  const [loadingScans, setLoadingScans] = useState(true)

  const authHeaders = () => ({
    Authorization: `Bearer ${localStorage.getItem('auth')}`,
  })

  useEffect(() => {
    const fetchRecent = async () => {
      try {
        const res = await axios.get(`${API_BASE_URL}/web-scans?limit=10`, {
          headers: authHeaders(),
        })
        setRecentScans(Array.isArray(res.data) ? res.data : [])
      } catch {
        // Non-fatal if empty or offline
      } finally {
        setLoadingScans(false)
      }
    }
    fetchRecent()
  }, [])

  const handleSingleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]
    if (!file) return
    setUploadChoice({ kind: 'file', file })
    setError('')
  }

  const handleFolderChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const files = Array.from(e.target.files ?? [])
    if (files.length === 0) return
    const firstPath = files[0].webkitRelativePath || files[0].name
    const folderName = firstPath.split('/')[0] || 'project-folder'
    setUploadChoice({ kind: 'folder', files, folderName })
    setError('')
  }

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setError('')

    if (!securityEnabled && !functionalEnabled) {
      setError('Select at least one testing module (Security or Functional).')
      return
    }
    if (!authorized) {
      setError('Please confirm that you are authorized to test this target.')
      return
    }

    setSubmitting(true)
    try {
      if (targetType === 'website') {
        if (!websiteUrl.trim()) {
          setError('Enter a website URL to scan.')
          setSubmitting(false)
          return
        }
        const res = await axios.post(
          `${API_BASE_URL}/web-scans`,
          {
            website_url: websiteUrl.trim(),
            page_limit: pageLimit,
            crawl_depth: crawlDepth,
            authorized: true,
            testing_modules: {
              security: securityEnabled,
              functional: functionalEnabled,
            },
          },
          { headers: authHeaders() }
        )
        navigate(`/web-scan/${res.data.id}`)
        return
      }

      if (!uploadChoice) {
        setError('Select a ZIP archive, source file, or project folder to upload.')
        setSubmitting(false)
        return
      }

      let uploadFile: File
      if (uploadChoice.kind === 'file') {
        if (uploadChoice.file.size > MAX_ARCHIVE_BYTES) {
          setError('Uploaded files must be 50 MB or smaller.')
          setSubmitting(false)
          return
        }
        uploadFile = uploadChoice.file
      } else {
        const totalSize = uploadChoice.files.reduce((sum, f) => sum + f.size, 0)
        if (totalSize > MAX_FOLDER_BYTES) {
          setError('Project folders must be 150 MB or smaller before compression.')
          setSubmitting(false)
          return
        }
        uploadFile = await buildZipFromFolderFiles(
          uploadChoice.files,
          uploadChoice.folderName
        )
        if (uploadFile.size > MAX_ARCHIVE_BYTES) {
          setError('Compressed folder exceeds the 50 MB upload limit.')
          setSubmitting(false)
          return
        }
      }

      const formData = new FormData()
      formData.append('file', uploadFile)
      formData.append('authorized', 'true')
      formData.append('page_limit', String(pageLimit))
      formData.append('crawl_depth', String(crawlDepth))
      formData.append('security_enabled', String(securityEnabled))
      formData.append('functional_enabled', String(functionalEnabled))

      const res = await axios.post(`${API_BASE_URL}/web-scans/upload`, formData, {
        headers: authHeaders(),
      })
      navigate(`/web-scan/${res.data.id}`)
    } catch (err: any) {
      setError(errorHandler(err))
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="dashboard-page">
      <div className="dashboard-container">
        <div className="dashboard-content">
          <div className="page-header-row">
            <div>
              <h1 className="page-title">Website & Source Scanner</h1>
              <p className="page-subtitle">
                Run security and functional testing against any live website URL or uploaded file/folder.
              </p>
            </div>
            <button
              type="button"
              onClick={() => navigate('/dashboard')}
              className="btn btn-outline btn-sm"
            >
              Back to Dashboard
            </button>
          </div>

          {error && (
            <div className="alert alert-error" style={{ marginBottom: '1.25rem' }}>
              <div className="alert-content">
                <strong className="alert-title">Error: </strong>
                <span className="alert-message">{error}</span>
              </div>
            </div>
          )}

          <div className="card" style={{ marginBottom: '1.5rem' }}>
            <div className="card-header">
              <h2 className="card-title">Configure Scan</h2>
            </div>
            <div className="card-body">
              <form onSubmit={handleSubmit} className="auth-form" style={{ gap: '1.25rem' }}>
                <div>
                  <label className="form-label">Target Source</label>
                  <div style={{ display: 'flex', gap: '0.75rem', flexWrap: 'wrap', marginTop: '0.4rem' }}>
                    <button
                      type="button"
                      className={`btn btn-sm ${targetType === 'website' ? 'btn-primary' : 'btn-outline'}`}
                      onClick={() => {
                        setTargetType('website')
                        setError('')
                      }}
                    >
                      Website URL
                    </button>
                    <button
                      type="button"
                      className={`btn btn-sm ${targetType === 'upload' ? 'btn-primary' : 'btn-outline'}`}
                      onClick={() => {
                        setTargetType('upload')
                        setError('')
                      }}
                    >
                      File / Folder Upload
                    </button>
                  </div>
                </div>

                {targetType === 'website' ? (
                  <div style={{ display: 'grid', gap: '1rem' }}>
                    <div className="form-group">
                      <label htmlFor="website-url" className="form-label">
                        Website URL
                      </label>
                      <input
                        id="website-url"
                        type="text"
                        className="form-input"
                        placeholder="https://example.com"
                        value={websiteUrl}
                        onChange={(e) => setWebsiteUrl(e.target.value)}
                      />
                    </div>
                    <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))', gap: '1rem' }}>
                      <div className="form-group">
                        <label htmlFor="page-limit" className="form-label">
                          Page Limit (1–100)
                        </label>
                        <input
                          id="page-limit"
                          type="number"
                          min={1}
                          max={100}
                          className="form-input"
                          value={pageLimit}
                          onChange={(e) => setPageLimit(Math.max(1, Math.min(100, Number(e.target.value) || 25)))}
                        />
                      </div>
                      <div className="form-group">
                        <label htmlFor="crawl-depth" className="form-label">
                          Crawl Depth (0–5)
                        </label>
                        <input
                          id="crawl-depth"
                          type="number"
                          min={0}
                          max={5}
                          className="form-input"
                          value={crawlDepth}
                          onChange={(e) => setCrawlDepth(Math.max(0, Math.min(5, Number(e.target.value) || 0)))}
                        />
                      </div>
                    </div>
                  </div>
                ) : (
                  <div style={{ display: 'grid', gap: '1rem' }}>
                    <div style={{ display: 'flex', gap: '0.75rem', flexWrap: 'wrap' }}>
                      <label className="btn btn-outline btn-sm" style={{ cursor: 'pointer' }}>
                        Choose ZIP or File
                        <input
                          type="file"
                          style={{ display: 'none' }}
                          onChange={handleSingleFileChange}
                        />
                      </label>
                      <label className="btn btn-outline btn-sm" style={{ cursor: 'pointer' }}>
                        Choose Project Folder
                        <input
                          type="file"
                          // @ts-expect-error webkitdirectory is supported by Chromium/Firefox/Safari
                          webkitdirectory=""
                          directory=""
                          multiple
                          style={{ display: 'none' }}
                          onChange={handleFolderChange}
                        />
                      </label>
                    </div>
                    {uploadChoice && (
                      <p className="activity-subtitle" style={{ margin: 0 }}>
                        Selected:{' '}
                        <strong>
                          {uploadChoice.kind === 'file'
                            ? `${uploadChoice.file.name} (${formatBytes(uploadChoice.file.size)})`
                            : `${uploadChoice.folderName}/ (${uploadChoice.files.length} files, ${formatBytes(
                                uploadChoice.files.reduce((sum, f) => sum + f.size, 0)
                              )})`}
                        </strong>
                      </p>
                    )}
                  </div>
                )}

                <div>
                  <label className="form-label">Testing Modules</label>
                  <div style={{ display: 'grid', gap: '0.65rem', marginTop: '0.4rem' }}>
                    <label style={{ display: 'flex', alignItems: 'flex-start', gap: '0.6rem', cursor: 'pointer' }}>
                      <input
                        type="checkbox"
                        checked={securityEnabled}
                        onChange={(e) => setSecurityEnabled(e.target.checked)}
                        style={{ marginTop: '0.2rem' }}
                      />
                      <span>
                        <strong>Security Testing</strong> — Passive HTTP header &amp; cookie checks, optional OWASP ZAP passive audit, and static source analysis for secrets &amp; unsafe patterns.
                      </span>
                    </label>
                    <label style={{ display: 'flex', alignItems: 'flex-start', gap: '0.6rem', cursor: 'pointer' }}>
                      <input
                        type="checkbox"
                        checked={functionalEnabled}
                        onChange={(e) => setFunctionalEnabled(e.target.checked)}
                        style={{ marginTop: '0.2rem' }}
                      />
                      <span>
                        <strong>Functional Testing</strong> — Crawl &amp; HTTP error checks, slow response detection, broken linked assets, and invalid HTML navigation/form elements.
                      </span>
                    </label>
                  </div>
                </div>

                <label style={{ display: 'flex', alignItems: 'center', gap: '0.6rem', cursor: 'pointer' }}>
                  <input
                    type="checkbox"
                    checked={authorized}
                    onChange={(e) => setAuthorized(e.target.checked)}
                  />
                  <span>
                    I confirm I am authorized to test this website or source code.
                  </span>
                </label>

                <div>
                  <button
                    type="submit"
                    className="btn btn-primary"
                    disabled={submitting}
                  >
                    {submitting ? 'Starting Scan...' : 'Start Scan'}
                  </button>
                </div>
              </form>
            </div>
          </div>

          <div className="card">
            <div className="card-header">
              <h2 className="card-title">Recent Website &amp; Source Scans</h2>
            </div>
            <div className="card-body" style={{ padding: 0 }}>
              {loadingScans ? (
                <p style={{ padding: '1rem' }} className="activity-subtitle">Loading scans...</p>
              ) : recentScans.length === 0 ? (
                <p style={{ padding: '1rem' }} className="activity-subtitle">
                  No website or source scans yet. Start your first scan above.
                </p>
              ) : (
                <div className="table-wrapper">
                  <table className="data-table">
                    <thead>
                      <tr>
                        <th>ID</th>
                        <th>Target</th>
                        <th>Type</th>
                        <th>Status</th>
                        <th>Issues</th>
                        <th>Actions</th>
                      </tr>
                    </thead>
                    <tbody>
                      {recentScans.map((scan) => (
                        <tr key={scan.id}>
                          <td className="font-mono">#{scan.id}</td>
                          <td>{scan.target_url || scan.source_name || 'Upload'}</td>
                          <td style={{ textTransform: 'capitalize' }}>{scan.target_type}</td>
                          <td>
                            <span
                              className={`badge ${
                                scan.status === 'completed'
                                  ? 'badge-success'
                                  : scan.status === 'running' || scan.status === 'queued'
                                  ? 'badge-warning'
                                  : scan.status === 'cancelled'
                                  ? 'badge-neutral'
                                  : 'badge-danger'
                              }`}
                            >
                              {scan.status}
                            </span>
                          </td>
                          <td>{scan.total_issues}</td>
                          <td>
                            <button
                              type="button"
                              className="btn btn-sm btn-outline"
                              onClick={() => navigate(`/web-scan/${scan.id}`)}
                            >
                              View
                            </button>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}

export default WebScanner
