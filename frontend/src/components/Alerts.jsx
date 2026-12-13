
import React, { useEffect, useState } from "react";
import {
  Bell,
  RefreshCw,
  CheckCircle,
  ShieldAlert,
  Clock,
  AlertTriangle,
  ChevronLeft,
  ChevronRight,
} from "lucide-react";

import {
  getAlertsStatus,
  acknowledgeAlert,
  resolveAlert,
} from "../services/api";

const PAGE_SIZE = 8;

export default function Alerts({ onAlertsChanged } = {}) {
  const [alerts, setAlerts] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [statusFilter, setStatusFilter] = useState("all");
  const [threatFilter, setThreatFilter] = useState("all");
  const [processingId, setProcessingId] = useState(null);
  const [currentPage, setCurrentPage] = useState(1);

  // Fetch alerts from backend
  const fetchAlerts = async () => {
    setLoading(true);
    setError("");

    try {
      const data = await getAlertsStatus();
      setAlerts(data.alerts || []);
    } catch (err) {
      console.error("Failed to fetch alerts:", err);
      setError("Unable to load alerts. Please check the backend.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchAlerts();
  }, []);

  // Acknowledge an alert
  const handleAcknowledge = async (alertId) => {
    setProcessingId(alertId);

    try {
      await acknowledgeAlert(alertId);
      await fetchAlerts();
      if (onAlertsChanged) await onAlertsChanged();
    } catch (err) {
      console.error("Failed to acknowledge alert:", err);
      setError(
        err.response?.data?.detail || "Failed to acknowledge alert."
      );
    } finally {
      setProcessingId(null);
    }
  };

  // Resolve an alert
  const handleResolve = async (alertId) => {
    setProcessingId(alertId);

    try {
      await resolveAlert(alertId);
      await fetchAlerts();
      if (onAlertsChanged) await onAlertsChanged();
    } catch (err) {
      console.error("Failed to resolve alert:", err);
      setError(
        err.response?.data?.detail || "Failed to resolve alert."
      );
    } finally {
      setProcessingId(null);
    }
  };

  // Apply filters
  const filteredAlerts = alerts.filter((alert) => {
    const matchesStatus =
      statusFilter === "all" || alert.status === statusFilter;

    const matchesThreat =
      threatFilter === "all" || alert.threat_level === threatFilter;

    return matchesStatus && matchesThreat;
  });

  // Pagination calculations
  const totalPages = Math.max(
    1,
    Math.ceil(filteredAlerts.length / PAGE_SIZE)
  );

  const startIndex = (currentPage - 1) * PAGE_SIZE;

  const paginatedAlerts = filteredAlerts.slice(
    startIndex,
    startIndex + PAGE_SIZE
  );

  // Keep the current page valid when filters or alert data change
  useEffect(() => {
    if (currentPage > totalPages) {
      setCurrentPage(totalPages);
    }
  }, [currentPage, totalPages]);

  const getThreatClass = (level) => {
    return `alert-threat alert-threat-${level}`;
  };

  const getStatusClass = (status) => {
    return `alert-status alert-status-${status}`;
  };

  const formatDate = (date) => {
    if (!date) return "—";

    return new Date(date).toLocaleString();
  };

  return (
    <section id="alerts-management" className="alerts-section">
      <div className="alerts-header">
        <div>
          <h2>
            <Bell size={22} />
            Alerts Management
          </h2>
          <p>Monitor and manage wildlife intrusion alerts.</p>
        </div>

        <button
          className="alerts-refresh"
          onClick={fetchAlerts}
          disabled={loading}
        >
          <RefreshCw size={16} />
          Refresh
        </button>
      </div>

      {/* Alert summary */}
      <div className="alerts-summary">
        <div className="alert-summary-card">
          <Bell size={20} />
          <span>Total Alerts</span>
          <strong>{alerts.length}</strong>
        </div>

        <div className="alert-summary-card">
          <AlertTriangle size={20} />
          <span>Active</span>
          <strong>
            {alerts.filter((a) => a.status === "active").length}
          </strong>
        </div>

        <div className="alert-summary-card">
          <Clock size={20} />
          <span>Acknowledged</span>
          <strong>
            {alerts.filter((a) => a.status === "acknowledged").length}
          </strong>
        </div>

        <div className="alert-summary-card">
          <CheckCircle size={20} />
          <span>Resolved</span>
          <strong>
            {alerts.filter((a) => a.status === "resolved").length}
          </strong>
        </div>
      </div>

      {/* Filters */}
      <div className="alerts-filters">
        <div>
          <label htmlFor="alert-status-filter">
            Filter by Status
          </label>

          <select
            id="alert-status-filter"
            value={statusFilter}
            onChange={(e) => {
              setStatusFilter(e.target.value);
              setCurrentPage(1);
            }}
          >
            <option value="all">All Statuses</option>
            <option value="pending">Pending</option>
            <option value="active">Active</option>
            <option value="acknowledged">Acknowledged</option>
            <option value="resolved">Resolved</option>
          </select>
        </div>

        <div>
          <label htmlFor="alert-threat-filter">
            Filter by Threat
          </label>

          <select
            id="alert-threat-filter"
            value={threatFilter}
            onChange={(e) => {
              setThreatFilter(e.target.value);
              setCurrentPage(1);
            }}
          >
            <option value="all">All Threat Levels</option>
            <option value="high">High</option>
            <option value="medium">Medium</option>
            <option value="low">Low</option>
          </select>
        </div>
      </div>

      {/* Alert list */}
      {loading ? (
        <p className="alerts-message">Loading alerts...</p>
      ) : error ? (
        <p className="alerts-error">{error}</p>
      ) : filteredAlerts.length === 0 ? (
        <p className="alerts-message">
          No alerts found for these filters.
        </p>
      ) : (
        <>
          <div className="alerts-list">
            {paginatedAlerts.map((alert) => (
              <div className="alert-card" key={alert.id}>
                <div className="alert-card-top">
                  <div className="alert-card-title">
                    <ShieldAlert size={21} />

                    <div>
                      <h3>Alert #{alert.id}</h3>
                      <span>
                        Detection ID: {alert.detection_id}
                      </span>
                    </div>
                  </div>

                  <span className={getThreatClass(alert.threat_level)}>
                    {alert.threat_level} threat
                  </span>
                </div>

                <div className="alert-card-details">
                  <div>
                    <span>Status</span>
                    <strong className={getStatusClass(alert.status)}>
                      {alert.status}
                    </strong>
                  </div>

                  <div>
                    <span>Created At</span>
                    <strong>{formatDate(alert.created_at)}</strong>
                  </div>

                  {alert.resolved_at && (
                    <div>
                      <span>Resolved At</span>
                      <strong>{formatDate(alert.resolved_at)}</strong>
                    </div>
                  )}
                </div>

                {alert.deterrent_action && (
                  <p className="alert-action-history">
                    Deterrent Action: {alert.deterrent_action}
                  </p>
                )}

                <div className="alert-card-actions">
                  {(alert.status === "active" ||
                    alert.status === "pending") && (
                    <button
                      className="alert-acknowledge-btn"
                      onClick={() => handleAcknowledge(alert.id)}
                      disabled={processingId === alert.id}
                    >
                      {processingId === alert.id
                        ? "Processing..."
                        : "Acknowledge"}
                    </button>
                  )}

                  {alert.status !== "resolved" && (
                    <button
                      className="alert-resolve-btn"
                      onClick={() => handleResolve(alert.id)}
                      disabled={processingId === alert.id}
                    >
                      {processingId === alert.id
                        ? "Processing..."
                        : "Resolve"}
                    </button>
                  )}
                </div>
              </div>
            ))}
          </div>

          {/* Pagination */}
          {filteredAlerts.length > PAGE_SIZE && (
            <div className="alerts-pagination">
              <span>
                Showing {startIndex + 1}–
                {Math.min(startIndex + PAGE_SIZE, filteredAlerts.length)}
                {" "}of {filteredAlerts.length} alerts
              </span>

              <div className="pagination-controls">
                <button
                  onClick={() =>
                    setCurrentPage((page) => Math.max(1, page - 1))
                  }
                  disabled={currentPage === 1}
                >
                  <ChevronLeft size={16} />
                  Previous
                </button>

                <span>
                  Page {currentPage} of {totalPages}
                </span>

                <button
                  onClick={() =>
                    setCurrentPage((page) =>
                      Math.min(totalPages, page + 1)
                    )
                  }
                  disabled={currentPage === totalPages}
                >
                  Next
                  <ChevronRight size={16} />
                </button>
              </div>
            </div>
          )}
        </>
      )}

      <p className="alerts-count">
        Showing {filteredAlerts.length} of {alerts.length} alerts
      </p>
    </section>
  );
}
