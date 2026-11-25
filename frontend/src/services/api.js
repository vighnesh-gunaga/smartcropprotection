import axios from 'axios';

const api = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000',
  headers: {
    'Content-Type': 'application/json',
  },
  timeout: 10000,
});

export const checkHealth = async () => {
  const response = await api.get('/api/v1/health');
  return response.data;
};

export const testMockDetection = async () => {
  const response = await api.post('/api/v1/detections/mock-test');
  return response.data;
};

export const getDevicesStatus = async () => {
  const response = await api.get('/api/v1/devices/');
  return response.data;
};

export const getZonesStatus = async () => {
  const response = await api.get('/api/v1/zones/');
  return response.data;
};

export const getAlertsStatus = async () => {
  const response = await api.get('/api/v1/alerts/');
  return response.data;
};

export const acknowledgeAlert = async (alertId, deterrentAction = null) => {
  const response = await api.patch(
    `/api/v1/alerts/${alertId}/acknowledge`,
    {
      deterrent_action: deterrentAction,
    }
  );

  return response.data;
};

export const resolveAlert = async (alertId, deterrentAction = null) => {
  const response = await api.patch(
    `/api/v1/alerts/${alertId}/resolve`,
    {
      deterrent_action: deterrentAction,
    }
  );

  return response.data;
};


export const getDashboardOverview = async () => {
  const response = await api.get('/api/v1/dashboard/overview');
  return response.data;
};


export const detectWebcamFrame = async (frameBlob) => {
  const formData = new FormData();

  formData.append('file', frameBlob, 'webcam-frame.jpg');

  const response = await fetch(
    `${api.defaults.baseURL}/api/v1/detections/webcam-frame`,
    {
      method: 'POST',
      body: formData,
    }
  );

  const data = await response.json();

  if (!response.ok) {
    throw new Error(
      data.detail || 'Webcam detection request failed.'
    );
  }

  return data;
};

export default api;
