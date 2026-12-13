
import { useCallback, useEffect, useState } from "react";
import {
  activateEsp32,
  getEsp32Status,
  stopEsp32,
} from "../services/api";

export default function Esp32Control() {
  const [status, setStatus] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  const fetchStatus = useCallback(async () => {
    try {
      const data = await getEsp32Status();
      setStatus(data);
      setError("");
    } catch {
      setError("ESP32 offline or unreachable");
    }
  }, []);

  useEffect(() => {
    fetchStatus();

    const timer = setInterval(fetchStatus, 2500);
    return () => clearInterval(timer);
  }, [fetchStatus]);

  const handleActivate = async (threat) => {
    const confirmed = window.confirm(
      `Send ${threat.toUpperCase()} deterrent command to ESP32?`
    );

    if (!confirmed) return;

    setLoading(true);
    setError("");
    setMessage("");

    try {
      const result = await activateEsp32(threat);
      setMessage(result.status || "Activation command sent.");
      await fetchStatus();
    } catch {
      setError(`Failed to trigger ${threat} deterrent.`);
    } finally {
      setLoading(false);
    }
  };

  const handleStop = async () => {
    setLoading(true);
    setError("");
    setMessage("");

    try {
      const result = await stopEsp32();
      setMessage(result.status || "Stop command sent.");
      await fetchStatus();
    } catch {
      setError("Failed to stop deterrent.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="esp32-control">
      <div className="esp32-header">
        <h3>ESP32 Deterrent Unit</h3>
        <span
          className={`esp32-status ${
            status ? "online" : "offline"
          }`}
        >
          {status ? "ONLINE" : "OFFLINE"}
        </span>
      </div>

      {error && <p className="esp32-error">{error}</p>}
      {message && <p className="esp32-message">{message}</p>}

      {status ? (
        <div className="esp32-details">
          <div>
            <strong>Deterrent:</strong>
            <span>
              {status.deterrent_active ? "ACTIVE" : "Standby"}
            </span>
          </div>

          <div>
            <strong>Buzzer:</strong>
            <span>
              {status.buzzer_active ? "ACTIVE" : "OFF"}
            </span>
          </div>

          <div>
            <strong>Servo Angle:</strong>
            <span>{status.angle}°</span>
          </div>

          <div>
            <strong>ESP32 IP:</strong>
            <span>{status.ip || "Unavailable"}</span>
          </div>
        </div>
      ) : (
        <p>Connecting to ESP32...</p>
      )}

      <div className="esp32-actions">
        <button
          disabled={loading || !status}
          onClick={() => handleActivate("medium")}
        >
          Trigger Medium
        </button>

        <button
          disabled={loading || !status}
          onClick={() => handleActivate("high")}
        >
          Trigger High
        </button>

        <button
          disabled={loading || !status}
          onClick={handleStop}
        >
          Stop Deterrent
        </button>
      </div>

      <p className="esp32-footer">
        Status refreshes automatically every 2.5 seconds.
      </p>
    </div>
  );
}
