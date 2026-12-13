import React, { useCallback, useEffect, useState } from "react";
import { ChevronLeft, ChevronRight, RefreshCw, Search } from "lucide-react";
import { getDetections } from "../services/api";

const PAGE_SIZE = 15;

const formatSpecies = (species) =>
  (species || "unknown").replaceAll("_", " ").toUpperCase();

export default function DetectionHistoryPage() {
  const [detections, setDetections] = useState([]);
  const [totalCount, setTotalCount] = useState(0);
  const [speciesFilter, setSpeciesFilter] = useState("");
  const [threatFilter, setThreatFilter] = useState("");
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const fetchDetections = useCallback(async () => {
    setLoading(true);
    setError("");

    try {
      const data = await getDetections({
        species: speciesFilter.trim() || undefined,
        threat_level: threatFilter || undefined,
        skip: (page - 1) * PAGE_SIZE,
        limit: PAGE_SIZE,
      });
      setDetections(data.detections || []);
      setTotalCount(data.total_count ?? 0);
    } catch (err) {
      console.error("Failed to fetch detection history:", err);
      setError("Unable to load detection history from the backend.");
    } finally {
      setLoading(false);
    }
  }, [speciesFilter, threatFilter, page]);

  useEffect(() => {
    fetchDetections();
  }, [fetchDetections]);

  const totalPages = Math.max(1, Math.ceil(totalCount / PAGE_SIZE));

  return (
    <div className="page-stack">
      <section className="surface-card">
        <div className="section-header-row" style={{ marginBottom: "18px" }}>
          <div>
            <h2 style={{ margin: 0, fontSize: "19px" }}>Recorded Detections</h2>
            <p style={{ margin: "4px 0 0", color: "var(--text-secondary)", fontSize: "13px" }}>
              Total matching records in database: <strong>{totalCount}</strong>
            </p>
          </div>
          <button
            type="button"
            className="btn btn-secondary btn-sm"
            onClick={fetchDetections}
            disabled={loading}
          >
            <RefreshCw size={14} />
            Refresh
          </button>
        </div>

        {/* Filter Controls */}
        <div className="alerts-filters" style={{ marginBottom: "18px" }}>
          <div className="form-field">
            <label htmlFor="detection-species-filter" className="form-label">
              Filter by Species
            </label>
            <div style={{ position: "relative" }}>
              <input
                id="detection-species-filter"
                type="text"
                className="form-input"
                placeholder="e.g. elephant, wild_boar"
                value={speciesFilter}
                onChange={(e) => {
                  setSpeciesFilter(e.target.value);
                  setPage(1);
                }}
              />
            </div>
          </div>

          <div className="form-field">
            <label htmlFor="detection-threat-filter" className="form-label">
              Filter by Threat Level
            </label>
            <select
              id="detection-threat-filter"
              className="form-select"
              value={threatFilter}
              onChange={(e) => {
                setThreatFilter(e.target.value);
                setPage(1);
              }}
            >
              <option value="">All Threat Levels</option>
              <option value="high">High</option>
              <option value="medium">Medium</option>
              <option value="low">Low</option>
            </select>
          </div>

          <div className="form-field" style={{ justifyContent: "flex-end" }}>
            <button
              type="button"
              className="btn btn-secondary btn-sm"
              onClick={() => {
                setSpeciesFilter("");
                setThreatFilter("");
                setPage(1);
              }}
            >
              <Search size={14} /> Clear Filters
            </button>
          </div>
        </div>

        {loading ? (
          <div className="loading-state-box">Loading detection records...</div>
        ) : error ? (
          <p className="alerts-error">{error}</p>
        ) : detections.length === 0 ? (
          <div className="loading-state-box">
            No detections match your current filters.
          </div>
        ) : (
          <>
            <div className="table-container">
              <table className="detection-table">
                <thead>
                  <tr>
                    <th>ID</th>
                    <th>Species</th>
                    <th>Confidence</th>
                    <th>Threat Level</th>
                    <th>Zone ID</th>
                    <th>Device ID</th>
                    <th>Detected At</th>
                  </tr>
                </thead>
                <tbody>
                  {detections.map((item) => (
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
                      <td>{item.zone_id ?? "—"}</td>
                      <td>{item.device_id ?? "—"}</td>
                      <td>{new Date(item.detected_at).toLocaleString()}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <div className="alerts-pagination">
              <span>
                Page {page} of {totalPages} ({totalCount} total records)
              </span>
              <div className="pagination-controls">
                <button
                  type="button"
                  onClick={() => setPage((p) => Math.max(1, p - 1))}
                  disabled={page === 1}
                >
                  <ChevronLeft size={16} /> Previous
                </button>
                <button
                  type="button"
                  onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                  disabled={page >= totalPages}
                >
                  Next <ChevronRight size={16} />
                </button>
              </div>
            </div>
          </>
        )}
      </section>
    </div>
  );
}
