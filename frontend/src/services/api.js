import axios from 'axios';

// Use relative URL by default so Vite's dev proxy handles /api and /health on both localhost and 127.0.0.1.
const API_BASE = import.meta.env.VITE_API_BASE_URL || '';

const api = axios.create({
  baseURL: API_BASE,
  timeout: 20000,
});

api.interceptors.request.use((config) => {
  const token =
    localStorage.getItem('medistock_token') ||
    sessionStorage.getItem('medistock_token');
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

api.interceptors.response.use(
  (res) => res,
  (err) => {
    const url = err.config?.url || '';
    console.error('[MediStock API Error]', {
      url,
      status: err.response?.status ?? 'NETWORK_ERROR',
      detail: err.response?.data?.detail || err.message,
    });

    if (
      err.response?.status === 401 &&
      !url.includes('/auth/login') &&
      !url.includes('/auth/me')
    ) {
      localStorage.removeItem('medistock_token');
      sessionStorage.removeItem('medistock_token');
      localStorage.removeItem('medistock_user');
      sessionStorage.removeItem('medistock_user');
      if (window.location.pathname !== '/login') {
        window.location.replace('/login');
      }
    }
    return Promise.reject(err);
  }
);

export function getFriendlyErrorMessage(err, fallback = 'Unable to complete this action. Please try again.') {
  if (!err?.response || err.response.status >= 500) {
    return fallback;
  }
  return err.response?.data?.detail || fallback;
}

export const authApi = {
  login: (payload) => api.post('/api/auth/login', payload).then((r) => r.data),
  me: () => api.get('/api/auth/me', { timeout: 4000 }).then((r) => r.data),
};

export const dashboardApi = {
  get: (facilityId = 'all') =>
    api.get('/api/dashboard', { params: { facility_id: facilityId } }).then((r) => r.data),
};

export const facilitiesApi = {
  list: () => api.get('/api/facilities').then((r) => r.data),
  create: (payload) => api.post('/api/facilities', payload).then((r) => r.data),
  update: (id, payload) => api.patch(`/api/facilities/${id}`, payload).then((r) => r.data),
};

export const medicinesApi = {
  list: () => api.get('/api/medicines').then((r) => r.data),
  create: (payload) => api.post('/api/medicines', payload).then((r) => r.data),
  update: (id, payload) => api.patch(`/api/medicines/${id}`, payload).then((r) => r.data),
};

export const inventoryApi = {
  list: (facilityId = 'all') =>
    api.get('/api/inventory', { params: { facility_id: facilityId } }).then((r) => r.data),
  addStock: (payload) => api.post('/api/inventory/add-stock', payload).then((r) => r.data),
  updateStock: (payload) => api.post('/api/inventory/update-stock', payload).then((r) => r.data),
  consume: (payload) => api.post('/api/inventory/consume', payload).then((r) => r.data),
  adjust: (payload) => api.post('/api/inventory/adjust', payload).then((r) => r.data),
};

export const predictionsApi = {
  list: (facilityId = 'all') =>
    api.get('/api/predictions', { params: { facility_id: facilityId } }).then((r) => r.data),
};

export const expiryApi = {
  list: (facilityId = 'all') =>
    api.get('/api/expiry', { params: { facility_id: facilityId } }).then((r) => r.data),
  disposeBatch: (batchId) => api.post(`/api/expiry/batches/${batchId}/dispose`).then((r) => r.data),
};

export const redistributionApi = {
  list: (facilityId = 'all') =>
    api.get('/api/redistribution', { params: { facility_id: facilityId } }).then((r) => r.data),
  createTransfer: (payload) => api.post('/api/redistribution/transfers', payload).then((r) => r.data),
  submit: (id) => api.post(`/api/redistribution/transfers/${id}/submit`).then((r) => r.data),
  approve: (id, payload = {}) => api.post(`/api/redistribution/transfers/${id}/approve`, payload).then((r) => r.data),
  dispatch: (id, payload = {}) => api.post(`/api/redistribution/transfers/${id}/dispatch`, payload).then((r) => r.data),
  reject: (id, payload = {}) => api.post(`/api/redistribution/transfers/${id}/reject`, payload).then((r) => r.data),
  cancel: (id, payload = {}) => api.post(`/api/redistribution/transfers/${id}/cancel`, payload).then((r) => r.data),
  complete: (id, payload = {}) => api.post(`/api/redistribution/transfers/${id}/complete`, payload).then((r) => r.data),
};

export const procurementApi = {
  list: (facilityId = 'all') =>
    api.get('/api/procurement', { params: { facility_id: facilityId } }).then((r) => r.data),
  createOrder: (payload) => api.post('/api/procurement/orders', payload).then((r) => r.data),
  actOnOrder: (id, action, payload = {}) =>
    api.post(`/api/procurement/orders/${id}/${action}`, payload).then((r) => r.data),
};

export const aiApi = {
  explain: (payload) => api.post('/api/ai/explain', payload).then((r) => r.data),
  whatIf: (payload) => api.post('/api/ai/what-if', payload).then((r) => r.data),
};

export const notificationsApi = {
  list: () => api.get('/api/notifications').then((r) => r.data),
  markRead: (id) => api.post(`/api/notifications/${id}/read`).then((r) => r.data),
  markAllRead: () => api.post('/api/notifications/read-all').then((r) => r.data),
};

export const reportsApi = {
  get: (facilityId = 'all', days = 30) =>
    api.get('/api/reports', { params: { facility_id: facilityId, days } }).then((r) => r.data),
  downloadCsv: async (reportType, facilityId = 'all', days = 30) => {
    const res = await api.get('/api/reports/export-csv', {
      params: { report_type: reportType, facility_id: facilityId, days },
      responseType: 'blob',
    });
    const url = window.URL.createObjectURL(new Blob([res.data]));
    const link = document.createElement('a');
    link.href = url;
    link.setAttribute('download', `medistock_${reportType}_report.csv`);
    document.body.appendChild(link);
    link.click();
    link.remove();
    window.URL.revokeObjectURL(url);
  },
};

export const settingsApi = {
  get: () => api.get('/api/settings').then((r) => r.data),
  update: (payload) => api.patch('/api/settings', payload).then((r) => r.data),
  resetDemo: () => api.post('/api/demo/reset').then((r) => r.data),
};

export const usersApi = {
  list: () => api.get('/api/users').then((r) => r.data),
  create: (payload) => api.post('/api/users', payload).then((r) => r.data),
  update: (id, payload) => api.patch(`/api/users/${id}`, payload).then((r) => r.data),
};

export default api;
