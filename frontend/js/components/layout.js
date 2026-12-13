/* EduPath AI - Reusable Layout Shell (Sidebar, Topbar, Toast) */
(function (global) {
  function escapeHtml(value) {
    return String(value ?? '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  const NAV_ITEMS = [
    {
      id: 'dashboard',
      label: 'Dashboard',
      href: 'index.html',
      section: 'Overview',
      icon: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="14" width="7" height="7" rx="1.5"/><rect x="3" y="14" width="7" height="7" rx="1.5"/></svg>`
    },
    {
      id: 'resume',
      label: 'AI Resume Analyzer',
      href: 'pages/resume-analyzer.html',
      section: 'Intelligence Modules',
      icon: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><line x1="16" y1="13" x2="8" y2="13"/><line x1="16" y1="17" x2="8" y2="17"/></svg>`
    },
    {
      id: 'career',
      label: 'Career Engine',
      href: 'pages/career-engine.html',
      section: 'Intelligence Modules',
      icon: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="10"/><polygon points="16.24 7.76 14.12 14.12 7.76 16.24 9.88 9.88 16.24 7.76"/></svg>`
    },
    {
      id: 'performance',
      label: 'Performance Predictor',
      href: 'pages/performance-predictor.html',
      section: 'Intelligence Modules',
      icon: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="22 12 18 12 15 21 9 3 6 12 2 12"/></svg>`
    },
    {
      id: 'skill-gap',
      label: 'Skill Gap Analyzer',
      href: 'pages/skill-gap.html',
      section: 'Growth & Prep',
      icon: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 20V10"/><path d="M18 20V4"/><path d="M6 20v-4"/></svg>`
    },
    {
      id: 'roadmap',
      label: 'Learning Roadmap',
      href: 'pages/learning-roadmap.html',
      section: 'Growth & Prep',
      icon: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20"/><path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z"/></svg>`
    },
    {
      id: 'interview',
      label: 'AI Interview Prep',
      href: 'pages/interview-prep.html',
      section: 'Growth & Prep',
      icon: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/></svg>`
    }
  ];

  function showToast(message) {
    let container = document.getElementById('toast-container');
    if (!container) {
      container = document.createElement('div');
      container.id = 'toast-container';
      container.className = 'toast-container';
      document.body.appendChild(container);
    }
    const toast = document.createElement('div');
    toast.className = 'toast';
    toast.textContent = message;
    container.appendChild(toast);
    setTimeout(() => {
      toast.style.opacity = '0';
      toast.style.transform = 'translateY(8px)';
      toast.style.transition = 'all 200ms ease';
      setTimeout(() => toast.remove(), 220);
    }, 2800);
  }

  function computeInitials(name) {
    return (
      (name || '')
        .trim()
        .split(/\s+/)
        .slice(0, 2)
        .map((p) => (p[0] ? p[0].toUpperCase() : ''))
        .join('') || 'ST'
    );
  }

  function initLayout(options) {
    const activePage = options.activePage || 'dashboard';
    const basePath = options.basePath || '.';
    const title = options.title || 'Dashboard';
    const subtitle = options.subtitle || 'EduPath AI Intelligence Workspace';

    const hasAuth = Boolean(global.EduPathAuth && global.EduPathAuth.getToken());
    const authUser = global.EduPathAuth ? global.EduPathAuth.getStoredUser() : null;
    const studentName = authUser ? authUser.full_name : 'Student Account';
    const studentInitials = authUser ? computeInitials(authUser.full_name) : 'ST';
    const targetRole = authUser ? authUser.target_role || authUser.email : 'Sign in to sync profile';

    const sidebarMount = document.getElementById('app-sidebar');
    const topbarMount = document.getElementById('app-topbar');

    let lastSection = '';
    const navHtml = NAV_ITEMS.map((item) => {
      let sectionHtml = '';
      if (item.section !== lastSection) {
        lastSection = item.section;
        sectionHtml = `<div class="nav-section-label">${item.section}</div>`;
      }
      const isActive = item.id === activePage ? 'active' : '';
      return `${sectionHtml}
        <a href="${basePath}/${item.href}" class="nav-item ${isActive}">
          ${item.icon}
          <span>${item.label}</span>
        </a>`;
    }).join('');

    if (sidebarMount) {
      sidebarMount.innerHTML = `
        <div class="sidebar-backdrop" id="sidebar-backdrop"></div>
        <aside class="sidebar" id="sidebar" aria-label="Primary Navigation">
          <div class="sidebar-header">
            <a href="${basePath}/index.html" class="brand-link">
              <div class="brand-logo">EP</div>
              <div class="brand-text">
                <span class="brand-name">EduPath AI</span>
                <span class="brand-tag">Career Intelligence</span>
              </div>
            </a>
            <button type="button" class="sidebar-close-btn" id="sidebar-close-btn" aria-label="Close navigation">
              <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>
            </button>
          </div>
          <nav class="sidebar-nav">${navHtml}</nav>
          <div class="sidebar-footer">
            <div class="sidebar-student-card">
              <div class="student-avatar" id="sidebar-student-initials">${escapeHtml(studentInitials)}</div>
              <div class="student-mini-info">
                <div class="student-mini-name" id="sidebar-student-name">${escapeHtml(studentName)}</div>
                <div class="student-mini-role" id="sidebar-student-role">${escapeHtml(targetRole)}</div>
              </div>
            </div>
          </div>
        </aside>
      `;
    }

    const authControlsHtml = hasAuth
      ? `
        <div class="profile-menu-wrap" id="profile-menu-wrap">
          <button type="button" class="profile-menu-btn" id="profile-menu-btn" aria-haspopup="true" aria-expanded="false">
            <span class="profile-menu-avatar" id="topbar-avatar">${escapeHtml(studentInitials)}</span>
            <span id="topbar-auth-badge">${escapeHtml(studentName)}</span>
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="6 9 12 15 18 9"/></svg>
          </button>
          <div class="profile-dropdown" id="profile-dropdown" role="menu">
            <div class="profile-dropdown-header">
              <div style="font-size:12.5px;font-weight:700;" id="dropdown-user-name">${escapeHtml(studentName)}</div>
              <div style="font-size:11px;color:var(--text-muted);overflow:hidden;text-overflow:ellipsis;" id="dropdown-user-email">${escapeHtml(authUser ? authUser.email : '')}</div>
            </div>
            <a href="${basePath}/index.html#section-profile" class="profile-dropdown-item" role="menuitem">My Profile</a>
            <a href="${basePath}/pages/learning-roadmap.html" class="profile-dropdown-item" role="menuitem">My Roadmap</a>
            <button type="button" class="profile-dropdown-item danger" id="topbar-logout-btn" role="menuitem">Sign Out</button>
          </div>
        </div>
      `
      : `
        <a href="${basePath}/pages/login.html" class="btn btn-secondary btn-sm">Sign In</a>
        <a href="${basePath}/pages/register.html" class="btn btn-navy btn-sm">Register</a>
      `;

    if (topbarMount) {
      topbarMount.innerHTML = `
        <header class="topbar">
          <div class="topbar-left">
            <button type="button" class="mobile-menu-btn" id="mobile-menu-btn" aria-label="Open navigation">
              <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><line x1="3" y1="12" x2="21" y2="12"/><line x1="3" y1="6" x2="21" y2="6"/><line x1="3" y1="18" x2="21" y2="18"/></svg>
            </button>
            <div class="topbar-title-group">
              <h1 class="topbar-title">${escapeHtml(title)}</h1>
              <p class="topbar-subtitle">${escapeHtml(subtitle)}</p>
            </div>
          </div>
          <div class="topbar-right">
            <div class="ai-status-pill">
              <span class="ai-status-dot"></span>
              <span>AI Engine Ready</span>
            </div>
            ${authControlsHtml}
            <a href="${basePath}/pages/learning-roadmap.html" class="btn btn-primary btn-sm">My Roadmap</a>
          </div>
        </header>
      `;
    }

    const menuBtn = document.getElementById('profile-menu-btn');
    const dropdown = document.getElementById('profile-dropdown');
    if (menuBtn && dropdown) {
      menuBtn.addEventListener('click', (e) => {
        e.stopPropagation();
        const isOpen = dropdown.classList.toggle('open');
        menuBtn.setAttribute('aria-expanded', String(isOpen));
      });
      document.addEventListener('click', (e) => {
        if (!dropdown.contains(e.target) && e.target !== menuBtn) {
          dropdown.classList.remove('open');
          menuBtn.setAttribute('aria-expanded', 'false');
        }
      });
    }

    const logoutBtn = document.getElementById('topbar-logout-btn');
    if (logoutBtn && global.EduPathAuth) {
      logoutBtn.addEventListener('click', () => {
        global.EduPathAuth.logout(`${basePath}/pages/login.html`);
      });
    }

    const sidebar = document.getElementById('sidebar');
    const backdrop = document.getElementById('sidebar-backdrop');
    const openBtn = document.getElementById('mobile-menu-btn');
    const closeBtn = document.getElementById('sidebar-close-btn');

    function toggleDrawer(open) {
      if (!sidebar || !backdrop) return;
      sidebar.classList.toggle('open', open);
      backdrop.classList.toggle('open', open);
    }

    if (openBtn) openBtn.addEventListener('click', () => toggleDrawer(true));
    if (closeBtn) closeBtn.addEventListener('click', () => toggleDrawer(false));
    if (backdrop) backdrop.addEventListener('click', () => toggleDrawer(false));
  }

  function refreshSidebarStudent(userObj) {
    const authUser = userObj || (global.EduPathAuth ? global.EduPathAuth.getStoredUser() : null);
    if (!authUser) return;
    const name = authUser.full_name || 'Student Account';
    const initials = computeInitials(name);
    const role = authUser.target_role || authUser.email || '';

    const nameEl = document.getElementById('sidebar-student-name');
    const initEl = document.getElementById('sidebar-student-initials');
    const roleEl = document.getElementById('sidebar-student-role');
    const topbarName = document.getElementById('topbar-auth-badge');
    const topbarAvatar = document.getElementById('topbar-avatar');
    const dropName = document.getElementById('dropdown-user-name');
    const dropEmail = document.getElementById('dropdown-user-email');

    if (nameEl) nameEl.textContent = name;
    if (initEl) initEl.textContent = initials;
    if (roleEl) roleEl.textContent = role;
    if (topbarName) topbarName.textContent = name;
    if (topbarAvatar) topbarAvatar.textContent = initials;
    if (dropName) dropName.textContent = name;
    if (dropEmail) dropEmail.textContent = authUser.email || '';
  }

  global.EduPathLayout = {
    initLayout,
    refreshSidebarStudent,
    showToast
  };
})(window);
