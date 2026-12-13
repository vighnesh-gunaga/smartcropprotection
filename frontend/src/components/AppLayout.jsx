import React, { useCallback, useEffect, useState } from "react";
import { Outlet, useLocation } from "react-router-dom";
import Sidebar from "./Sidebar";
import TopBar from "./TopBar";
import { getRouteMeta } from "../config/routes";
import {
  checkHealth,
  getDashboardOverview,
  getMonitoringStatus,
  getEsp32Status,
} from "../services/api";

const SIDEBAR_STORAGE_KEY = "scp_sidebar_collapsed";

export default function AppLayout() {
  const location = useLocation();
  const routeMeta = getRouteMeta(location.pathname);

  const [sidebarCollapsed, setSidebarCollapsed] = useState(() => {
    try {
      return window.localStorage.getItem(SIDEBAR_STORAGE_KEY) === "true";
    } catch {
      return false;
    }
  });
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  // Shared backend telemetry & dashboard state (preserved across route switches)
  const [health, setHealth] = useState(null);
  const [connectionStatus, setConnectionStatus] = useState("checking");
  const [lastChecked, setLastChecked] = useState(null);

  const [dashboardData, setDashboardData] = useState(null);
  const [loadingDashboard, setLoadingDashboard] = useState(true);
  const [dashboardError, setDashboardError] = useState(null);

  const [monitoringStatus, setMonitoringStatus] = useState(null);
  const [esp32Status, setEsp32Status] = useState({
    connected: false,
    checked: false,
    data: null,
  });

  useEffect(() => {
    try {
      window.localStorage.setItem(
        SIDEBAR_STORAGE_KEY,
        String(sidebarCollapsed)
      );
    } catch {
      // Ignore storage errors.
    }
  }, [sidebarCollapsed]);

  // Close mobile drawer automatically on route change
  useEffect(() => {
    setMobileMenuOpen(false);
  }, [location.pathname]);

  // Update browser document title per active route
  useEffect(() => {
    document.title = `${routeMeta.title} | Smart Crop Protection System`;
  }, [routeMeta.title]);

  const fetchHealth = useCallback(async () => {
    setConnectionStatus("checking");
    try {
      const data = await checkHealth();
      setHealth(data);
      setConnectionStatus("connected");
      setLastChecked(new Date().toLocaleTimeString());
    } catch (err) {
      console.error("Failed to connect to backend:", err);
      setConnectionStatus("error");
      setHealth(null);
      setLastChecked(new Date().toLocaleTimeString());
    }
  }, []);

  const fetchDashboard = useCallback(async () => {
    setLoadingDashboard(true);
    setDashboardError(null);
    try {
      const data = await getDashboardOverview();
      setDashboardData(data);
    } catch (err) {
      console.error("Failed to fetch dashboard statistics:", err);
      setDashboardError(
        "Unable to load dashboard statistics. Please check the backend."
      );
    } finally {
      setLoadingDashboard(false);
    }
  }, []);

  const fetchSystemStatuses = useCallback(async () => {
    try {
      const monData = await getMonitoringStatus();
      setMonitoringStatus(monData);
    } catch {
      setMonitoringStatus(null);
    }

    try {
      const espData = await getEsp32Status();
      setEsp32Status({ connected: true, checked: true, data: espData });
    } catch {
      setEsp32Status({ connected: false, checked: true, data: null });
    }
  }, []);

  const refreshAll = useCallback(async () => {
    await Promise.all([
      fetchHealth(),
      fetchDashboard(),
      fetchSystemStatuses(),
    ]);
  }, [fetchHealth, fetchDashboard, fetchSystemStatuses]);

  useEffect(() => {
    refreshAll();
  }, [refreshAll]);

  const activeAlertsCount = dashboardData?.summary?.active_alerts || 0;

  return (
    <div className="app-layout">
      <Sidebar
        collapsed={sidebarCollapsed}
        setCollapsed={setSidebarCollapsed}
        mobileOpen={mobileMenuOpen}
        onCloseMobile={() => setMobileMenuOpen(false)}
        activeAlertsCount={activeAlertsCount}
      />

      <main className="app-main">
        <div className="container">
          <TopBar
            title={routeMeta.title}
            subtitle={routeMeta.subtitle}
            breadcrumb={routeMeta.breadcrumb}
            isHome={location.pathname === "/"}
            health={health}
            connectionStatus={connectionStatus}
            onRefreshHealth={refreshAll}
            onOpenMobileMenu={() => setMobileMenuOpen(true)}
            activeAlertsCount={activeAlertsCount}
          />

          <div key={location.pathname} className="page-transition">
            <Outlet
              context={{
                health,
                connectionStatus,
                lastChecked,
                fetchHealth,
                dashboardData,
                loadingDashboard,
                dashboardError,
                fetchDashboard,
                monitoringStatus,
                esp32Status,
                refreshAll,
              }}
            />
          </div>

          <footer className="footer">
            <p>
              Smart Crop Protection System &bull; Wildlife Intrusion Monitoring
              &amp; Deterrent Platform
            </p>
          </footer>
        </div>
      </main>
    </div>
  );
}
