/**
 * VidDoc AI — Auth Module
 */
function getUser() {
  try { return JSON.parse(localStorage.getItem('viddoc_user')); } catch { return null; }
}
function setUser(user) { localStorage.setItem('viddoc_user', JSON.stringify(user)); }
function isLoggedIn() { return !!api.token && !!getUser(); }

function renderLoginPage() {
  return `
    <div class="auth-page">
      <div class="auth-card card glass">
        <div style="font-size:2.5rem;margin-bottom:12px">📄</div>
        <h2 class="gradient-text">Welcome Back</h2>
        <p class="subtitle">Sign in to continue to VidDoc AI</p>
        <div id="authError" class="auth-error hidden"></div>
        <form id="loginForm">
          <div class="form-group">
            <label for="loginEmail">Email</label>
            <input type="email" id="loginEmail" class="form-input" placeholder="you@example.com" required>
          </div>
          <div class="form-group">
            <label for="loginPassword">Password</label>
            <input type="password" id="loginPassword" class="form-input" placeholder="••••••••" required>
          </div>
          <button type="submit" class="btn btn-primary btn-lg w-full">Sign In</button>
        </form>
        <p class="auth-toggle">Don't have an account? <a href="#" onclick="navigate('signup')">Sign up</a></p>
      </div>
    </div>`;
}

function renderSignupPage() {
  return `
    <div class="auth-page">
      <div class="auth-card card glass">
        <div style="font-size:2.5rem;margin-bottom:12px">🚀</div>
        <h2 class="gradient-text">Create Account</h2>
        <p class="subtitle">Start converting videos to PDFs</p>
        <div id="authError" class="auth-error hidden"></div>
        <form id="signupForm">
          <div class="form-group">
            <label for="signupName">Full Name</label>
            <input type="text" id="signupName" class="form-input" placeholder="John Doe" required>
          </div>
          <div class="form-group">
            <label for="signupEmail">Email</label>
            <input type="email" id="signupEmail" class="form-input" placeholder="you@example.com" required>
          </div>
          <div class="form-group">
            <label for="signupPassword">Password</label>
            <input type="password" id="signupPassword" class="form-input" placeholder="Min 6 characters" required minlength="6">
          </div>
          <button type="submit" class="btn btn-primary btn-lg w-full">Create Account</button>
        </form>
        <p class="auth-toggle">Already have an account? <a href="#" onclick="navigate('login')">Sign in</a></p>
      </div>
    </div>`;
}

function bindLoginForm() {
  const form = document.getElementById('loginForm');
  if (!form) return;
  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    const btn = form.querySelector('button');
    btn.disabled = true;
    btn.textContent = 'Signing in...';
    try {
      const res = await api.login(
        document.getElementById('loginEmail').value,
        document.getElementById('loginPassword').value
      );
      api.setToken(res.access_token);
      setUser(res.user);
      showToast('Welcome back!', 'success');
      navigate('home');
    } catch (err) {
      showAuthError(err.message);
    } finally {
      btn.disabled = false;
      btn.textContent = 'Sign In';
    }
  });
}

function bindSignupForm() {
  const form = document.getElementById('signupForm');
  if (!form) return;
  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    const btn = form.querySelector('button');
    btn.disabled = true;
    btn.textContent = 'Creating account...';
    try {
      const res = await api.signup(
        document.getElementById('signupEmail').value,
        document.getElementById('signupName').value,
        document.getElementById('signupPassword').value
      );
      api.setToken(res.access_token);
      setUser(res.user);
      showToast('Account created!', 'success');
      navigate('home');
    } catch (err) {
      showAuthError(err.message);
    } finally {
      btn.disabled = false;
      btn.textContent = 'Create Account';
    }
  });
}

function showAuthError(msg) {
  const el = document.getElementById('authError');
  if (el) { el.textContent = msg; el.classList.remove('hidden'); }
}

function logout() {
  api.clearToken();
  showToast('Logged out', 'info');
  navigate('login');
}
