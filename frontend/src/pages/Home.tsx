import React from 'react'
import { Link } from 'react-router-dom'

const Home: React.FC = () => {
    const isAuthenticated = Boolean(localStorage.getItem('auth'))

    return (
        <div className="home-page">
            <section className="hero-section">
                <div className="hero-content">
                    <p className="hero-kicker">
                        <span className="status-dot" aria-hidden="true" />
                        Security &amp; functional testing
                    </p>
                    <h1 className="hero-title">
                        Test any website, archive, or practice lab with confidence.
                    </h1>
                    <p className="hero-description">
                        Webprobe ai runs passive security audits, functional health checks, and
                        static source analysis on any website URL or uploaded file/folder — plus
                        isolated practice labs with an autonomous AI analyst.
                    </p>
                    <div className="hero-actions">
                        <Link
                            to={isAuthenticated ? '/scanner' : '/login'}
                            className="btn btn-primary btn-lg"
                        >
                            {isAuthenticated ? 'Open Web Scanner' : 'Get Started'}
                        </Link>
                        <Link to="/labs" className="btn btn-outline btn-lg">
                            Browse labs
                        </Link>
                    </div>
                    <p className="hero-fineprint">
                        Enter any URL, upload a ZIP/folder, or practice on isolated targets.
                    </p>
                </div>

                <div className="hero-panel" aria-hidden="true">
                    <div className="panel-bar">
                        <span className="panel-dot" />
                        <span className="panel-dot" />
                        <span className="panel-dot" />
                        <span className="panel-title">Webprobe ai / web-scan</span>
                    </div>
                    <div className="panel-body">
                        <p className="panel-line">
                            <span className="panel-prompt">$</span>
                            <span>webprobe scan --target https://example.com</span>
                        </p>
                        <p className="panel-line panel-muted">
                            GET / (checking security headers &amp; functional health)
                        </p>
                        <p className="panel-line">
                            <span className="panel-status">✓</span>
                            <span>Authentication bypass verified</span>
                        </p>
                        <div className="panel-result">
                            <span className="badge badge-danger">High</span>
                            <span>SQL injection</span>
                        </div>
                        <p className="panel-line panel-muted">
                            <span className="panel-prompt">›</span>
                            <span>Writing remediation guidance</span>
                            <span className="panel-cursor" />
                        </p>
                    </div>
                </div>
            </section>

            <section className="features-section">
                <div className="section-header">
                    <h2 className="section-title">Practice the parts that matter</h2>
                    <p className="section-subtitle">
                        Each lab is built around a real web vulnerability, with the evidence you
                        need to understand it.
                    </p>
                </div>

                <div className="features-grid">
                    <div className="feature-card">
                        <div className="feature-icon-wrap">
                            <svg className="feature-icon" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.8}>
                                <path strokeLinecap="round" strokeLinejoin="round" d="M12 15v2m-6 4h12a2 2 0 002-2v-6a2 2 0 00-2-2H6a2 2 0 00-2 2v6a2 2 0 002 2zm10-10V7a4 4 0 00-8 0v4h8z" />
                            </svg>
                        </div>
                        <div className="feature-info">
                            <h3 className="feature-title">Isolated targets</h3>
                            <p className="feature-desc">
                                Every lab runs in a controlled environment, so you can experiment
                                without risk.
                            </p>
                        </div>
                    </div>

                    <div className="feature-card">
                        <div className="feature-icon-wrap">
                            <svg className="feature-icon" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.8}>
                                <path strokeLinecap="round" strokeLinejoin="round" d="M12 3l1.7 4.3L18 9l-4.3 1.7L12 15l-1.7-4.3L6 9l4.3-1.7L12 3z" />
                                <path strokeLinecap="round" strokeLinejoin="round" d="M18.5 15l.8 2L21.5 18l-2.2.8-.8 2-.8-2L15.5 18l2.2-1 .8-2z" />
                            </svg>
                        </div>
                        <div className="feature-info">
                            <h3 className="feature-title">AI analysis</h3>
                            <p className="feature-desc">
                                Findings come with a plain-language explanation and a secure-code
                                recommendation.
                            </p>
                        </div>
                    </div>

                    <div className="feature-card">
                        <div className="feature-icon-wrap">
                            <svg className="feature-icon" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.8}>
                                <circle cx="12" cy="12" r="9" />
                                <path strokeLinecap="round" strokeLinejoin="round" d="M3 12h18M12 3c2.4 2.5 3.7 5.6 3.7 9s-1.3 6.5-3.7 9c-2.4-2.5-3.7-5.6-3.7-9S9.6 5.5 12 3z" />
                            </svg>
                        </div>
                        <div className="feature-info">
                            <h3 className="feature-title">Live applications</h3>
                            <p className="feature-desc">
                                Test against running web apps, not static quizzes or multiple-choice
                                questions.
                            </p>
                        </div>
                    </div>

                    <div className="feature-card">
                        <div className="feature-icon-wrap">
                            <svg className="feature-icon" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.8}>
                                <path strokeLinecap="round" strokeLinejoin="round" d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.6a1 1 0 01.7.3l5.4 5.4a1 1 0 01.3.7V19a2 2 0 01-2 2z" />
                            </svg>
                        </div>
                        <div className="feature-info">
                            <h3 className="feature-title">Readable evidence</h3>
                            <p className="feature-desc">
                                Requests, responses, and reproduction steps are captured for every
                                confirmed issue.
                            </p>
                        </div>
                    </div>
                </div>
            </section>

            <section className="how-it-works-section">
                <div className="section-header">
                    <h2 className="section-title">From first login to your first finding</h2>
                    <p className="section-subtitle">
                        A short, repeatable loop for learning how attacks work and how to stop them.
                    </p>
                </div>

                <div className="steps-container">
                    <div className="steps-grid">
                        <div className="step-card">
                            <div className="step-number-wrap">
                                <span className="step-number">01</span>
                            </div>
                            <h3 className="step-title">Create an account</h3>
                            <p className="step-desc">
                                Sign in to track scans and keep your reports in one place.
                            </p>
                        </div>

                        <div className="step-card">
                            <div className="step-number-wrap">
                                <span className="step-number">02</span>
                            </div>
                            <h3 className="step-title">Choose a lab</h3>
                            <p className="step-desc">
                                Pick a target built around SQL injection, XSS, IDOR, or file
                                upload.
                            </p>
                        </div>

                        <div className="step-card">
                            <div className="step-number-wrap">
                                <span className="step-number">03</span>
                            </div>
                            <h3 className="step-title">Run the analyst</h3>
                            <p className="step-desc">
                                Start an autonomous assessment and watch the trace as it tests
                                hypotheses.
                            </p>
                        </div>

                        <div className="step-card">
                            <div className="step-number-wrap">
                                <span className="step-number">04</span>
                            </div>
                            <h3 className="step-title">Read the evidence</h3>
                            <p className="step-desc">
                                Review the request, response, and severity behind each confirmed
                                finding.
                            </p>
                        </div>

                        <div className="step-card">
                            <div className="step-number-wrap">
                                <span className="step-number">05</span>
                            </div>
                            <h3 className="step-title">Fix and retry</h3>
                            <p className="step-desc">
                                Apply the recommended fix, then rerun the scan to verify it worked.
                            </p>
                        </div>
                    </div>
                </div>
            </section>

            <section className="cta-band">
                <div className="cta-copy">
                    <h2 className="cta-title">Ready to find your first vulnerability?</h2>
                    <p className="cta-text">
                        Create an account, choose a target, and let the AI analyst walk you through
                        the result.
                    </p>
                </div>
                <div className="cta-actions">
                    <Link
                        to={isAuthenticated ? '/labs' : '/register'}
                        className="btn btn-primary"
                    >
                        {isAuthenticated ? 'Open the labs' : 'Create an account'}
                    </Link>
                </div>
            </section>
        </div>
    )
}

export default Home
