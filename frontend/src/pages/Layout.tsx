import React, { useEffect, useState } from 'react'
import { Link, Outlet, useLocation, useNavigate } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import logoSvg from '../logo.svg'

type Theme = 'dark' | 'light'

const getInitialTheme = (): Theme => {
  if (typeof window === 'undefined') return 'dark'
  const stored = window.localStorage.getItem('theme')
  if (stored === 'light' || stored === 'dark') return stored
  return window.matchMedia('(prefers-color-scheme: light)').matches ? 'light' : 'dark'
}

const Layout: React.FC = () => {
  const { user, loading, logout } = useAuth()
  const location = useLocation()
  const navigate = useNavigate()

  const navigationItems = [
    { path: '/', name: 'Home' },
    { path: '/dashboard', name: 'Dashboard' },
    { path: '/scanner', name: 'Scanner' },
    { path: '/labs', name: 'Labs' },
    { path: '/profile', name: 'Profile' },
  ]

  const [mobileMenuOpen, setMobileMenuOpen] = useState(false)
  const [theme, setTheme] = useState<Theme>(getInitialTheme)

  useEffect(() => {
    document.documentElement.setAttribute('data-theme', theme)
    window.localStorage.setItem('theme', theme)
  }, [theme])

  // Close the mobile menu when the route changes.
  useEffect(() => {
    setMobileMenuOpen(false)
  }, [location.pathname])

  return (
    <div className="app-layout">

      {/* Header */}
      <header className="site-header">
        <div className="header-container">
          <div className="header-inner">

            {/* Logo */}
            <div className="header-brand">
              <Link to="/" className="brand-link">
                <img
                  className="brand-logo"
                  src={logoSvg}
                  alt="Webprobe ai"
                />
                <span className="brand-name">Webprobe ai</span>
              </Link>
            </div>

            {/* Desktop Navigation */}
            {user && (
              <nav className="desktop-nav">
                {navigationItems.map((item) => {
                  const isActive = location.pathname === item.path

                  return (
                    <Link
                      key={item.path}
                      to={item.path}
                      aria-current={isActive ? 'page' : undefined}
                      className={`nav-link ${isActive ? 'active' : ''}`}
                    >
                      {item.name}
                    </Link>
                  )
                })}
              </nav>
            )}

            {/* Mobile Hamburger */}
            {user && (
              <div className="mobile-nav-toggle-wrap">
                <button
                  type="button"
                  onClick={() => setMobileMenuOpen(!mobileMenuOpen)}
                  className="mobile-menu-btn"
                  aria-label="Toggle navigation menu"
                  aria-expanded={mobileMenuOpen}
                >
                  {mobileMenuOpen ? (
                    <svg
                      className="icon-menu"
                      fill="none"
                      stroke="currentColor"
                      viewBox="0 0 24 24"
                    >
                      <path
                        strokeLinecap="round"
                        strokeLinejoin="round"
                        strokeWidth={2}
                        d="M6 18L18 6M6 6l12 12"
                      />
                    </svg>
                  ) : (
                    <svg
                      className="icon-menu"
                      fill="none"
                      stroke="currentColor"
                      viewBox="0 0 24 24"
                    >
                      <path
                        strokeLinecap="round"
                        strokeLinejoin="round"
                        strokeWidth={2}
                        d="M4 6h16M4 12h16M4 18h16"
                      />
                    </svg>
                  )}
                </button>

                {/* Mobile Menu */}
                {mobileMenuOpen && (
                  <nav className="mobile-menu-dropdown">
                    {navigationItems.map((item) => {
                      const isActive = location.pathname === item.path

                      return (
                        <Link
                          key={item.path}
                          to={item.path}
                          aria-current={isActive ? 'page' : undefined}
                          className={`mobile-nav-link ${isActive ? 'active' : ''}`}
                        >
                          {item.name}
                        </Link>
                      )
                    })}
                  </nav>
                )}
              </div>
            )}

            {/* Account / theme */}
            <div className="header-auth">
              <button
                type="button"
                className="theme-toggle"
                onClick={() => setTheme(theme === 'dark' ? 'light' : 'dark')}
                aria-label={`Switch to ${theme === 'dark' ? 'light' : 'dark'} theme`}
                title={`Switch to ${theme === 'dark' ? 'light' : 'dark'} theme`}
              >
                {theme === 'dark' ? (
                  <svg fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.8}>
                    <path strokeLinecap="round" strokeLinejoin="round" d="M12 3v1.5M12 19.5V21M4.22 4.22l1.06 1.06M18.72 18.72l1.06 1.06M3 12h1.5M19.5 12H21M4.22 19.78l1.06-1.06M18.72 5.28l1.06-1.06" />
                    <circle cx="12" cy="12" r="4" />
                  </svg>
                ) : (
                  <svg fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={1.8}>
                    <path strokeLinecap="round" strokeLinejoin="round" d="M20.5 14.2A8.5 8.5 0 019.8 3.5 7 7 0 0020.5 14.2z" />
                  </svg>
                )}
              </button>

              {loading ? (
                <div className="auth-loading">
                  <span className="auth-loading-text">Loading…</span>
                </div>
              ) : user ? (
                <div className="user-profile-bar">
                  <button
                    onClick={() => logout(navigate)}
                    className="btn btn-sm btn-outline btn-logout"
                  >
                    Log out
                  </button>
                </div>
              ) : (
                <div className="auth-links">
                  <Link
                    to="/login"
                    className="btn btn-sm btn-outline"
                  >
                    Log in
                  </Link>

                  <Link
                    to="/register"
                    className="btn btn-sm btn-primary"
                  >
                    Register
                  </Link>
                </div>
              )}
            </div>
          </div>
        </div>
      </header>


      {/* Main content */}
      <main className="main-content">
        <Outlet />
      </main>

      {/* Footer */}
      <footer className="site-footer">
        <div className="footer-container footer-inner">
          <p className="footer-text">
            Webprobe ai — Security and functional testing for any website, source archive, or practice lab.
          </p>
          <span className="footer-note">Authorized testing only</span>
        </div>
      </footer>
    </div>
  )
}

export default Layout
