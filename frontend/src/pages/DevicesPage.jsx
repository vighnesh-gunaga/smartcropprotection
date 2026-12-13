import React, { useCallback, useEffect, useState } from "react";
import { Cpu, RefreshCw } from "lucide-react";
import Esp32Control from "../components/Esp32Control";
import { getDevices } from "../services/api";

export default function DevicesPage() {
  const [devices, setDevices] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const fetchDevices = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const data = await getDevices();
      setDevices(Array.isArray(data) ? data : []);
    } catch (err) {
      console.error("Failed to fetch devices:", err);
      setError("Unable to load registered IoT devices.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchDevices();
  }, [fetchDevices]);

  return (
    <div className="page-stack">
      {/* Existing Manual ESP32 Deterrent Control Panel */}
      <Esp32Control />

      {/* Registered IoT Devices Table */}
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
              <Cpu size={19} /> Registered Field Hardware
            </h2>
            <p
              style={{
                margin: "4px 0 0",
                color: "var(--text-secondary)",
                fontSize: "13px",
              }}
            >
              Camera nodes, ESP32 units, acoustic deterrents, and strobe lights
            </p>
          </div>
          <button
            type="button"
            className="btn btn-secondary btn-sm"
            onClick={fetchDevices}
            disabled={loading}
          >
            <RefreshCw size={14} /> Refresh
          </button>
        </div>

        {loading ? (
          <div className="loading-state-box">Loading registered devices...</div>
        ) : error ? (
          <p className="alerts-error">{error}</p>
        ) : devices.length === 0 ? (
          <div className="loading-state-box">
            No IoT devices registered in PostgreSQL yet.
          </div>
        ) : (
          <div className="table-container">
            <table className="detection-table">
              <thead>
                <tr>
                  <th>ID</th>
                  <th>Device Code</th>
                  <th>Type</th>
                  <th>Status</th>
                  <th>IP Address</th>
                  <th>Battery</th>
                  <th>Wi-Fi</th>
                  <th>Zone ID</th>
                  <th>Last Seen</th>
                </tr>
              </thead>
              <tbody>
                {devices.map((dev) => (
                  <tr key={dev.id}>
                    <td>#{dev.id}</td>
                    <td>
                      <strong>{dev.device_code}</strong>
                    </td>
                    <td>{dev.device_type.replaceAll("_", " ")}</td>
                    <td>
                      <span
                        className={`badge ${
                          dev.status === "online"
                            ? "badge-ready"
                            : "badge-pending"
                        }`}
                      >
                        {dev.status}
                      </span>
                    </td>
                    <td>{dev.ip_address || "—"}</td>
                    <td>
                      {dev.battery_level !== null &&
                      dev.battery_level !== undefined
                        ? `${dev.battery_level}%`
                        : "—"}
                    </td>
                    <td>
                      {dev.wifi_signal !== null &&
                      dev.wifi_signal !== undefined
                        ? `${dev.wifi_signal} dBm`
                        : "—"}
                    </td>
                    <td>{dev.zone_id ?? "—"}</td>
                    <td>
                      {dev.last_seen
                        ? new Date(dev.last_seen).toLocaleString()
                        : "—"}
                    </td>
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
