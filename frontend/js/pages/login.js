/* EduPath AI - Login Page Controller */
(function () {
  const EMAIL_PATTERN = /^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$/;

  function setAlert(type, message) {
    const alertEl = document.getElementById('login-alert');
    alertEl.className = `auth-alert visible ${type}`;
    alertEl.textContent = message;
  }

  function clearAlert() {
    const alertEl = document.getElementById('login-alert');
    alertEl.className = 'auth-alert';
    alertEl.textContent = '';
  }

  function setLoading(isLoading) {
    const btn = document.getElementById('login-submit-btn');
    btn.disabled = isLoading;
    btn.classList.toggle('loading', isLoading);
    btn.querySelector('.btn-label').textContent = isLoading ? 'Signing In...' : 'Sign In to Dashboard';
  }

  document.addEventListener('DOMContentLoaded', () => {
    const emailInput = document.getElementById('login-email');
    const passwordInput = document.getElementById('login-password');
    const emailErr = document.getElementById('login-email-error');
    const passwordErr = document.getElementById('login-password-error');
    const toggleBtn = document.getElementById('toggle-login-password');

    toggleBtn.addEventListener('click', () => {
      const hidden = passwordInput.type === 'password';
      passwordInput.type = hidden ? 'text' : 'password';
      toggleBtn.setAttribute('aria-label', hidden ? 'Hide password' : 'Show password');
    });

    document.getElementById('login-form').addEventListener('submit', async (e) => {
      e.preventDefault();
      clearAlert();
      emailErr.textContent = '';
      passwordErr.textContent = '';

      const email = emailInput.value.trim().toLowerCase();
      const password = passwordInput.value;

      let valid = true;
      if (!EMAIL_PATTERN.test(email)) {
        emailErr.textContent = 'Please enter a valid email address.';
        valid = false;
      }
      if (!password) {
        passwordErr.textContent = 'Please enter your password.';
        valid = false;
      }
      if (!valid) return;

      setLoading(true);
      try {
        await window.EduPathAuth.login({ email, password });
        setAlert('success', 'Signed in successfully! Redirecting to your dashboard...');
        if (window.EduPathLayout) {
          window.EduPathLayout.showToast('Welcome back to EduPath AI!');
        }
        setTimeout(() => {
          window.location.href = '../index.html';
        }, 550);
      } catch (err) {
        setAlert('error', err.message || 'Invalid credentials. Please try again.');
        setLoading(false);
      }
    });
  });
})();
