import React, { useCallback, useEffect, useRef, useState } from "react";
import { Link, useOutletContext } from "react-router-dom";
import { Activity, Bell, History, RefreshCw } from "lucide-react";
import LiveMonitoring from "../components/LiveMonitoring";
import { getMonitoringStatus } from "../services/api";

export default function LiveMonitoringPage() {
  const outlet = useOutletContext() || {};
  const [status, setStatus] = useState(outlet.monitoringStatus || null);
  const [loading, setLoading] = useState(false);
  const inFlightRef = useRef(false);

  const refreshMonitoring = useCallback(async ({ silent = false } = {}) => {
    if (inFlightRef.current) return;
    inFlightRef.current = true;
    if (!silent) setLoading(true);

    try {
      const data = await getMonitoringStatus();
      setStatus(data);
    } catch {
      // Preserve last known status on transient error.
    } finally {
      inFlightRef.current = false;
      if (!silent) setLoading(false);
    }
  }, []);

  useEffect(() => {
    refreshMonitoring();
    const timer = setInterval(() => {
      refreshMonitoring({ silent: true });
    }, 2000);
    return () => clearInterval(timer);
  }, [refreshMonitoring]);

  const cam = status?.camera;
  const bg = status?.background_detection;

  return (
    <div className="page-stack">
      <div className="surface-card">
        <div className="section-header-row" style={{ marginBottom: "14px" }}>
          <h2 style={{ margin: 0, fontSize: "18px", display: "flex", alignItems: "center", gap: "8px" }}>
            <Activity size={18} /> Backend Camera &amp; AI Worker Telemetry
          </h2>
          <div className="btn-group">
            <button
              type="button"
              className="btn btn-secondary btn-sm"
              onClick={() => refreshMonitoring()}
              disabled={loading}
            >
              <RefreshCw size={14} />
              {loading ? "Refreshing..." : "Refresh Telemetry"}
            </button>
            <Link to="/detections" className="btn btn-secondary btn-sm">
              <History size={14} /> Detection History
            </Link>
            <Link to="/alerts" className="btn btn-secondary btn-sm">
              <Bell size={14} /> View Alerts
            </Link>
          </div>
        </div>

        <div className="readiness-grid">
          <div className="readiness-card">
            <span>USB Camera (Index {cam?.camera_index ?? 1})</span>
            <strong className={cam?.running ? "text-ok" : "text-muted"}>
              {cam
                ? cam.running
                  ? "Online"
                  : cam.status === "reconnecting"
                  ? "Reconnecting"
                  : "Offline"
                : "—"}
            </strong>
          </div>
          <div className="readiness-card">
            <span>Resolution &amp; FPS</span>
            <strong>
              {cam?.width && cam?.height
                ? `${cam.width} × ${cam.height}${cam.fps != null ? ` @ ${cam.fps} FPS` : ""}`
                : "—"}
            </strong>
          </div>
          <div className="readiness-card">
            <span>YOLO Background Worker</span>
            <strong className={bg?.running ? "text-ok" : "text-muted"}>
              {bg
                ? bg.status === "detecting"
                  ? "Detecting"
                  : bg.status === "waiting_for_camera"
                  ? "Waiting for Camera"
                  : bg.running
                  ? "Active"
                  : "Stopped"
                : "—"}
            </strong>
          </div>
          <div className="readiness-card">
            <span>Frames Processed / Saved</span>
            <strong>
              {bg
                ? `${bg.frames_processed} / ${bg.detections_saved}`
                : "—"}
            </strong>
          </div>
        </div>
      </div>

      {/* Backend-Owned MJPEG Live Stream & Telemetry Component */}
      <LiveMonitoring monitoringStatus={status} />
    </div>
  );
}
