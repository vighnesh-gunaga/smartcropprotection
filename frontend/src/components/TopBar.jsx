import React from "react";
import { Link } from "react-router-dom";
import {
  ShieldCheck,
  RefreshCw,
  Sun,
  Moon,
  Menu,
  Bell,
  User,
  ChevronRight,
} from "lucide-react";
import { useTheme } from "../context/ThemeContext";
import { useAuth } from "../context/AuthContext";

export default function TopBar({
  title = "Smart Crop Protection System",
  subtitle = "AI-Powered Wildlife Intrusion Monitoring & Deterrent Platform",
  breadcrumb = "Dashboard",
  isHome = true,
  health = null,
  connectionStatus = "checking",
  onRefreshHealth,
  onOpenMobileMenu,
  activeAlertsCount = 0,
}) {
  const { isDark, toggleTheme } = useTheme();
  const { user, isAuthenticated } = useAuth();

  const toggleTooltip = isDark
    ? "Switch to Light Mode (Daylight)"
    : "Switch to Dark Mode (Night Watch)";

  return (
    <header className="topbar">
      <div className="topbar-left">
        {onOpenMobileMenu && (
          <button
            type="button"
            className="topbar-menu-btn"
            onClick={onOpenMobileMenu}
            aria-label="Open navigation menu"
            aria-controls="app-sidebar"
          >
            <Menu size={20} />
          </button>
        )}

        <div className="topbar-title-wrap">
          <ShieldCheck className="topbar-icon" size={30} />

          <div>
            <nav className="topbar-breadcrumb" aria-label="Breadcrumb">
              <Link to="/" className="breadcrumb-link">
                Farm Home
              </Link>
              {!isHome && (
                <>
                  <ChevronRight size={13} aria-hidden="true" />
                  <span className="breadcrumb-current" aria-current="page">
                    {breadcrumb}
                  </span>
                </>
              )}
            </nav>

            <h1>{title}</h1>
            <p>{subtitle}</p>
          </div>
        </div>
      </div>

      <div className="topbar-actions">
        {/* Quick Active Alerts Shortcut */}
        <Link
          to="/alerts"
          className="topbar-icon-btn"
          title={
            activeAlertsCount > 0
              ? `${activeAlertsCount} active animal alerts`
              : "View Animal Alerts"
          }
          aria-label={
            activeAlertsCount > 0
              ? `Animal Alerts (${activeAlertsCount} active)`
              : "View Animal Alerts"
          }
        >
          <Bell size={16} />
          {activeAlertsCount > 0 && (
            <span className="topbar-alert-count">{activeAlertsCount}</span>
          )}
        </Link>

        {/* Backend Connection Status Pill */}
        <div className={`status-pill status-${connectionStatus}`}>
          <span className="status-dot" />

          <span>
            {connectionStatus === "connected" &&
              `Backend Online (${health?.version || "v1"})`}
            {connectionStatus === "checking" && "Checking Backend..."}
            {connectionStatus === "error" && "Backend Disconnected"}
          </span>

          {onRefreshHealth && (
            <button
              type="button"
              className="status-refresh-btn"
              onClick={onRefreshHealth}
              title="Refresh backend status"
              aria-label="Refresh backend status"
            >
              <RefreshCw size={14} />
            </button>
          )}
        </div>

        {/* Light / Dark Theme Toggle */}
        <button
          type="button"
          className="theme-toggle-btn"
          onClick={toggleTheme}
          title={toggleTooltip}
          aria-label={toggleTooltip}
          aria-pressed={isDark}
        >
          <span className="theme-toggle-icon" aria-hidden="true">
            {isDark ? <Moon size={16} /> : <Sun size={16} />}
          </span>
          <span>{isDark ? "Dark" : "Light"}</span>
        </button>

        {/* Farmer Account Shortcut */}
        <Link
          to="/settings"
          className="topbar-account-btn"
          title={
            isAuthenticated
              ? `Signed in as ${user?.full_name}`
              : "Sign in or manage account settings"
          }
        >
          <User size={15} />
          <span>{isAuthenticated ? user?.full_name : "Account"}</span>
        </Link>
      </div>
    </header>
  );
}
