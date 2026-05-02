/**
 * VidDoc AI — Main Application Controller
 */
let currentPage = 'home';
let pollingInterval = null;
let selectedMode = 'cleaned';

// ─── Navigation ──────────────────────────────────────────
function navigate(page) {
  currentPage = page;
  if (pollingInterval) { clearInterval(pollingInterval); pollingInterval = null; }
  renderPage();
}
window.navigate = navigate;

function renderPage() {
  const app = document.getElementById('app');
  updateNav();
  if (!isLoggedIn() && !['login','signup'].includes(currentPage)) { currentPage = 'login'; }
  switch (currentPage) {
    case 'login':  app.innerHTML = renderLoginPage(); bindLoginForm(); break;
    case 'signup': app.innerHTML = renderSignupPage(); bindSignupForm(); break;
    case 'home':   app.innerHTML = renderHomePage(); bindHomePage(); break;
    case 'jobs':   app.innerHTML = '<div class="page"><div class="container"><div class="loading-state"><div class="spinner"></div><p>Loading jobs...</p></div></div></div>'; loadJobs(); break;
    case 'pdfs':   app.innerHTML = '<div class="page"><div class="container"><div class="loading-state"><div class="spinner"></div><p>Loading PDFs...</p></div></div></div>'; loadPDFs(); break;
    default:       app.innerHTML = renderHomePage(); bindHomePage(); break;
  }
}

function updateNav() {
  const links = document.getElementById('navLinks');
  if (isLoggedIn()) {
    const user = getUser();
    const initials = (user?.name || 'U').split(' ').map(n=>n[0]).join('').toUpperCase().slice(0,2);
    links.innerHTML = `
      <button class="btn btn-secondary btn-sm" onclick="navigate('home')">🏠 Home</button>
      <button class="btn btn-secondary btn-sm" onclick="navigate('jobs')">📋 Jobs</button>
      <button class="btn btn-secondary btn-sm" onclick="navigate('pdfs')">📄 PDFs</button>
      <div class="user-badge">
        <div class="avatar">${initials}</div>
        <span>${user?.name || 'User'}</span>
      </div>
      <button class="btn btn-sm" onclick="logout()" style="color:var(--text-muted)">Logout</button>`;
  } else {
    links.innerHTML = `
      <button class="btn btn-secondary btn-sm" onclick="navigate('login')">Sign In</button>
      <button class="btn btn-primary btn-sm" onclick="navigate('signup')">Sign Up</button>`;
  }
}

// ─── Home Page ───────────────────────────────────────────
function renderHomePage() {
  return `
    <div class="page">
      <div class="container">
        <div class="hero">
          <h1><span class="gradient-text">Video → Structured PDF</span></h1>
          <p>Upload any video or paste a YouTube URL. Our AI extracts slides, text, and knowledge — then generates a beautiful, searchable PDF document.</p>
          <div class="hero-badges">
            <span class="badge badge-primary">🎯 Smart OCR</span>
            <span class="badge badge-accent">🧠 AI Structuring</span>
            <span class="badge">🎤 Whisper Transcription</span>
            <span class="badge badge-primary">📄 Professional PDFs</span>
          </div>
        </div>

        <div class="upload-section">
          <div class="upload-tabs">
            <button class="upload-tab active" id="tabFile" onclick="switchTab('file')">📁 File Upload</button>
            <button class="upload-tab" id="tabYoutube" onclick="switchTab('youtube')">🔗 YouTube URL</button>
          </div>

          <div id="uploadFile">
            <div class="dropzone" id="dropzone">
              <div class="dropzone-icon">📤</div>
              <h3>Drop your video here</h3>
              <p>or click to browse • MP4, MOV, MKV, AVI • Up to 2GB</p>
              <input type="file" id="fileInput" accept=".mp4,.mov,.mkv,.avi,.webm">
            </div>
          </div>

          <div id="uploadYoutube" class="hidden">
            <div class="youtube-input">
              <input type="url" id="youtubeUrl" class="form-input" placeholder="https://www.youtube.com/watch?v=...">
              <button class="btn btn-primary" id="youtubeBtn" onclick="handleYoutubeUpload()">Process</button>
            </div>
          </div>

          <div class="mode-selector">
            <button class="mode-option active" data-mode="raw" onclick="selectMode('raw', this)">📝 Raw Extract</button>
            <button class="mode-option" data-mode="cleaned" onclick="selectMode('cleaned', this)">✨ Cleaned Notes</button>
            <button class="mode-option" data-mode="summarized" onclick="selectMode('summarized', this)">📊 Summarized</button>
          </div>
        </div>

        <div id="progressSection" class="hidden">
          <div class="progress-container">
            <div class="card glass text-center" style="padding:32px">
              <div class="progress-step" id="progressStep">Preparing...</div>
              <div class="progress-bar-wrapper">
                <div class="progress-bar-fill" id="progressBar" style="width:0%"></div>
              </div>
              <div class="progress-info">
                <span id="progressPercent">0%</span>
                <span id="progressFrames"></span>
              </div>
            </div>
          </div>
        </div>

        <div id="dashboardSection"></div>

        <div class="features">
          <h2 class="gradient-text">Powerful AI Pipeline</h2>
          <div class="features-grid">
            <div class="feature-card card">
              <div class="icon">🎬</div>
              <h3>Smart Frame Extraction</h3>
              <p>Scene change detection, adaptive sampling, and duplicate filtering to capture only meaningful frames.</p>
            </div>
            <div class="feature-card card">
              <div class="icon">🔍</div>
              <h3>Advanced OCR</h3>
              <p>EasyOCR with image preprocessing — detects headings, bullets, code, and tables from slides.</p>
            </div>
            <div class="feature-card card">
              <div class="icon">🧠</div>
              <h3>AI Structuring</h3>
              <p>Intelligent chapter detection, duplicate removal, and content organization into study-ready format.</p>
            </div>
            <div class="feature-card card">
              <div class="icon">🎤</div>
              <h3>Transcript Integration</h3>
              <p>Whisper-powered audio transcription aligned with slides for complete knowledge capture.</p>
            </div>
            <div class="feature-card card">
              <div class="icon">📄</div>
              <h3>Professional PDFs</h3>
              <p>Structured, searchable PDFs with table of contents, embedded screenshots, and code blocks.</p>
            </div>
            <div class="feature-card card">
              <div class="icon">⚡</div>
              <h3>Background Processing</h3>
              <p>Celery workers handle heavy lifting — upload and get notified when your PDF is ready.</p>
            </div>
          </div>
        </div>
      </div>
    </div>`;
}

function bindHomePage() {
  // Dropzone
  const dz = document.getElementById('dropzone');
  const fi = document.getElementById('fileInput');
  if (dz && fi) {
    dz.addEventListener('click', () => fi.click());
    dz.addEventListener('dragover', (e) => { e.preventDefault(); dz.classList.add('dragover'); });
    dz.addEventListener('dragleave', () => dz.classList.remove('dragover'));
    dz.addEventListener('drop', (e) => { e.preventDefault(); dz.classList.remove('dragover'); if (e.dataTransfer.files.length) handleFileUpload(e.dataTransfer.files[0]); });
    fi.addEventListener('change', (e) => { if (e.target.files.length) handleFileUpload(e.target.files[0]); });
  }
  // Load dashboard stats
  loadDashboard();
}

function switchTab(tab) {
  document.getElementById('tabFile').classList.toggle('active', tab === 'file');
  document.getElementById('tabYoutube').classList.toggle('active', tab === 'youtube');
  document.getElementById('uploadFile').classList.toggle('hidden', tab !== 'file');
  document.getElementById('uploadYoutube').classList.toggle('hidden', tab !== 'youtube');
}

function selectMode(mode, el) {
  selectedMode = mode;
  document.querySelectorAll('.mode-option').forEach(b => b.classList.remove('active'));
  el.classList.add('active');
}

// ─── Upload Handlers ─────────────────────────────────────
async function handleFileUpload(file) {
  const allowed = ['.mp4','.mov','.mkv','.avi','.webm'];
  const ext = '.' + file.name.split('.').pop().toLowerCase();
  if (!allowed.includes(ext)) { showToast('Unsupported file type', 'error'); return; }
  showProgress();
  try {
    const res = await api.uploadVideo(file, selectedMode);
    showToast('Video uploaded! Processing started...', 'success');
    startPolling(res.job.id);
  } catch (err) { showToast(err.message, 'error'); hideProgress(); }
}

async function handleYoutubeUpload() {
  const url = document.getElementById('youtubeUrl').value.trim();
  if (!url) { showToast('Please enter a YouTube URL', 'error'); return; }
  const btn = document.getElementById('youtubeBtn');
  btn.disabled = true; btn.textContent = 'Processing...';
  showProgress();
  try {
    const res = await api.uploadYouTube(url, selectedMode);
    showToast('YouTube video queued for processing!', 'success');
    startPolling(res.job.id);
  } catch (err) { showToast(err.message, 'error'); hideProgress(); }
  finally { btn.disabled = false; btn.textContent = 'Process'; }
}

// ─── Progress Polling ────────────────────────────────────
function showProgress() {
  const el = document.getElementById('progressSection');
  if (el) el.classList.remove('hidden');
}
function hideProgress() {
  const el = document.getElementById('progressSection');
  if (el) el.classList.add('hidden');
}

function startPolling(jobId) {
  updateProgress('Starting...', 0);
  pollingInterval = setInterval(async () => {
    try {
      const data = await api.getJob(jobId);
      const job = data.job;
      updateProgress(job.current_step, job.progress, job.extracted_frames);
      if (job.status === 'completed') {
        clearInterval(pollingInterval); pollingInterval = null;
        showToast('🎉 PDF generated successfully!', 'success');
        hideProgress();
        navigate('pdfs');
      } else if (job.status === 'failed') {
        clearInterval(pollingInterval); pollingInterval = null;
        showToast(`Processing failed: ${job.error_message || 'Unknown error'}`, 'error');
        hideProgress();
      }
    } catch (err) { /* keep polling */ }
  }, 2000);
}

function updateProgress(step, percent, frames) {
  const stepEl = document.getElementById('progressStep');
  const barEl = document.getElementById('progressBar');
  const pctEl = document.getElementById('progressPercent');
  const frEl = document.getElementById('progressFrames');
  if (stepEl) stepEl.textContent = step;
  if (barEl) barEl.style.width = percent + '%';
  if (pctEl) pctEl.textContent = Math.round(percent) + '%';
  if (frEl && frames) frEl.textContent = frames + ' frames';
}

// ─── Dashboard ───────────────────────────────────────────
async function loadDashboard() {
  const el = document.getElementById('dashboardSection');
  if (!el) return;
  try {
    const stats = await api.getDashboard();
    el.innerHTML = `
      <div class="stats-grid">
        <div class="stat-card card"><div class="stat-value">${stats.total_uploads}</div><div class="stat-label">Total Uploads</div></div>
        <div class="stat-card card"><div class="stat-value">${stats.total_pdfs}</div><div class="stat-label">PDFs Generated</div></div>
        <div class="stat-card card"><div class="stat-value">${stats.total_pages_generated}</div><div class="stat-label">Pages Created</div></div>
        <div class="stat-card card"><div class="stat-value">${stats.processing_jobs}</div><div class="stat-label">In Progress</div></div>
      </div>`;
  } catch { el.innerHTML = ''; }
}

// ─── Jobs Page ───────────────────────────────────────────
async function loadJobs() {
  const app = document.getElementById('app');
  try {
    const jobs = await api.getJobs();
    if (!jobs.length) {
      app.innerHTML = `<div class="page"><div class="container"><div class="page-header"><h1 class="gradient-text">Processing Jobs</h1></div><div class="empty-state"><div class="icon">📋</div><h3>No jobs yet</h3><p>Upload a video to get started</p><button class="btn btn-primary" onclick="navigate('home')" style="margin-top:16px">Upload Video</button></div></div></div>`;
      return;
    }
    const jobsHtml = jobs.map(j => {
      const statusClass = j.job.status === 'completed' ? 'status-completed' : j.job.status === 'failed' ? 'status-failed' : 'status-processing';
      return `<div class="job-card card">
        <div class="job-info">
          <h4>${j.upload.original_filename}</h4>
          <p>${j.job.current_step} • ${new Date(j.job.created_at).toLocaleDateString()}</p>
        </div>
        <span class="job-status ${statusClass}">${j.job.status}</span>
        <span style="color:var(--text-muted);font-size:0.85rem">${Math.round(j.job.progress)}%</span>
      </div>`;
    }).join('');
    app.innerHTML = `<div class="page"><div class="container"><div class="page-header"><h1 class="gradient-text">Processing Jobs</h1><p>${jobs.length} total jobs</p></div><div class="job-list">${jobsHtml}</div></div></div>`;
  } catch (err) { showToast(err.message, 'error'); }
}

// ─── PDFs Page ───────────────────────────────────────────
async function loadPDFs() {
  const app = document.getElementById('app');
  try {
    const pdfs = await api.getPDFs();
    if (!pdfs.length) {
      app.innerHTML = `<div class="page"><div class="container"><div class="page-header"><h1 class="gradient-text">Generated PDFs</h1></div><div class="empty-state"><div class="icon">📄</div><h3>No PDFs yet</h3><p>Process a video to generate your first PDF</p><button class="btn btn-primary" onclick="navigate('home')" style="margin-top:16px">Upload Video</button></div></div></div>`;
      return;
    }
    const pdfsHtml = pdfs.map(p => `
      <div class="job-card card">
        <div class="job-info">
          <h4>${p.title}</h4>
          <p>${p.page_count} pages • ${(p.file_size/1024).toFixed(0)} KB • ${p.output_mode}</p>
        </div>
        <span class="badge badge-accent">${new Date(p.created_at).toLocaleDateString()}</span>
        <a href="${api.getPDFDownloadURL(p.id)}" target="_blank" class="btn btn-primary btn-sm">⬇ Download</a>
      </div>`).join('');
    app.innerHTML = `<div class="page"><div class="container"><div class="page-header"><h1 class="gradient-text">Generated PDFs</h1><p>${pdfs.length} documents ready</p></div><div class="job-list">${pdfsHtml}</div></div></div>`;
  } catch (err) { showToast(err.message, 'error'); }
}

// ─── Toast Notifications ─────────────────────────────────
function showToast(message, type = 'info') {
  const container = document.getElementById('toastContainer');
  const toast = document.createElement('div');
  toast.className = `toast toast-${type}`;
  toast.textContent = message;
  container.appendChild(toast);
  setTimeout(() => { toast.style.opacity = '0'; toast.style.transform = 'translateX(100%)'; setTimeout(() => toast.remove(), 300); }, 4000);
}
window.showToast = showToast;

// ─── Init ────────────────────────────────────────────────
document.addEventListener('DOMContentLoaded', () => {
  if (isLoggedIn()) { currentPage = 'home'; } else { currentPage = 'login'; }
  renderPage();
});
