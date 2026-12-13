/* EduPath AI - Registration Page Controller */
(function () {
  const EMAIL_PATTERN = /^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$/;

  function setAlert(type, message) {
    const alertEl = document.getElementById('register-alert');
    alertEl.className = `auth-alert visible ${type}`;
    alertEl.textContent = message;
  }

  function clearAlert() {
    const alertEl = document.getElementById('register-alert');
    alertEl.className = 'auth-alert';
    alertEl.textContent = '';
  }

  function setLoading(isLoading) {
    const btn = document.getElementById('reg-submit-btn');
    btn.disabled = isLoading;
    btn.classList.toggle('loading', isLoading);
    btn.querySelector('.btn-label').textContent = isLoading ? 'Creating Account...' : 'Create Account';
  }

  function wirePasswordToggle(btnId, inputId) {
    const btn = document.getElementById(btnId);
    const input = document.getElementById(inputId);
    if (!btn || !input) return;
    btn.addEventListener('click', () => {
      const hidden = input.type === 'password';
      input.type = hidden ? 'text' : 'password';
      btn.setAttribute('aria-label', hidden ? 'Hide password' : 'Show password');
    });
  }

  document.addEventListener('DOMContentLoaded', () => {
    wirePasswordToggle('toggle-reg-password', 'reg-password');
    wirePasswordToggle('toggle-reg-confirm', 'reg-confirm-password');

    const nameInput = document.getElementById('reg-name');
    const emailInput = document.getElementById('reg-email');
    const passwordInput = document.getElementById('reg-password');
    const confirmInput = document.getElementById('reg-confirm-password');

    const nameErr = document.getElementById('reg-name-error');
    const emailErr = document.getElementById('reg-email-error');
    const passwordErr = document.getElementById('reg-password-error');
    const confirmErr = document.getElementById('reg-confirm-error');

    document.getElementById('register-form').addEventListener('submit', async (e) => {
      e.preventDefault();
      clearAlert();
      nameErr.textContent = '';
      emailErr.textContent = '';
      passwordErr.textContent = '';
      confirmErr.textContent = '';

      const full_name = nameInput.value.trim();
      const email = emailInput.value.trim().toLowerCase();
      const password = passwordInput.value;
      const confirm_password = confirmInput.value;

      let valid = true;
      if (full_name.length < 2) {
        nameErr.textContent = 'Full name must be at least 2 characters.';
        valid = false;
      }
      if (!EMAIL_PATTERN.test(email)) {
        emailErr.textContent = 'Please enter a valid email address.';
        valid = false;
      }
      if (password.length < 8 || !/[A-Za-z]/.test(password) || !/\d/.test(password)) {
        passwordErr.textContent = 'Use at least 8 characters with at least one letter and one number.';
        valid = false;
      }
      if (password !== confirm_password) {
        confirmErr.textContent = 'Passwords do not match.';
        valid = false;
      }
      if (!valid) return;

      setLoading(true);
      try {
        await window.EduPathAuth.register({
          full_name,
          email,
          password,
          confirm_password,
        });
        setAlert('success', 'Account created! Redirecting to your student dashboard...');
        if (window.EduPathLayout) {
          window.EduPathLayout.showToast('Account registered successfully!');
        }
        setTimeout(() => {
          window.location.href = '../index.html';
        }, 650);
      } catch (err) {
        setAlert('error', err.message || 'Registration failed. Please check your details.');
        setLoading(false);
      }
    });
  });
})();
