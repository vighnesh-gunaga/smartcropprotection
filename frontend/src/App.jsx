import React, { useState, useEffect, useRef } from "react";
import Sidebar from "./components/Sidebar";
import Alerts from "./components/Alerts";
import {
  ShieldCheck,
  Activity,
  Cpu,
  MapPin,
  AlertTriangle,
  RefreshCw,
  Sparkles,
  Server,
  Camera,
  CameraOff,
} from "lucide-react";

import {
  checkHealth,
  testMockDetection,
  getDashboardOverview,
  detectWebcamFrame,
} from "./services/api";

export default function App() {
  // Dashboard states
  const [health, setHealth] = useState(null);
  const [connectionStatus, setConnectionStatus] = useState("checking");
  const [detectionResult, setDetectionResult] = useState(null);
  const [loadingDetection, setLoadingDetection] = useState(false);
  const [lastChecked, setLastChecked] = useState(null);
  const [dashboardData, setDashboardData] = useState(null);
  const [loadingDashboard, setLoadingDashboard] = useState(true);
  const [dashboardError, setDashboardError] = useState(null);
  // Sidebar navigation states
  const [activePage, setActivePage] = useState("Dashboard");
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);

  // Webcam states
  const videoRef = useRef(null);
  const streamRef = useRef(null);
  const intervalRef = useRef(null);
  const isDetectingRef = useRef(false);

  const [cameraActive, setCameraActive] = useState(false);
  const [cameraError, setCameraError] = useState(null);
  const [webcamResult, setWebcamResult] = useState(null);
  const [webcamLoading, setWebcamLoading] = useState(false);
  const [webcamError, setWebcamError] = useState(null);
  const [frameSize, setFrameSize] = useState({
    width: 0,
    height: 0,
  });

  // Backend health check
  const fetchHealth = async () => {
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
  };

  // Dashboard statistics
  const fetchDashboard = async () => {
    setLoadingDashboard(true);
    setDashboardError(null);

    try {
      const data = await getDashboardOverview();

      setDashboardData(data);
      console.log("Dashboard statistics:", data);
    } catch (err) {
      console.error("Failed to fetch dashboard statistics:", err);

      setDashboardError(
        "Unable to load dashboard statistics. Please check the backend.",
      );
    } finally {
      setLoadingDashboard(false);
    }
  };

  // Mock detection test
  const handleTestMockDetection = async () => {
    setLoadingDetection(true);

    try {
      const data = await testMockDetection();
      setDetectionResult(data);
    } catch (err) {
      console.error("Error testing mock detection:", err);

      setDetectionResult({
        error: "Failed to communicate with detection endpoint",
      });
    } finally {
      setLoadingDetection(false);
    }
  };

  // Capture one webcam frame and send it to YOLO
  const captureAndDetect = async () => {
    if (isDetectingRef.current) return;

    const video = videoRef.current;

    if (!video || video.readyState < 2) return;

    isDetectingRef.current = true;
    setWebcamLoading(true);
    setWebcamError(null);

    try {
      const canvas = document.createElement("canvas");

      canvas.width = video.videoWidth;
      canvas.height = video.videoHeight;

      const context = canvas.getContext("2d");

      if (!context) {
        throw new Error("Unable to capture webcam frame.");
      }

      context.drawImage(video, 0, 0, canvas.width, canvas.height);

      const frameBlob = await new Promise((resolve, reject) => {
        canvas.toBlob(
          (blob) => {
            if (blob) {
              resolve(blob);
            } else {
              reject(new Error("Failed to create webcam image."));
            }
          },
          "image/jpeg",
          0.8,
        );
      });

      const response = await detectWebcamFrame(frameBlob);

      setWebcamResult(response.result);

      // Refresh dashboard only when a new detection is saved.
      if (response.detections_saved > 0) {
        await fetchDashboard();
      }
    } catch (err) {
      console.error("Webcam detection failed:", err);

      setWebcamError(err.message || "Unable to process webcam frame.");
    } finally {
      isDetectingRef.current = false;
      setWebcamLoading(false);
    }
  };

  // Start webcam
  const startCamera = async () => {
    setCameraError(null);
    setWebcamError(null);
    setWebcamResult(null);

    try {
      if (!navigator.mediaDevices?.getUserMedia) {
        throw new Error(
          "Your browser does not support webcam access. Use localhost or HTTPS.",
        );
      }

      const stream = await navigator.mediaDevices.getUserMedia({
        video: {
          width: { ideal: 640 },
          height: { ideal: 480 },
        },
        audio: false,
      });

      streamRef.current = stream;

      if (videoRef.current) {
        videoRef.current.srcObject = stream;
        await videoRef.current.play();
      }

      setCameraActive(true);
    } catch (err) {
      console.error("Camera access failed:", err);

      setCameraError(
        err.name === "NotAllowedError"
          ? "Camera permission denied. Please allow camera access in your browser."
          : err.message || "Unable to access the camera.",
      );
    }
  };

  // Stop webcam and release camera resources
  const stopCamera = () => {
    if (intervalRef.current) {
      clearInterval(intervalRef.current);
      intervalRef.current = null;
    }

    if (streamRef.current) {
      streamRef.current.getTracks().forEach((track) => track.stop());
      streamRef.current = null;
    }

    if (videoRef.current) {
      videoRef.current.srcObject = null;
    }

    setCameraActive(false);
    setWebcamLoading(false);
  };

  // Update video dimensions after camera starts
  const handleVideoMetadata = () => {
    const video = videoRef.current;

    if (video) {
      setFrameSize({
        width: video.videoWidth,
        height: video.videoHeight,
      });
    }
  };

  // Start automatic YOLO detection after camera becomes active
  useEffect(() => {
    if (!cameraActive) return;

    captureAndDetect();

    intervalRef.current = setInterval(() => {
      captureAndDetect();
    }, 1500);

    return () => {
      if (intervalRef.current) {
        clearInterval(intervalRef.current);
        intervalRef.current = null;
      }
    };
  }, [cameraActive]);

  // Release camera when component unmounts
  useEffect(() => {
    return () => {
      if (intervalRef.current) {
        clearInterval(intervalRef.current);
      }

      if (streamRef.current) {
        streamRef.current.getTracks().forEach((track) => track.stop());
      }
    };
  }, []);

  // Initial dashboard loading
  useEffect(() => {
    fetchHealth();
    fetchDashboard();
  }, []);

  // Format species names
  const formatSpecies = (species) => {
    return species.replaceAll("_", " ").toUpperCase();
  };

  return (
    <div className="app-layout">
      <Sidebar
        activePage={activePage}
        setActivePage={setActivePage}
        collapsed={sidebarCollapsed}
        setCollapsed={setSidebarCollapsed}
      />

      <main className="app-main">
        <div className="container">
          {/* Header */}
          <header className="header">
            <div className="header-title-wrap">
              <ShieldCheck className="header-icon" size={36} />

              <div>
                <h1>Smart Crop Protection System</h1>
                <p>
                  AI-Powered Wildlife Intrusion Monitoring & Deterrent Platform
                </p>
              </div>
            </div>

            {/* Backend Connection Badge */}
            <div className={`status-pill status-${connectionStatus}`}>
              <span className="status-dot"></span>

              <span>
                {connectionStatus === "connected" &&
                  `Backend Online (${health?.version})`}

                {connectionStatus === "checking" && "Checking Backend..."}

                {connectionStatus === "error" && "Backend Disconnected"}
              </span>

              <button
                onClick={fetchHealth}
                title="Refresh status"
                style={{
                  background: "transparent",
                  border: "none",
                  cursor: "pointer",
                  color: "inherit",
                  display: "flex",
                  alignItems: "center",
                }}
              >
                <RefreshCw size={14} />
              </button>
            </div>
          </header>

          {/* Dashboard Statistics */}
          <section id="dashboard-overview" className="dashboard-section">
            <h2>Live Dashboard Overview</h2>

            {loadingDashboard ? (
              <p>Loading dashboard statistics...</p>
            ) : dashboardError ? (
              <p>{dashboardError}</p>
            ) : dashboardData ? (
              <div className="stats-grid">
                <div className="stat-card">
                  <h3>Total Detections</h3>
                  <p>{dashboardData.summary.total_detections}</p>
                </div>

                <div className="stat-card">
                  <h3>Wildlife Detections</h3>
                  <p>{dashboardData.summary.wildlife_detections}</p>
                </div>

                <div className="stat-card">
                  <h3>Active Alerts</h3>
                  <p>{dashboardData.summary.active_alerts}</p>
                </div>

                <div className="stat-card">
                  <h3>Resolved Alerts</h3>
                  <p>{dashboardData.summary.resolved_alerts}</p>
                </div>
              </div>
            ) : (
              <p>No dashboard data available.</p>
            )}
          </section>

          {/* Analytics Section */}
          {dashboardData && (
            <section id="analytics" className="analytics-grid">
              {/* Species Distribution */}
              <div className="analytics-card">
                <h2>Species Distribution</h2>

                {dashboardData.species_distribution.map((item) => (
                  <div className="analytics-item" key={item.species}>
                    <div className="analytics-label">
                      <span>{formatSpecies(item.species)}</span>
                      <strong>{item.count}</strong>
                    </div>

                    <div className="progress-track">
                      <div
                        className="progress-fill species-fill"
                        style={{
                          width: `${
                            dashboardData.summary.total_detections > 0
                              ? (item.count /
                                  dashboardData.summary.total_detections) *
                                100
                              : 0
                          }%`,
                        }}
                      />
                    </div>
                  </div>
                ))}
              </div>

              {/* Threat Distribution */}
              <div className="analytics-card">
                <h2>Threat Distribution</h2>

                {dashboardData.threat_distribution.map((item) => (
                  <div className="analytics-item" key={item.threat_level}>
                    <div className="analytics-label">
                      <span>{item.threat_level.toUpperCase()}</span>
                      <strong>{item.count}</strong>
                    </div>

                    <div className="progress-track">
                      <div
                        className={`progress-fill threat-${item.threat_level}`}
                        style={{
                          width: `${
                            dashboardData.summary.total_detections > 0
                              ? (item.count /
                                  dashboardData.summary.total_detections) *
                                100
                              : 0
                          }%`,
                        }}
                      />
                    </div>
                  </div>
                ))}
              </div>
            </section>
          )}

          {/* Recent Detection Activity */}
          {dashboardData && (
            <section id="detection-history" className="recent-section">
              <h2>Recent Detection Activity</h2>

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
            </section>
          )}

          {/* Live Webcam Detection */}
          <section
            id="live-monitoring"
            style={{
              marginTop: "30px",
              padding: "24px",
              background: "var(--bg-surface)",
              border: "1px solid var(--border-color)",
              borderRadius: "12px",
            }}
          >
            <div
              style={{
                display: "flex",
                justifyContent: "space-between",
                alignItems: "center",
                flexWrap: "wrap",
                gap: "16px",
                marginBottom: "20px",
              }}
            >
              <div>
                <h2 style={{ margin: 0 }}>Live AI Wildlife Detection</h2>
                <p style={{ color: "var(--text-secondary)" }}>
                  Real-time webcam monitoring powered by your custom-trained
                  YOLO model.
                </p>
              </div>

              <div style={{ display: "flex", gap: "10px" }}>
                {!cameraActive ? (
                  <button className="btn btn-primary" onClick={startCamera}>
                    <Camera size={16} />
                    Start Camera
                  </button>
                ) : (
                  <button className="btn btn-secondary" onClick={stopCamera}>
                    <CameraOff size={16} />
                    Stop Camera
                  </button>
                )}
              </div>
            </div>

            {cameraError && (
              <p style={{ color: "var(--accent-red)" }}>{cameraError}</p>
            )}

            {webcamError && (
              <p style={{ color: "var(--accent-red)" }}>{webcamError}</p>
            )}

            <div
              style={{
                position: "relative",
                width: "100%",
                maxWidth: "850px",
                margin: "0 auto",
                background: "#020617",
                borderRadius: "10px",
                overflow: "hidden",
                aspectRatio:
                  frameSize.width && frameSize.height
                    ? `${frameSize.width} / ${frameSize.height}`
                    : "16 / 9",
              }}
            >
              <video
                ref={videoRef}
                autoPlay
                playsInline
                muted
                onLoadedMetadata={handleVideoMetadata}
                style={{
                  width: "100%",
                  height: "100%",
                  display: cameraActive ? "block" : "none",
                  objectFit: "fill",
                }}
              />

              {!cameraActive && (
                <div
                  style={{
                    position: "absolute",
                    inset: 0,
                    display: "flex",
                    flexDirection: "column",
                    justifyContent: "center",
                    alignItems: "center",
                    color: "var(--text-secondary)",
                    gap: "12px",
                  }}
                >
                  <CameraOff size={48} />
                  <p>Camera is currently stopped.</p>
                  <p>Click Start Camera to begin wildlife monitoring.</p>
                </div>
              )}

              {/* YOLO Bounding Boxes */}
              {cameraActive &&
                webcamResult?.detections?.map((item, index) => {
                  if (!frameSize.width || !frameSize.height) return null;

                  const box = item.bounding_box;

                  const left = (box.x_min / frameSize.width) * 100;
                  const top = (box.y_min / frameSize.height) * 100;
                  const width =
                    ((box.x_max - box.x_min) / frameSize.width) * 100;
                  const height =
                    ((box.y_max - box.y_min) / frameSize.height) * 100;

                  const boxColor = item.is_wildlife ? "#ef4444" : "#38bdf8";

                  return (
                    <div
                      key={`${item.species}-${index}`}
                      style={{
                        position: "absolute",
                        left: `${left}%`,
                        top: `${top}%`,
                        width: `${width}%`,
                        height: `${height}%`,
                        border: `2px solid ${boxColor}`,
                        pointerEvents: "none",
                        boxSizing: "border-box",
                      }}
                    >
                      <span
                        style={{
                          position: "absolute",
                          left: "-2px",
                          top: "-24px",
                          background: boxColor,
                          color: "#ffffff",
                          padding: "3px 7px",
                          fontSize: "11px",
                          fontWeight: "bold",
                          whiteSpace: "nowrap",
                          borderRadius: "3px",
                        }}
                      >
                        {formatSpecies(item.species)}{" "}
                        {(item.confidence * 100).toFixed(1)}%
                      </span>
                    </div>
                  );
                })}
            </div>

            {/* Webcam Status */}
            <div
              style={{
                display: "flex",
                justifyContent: "space-between",
                alignItems: "center",
                flexWrap: "wrap",
                gap: "10px",
                marginTop: "15px",
              }}
            >
              <span
                style={{
                  color: cameraActive
                    ? "var(--accent-green)"
                    : "var(--text-muted)",
                }}
              >
                ● {cameraActive ? "Camera Active" : "Camera Offline"}
              </span>

              <span style={{ color: "var(--text-secondary)" }}>
                {webcamLoading
                  ? "YOLO is processing frame..."
                  : cameraActive
                    ? "Automatic detection enabled"
                    : "Waiting for camera"}
              </span>
            </div>

            {/* YOLO Detection Results */}
            <div style={{ marginTop: "24px" }}>
              <h3>Latest YOLO Detection Results</h3>

              {!cameraActive && !webcamResult ? (
                <p style={{ color: "var(--text-secondary)" }}>
                  Start the camera to see detection results.
                </p>
              ) : webcamLoading && !webcamResult ? (
                <p>Processing the first webcam frame...</p>
              ) : webcamResult ? (
                <>
                  <div className="stats-grid">
                    <div className="stat-card">
                      <h3>Objects Detected</h3>
                      <p>{webcamResult.detections_count}</p>
                    </div>

                    <div className="stat-card">
                      <h3>Wildlife Detected</h3>
                      <p>
                        {
                          webcamResult.detections.filter(
                            (item) => item.is_wildlife,
                          ).length
                        }
                      </p>
                    </div>

                    <div className="stat-card">
                      <h3>Inference Engine</h3>
                      <p style={{ fontSize: "15px" }}>
                        {webcamResult.inference_engine}
                      </p>
                    </div>
                  </div>

                  {webcamResult.detections.length > 0 ? (
                    <div className="table-container">
                      <table className="detection-table">
                        <thead>
                          <tr>
                            <th>Species</th>
                            <th>Confidence</th>
                            <th>Threat Level</th>
                            <th>Classification</th>
                          </tr>
                        </thead>

                        <tbody>
                          {webcamResult.detections.map((item, index) => (
                            <tr key={`${item.species}-${index}`}>
                              <td>{formatSpecies(item.species)}</td>

                              <td>{(item.confidence * 100).toFixed(2)}%</td>

                              <td>
                                <span
                                  className={`threat-badge threat-badge-${item.threat_level}`}
                                >
                                  {item.threat_level.toUpperCase()}
                                </span>
                              </td>

                              <td>
                                {item.is_wildlife ? "Wildlife" : "Non-wildlife"}
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  ) : (
                    <p style={{ color: "var(--text-secondary)" }}>
                      No objects detected in the latest processed frame.
                    </p>
                  )}
                </>
              ) : (
                <p>Waiting for YOLO detection...</p>
              )}
            </div>
          </section>

          {/* Architecture Modules Grid */}
          <h3 className="grid-title">
            <Server size={20} /> System Architecture Modules
          </h3>

          <div className="grid">
            {/* Module 1 */}
            <div className="module-card">
              <div className="module-icon-wrap icon-green">
                <Sparkles size={22} />
              </div>

              <h3>AI Wildlife Detection</h3>

              <p>
                Custom-trained YOLO wildlife detection model. Recognizes seven
                classes, including elephant, monkey, wild boar, human, dog,
                goat, and cattle.
              </p>

              <span className="badge badge-ready">YOLO Integrated</span>
            </div>

            {/* Module 2 */}
            <div className="module-card">
              <div className="module-icon-wrap icon-blue">
                <Cpu size={22} />
              </div>

              <h3>ESP32 IoT Devices</h3>

              <p>
                Telemetry receiver and command hub for field microcontrollers,
                sound buzzers, and strobe lights.
              </p>

              <span className="badge badge-pending">Hardware Ready</span>
            </div>

            {/* Module 3 */}
            <div className="module-card">
              <div className="module-icon-wrap icon-amber">
                <MapPin size={22} />
              </div>

              <h3>Farm Perimeter Zones</h3>

              <p>
                Zone partitioning engine to track field sectors, crop
                vulnerability levels, and perimeter boundaries.
              </p>

              <span className="badge badge-pending">Area Mapping</span>
            </div>

            {/* Module 4 */}
            <div className="module-card">
              <div className="module-icon-wrap icon-purple">
                <AlertTriangle size={22} />
              </div>

              <h3>Decoupled Alert Engine</h3>

              <p>
                Independent alert dispatcher separating threat classification
                and farmer notifications from detection pipelines.
              </p>

              <span className="badge badge-ready">Decoupled</span>
            </div>
          </div>

          {/* Interactive Verification Console */}
          <section className="verification-card">
            <div className="verification-header">
              <div>
                <h3>API Contract Verification</h3>

                <p
                  style={{
                    color: "var(--text-secondary)",
                    fontSize: "0.875rem",
                  }}
                >
                  Test the modular communication between React and FastAPI
                  endpoint contracts.
                </p>
              </div>

              <div className="btn-group">
                <button className="btn btn-secondary" onClick={fetchHealth}>
                  <Activity size={16} /> Test Health Check
                </button>

                <button
                  className="btn btn-primary"
                  onClick={handleTestMockDetection}
                  disabled={loadingDetection}
                >
                  <Sparkles size={16} />

                  {loadingDetection ? "Running Inference..." : "Test Mock YOLO"}
                </button>
              </div>
            </div>

            {/* Console Output */}
            <div className="console-output">
              {detectionResult ? (
                <pre>{JSON.stringify(detectionResult, null, 2)}</pre>
              ) : (
                <div>
                  {connectionStatus === "connected" ? (
                    <span>
                      Backend responding normally at{" "}
                      <strong>{health?.service}</strong> (Environment:{" "}
                      {health?.environment}, Last checked:{" "}
                      {lastChecked || "just now"}). Click "Test Mock YOLO" above
                      to verify the detection contract.
                    </span>
                  ) : connectionStatus === "checking" ? (
                    <span>
                      Connecting to FastAPI backend at
                      http://localhost:8000/api/v1/health...
                    </span>
                  ) : (
                    <span style={{ color: "var(--accent-red)" }}>
                      Unable to reach backend at http://localhost:8000. Ensure
                      the FastAPI server is running.
                    </span>
                  )}
                </div>
              )}
            </div>
          </section>
          {/* Alerts Management */}
          <Alerts />
          {/* Footer */}
          <footer className="footer">
            <p>
              Smart Crop Protection System &bull; Phase 1 Architecture &bull;
              Ready for Phase 2
            </p>
          </footer>
        </div>
      </main>
    </div>
  );
}
