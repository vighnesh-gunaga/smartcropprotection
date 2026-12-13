import React, { useEffect } from "react";
import { NavLink } from "react-router-dom";
import {
  ShieldCheck,
  ChevronLeft,
  ChevronRight,
  Leaf,
  X,
} from "lucide-react";
import { MENU_GROUPS } from "../config/routes";

export default function Sidebar({
  collapsed,
  setCollapsed,
  mobileOpen,
  onCloseMobile,
  activeAlertsCount = 0,
}) {
  const isCollapsed = collapsed && !mobileOpen;

  useEffect(() => {
    if (!mobileOpen) return undefined;

    const handleKeyDown = (event) => {
      if (event.key === "Escape") {
        onCloseMobile();
      }
    };

    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [mobileOpen, onCloseMobile]);

  return (
    <>
      {/* Mobile Drawer Backdrop */}
      {mobileOpen && (
        <div
          className="sidebar-backdrop"
          onClick={onCloseMobile}
          aria-hidden="true"
        />
      )}

      <aside
        id="app-sidebar"
        aria-label="Primary Navigation"
        className={`sidebar ${isCollapsed ? "sidebar-collapsed" : ""} ${
          mobileOpen ? "sidebar-mobile-open" : ""
        }`}
      >
        <div className="sidebar-brand">
          <div className="sidebar-logo">
            <ShieldCheck size={24} />
          </div>

          {!isCollapsed && (
            <div className="sidebar-brand-text">
              <h2>SMART CROP</h2>
              <span>PROTECTION SYSTEM</span>
            </div>
          )}

          <button
            type="button"
            className="sidebar-mobile-close"
            onClick={onCloseMobile}
            aria-label="Close navigation menu"
          >
            <X size={18} />
          </button>
        </div>

        <button
          type="button"
          className="sidebar-toggle"
          onClick={() => setCollapsed(!collapsed)}
          title={isCollapsed ? "Expand sidebar" : "Collapse sidebar"}
          aria-label={isCollapsed ? "Expand sidebar" : "Collapse sidebar"}
          aria-expanded={!isCollapsed}
        >
          {isCollapsed ? <ChevronRight size={16} /> : <ChevronLeft size={16} />}
        </button>

        <nav className="sidebar-navigation">
          {MENU_GROUPS.map((group) => (
            <div className="sidebar-group" key={group.title}>
              {!isCollapsed && (
                <p className="sidebar-group-title">{group.title}</p>
              )}

              {group.items.map((item) => {
                const Icon = item.icon;
                const hasBadge = item.showAlertBadge && activeAlertsCount > 0;

                return (
                  <NavLink
                    key={item.path}
                    to={item.path}
                    end={item.path === "/"}
                    onClick={onCloseMobile}
                    title={isCollapsed ? item.label : undefined}
                    className={({ isActive }) =>
                      `sidebar-item ${isActive ? "active" : ""}`
                    }
                  >
                    <span className="sidebar-item-icon">
                      <Icon size={20} />
                      {isCollapsed && hasBadge && (
                        <span
                          className="sidebar-badge-dot"
                          aria-label={`${activeAlertsCount} active alerts`}
                        />
                      )}
                    </span>

                    {!isCollapsed && (
                      <span className="sidebar-item-label">{item.label}</span>
                    )}

                    {!isCollapsed && hasBadge && (
                      <span
                        className="sidebar-alert-badge"
                        aria-label={`${activeAlertsCount} active alerts`}
                      >
                        {activeAlertsCount}
                      </span>
                    )}
                  </NavLink>
                );
              })}
            </div>
          ))}
        </nav>

        <div className="sidebar-footer">
          <Leaf size={18} />
          {!isCollapsed && <span>Smart Agriculture</span>}
        </div>
      </aside>
    </>
  );
}
