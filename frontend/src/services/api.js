import axios from "axios";

export const API_BASE_URL = (
  import.meta.env.VITE_API_BASE_URL || "http://localhost:8000"
).replace(/\/+$/, "");

export const LIVE_STREAM_URL = `${API_BASE_URL}/api/v1/live/stream`;
export const LIVE_SNAPSHOT_URL = `${API_BASE_URL}/api/v1/live/snapshot`;

const api = axios.create({
  baseURL: API_BASE_URL,
  withCredentials: true,
  headers: {
    "Content-Type": "application/json",
  },
  timeout: 10000,
});

const cleanParams = (params = {}) => {
  const cleaned = {};
  Object.entries(params).forEach(([key, value]) => {
    if (value !== undefined && value !== null && value !== "") {
      cleaned[key] = value;
    }
  });
  return cleaned;
};

/* =========================================
   HEALTH & MONITORING
========================================= */

export const checkHealth = async () => {
  const response = await api.get("/api/v1/health");
  return response.data;
};

export const getMonitoringStatus = async () => {
  const response = await api.get("/monitoring/status");
  return response.data;
};

export const getLiveStatus = async () => {
  const response = await api.get("/api/v1/live/status");
  return response.data;
};

export const getDashboardOverview = async () => {
  const response = await api.get("/api/v1/dashboard/overview");
  return response.data;
};

/* =========================================
   AUTHENTICATION
========================================= */

export const registerUser = async (payload) => {
  const response = await api.post("/api/v1/auth/register", payload);
  return response.data;
};

export const loginUser = async (payload) => {
  const response = await api.post("/api/v1/auth/login", payload);
  return response.data;
};

/* =========================================
   DETECTIONS & YOLO INFERENCE
========================================= */

export const testMockDetection = async () => {
  const response = await api.post("/api/v1/detections/mock-test");
  return response.data;
};

export const getDetections = async (params = {}) => {
  const response = await api.get("/api/v1/detections/", {
    params: cleanParams(params),
  });
  return response.data;
};

export const uploadDetectionImage = async (file) => {
  const formData = new FormData();
  formData.append("file", file);

  const response = await fetch(`${API_BASE_URL}/api/v1/detections/upload`, {
    method: "POST",
    body: formData,
    credentials: "include",
  });

  const data = await response.json();

  if (!response.ok) {
    throw new Error(data.detail || "Image detection request failed.");
  }

  return data;
};

/* =========================================
   ALERTS MANAGEMENT
========================================= */

export const getAlertsStatus = async () => {
  const response = await api.get("/api/v1/alerts/");
  return response.data;
};

export const getAlerts = async (params = {}) => {
  const response = await api.get("/api/v1/alerts/", {
    params: cleanParams(params),
  });
  return response.data;
};

export const getAlertById = async (alertId) => {
  const response = await api.get(`/api/v1/alerts/${alertId}`);
  return response.data;
};

export const acknowledgeAlert = async (alertId, deterrentAction = null) => {
  const response = await api.patch(`/api/v1/alerts/${alertId}/acknowledge`, {
    deterrent_action: deterrentAction,
  });
  return response.data;
};

export const resolveAlert = async (alertId, deterrentAction = null) => {
  const response = await api.patch(`/api/v1/alerts/${alertId}/resolve`, {
    deterrent_action: deterrentAction,
  });
  return response.data;
};

/* =========================================
   IOT DEVICES
========================================= */

export const getDevicesStatus = async () => {
  const response = await api.get("/api/v1/devices/");
  return response.data;
};

export const getDevices = async (params = {}) => {
  const response = await api.get("/api/v1/devices/", {
    params: cleanParams(params),
  });
  return response.data;
};

export const getDeviceById = async (deviceId) => {
  const response = await api.get(`/api/v1/devices/${deviceId}`);
  return response.data;
};

export const registerDevice = async (payload) => {
  const response = await api.post("/api/v1/devices/", payload);
  return response.data;
};

export const updateDevice = async (deviceId, payload) => {
  const response = await api.put(`/api/v1/devices/${deviceId}`, payload);
  return response.data;
};

export const updateDeviceTelemetry = async (deviceId, payload) => {
  const response = await api.patch(
    `/api/v1/devices/${deviceId}/telemetry`,
    payload
  );
  return response.data;
};

export const sendDeviceHeartbeat = async (deviceId, payload = null) => {
  const response = await api.post(
    `/api/v1/devices/${deviceId}/heartbeat`,
    payload
  );
  return response.data;
};

export const deleteDevice = async (deviceId) => {
  await api.delete(`/api/v1/devices/${deviceId}`);
};

/* =========================================
   FARM ZONES
========================================= */

export const getZonesStatus = async () => {
  const response = await api.get("/api/v1/zones/");
  return response.data;
};

export const getZones = async (params = {}) => {
  const response = await api.get("/api/v1/zones/", {
    params: cleanParams(params),
  });
  return response.data;
};

export const getZoneById = async (zoneId) => {
  const response = await api.get(`/api/v1/zones/${zoneId}`);
  return response.data;
};

export const createZone = async (payload) => {
  const response = await api.post("/api/v1/zones/", payload);
  return response.data;
};

export const updateZone = async (zoneId, payload) => {
  const response = await api.put(`/api/v1/zones/${zoneId}`, payload);
  return response.data;
};

export const deleteZone = async (zoneId) => {
  await api.delete(`/api/v1/zones/${zoneId}`);
};

/* =========================================
   ESP32 HARDWARE DETERRENT CONTROL
========================================= */

export const getEsp32Status = () =>
  api.get("/api/v1/esp32/status").then((res) => res.data);

export const activateEsp32 = (threat = "high") =>
  api
    .post("/api/v1/esp32/activate", null, { params: { threat } })
    .then((res) => res.data);

export const stopEsp32 = () =>
  api.post("/api/v1/esp32/stop").then((res) => res.data);

export default api;
