import React from "react";
import { useOutletContext } from "react-router-dom";
import { RefreshCw } from "lucide-react";

const formatSpecies = (species) =>
  (species || "unknown").replaceAll("_", " ").toUpperCase();

export default function AnalyticsPage() {
  const {
    dashboardData,
    loadingDashboard,
    dashboardError,
    fetchDashboard,
  } = useOutletContext();

  return (
    <div className="page-stack">
      <div className="section-header-row">
        <h2 style={{ margin: 0, fontSize: "20px" }}>
          Wildlife &amp; Alert Analytics
        </h2>
        <button
          type="button"
          className="btn btn-secondary btn-sm"
          onClick={fetchDashboard}
          disabled={loadingDashboard}
        >
          <RefreshCw size={14} /> Refresh Data
        </button>
      </div>

      {loadingDashboard ? (
        <div className="loading-state-box">Loading analytics data...</div>
      ) : dashboardError ? (
        <p className="alerts-error">{dashboardError}</p>
      ) : dashboardData ? (
        <>
          <div className="stats-grid">
            <div className="stat-card">
              <h3>Total Detections</h3>
              <p>{dashboardData.summary.total_detections}</p>
            </div>
            <div className="stat-card">
              <h3>Wildlife Intrusions</h3>
              <p>{dashboardData.summary.wildlife_detections}</p>
            </div>
            <div className="stat-card">
              <h3>Total Alerts</h3>
              <p>{dashboardData.summary.total_alerts}</p>
            </div>
            <div className="stat-card">
              <h3>Acknowledged Alerts</h3>
              <p>{dashboardData.summary.acknowledged_alerts}</p>
            </div>
          </div>

          <section id="analytics" className="analytics-grid">
            <div className="analytics-card">
              <h2>Species Distribution</h2>
              {dashboardData.species_distribution.length === 0 ? (
                <p style={{ color: "var(--text-secondary)", fontSize: "13px" }}>
                  No species data recorded yet.
                </p>
              ) : (
                dashboardData.species_distribution.map((item) => (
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
                ))
              )}
            </div>

            <div className="analytics-card">
              <h2>Threat Distribution</h2>
              {dashboardData.threat_distribution.length === 0 ? (
                <p style={{ color: "var(--text-secondary)", fontSize: "13px" }}>
                  No threat classification data recorded yet.
                </p>
              ) : (
                dashboardData.threat_distribution.map((item) => (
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
                ))
              )}
            </div>
          </section>
        </>
      ) : (
        <div className="loading-state-box">No analytics data available.</div>
      )}
    </div>
  );
}
