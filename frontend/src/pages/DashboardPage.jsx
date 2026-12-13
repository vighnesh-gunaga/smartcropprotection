import React, { useEffect, useState } from "react";
import { Link, useOutletContext } from "react-router-dom";
import {
  ShieldCheck,
  ShieldAlert,
  Camera,
  Bot,
  Bell,
  Cpu,
  CalendarCheck,
  ArrowRight,
  RefreshCw,
} from "lucide-react";
import { getDetections } from "../services/api";

const formatSpecies = (species) =>
  (species || "unknown").replaceAll("_", " ").toUpperCase();

export default function DashboardPage() {
  const {
    connectionStatus,
    dashboardData,
    loadingDashboard,
    dashboardError,
    monitoringStatus,
    esp32Status,
    refreshAll,
  } = useOutletContext();

  const [todayDetectionsCount, setTodayDetectionsCount] = useState(null);

  useEffect(() => {
    let active = true;
    const startOfToday = new Date();
    startOfToday.setHours(0, 0, 0, 0);

    getDetections({
      start_date: startOfToday.toISOString(),
      limit: 1,
    })
      .then((res) => {
        if (active) {
          setTodayDetectionsCount(res?.total_count ?? 0);
        }
      })
      .catch(() => {
        if (active) {
          setTodayDetectionsCount(null);
        }
      });

    return () => {
      active = false;
    };
  }, [dashboardData]);

  const activeAlerts = dashboardData?.summary?.active_alerts ?? 0;
  const cameraRunning = Boolean(monitoringStatus?.camera?.running);
  const workerRunning = Boolean(
    monitoringStatus?.background_detection?.running
  );

  const protectionBannerState =
    connectionStatus === "error"
      ? "danger"
      : activeAlerts > 0
      ? "warning"
      : "safe";

  return (
    <div className="page-stack">
      {/* Farm Safety Status Priority Banner */}
      <section
        className={`safety-banner safety-banner-${protectionBannerState}`}
        aria-label="Farm Safety Status"
      >
        <div className="safety-banner-main">
          <div className="safety-banner-icon">
            {protectionBannerState === "safe" ? (
              <ShieldCheck size={28} />
            ) : (
              <ShieldAlert size={28} />
            )}
          </div>
          <div>
            <h2>
              {connectionStatus === "error"
                ? "Backend Connection Lost"
                : activeAlerts > 0
                ? `${activeAlerts} Active Animal Alert${
                    activeAlerts > 1 ? "s" : ""
                  } Require Attention`
                : "Farm Perimeter Protected — All Clear"}
            </h2>
            <p>
              {connectionStatus === "error"
                ? "Unable to reach FastAPI server. Check backend service status."
                : activeAlerts > 0
                ? "Wildlife intrusion detected. Review active alerts or inspect live camera feed."
                : "No unresolved animal alerts. Monitoring systems are standing by."}
            </p>
          </div>
        </div>

        <div className="btn-group">
          <button
            type="button"
            className="btn btn-secondary btn-sm"
            onClick={refreshAll}
          >
            <RefreshCw size={14} />
            Refresh
          </button>
          <Link to="/live" className="btn btn-primary btn-sm">
            <Camera size={14} />
            Open Live Camera
          </Link>
        </div>
      </section>

      {/* Real-Time System Readiness Grid */}
      <section aria-label="System Readiness">
        <div className="readiness-grid">
          <div className="readiness-card">
            <div className="readiness-head">
              <Camera size={18} />
              <span>Camera Connection</span>
            </div>
            <strong className={cameraRunning ? "text-ok" : "text-muted"}>
              {monitoringStatus
                ? cameraRunning
                  ? `Online (${monitoringStatus.camera.width}×${monitoringStatus.camera.height})`
                  : monitoringStatus.camera?.status === "reconnecting"
                  ? "Reconnecting..."
                  : "Offline"
                : "Unavailable"}
            </strong>
          </div>

          <div className="readiness-card">
            <div className="readiness-head">
              <Bot size={18} />
              <span>AI Detection Worker</span>
            </div>
            <strong className={workerRunning ? "text-ok" : "text-muted"}>
              {monitoringStatus
                ? workerRunning
                  ? monitoringStatus.background_detection.last_detected_species
                    ? `Active • Last: ${formatSpecies(
                        monitoringStatus.background_detection.last_detected_species
                      )}`
                    : `Running (${monitoringStatus.background_detection.frames_processed} frames)`
                  : "Stopped"
                : "Unavailable"}
            </strong>
          </div>

          <div className="readiness-card">
            <div className="readiness-head">
              <CalendarCheck size={18} />
              <span>Today&apos;s Detections</span>
            </div>
            <strong>
              {todayDetectionsCount !== null ? todayDetectionsCount : "—"}
            </strong>
          </div>

          <div className="readiness-card">
            <div className="readiness-head">
              <Cpu size={18} />
              <span>ESP32 Hardware</span>
            </div>
            <strong
              className={esp32Status.connected ? "text-ok" : "text-warn"}
            >
              {!esp32Status.checked
                ? "Checking..."
                : esp32Status.connected
                ? `Connected (${esp32Status.data?.ip || "Active"})`
                : "Offline / Unreachable"}
            </strong>
          </div>
        </div>
      </section>

      {/* Core KPI Summary */}
      <section id="dashboard-overview" className="dashboard-section">
        <div className="section-header-row">
          <h2>Protection Overview</h2>
          <Link to="/analytics" className="section-link">
            View Analytics <ArrowRight size={14} />
          </Link>
        </div>

        {loadingDashboard ? (
          <div className="loading-state-box">
            Loading dashboard statistics...
          </div>
        ) : dashboardError ? (
          <p className="alerts-error">{dashboardError}</p>
        ) : dashboardData ? (
          <div className="stats-grid">
            <Link to="/detections" className="stat-card stat-card-link">
              <h3>Total Detections</h3>
              <p>{dashboardData.summary.total_detections}</p>
            </Link>

            <Link to="/detections" className="stat-card stat-card-link">
              <h3>Wildlife Detections</h3>
              <p>{dashboardData.summary.wildlife_detections}</p>
            </Link>

            <Link to="/alerts" className="stat-card stat-card-link">
              <h3>Active Animal Alerts</h3>
              <p>{dashboardData.summary.active_alerts}</p>
            </Link>

            <Link to="/alerts" className="stat-card stat-card-link">
              <h3>Resolved Alerts</h3>
              <p>{dashboardData.summary.resolved_alerts}</p>
            </Link>
          </div>
        ) : (
          <div className="loading-state-box">No dashboard data available.</div>
        )}
      </section>

      {/* Recent Detection Activity Preview */}
      {dashboardData && (
        <section className="recent-section">
          <div className="section-header-row">
            <h2>Recent Detection Activity</h2>
            <Link to="/detections" className="section-link">
              Full Detection History <ArrowRight size={14} />
            </Link>
          </div>

          {dashboardData.recent_detections.length === 0 ? (
            <div className="surface-card">
              <p style={{ margin: 0, color: "var(--text-secondary)" }}>
                No wildlife detections recorded yet.
              </p>
            </div>
          ) : (
            <div className="table-container">
              <table className="detection-table">
                <thead>
                  <tr>
                    <th>ID</th>
                    <th>Species</th>
                    <th>Confidence</th>
                    <th>Threat Level</th>
                    <th>Detected At</th>
                  </tr>
                </thead>
                <tbody>
                  {dashboardData.recent_detections.map((item) => (
                    <tr key={item.id}>
                      <td>#{item.id}</td>
                      <td>{formatSpecies(item.species)}</td>
                      <td>{(item.confidence * 100).toFixed(2)}%</td>
                      <td>
                        <span
                          className={`threat-badge threat-badge-${item.threat_level}`}
                        >
                          {item.threat_level.toUpperCase()}
                        </span>
                      </td>
                      <td>{new Date(item.detected_at).toLocaleString()}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>
      )}
    </div>
  );
}
