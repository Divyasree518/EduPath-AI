/* EduPath AI - MySQL-Backed Student Dashboard Controller */
(function () {
  let activeChartMode = 'modules';
  let currentOverview = null;
  let currentProgress = null;

  function escapeHtml(value) {
    return String(value ?? '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  function getInitials(name) {
    return (
      String(name || '')
        .trim()
        .split(/\s+/)
        .slice(0, 2)
        .map((part) => (part[0] ? part[0].toUpperCase() : ''))
        .join('') || 'ST'
    );
  }

  function formatDate(isoStr) {
    if (!isoStr) return 'Recently';
    const dt = new Date(isoStr);
    if (Number.isNaN(dt.getTime())) return String(isoStr);
    return dt.toLocaleDateString(undefined, { month: 'short', day: 'numeric', year: 'numeric' });
  }

  function setStatusBanner(mode, text) {
    const banner = document.getElementById('dashboard-status-banner');
    const textEl = document.getElementById('dashboard-status-text');
    const retryBtn = document.getElementById('dashboard-retry-btn');

    if (mode === 'hidden') {
      banner.style.display = 'none';
      return;
    }

    banner.style.display = 'flex';
    banner.className = `status-banner ${mode}`;
    textEl.textContent = text;
    retryBtn.style.display = mode === 'error' ? 'inline-flex' : 'none';
  }

  function renderOverviewAndProfile(overview) {
    const user = overview.user;
    const summary = overview.summary;
    const firstName = (user.full_name || 'Student').split(' ')[0];

    // Welcome Banner
    document.getElementById('welcome-heading').textContent = `Welcome back, ${firstName}!`;
    const roleLabel = user.target_role ? `Target Career: ${user.target_role}. ` : '';
    document.getElementById('welcome-subtext').textContent =
      `${roleLabel}Your profile is ${summary.profile_completion_pct}% complete with ${summary.resumes_count} resume(s), ${summary.roadmap_completed}/${summary.roadmap_total} roadmap milestones, and ${summary.interviews_attempted} interview attempt(s) recorded in MySQL.`;

    // KPI Summary Cards
    document.getElementById('kpi-resumes-count').textContent = String(summary.resumes_count);
    document.getElementById('kpi-resume-score-meta').innerHTML =
      summary.latest_resume_score !== null
        ? `<span class="badge badge-purple">Latest ATS: ${summary.latest_resume_score}/100</span>`
        : '<span style="color:var(--text-muted);">No resume score calculated yet</span>';

    document.getElementById('kpi-careers-count').textContent = String(summary.career_recommendations_count);
    document.getElementById('kpi-careers-meta').innerHTML =
      summary.career_recommendations_count > 0
        ? '<span class="badge badge-success">Recommendations saved</span>'
        : '<span style="color:var(--text-muted);">Run Career Engine to generate matches</span>';

    document.getElementById('kpi-gaps-count').textContent = String(summary.skill_gaps_count);
    document.getElementById('kpi-gaps-meta').innerHTML =
      summary.skill_completion_pct !== null
        ? `<span class="badge badge-navy">${summary.skill_completion_pct}% benchmark completion</span>`
        : '<span style="color:var(--text-muted);">No skill gaps evaluated yet</span>';

    document.getElementById('kpi-roadmap-pct').textContent = `${summary.roadmap_progress_pct}%`;
    document.getElementById('kpi-roadmap-meta').textContent =
      summary.roadmap_total > 0
        ? `${summary.roadmap_completed} of ${summary.roadmap_total} milestones • ${summary.interviews_attempted} interviews`
        : 'No roadmap milestones yet';

    // Section B: My Profile
    document.getElementById('profile-avatar').textContent = getInitials(user.full_name);
    document.getElementById('profile-name').textContent = user.full_name;
    document.getElementById('profile-email').textContent = user.email;

    const eduParts = [user.degree, user.semester].filter(Boolean);
    document.getElementById('profile-education').textContent =
      eduParts.length > 0 ? eduParts.join(' • ') : 'Education details not added yet';

    document.getElementById('profile-cgpa').textContent =
      user.cgpa > 0 ? Number(user.cgpa).toFixed(2) : 'N/A';
    document.getElementById('profile-skill-count').textContent = String((user.skills || []).length);
    document.getElementById('profile-completion-val').textContent = `${user.profile_completion_pct}%`;
    document.getElementById('profile-completion-label').textContent = `${user.profile_completion_pct}%`;
    document.getElementById('profile-completion-bar').style.width = `${user.profile_completion_pct}%`;

    const skillsMount = document.getElementById('profile-skills-list');
    if (user.skills && user.skills.length > 0) {
      skillsMount.innerHTML = user.skills
        .map((s) => `<span class="skill-chip">${escapeHtml(s)}</span>`)
        .join('');
    } else {
      skillsMount.innerHTML =
        '<span style="font-size:12.5px;color:var(--text-muted);">No skills recorded yet. Click <strong>Edit Profile</strong> to add your skills.</span>';
    }
  }

  function renderResumeSection(resumeSec) {
    const mount = document.getElementById('resume-section-body');
    if (!resumeSec || resumeSec.count === 0 || !resumeSec.latest) {
      mount.innerHTML = `
        <div class="empty-state">
          <div class="empty-state-title">No resumes uploaded yet</div>
          <p class="empty-state-text">Upload or analyze a resume to view your latest ATS score, extracted skills, and optimization feedback.</p>
          <a href="pages/resume-analyzer.html" class="btn btn-primary btn-sm">Analyze First Resume</a>
        </div>`;
      return;
    }

    const r = resumeSec.latest;
    const scoreBadge =
      r.ats_score !== null
        ? `<span class="badge badge-purple">ATS Score: ${r.ats_score}/100</span>`
        : '<span class="badge badge-navy">Score not calculated</span>';
    const skillsHtml =
      r.detected_skills && r.detected_skills.length > 0
        ? r.detected_skills.map((s) => `<span class="skill-chip matched">${escapeHtml(s)}</span>`).join('')
        : '<span style="font-size:12px;color:var(--text-muted);">No extracted skills recorded.</span>';

    mount.innerHTML = `
      <div style="display:flex;justify-content:space-between;align-items:center;gap:10px;margin-bottom:12px;flex-wrap:wrap;">
        <div>
          <div style="font-weight:700;font-size:14px;">${escapeHtml(r.file_name)}</div>
          <div style="font-size:12px;color:var(--text-muted);">Uploaded resumes: ${resumeSec.count} • Latest on ${formatDate(r.created_at)}</div>
        </div>
        ${scoreBadge}
      </div>
      ${
        r.feedback_summary
          ? `<p style="font-size:13px;color:var(--text-secondary);margin-bottom:12px;">${escapeHtml(r.feedback_summary)}</p>`
          : ''
      }
      <div style="font-size:12px;font-weight:600;color:var(--text-secondary);margin-bottom:6px;">Extracted Skills</div>
      <div class="skill-chip-list">${skillsHtml}</div>`;
  }

  function renderCareerSection(careerSec) {
    const mount = document.getElementById('career-section-body');
    if (!careerSec || careerSec.count === 0 || !careerSec.recommendations.length) {
      const catalogCount = careerSec && careerSec.available_roles ? careerSec.available_roles.length : 0;
      mount.innerHTML = `
        <div class="empty-state">
          <div class="empty-state-title">No career recommendations generated yet</div>
          <p class="empty-state-text">Run the Career Recommendation Engine to compute suitability scores across ${catalogCount} career track(s) in MySQL.</p>
          <a href="pages/career-engine.html" class="btn btn-primary btn-sm">Explore Career Engine</a>
        </div>`;
      return;
    }

    mount.innerHTML = `<div style="display:flex;flex-direction:column;gap:12px;">${careerSec.recommendations
      .slice(0, 4)
      .map((rec) => {
        const scoreTag =
          rec.suitability_score !== null
            ? `<span class="badge badge-purple">${rec.suitability_score}% Suitability</span>`
            : '';
        const reqChips = (rec.required_skills || [])
          .slice(0, 4)
          .map((rs) => `<span class="skill-chip">${escapeHtml(rs.skill_name || rs)}</span>`)
          .join('');
        return `
          <div style="padding:12px;border:1px solid var(--border-color);border-radius:12px;background:var(--bg-subtle);">
            <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;margin-bottom:6px;">
              <strong style="font-size:13.5px;">${escapeHtml(rec.role_title)}</strong>
              ${scoreTag}
            </div>
            ${rec.summary ? `<p style="font-size:12px;color:var(--text-secondary);margin-bottom:8px;">${escapeHtml(rec.summary)}</p>` : ''}
            <div class="skill-chip-list">${reqChips}</div>
          </div>`;
      })
      .join('')}</div>`;
  }

  function renderSkillGapSection(gapSec) {
    const badge = document.getElementById('skill-completion-badge');
    const mount = document.getElementById('skill-gap-section-body');

    if (!gapSec || gapSec.total_tracked === 0) {
      badge.textContent = 'Not Analyzed';
      badge.className = 'badge badge-navy';
      mount.innerHTML = `
        <div class="empty-state">
          <div class="empty-state-title">No skill gap analysis saved yet</div>
          <p class="empty-state-text">Compare your current skills against target role benchmarks to identify missing skills and priority gaps.</p>
          <a href="pages/skill-gap.html" class="btn btn-primary btn-sm">Run Skill Gap Analyzer</a>
        </div>`;
      return;
    }

    badge.textContent = `${gapSec.completion_pct ?? 0}% Complete`;
    badge.className = gapSec.completion_pct >= 80 ? 'badge badge-success' : 'badge badge-purple';

    const existingHtml =
      gapSec.existing_skills.length > 0
        ? gapSec.existing_skills.map((s) => `<span class="skill-chip matched">${escapeHtml(s)}</span>`).join('')
        : '<span style="font-size:12px;color:var(--text-muted);">None recorded yet</span>';

    const missingHtml =
      gapSec.missing_skills.length > 0
        ? gapSec.missing_skills
            .map(
              (m) =>
                `<span class="skill-chip missing">${escapeHtml(m.skill_name)} (-${m.gap_score} pts)</span>`
            )
            .join('')
        : '<span class="badge badge-success">No missing skill gaps!</span>';

    mount.innerHTML = `
      <div class="progress-row" style="margin-bottom:14px;">
        <div class="progress-meta">
          <span style="font-weight:600;">Skill Benchmark Completion</span>
          <span style="font-family:var(--font-mono);font-weight:700;">${gapSec.completion_pct ?? 0}%</span>
        </div>
        <div class="progress-track">
          <div class="progress-fill" style="width:${gapSec.completion_pct ?? 0}%;"></div>
        </div>
      </div>
      <div style="font-size:12px;font-weight:600;color:var(--text-secondary);margin-bottom:6px;">Existing / Met Skills</div>
      <div class="skill-chip-list" style="margin-bottom:12px;">${existingHtml}</div>
      <div style="font-size:12px;font-weight:600;color:var(--text-secondary);margin-bottom:6px;">Missing Skills (${gapSec.gaps_count})</div>
      <div class="skill-chip-list">${missingHtml}</div>`;
  }

  function renderRoadmapSection(rmSec) {
    const mount = document.getElementById('roadmap-section-body');
    if (!rmSec || rmSec.total === 0) {
      mount.innerHTML = `
        <div class="empty-state">
          <div class="empty-state-title">Your learning roadmap is empty</div>
          <p class="empty-state-text">Create or generate learning milestones to track completed tasks, pending goals, and overall progress.</p>
          <a href="pages/learning-roadmap.html" class="btn btn-primary btn-sm">Build Learning Roadmap</a>
        </div>`;
      return;
    }

    const itemsHtml = rmSec.items
      .slice(0, 5)
      .map(
        (item) => `
        <div class="activity-item">
          <div class="activity-dot" style="background:${item.is_completed ? 'var(--success)' : 'var(--accent)'};"></div>
          <div style="flex:1;">
            <div class="activity-title">${escapeHtml(item.title)}</div>
            <div class="activity-meta">${escapeHtml(item.phase)} • ${escapeHtml(item.topic)} • ${item.is_completed ? 'Completed' : 'Pending'}</div>
          </div>
        </div>`
      )
      .join('');

    mount.innerHTML = `
      <div class="profile-stat-grid" style="margin-bottom:14px;">
        <div class="profile-stat-item">
          <div class="profile-stat-val">${rmSec.total}</div>
          <div class="profile-stat-lbl">Goals</div>
        </div>
        <div class="profile-stat-item">
          <div class="profile-stat-val">${rmSec.completed_count}</div>
          <div class="profile-stat-lbl">Completed</div>
        </div>
        <div class="profile-stat-item">
          <div class="profile-stat-val">${rmSec.pending_count}</div>
          <div class="profile-stat-lbl">Pending</div>
        </div>
      </div>
      <div class="progress-row" style="margin-bottom:14px;">
        <div class="progress-meta">
          <span style="font-weight:600;">Overall Completion</span>
          <span style="font-family:var(--font-mono);font-weight:700;">${rmSec.progress_pct}%</span>
        </div>
        <div class="progress-track">
          <div class="progress-fill ${rmSec.progress_pct === 100 ? 'success' : ''}" style="width:${rmSec.progress_pct}%;"></div>
        </div>
      </div>
      <div class="activity-list">${itemsHtml}</div>`;
  }

  function renderInterviewSection(intSec) {
    const mount = document.getElementById('interview-section-body');
    if (!intSec || intSec.total_attempted === 0) {
      mount.innerHTML = `
        <div class="empty-state">
          <div class="empty-state-title">No interview attempts recorded yet</div>
          <p class="empty-state-text">Complete mock technical or behavioral interviews to track your attempts, correct answers, and history.</p>
          <a href="pages/interview-prep.html" class="btn btn-primary btn-sm">Start Interview Prep</a>
        </div>`;
      return;
    }

    const historyHtml = intSec.history
      .slice(0, 4)
      .map(
        (h) => `
        <div class="activity-item">
          <div class="activity-dot" style="background:${h.is_correct ? 'var(--success)' : 'var(--warning)'};"></div>
          <div>
            <div class="activity-title">${escapeHtml(h.question_text)}</div>
            <div class="activity-meta">${escapeHtml(h.category)} • ${
          h.score !== null ? `Score: ${h.score}%` : 'Pending evaluation'
        } • ${formatDate(h.practiced_at)}</div>
          </div>
        </div>`
      )
      .join('');

    mount.innerHTML = `
      <div class="profile-stat-grid" style="margin-bottom:14px;">
        <div class="profile-stat-item">
          <div class="profile-stat-val">${intSec.total_attempted}</div>
          <div class="profile-stat-lbl">Attempted</div>
        </div>
        <div class="profile-stat-item">
          <div class="profile-stat-val">${intSec.correct_answers}</div>
          <div class="profile-stat-lbl">Correct (70%+)</div>
        </div>
        <div class="profile-stat-item">
          <div class="profile-stat-val">${intSec.average_score !== null ? `${intSec.average_score}%` : 'N/A'}</div>
          <div class="profile-stat-lbl">Avg Score</div>
        </div>
      </div>
      <div class="activity-list">${historyHtml}</div>`;
  }

  function renderActivities(activities) {
    document.getElementById('activity-count-badge').textContent = `${activities.length} event${activities.length === 1 ? '' : 's'}`;
    const mount = document.getElementById('dashboard-activity-list');

    if (!activities || activities.length === 0) {
      mount.innerHTML = `
        <div class="empty-state">
          <div class="empty-state-title">No recent activity yet</div>
          <p class="empty-state-text">Your resume uploads, career predictions, roadmap milestones, and mock interviews will appear here automatically.</p>
        </div>`;
      return;
    }

    mount.innerHTML = activities
      .map(
        (act) => `
        <div class="activity-item">
          <div class="activity-dot"></div>
          <div>
            <div class="activity-title">${escapeHtml(act.title)}</div>
            <div class="activity-meta">${escapeHtml(act.detail)} • ${formatDate(act.occurred_at)}</div>
          </div>
        </div>`
      )
      .join('');
  }

  function showChartEmpty(message) {
    document.getElementById('dashboardProgressChart').style.display = 'none';
    const emptyEl = document.getElementById('progress-chart-empty');
    emptyEl.style.display = 'flex';
    emptyEl.innerHTML = `<div class="empty-state-title">No chart data available yet</div><p class="empty-state-text">${escapeHtml(message)}</p>`;
  }

  function showChartCanvas() {
    document.getElementById('dashboardProgressChart').style.display = 'block';
    document.getElementById('progress-chart-empty').style.display = 'none';
  }

  function renderProgressChart() {
    if (!currentProgress) return;
    const subtitle = document.getElementById('progress-chart-subtitle');

    if (activeChartMode === 'modules') {
      subtitle.textContent = 'Completion percentages computed from your MySQL records';
      const mp = currentProgress.module_progress || {};
      const entries = [
        { label: 'Profile', val: mp.profile_completion_pct ?? 0 },
        { label: 'Roadmap', val: mp.roadmap_progress_pct ?? 0 },
        { label: 'Skill Benchmark', val: mp.skill_completion_pct },
        { label: 'Interview Accuracy', val: mp.interview_accuracy_pct },
        { label: 'Latest Resume ATS', val: mp.latest_resume_score }
      ].filter((e) => e.val !== null && e.val !== undefined);

      showChartCanvas();
      window.EduPathCharts.createOrReplace('dashboardProgressChart', {
        type: 'bar',
        data: {
          labels: entries.map((e) => e.label),
          datasets: [
            {
              label: 'Progress (%)',
              data: entries.map((e) => e.val),
              backgroundColor: [
                window.EduPathCharts.PALETTE.navy,
                window.EduPathCharts.PALETTE.purple,
                '#4f46e5',
                window.EduPathCharts.PALETTE.emerald,
                window.EduPathCharts.PALETTE.amber
              ],
              borderRadius: 8
            }
          ]
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          scales: { y: { beginAtZero: true, max: 100 }, x: { grid: { display: false } } },
          plugins: { legend: { display: false } }
        }
      });
      return;
    }

    if (activeChartMode === 'skills') {
      subtitle.textContent = 'Current skill proficiency vs target role benchmark from MySQL';
      const sp = currentProgress.skill_proficiency;
      if (!sp || !sp.labels || sp.labels.length === 0) {
        showChartEmpty('Run Skill Gap Analysis to visualize your current vs target skill levels.');
        return;
      }
      showChartCanvas();
      window.EduPathCharts.createOrReplace('dashboardProgressChart', {
        type: 'radar',
        data: {
          labels: sp.labels,
          datasets: [
            {
              label: 'Current Level',
              data: sp.current,
              backgroundColor: window.EduPathCharts.PALETTE.purpleSoft,
              borderColor: window.EduPathCharts.PALETTE.purple,
              borderWidth: 2
            },
            {
              label: 'Target Benchmark',
              data: sp.target,
              backgroundColor: window.EduPathCharts.PALETTE.navySoft,
              borderColor: window.EduPathCharts.PALETTE.navy,
              borderDash: [5, 4],
              borderWidth: 2
            }
          ]
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          scales: { r: { beginAtZero: true, max: 100 } },
          plugins: { legend: { position: 'bottom' } }
        }
      });
      return;
    }

    if (activeChartMode === 'academic') {
      subtitle.textContent = 'Historical academic & predicted GPA records from MySQL';
      const preds = currentProgress.academic_predictions || [];
      if (preds.length === 0) {
        showChartEmpty('Save an academic forecast in Performance Predictor to plot your GPA predictions.');
        return;
      }
      showChartCanvas();
      window.EduPathCharts.createOrReplace('dashboardProgressChart', {
        type: 'line',
        data: {
          labels: preds.map((p) => formatDate(p.created_at)),
          datasets: [
            {
              label: 'Predicted GPA',
              data: preds.map((p) => p.predicted_gpa),
              borderColor: window.EduPathCharts.PALETTE.purple,
              backgroundColor: window.EduPathCharts.PALETTE.purpleSoft,
              fill: true,
              tension: 0.3
            },
            {
              label: 'Current CGPA',
              data: preds.map((p) => p.current_cgpa),
              borderColor: window.EduPathCharts.PALETTE.navy,
              borderDash: [5, 4],
              tension: 0.3
            }
          ]
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          scales: { y: { min: 0, max: 10 }, x: { grid: { display: false } } },
          plugins: { legend: { position: 'bottom' } }
        }
      });
    }
  }

  function populateProfileModal(overview) {
    const user = overview.user;
    const roles = (overview.sections && overview.sections.career_recommendations && overview.sections.career_recommendations.available_roles) || [];

    document.getElementById('edit-name').value = user.full_name || '';
    document.getElementById('edit-degree').value = user.degree || '';
    document.getElementById('edit-semester').value = user.semester || '';
    document.getElementById('edit-cgpa').value = user.cgpa || 0;
    document.getElementById('edit-skills').value = (user.skills || []).join(', ');

    const roleSelect = document.getElementById('edit-role');
    roleSelect.innerHTML = `<option value="">Not selected</option>${roles
      .map(
        (r) =>
          `<option value="${r.id}" ${Number(user.target_role_id) === Number(r.id) ? 'selected' : ''}>${escapeHtml(r.title)}</option>`
      )
      .join('')}`;
  }

  async function loadDashboardData() {
    if (!window.EduPathAuth || !window.EduPathAuth.getToken()) {
      window.location.href = 'pages/login.html';
      return;
    }

    setStatusBanner('loading', 'Syncing your dashboard from MySQL...');
    try {
      const [overview, activities, progress] = await Promise.all([
        window.EduPathAuth.fetchDashboardOverview(),
        window.EduPathAuth.fetchDashboardActivity(),
        window.EduPathAuth.fetchDashboardProgress()
      ]);

      currentOverview = overview;
      currentProgress = progress;

      if (overview && overview.user) {
        window.EduPathAuth.setSession(window.EduPathAuth.getToken(), overview.user);
        window.EduPathLayout.refreshSidebarStudent(overview.user);
      }

      renderOverviewAndProfile(overview);
      renderResumeSection(overview.sections.resume_analysis);
      renderCareerSection(overview.sections.career_recommendations);
      renderSkillGapSection(overview.sections.skill_gap_analysis);
      renderRoadmapSection(overview.sections.learning_roadmap);
      renderInterviewSection(overview.sections.interview_preparation);
      renderActivities(activities || overview.recent_activity || []);
      renderProgressChart();

      setStatusBanner('hidden', '');
    } catch (err) {
      if (err && err.status === 401) {
        window.EduPathAuth.clearSession();
        window.location.href = 'pages/login.html';
        return;
      }
      setStatusBanner('error', err.message || 'Unable to load dashboard data from MySQL.');
    }
  }

  function bindEvents() {
    document.getElementById('refresh-dashboard-btn').addEventListener('click', loadDashboardData);
    document.getElementById('dashboard-retry-btn').addEventListener('click', loadDashboardData);

    document.querySelectorAll('[data-chart-mode]').forEach((tab) => {
      tab.addEventListener('click', () => {
        document.querySelectorAll('[data-chart-mode]').forEach((t) => t.classList.remove('active'));
        tab.classList.add('active');
        activeChartMode = tab.dataset.chartMode;
        renderProgressChart();
      });
    });

    const modal = document.getElementById('profile-modal');
    const closeModal = () => modal.classList.remove('open');

    document.getElementById('edit-profile-btn').addEventListener('click', () => {
      if (currentOverview) populateProfileModal(currentOverview);
      modal.classList.add('open');
    });
    document.getElementById('close-profile-modal').addEventListener('click', closeModal);
    document.getElementById('cancel-profile-modal').addEventListener('click', closeModal);
    modal.addEventListener('click', (e) => {
      if (e.target === modal) closeModal();
    });

    document.getElementById('profile-edit-form').addEventListener('submit', async (e) => {
      e.preventDefault();
      const saveBtn = document.getElementById('save-profile-submit-btn');
      saveBtn.disabled = true;
      saveBtn.textContent = 'Saving...';

      try {
        const targetRoleVal = document.getElementById('edit-role').value;
        await window.EduPathAuth.updateDashboardProfile({
          full_name: document.getElementById('edit-name').value.trim(),
          degree: document.getElementById('edit-degree').value.trim(),
          semester: document.getElementById('edit-semester').value.trim(),
          cgpa: parseFloat(document.getElementById('edit-cgpa').value) || 0,
          target_role_id: targetRoleVal ? Number(targetRoleVal) : null,
          skills: document.getElementById('edit-skills').value
        });
        closeModal();
        window.EduPathLayout.showToast('Profile saved to MySQL');
        await loadDashboardData();
      } catch (err) {
        window.EduPathLayout.showToast(err.message || 'Failed to update profile');
      } finally {
        saveBtn.disabled = false;
        saveBtn.textContent = 'Save to Database';
      }
    });
  }

  document.addEventListener('DOMContentLoaded', () => {
    if (!window.EduPathAuth || !window.EduPathAuth.getToken()) {
      window.location.href = 'pages/login.html';
      return;
    }

    window.EduPathLayout.initLayout({
      activePage: 'dashboard',
      basePath: '.',
      title: 'Student Intelligence Dashboard',
      subtitle: 'Live academic, career, skill gap, roadmap & interview insights from MySQL'
    });
    bindEvents();
    loadDashboardData();
  });
})();
