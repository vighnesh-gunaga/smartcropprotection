import React, { useCallback, useEffect, useState } from "react";
import { MapPin, RefreshCw } from "lucide-react";
import { getZones } from "../services/api";

export default function ZonesPage() {
  const [zones, setZones] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const fetchZones = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const data = await getZones();
      setZones(Array.isArray(data) ? data : []);
    } catch (err) {
      console.error("Failed to fetch farm zones:", err);
      setError("Unable to load farm zones from the backend.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchZones();
  }, [fetchZones]);

  return (
    <div className="page-stack">
      <section className="surface-card">
        <div className="section-header-row" style={{ marginBottom: "18px" }}>
          <div>
            <h2
              style={{
                margin: 0,
                fontSize: "19px",
                display: "flex",
                alignItems: "center",
                gap: "8px",
              }}
            >
              <MapPin size={19} /> Protected Farm Perimeter Zones
            </h2>
            <p
              style={{
                margin: "4px 0 0",
                color: "var(--text-secondary)",
                fontSize: "13px",
              }}
            >
              Field sectors configured in PostgreSQL ({zones.length} total)
            </p>
          </div>
          <button
            type="button"
            className="btn btn-secondary btn-sm"
            onClick={fetchZones}
            disabled={loading}
          >
            <RefreshCw size={14} /> Refresh
          </button>
        </div>

        {loading ? (
          <div className="loading-state-box">Loading farm zones...</div>
        ) : error ? (
          <p className="alerts-error">{error}</p>
        ) : zones.length === 0 ? (
          <div className="loading-state-box">
            No farm perimeter zones have been created yet.
          </div>
        ) : (
          <div className="table-container">
            <table className="detection-table">
              <thead>
                <tr>
                  <th>ID</th>
                  <th>Zone Name</th>
                  <th>Crop Type</th>
                  <th>Description</th>
                  <th>Created At</th>
                </tr>
              </thead>
              <tbody>
                {zones.map((zone) => (
                  <tr key={zone.id}>
                    <td>#{zone.id}</td>
                    <td>
                      <strong>{zone.name}</strong>
                    </td>
                    <td>{zone.crop_type || "—"}</td>
                    <td>{zone.description || "—"}</td>
                    <td>{new Date(zone.created_at).toLocaleString()}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}
