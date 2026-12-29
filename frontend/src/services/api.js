import axios from 'axios';

const API_BASE = import.meta.env.VITE_API_BASE_URL || '/api';

const api = axios.create({
  baseURL: API_BASE,
  timeout: 120000,
});

api.interceptors.request.use((config) => {
  const token = localStorage.getItem('bsa_token');
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401 && !error.config?.url?.includes('/auth/login')) {
      localStorage.removeItem('bsa_token');
      localStorage.removeItem('bsa_user');
      if (window.location.pathname !== '/login') {
        window.location.href = '/login';
      }
    }
    return Promise.reject(error);
  }
);

export const authAPI = {
  login: (username, password) => api.post('/auth/login', { username, password }),
  logout: () => api.post('/auth/logout'),
  me: () => api.get('/auth/me'),
};

export const dashboardAPI = {
  stats: () => api.get('/dashboard/stats'),
  recent: () => api.get('/dashboard/recent-analyses'),
};

export const statementsAPI = {
  upload: (formData, onUploadProgress) =>
    api.post('/statements/upload', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
      onUploadProgress,
    }),
  list: (params) => api.get('/statements', { params }),
  get: (id) => api.get(`/statements/${id}`),
  remove: (id) => api.delete(`/statements/${id}`),
  process: (id, data = {}) => api.post(`/statements/${id}/process`, data),
  status: (id) => api.get(`/statements/${id}/status`),
  downloadFileUrl: (id) => {
    const token = localStorage.getItem('bsa_token') || '';
    return `${API_BASE}/statements/${id}/file?token=${encodeURIComponent(token)}`;
  },
};

export const transactionsAPI = {
  list: (statementId, params) => api.get(`/statements/${statementId}/transactions`, { params }),
  update: (txId, data) => api.put(`/transactions/${txId}`, data),
  validate: (statementId) => api.post(`/statements/${statementId}/validate`),
  categories: () => api.get('/categories'),
};

export const analysisAPI = {
  run: (statementId, data = { run_llm: true }) => api.post(`/statements/${statementId}/analyse`, data),
  get: (statementId) => api.get(`/statements/${statementId}/analysis`),
};

export const reportsAPI = {
  downloadPdf: async (statementId, customerRef = 'statement') => {
    const resp = await api.get(`/statements/${statementId}/report/pdf`, { responseType: 'blob' });
    triggerDownload(resp.data, `AAVAS_BSA_Report_${customerRef}.pdf`);
  },
  downloadExcel: async (statementId, customerRef = 'statement') => {
    const resp = await api.get(`/statements/${statementId}/report/excel`, { responseType: 'blob' });
    triggerDownload(resp.data, `AAVAS_BSA_Report_${customerRef}.xlsx`);
  },
};

export const settingsAPI = {
  status: () => api.get('/settings/status'),
  auditLogs: (limit = 50) => api.get('/settings/audit-logs', { params: { limit } }),
  users: () => api.get('/settings/users'),
  createUser: (data) => api.post('/settings/users', data),
};

function triggerDownload(blob, filename) {
  const url = window.URL.createObjectURL(new Blob([blob]));
  const link = document.createElement('a');
  link.href = url;
  link.setAttribute('download', filename.replace(/[^A-Za-z0-9_.\-]/g, '_'));
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.URL.revokeObjectURL(url);
}

export default api;
