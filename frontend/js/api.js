/**
 * VidDoc AI — API Client
 */
const API_BASE = window.location.origin + '/api';

class ApiClient {
  constructor() {
    this.token = localStorage.getItem('viddoc_token');
  }

  setToken(token) {
    this.token = token;
    localStorage.setItem('viddoc_token', token);
  }

  clearToken() {
    this.token = null;
    localStorage.removeItem('viddoc_token');
    localStorage.removeItem('viddoc_user');
  }

  async request(endpoint, options = {}) {
    const headers = { ...options.headers };
    if (this.token) headers['Authorization'] = `Bearer ${this.token}`;
    if (!(options.body instanceof FormData)) {
      headers['Content-Type'] = 'application/json';
    }

    const res = await fetch(`${API_BASE}${endpoint}`, { ...options, headers });
    if (res.status === 401) {
      this.clearToken();
      window.navigate('login');
      throw new Error('Session expired');
    }
    const data = await res.json().catch(() => null);
    if (!res.ok) throw new Error(data?.detail || `Request failed (${res.status})`);
    return data;
  }

  // Auth
  signup(email, name, password) {
    return this.request('/auth/signup', {
      method: 'POST', body: JSON.stringify({ email, name, password })
    });
  }
  login(email, password) {
    return this.request('/auth/login', {
      method: 'POST', body: JSON.stringify({ email, password })
    });
  }
  getMe() { return this.request('/auth/me'); }

  // Uploads
  uploadVideo(file, outputMode = 'cleaned') {
    const form = new FormData();
    form.append('file', file);
    form.append('output_mode', outputMode);
    return this.request('/upload', { method: 'POST', body: form });
  }
  uploadYouTube(url, outputMode = 'cleaned') {
    return this.request('/upload/youtube', {
      method: 'POST', body: JSON.stringify({ url, output_mode: outputMode })
    });
  }

  // Jobs
  getJobs() { return this.request('/jobs'); }
  getJob(id) { return this.request(`/jobs/${id}`); }
  getJobContent(id) { return this.request(`/jobs/${id}/content`); }

  // PDFs
  getPDFs() { return this.request('/pdfs'); }
  getPDFDownloadURL(id) { return `${API_BASE}/pdfs/${id}/download?token=${this.token}`; }

  // Dashboard
  getDashboard() { return this.request('/dashboard'); }

  // Health
  health() { return this.request('/health'); }
}

const api = new ApiClient();
