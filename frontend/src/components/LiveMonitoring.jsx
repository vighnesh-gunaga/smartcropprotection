import React, { useEffect, useRef, useState } from "react";
import {
  Activity,
  AlertTriangle,
  Camera,
  CameraOff,
  CheckCircle2,
  Eye,
  Gauge,
  Radio,
} from "lucide-react";
import { LIVE_STREAM_URL, getMonitoringStatus } from "../services/api";

const formatSpecies = (species) =>
  (species || "").replaceAll("_", " ").toUpperCase();

const formatDetectionStatus = (bg) => {
  if (!bg) return "Unknown";
  switch (bg.status) {
    case "detecting":
      return "Detecting Wildlife";
    case "idle":
      return "Active (Scanning)";
    case "waiting_for_camera":
      return "Waiting for Camera";
    case "error":
      return "Worker Error";
    case "stopped":
      return "Stopped";
    default:
      return bg.running ? "Running" : "Stopped";
  }
};

export default function LiveMonitoring({ monitoringStatus = null }) {
  const [streamEnabled, setStreamEnabled] = useState(true);
  const [streamNonce, setStreamNonce] = useState(() => Date.now());
  const [streamConnected, setStreamConnected] = useState(false);
  const [streamError, setStreamError] = useState(null);
  const [localStatus, setLocalStatus] = useState(monitoringStatus);
  const prevCameraRunningRef = useRef(Boolean(monitoringStatus?.camera?.running));

  useEffect(() => {
    if (monitoringStatus) {
      setLocalStatus(monitoringStatus);
    }
  }, [monitoringStatus]);

  // Standalone fallback polling only if parent doesn't supply monitoringStatus
  useEffect(() => {
    if (monitoringStatus !== null) return undefined;

    let active = true;
    const poll = async () => {
      try {
        const data = await getMonitoringStatus();
        if (active) setLocalStatus(data);
      } catch {
        // Keep last known status.
      }
    };

    poll();
    const timer = setInterval(poll, 2000);
    return () => {
      active = false;
      clearInterval(timer);
    };
  }, [monitoringStatus]);

  const camera = localStatus?.camera || null;
  const detection = localStatus?.background_detection || null;
  const cameraOnline = Boolean(camera?.running);

  // Automatically reconnect the MJPEG stream when the backend camera comes back online.
  useEffect(() => {
    const wasRunning = prevCameraRunningRef.current;
    prevCameraRunningRef.current = cameraOnline;

    if (!wasRunning && cameraOnline && streamEnabled) {
      setStreamError(null);
      setStreamConnected(false);
      setStreamNonce(Date.now());
    }

    if (!cameraOnline) {
      setStreamConnected(false);
    }
  }, [cameraOnline, streamEnabled]);

  const startCamera = () => {
    setStreamError(null);
    setStreamConnected(false);
    setStreamNonce(Date.now());
    setStreamEnabled(true);
  };

  const stopCamera = () => {
    setStreamEnabled(false);
    setStreamConnected(false);
    setStreamError(null);
  };

  const shouldRenderImg = streamEnabled && (camera === null || cameraOnline) && !streamError;
  const streamUrl = `${LIVE_STREAM_URL}?t=${streamNonce}`;

  const activeDetections = detection?.active_detections || [];
  const lastSpecies = detection?.last_detected_species;
  const lastConfidence = detection?.last_detection_confidence;
  const lastThreat = detection?.last_detection_threat_level;
  const lastTime = detection?.last_detection_time;

  const cameraErrorMessage =
    camera?.error ||
    detection?.error ||
    streamError ||
    null;

  const cameraFpsText =
    camera?.fps != null
      ? `${camera.fps} FPS`
      : camera?.reported_fps != null
      ? `${camera.reported_fps} FPS (reported)`
      : "—";

  const inferencePerfText =
    detection?.last_inference_ms != null
      ? `${Math.round(detection.last_inference_ms)} ms` +
        (detection?.inference_fps != null ? ` (${detection.inference_fps} inf/s)` : "")
      : detection?.interval_seconds != null
      ? `${detection.interval_seconds}s interval`
      : "—";

  return (
    <section id="live-monitoring" className="webcam-section">
      <div className="webcam-header">
        <div>
          <h2>Live AI Wildlife Detection</h2>
          <p>
            Persistent backend camera capture (Index {camera?.camera_index ?? 1})
            with YOLO Wildlife V3 bounding boxes and labels.
          </p>
        </div>

        <div className="webcam-controls">
          {!streamEnabled || streamError ? (
            <button type="button" className="btn btn-primary" onClick={startCamera}>
              <Camera size={16} />
              {streamError ? "Reconnect Stream" : "Connect Stream"}
            </button>
          ) : (
            <button type="button" className="btn btn-secondary" onClick={stopCamera}>
              <CameraOff size={16} />
              Pause Display
            </button>
          )}
        </div>
      </div>

      <div className="webcam-preview">
        {shouldRenderImg && (
          <img
            key={streamUrl}
            src={streamUrl}
            alt="Live backend camera stream with YOLO detection overlays"
            onLoad={() => {
              setStreamConnected(true);
              setStreamError(null);
            }}
            onError={() => {
              setStreamConnected(false);
              setStreamError(
                cameraOnline
                  ? "Unable to connect to the backend camera stream. Check that the backend is running."
                  : camera?.error || "Backend camera is currently offline or reconnecting."
              );
            }}
          />
        )}

        {!shouldRenderImg && (
          <div className="camera-placeholder">
            <CameraOff size={48} />
            <p>
              {!streamEnabled
                ? "Live display paused by user."
                : camera?.status === "reconnecting"
                ? "Camera disconnected — backend is attempting to reconnect..."
                : streamError || camera?.error || "Backend camera is offline."}
            </p>
            <p style={{ fontSize: "12px", opacity: 0.85 }}>
              {!streamEnabled
                ? "Backend camera capture and YOLO monitoring continue independently."
                : "Stream will resume automatically once the webcam comes online."}
            </p>
          </div>
        )}
      </div>

      <div className="webcam-status">
        <span
          className={
            cameraOnline && streamEnabled && !streamError
              ? "camera-online"
              : "camera-offline"
          }
          style={{ display: "inline-flex", alignItems: "center", gap: "6px" }}
        >
          {cameraOnline && streamEnabled && !streamError ? (
            <>
              <CheckCircle2 size={15} />
              {streamConnected
                ? "Camera Online • Live YOLO Stream Connected"
                : "Camera Online • Connecting Stream..."}
            </>
          ) : (
            <>
              <Radio size={15} />
              {camera
                ? camera.status === "reconnecting"
                  ? "Camera Reconnecting"
                  : "Camera Offline"
                : "Stream Disconnected"}
            </>
          )}
        </span>

        <span>
          {camera?.width && camera?.height
            ? `${camera.width} × ${camera.height} (${camera.backend || "OpenCV"})`
            : `Target: ${camera?.requested_width ?? 1280} × ${camera?.requested_height ?? 720}`}
        </span>
      </div>

      {cameraErrorMessage && (
        <div className="webcam-error" role="alert" style={{ display: "flex", alignItems: "center", gap: "8px" }}>
          <AlertTriangle size={16} style={{ flexShrink: 0 }} />
          <span>{cameraErrorMessage}</span>
        </div>
      )}

      {/* Live Telemetry Summary Grid */}
      <div className="webcam-telemetry-grid">
        <div className="webcam-telemetry-card">
          <span className="webcam-telemetry-label">
            <Activity size={14} /> Detection Status
          </span>
          <strong className={detection?.running ? "text-ok" : "text-muted"}>
            {formatDetectionStatus(detection)}
          </strong>
          <small>{detection?.model_name || "YOLO Wildlife V3"}</small>
        </div>

        <div className="webcam-telemetry-card">
          <span className="webcam-telemetry-label">
            <Eye size={14} /> Last Detected Animal
          </span>
          <strong style={{ display: "flex", alignItems: "center", gap: "8px", flexWrap: "wrap" }}>
            {lastSpecies ? formatSpecies(lastSpecies) : "None yet"}
            {lastThreat && (
              <span className={`threat-badge threat-badge-${lastThreat}`}>
                {lastThreat}
              </span>
            )}
          </strong>
          <small>
            {lastTime ? new Date(lastTime).toLocaleTimeString() : "Awaiting wildlife"}
          </small>
        </div>

        <div className="webcam-telemetry-card">
          <span className="webcam-telemetry-label">
            <CheckCircle2 size={14} /> Detection Confidence
          </span>
          <strong>
            {lastConfidence != null ? `${(lastConfidence * 100).toFixed(1)}%` : "—"}
          </strong>
          <small>
            Saved: {detection?.detections_saved ?? 0} • Alerts: {detection?.alerts_generated ?? 0}
          </small>
        </div>

        <div className="webcam-telemetry-card">
          <span className="webcam-telemetry-label">
            <Gauge size={14} /> Performance / FPS
          </span>
          <strong>{cameraFpsText}</strong>
          <small>YOLO: {inferencePerfText}</small>
        </div>
      </div>

      <div className="webcam-results">
        <h3>Active Frame Detections</h3>
        {activeDetections.length > 0 ? (
          <div className="webcam-live-badges">
            {activeDetections.map((item, idx) => (
              <span
                key={`${item.species}-${idx}`}
                className={`threat-badge threat-badge-${item.threat_level || "low"}`}
              >
                {formatSpecies(item.species)} • {(Number(item.confidence || 0) * 100).toFixed(1)}%
              </span>
            ))}
          </div>
        ) : (
          <p>
            No target wildlife currently detected in the live frame. Ignored
            classes (dog, human, goat) are filtered out automatically.
          </p>
        )}
        <p style={{ marginTop: "10px" }}>
          YOLO inference and detection persistence run on a single shared
          backend worker; pausing this display does not interrupt monitoring.
        </p>
      </div>
    </section>
  );
}
