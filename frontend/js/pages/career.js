/* EduPath AI - ML-Based Career Recommendation Engine Controller */
(function () {
  const INTEREST_OPTIONS = [
    'Machine Learning',
    'Generative AI',
    'Data Science',
    'Backend Development',
    'Web Development',
    'Cybersecurity',
    'Cloud Infrastructure',
    'System Design'
  ];

  const selectedInterests = new Set();
  let activeTargetRole = '';

  function escapeHtml(val) {
    return String(val ?? '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  function setStatusBanner(mode, msg) {
    const banner = document.getElementById('career-status-banner');
    const txt = document.getElementById('career-status-text');
    if (mode === 'hidden') {
      banner.style.display = 'none';
      return;
    }
    banner.style.display = 'flex';
    banner.className = `status-banner ${mode}`;
    txt.textContent = msg;
  }

  function renderInterestChips() {
    const mount = document.getElementById('interest-chips');
    mount.innerHTML = INTEREST_OPTIONS.map(
      (item) =>
        `<button type="button" class="skill-chip selectable ${selectedInterests.has(item) ? 'selected' : ''}" data-interest="${escapeHtml(item)}">${escapeHtml(item)}</button>`
    ).join('');
  }

  function renderModelStatus(status) {
    const badge = document.getElementById('ml-model-badge');
    const body = document.getElementById('model-diagnostics-body');

    if (!status || !status.model_available) {
      badge.textContent = 'Model Unavailable';
      badge.className = 'badge badge-warning';
      body.innerHTML = '<div>Trained model artifact not loaded.</div>';
      return;
    }

    const m = status.evaluation_metrics || {};
    badge.textContent = status.algorithm || 'Scikit-learn Ready';
    badge.className = 'badge badge-purple';

    body.innerHTML = `
      <div><strong>Algorithm:</strong> ${escapeHtml(status.algorithm)}</div>
      <div><strong>Training Dataset:</strong> ${status.dataset_rows || 0} profiles across ${status.num_classes || 0} roles</div>
      <div><strong>Test Accuracy:</strong> ${m.test_accuracy ? `${(m.test_accuracy * 100).toFixed(1)}%` : 'N/A'}</div>
      <div><strong>Macro F1 Score:</strong> ${m.macro_f1 ?? 'N/A'}</div>
      <div><strong>Top-3 / Top-5 Accuracy:</strong> ${m.top_3_accuracy ? `${(m.top_3_accuracy * 100).toFixed(1)}%` : 'N/A'} / ${m.top_5_accuracy ? `${(m.top_5_accuracy * 100).toFixed(1)}%` : 'N/A'}</div>
    `;
  }

  function renderStudentProfile(profile) {
    const skills = profile.technical_skills || [];
    document.getElementById('prof-skill-count').textContent = String(skills.length);
    document.getElementById('prof-proj-count').textContent = String(profile.projects_count || 0);
    document.getElementById('prof-exp-count').textContent = String(profile.experience_count || 0);

    const chipsEl = document.getElementById('student-skills-chips');
    if (skills.length > 0) {
      chipsEl.innerHTML = skills.map((s) => `<span class="skill-chip matched">${escapeHtml(s)}</span>`).join('');
    } else {
      chipsEl.innerHTML = '<span style="font-size:12px;color:var(--text-muted);">No skills recorded yet.</span>';
    }

    const sourceEl = document.getElementById('student-resume-source');
    const eduText = profile.education && profile.education.length ? profile.education[0] : 'Education not set';
    const resumeText = profile.has_resume ? `Latest Resume: ${profile.latest_resume_name}` : 'No resume uploaded yet';
    sourceEl.textContent = `${eduText} • ${resumeText}`;

    if (Array.isArray(profile.career_interests)) {
      selectedInterests.clear();
      profile.career_interests.forEach((i) => selectedInterests.add(i));
      renderInterestChips();
    }
  }

  function renderRecommendations(payload) {
    renderStudentProfile(payload.profile || {});
    document.getElementById('career-disclaimer').textContent = payload.score_disclaimer || '';

    const emptyBox = document.getElementById('career-empty-state');
    const cardsGrid = document.getElementById('career-cards-grid');
    const chartCanvas = document.getElementById('careerMatchChart');
    const chartEmpty = document.getElementById('career-chart-empty');
    const topBadge = document.getElementById('career-top-badge');

    const recs = payload.recommendations || [];
    if (payload.profile_empty || recs.length === 0) {
      emptyBox.style.display = 'block';
      if (payload.message) {
        document.getElementById('career-empty-msg').textContent = payload.message;
      }
      cardsGrid.innerHTML = '';
      chartCanvas.style.display = 'none';
      chartEmpty.style.display = 'flex';
      chartEmpty.innerHTML =
        '<div class="empty-state-title">No ML predictions yet</div><p class="empty-state-text">Provide skills, resume data, or career interests to plot Top 5 compatibility.</p>';
      topBadge.textContent = 'Awaiting Profile';
      return;
    }

    emptyBox.style.display = 'none';
    chartCanvas.style.display = 'block';
    chartEmpty.style.display = 'none';

    const top = recs[0];
    topBadge.textContent = `#1 ${top.role_title} (${top.suitability_score}%)`;

    window.EduPathCharts.createOrReplace('careerMatchChart', {
      type: 'bar',
      data: {
        labels: recs.map((r) => r.role_title),
        datasets: [
          {
            label: 'Suitability Score (%)',
            data: recs.map((r) => r.suitability_score),
            backgroundColor: window.EduPathCharts.PALETTE.purple,
            borderRadius: 6
          },
          {
            label: 'ML Confidence (%)',
            data: recs.map((r) => r.ml_confidence_pct),
            backgroundColor: window.EduPathCharts.PALETTE.navy,
            borderRadius: 6
          },
          {
            label: 'Skill Match (%)',
            data: recs.map((r) => r.skill_match_pct),
            backgroundColor: window.EduPathCharts.PALETTE.emerald,
            borderRadius: 6
          }
        ]
      },
      options: {
        indexAxis: 'y',
        responsive: true,
        maintainAspectRatio: false,
        scales: { x: { min: 0, max: 100 }, y: { grid: { display: false } } },
        plugins: { legend: { position: 'bottom' } }
      }
    });

    cardsGrid.innerHTML = recs
      .map((role, idx) => {
        const isTarget = role.role_title === activeTargetRole;
        const matchingChips = (role.matching_skills || [])
          .map((s) => `<span class="skill-chip matched">${escapeHtml(s)}</span>`)
          .join('');
        const missingChips = (role.missing_skills || [])
          .map((s) => `<span class="skill-chip missing">- ${escapeHtml(s)}</span>`)
          .join('');
        const improveText = (role.skills_to_improve || []).join(', ') || 'Keep sharpening advanced system skills';

        return `
          <article class="card card-interactive" style="border-color:${isTarget ? 'var(--accent)' : 'var(--border-color)'};">
            <div class="card-header">
              <div>
                <span class="badge ${idx === 0 ? 'badge-purple' : 'badge-navy'}" style="margin-bottom:6px;">
                  Rank #${idx + 1} • Suitability ${role.suitability_score}%
                </span>
                <h3 class="card-title">${escapeHtml(role.role_title)}</h3>
                <div style="font-size:11.5px;color:var(--text-muted);">${escapeHtml(role.category)} • ${escapeHtml(role.avg_salary_range || '')}</div>
              </div>
              <span class="badge badge-success">${escapeHtml(role.demand_trend || 'Active')}</span>
            </div>

            <div class="profile-stat-grid" style="margin-bottom:10px;padding:9px;">
              <div class="profile-stat-item">
                <div class="profile-stat-val" style="font-size:14px;">${role.suitability_score}%</div>
                <div class="profile-stat-lbl">Suitability</div>
              </div>
              <div class="profile-stat-item">
                <div class="profile-stat-val" style="font-size:14px;">${role.ml_confidence_pct}%</div>
                <div class="profile-stat-lbl">ML Confidence</div>
              </div>
              <div class="profile-stat-item">
                <div class="profile-stat-val" style="font-size:14px;">${role.skill_match_pct}%</div>
                <div class="profile-stat-lbl">Skill Match</div>
              </div>
            </div>

            <p style="font-size:12.5px;color:var(--text-secondary);margin-bottom:8px;">${escapeHtml(role.description)}</p>
            <p style="font-size:12px;color:var(--text-muted);margin-bottom:10px;">${escapeHtml(role.career_explanation)}</p>

            <div style="font-size:11.5px;font-weight:700;color:var(--text-secondary);margin-bottom:5px;">Matching Skills</div>
            <div class="skill-chip-list" style="margin-bottom:10px;">
              ${matchingChips || '<span style="font-size:12px;color:var(--text-muted);">None matched yet</span>'}
            </div>

            <div style="font-size:11.5px;font-weight:700;color:var(--text-secondary);margin-bottom:5px;">Missing Required Skills</div>
            <div class="skill-chip-list" style="margin-bottom:10px;">
              ${missingChips || '<span class="badge badge-success">All core required skills matched!</span>'}
            </div>

            <div style="font-size:12px;color:var(--text-secondary);margin-bottom:14px;">
              <strong>Recommended to Improve:</strong> ${escapeHtml(improveText)}
            </div>

            <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;">
              <button type="button" class="btn ${isTarget ? 'btn-secondary' : 'btn-primary'} btn-sm select-career-btn" data-role-id="${role.role_id}" data-role-title="${escapeHtml(role.role_title)}">
                ${isTarget ? 'Active Target Role' : 'Set as Target Career'}
              </button>
              <a href="skill-gap.html" class="btn-link">Skill Gap →</a>
            </div>
          </article>`;
      })
      .join('');
  }

  async function loadPageData() {
    setStatusBanner('loading', 'Running Scikit-learn career compatibility analysis...');
    try {
      const [modelStatus, userProfile, recPayload] = await Promise.all([
        window.EduPathAuth.fetchCareerModelStatus(),
        window.EduPathAuth.fetchDashboardProfile(),
        window.EduPathAuth.fetchCareerRecommendations()
      ]);

      if (userProfile) {
        activeTargetRole = userProfile.target_role || '';
        window.EduPathAuth.setSession(window.EduPathAuth.getToken(), userProfile);
        window.EduPathLayout.refreshSidebarStudent(userProfile);
      }

      renderModelStatus(modelStatus);
      renderRecommendations(recPayload);
      setStatusBanner('hidden', '');
    } catch (err) {
      if (err && err.status === 401) {
        window.location.href = 'login.html';
        return;
      }
      setStatusBanner('error', err.message || 'Unable to load career recommendations.');
    }
  }

  async function refreshRecommendations() {
    const btn = document.getElementById('refresh-recommendations-btn');
    btn.disabled = true;
    btn.textContent = 'Running ML Model...';
    setStatusBanner('loading', 'Computing Top 5 ML career recommendations and saving to MySQL...');

    try {
      const extraRaw = document.getElementById('extra-skills-input').value;
      const additionalSkills = extraRaw
        .split(',')
        .map((s) => s.trim())
        .filter(Boolean);

      const recPayload = await window.EduPathAuth.refreshCareerRecommendations({
        career_interests: Array.from(selectedInterests),
        additional_skills: additionalSkills
      });

      renderRecommendations(recPayload);
      setStatusBanner('hidden', '');
      if (!recPayload.profile_empty) {
        window.EduPathLayout.showToast('Career recommendations updated and saved to MySQL');
      }
    } catch (err) {
      setStatusBanner('error', err.message || 'Failed to generate career recommendations.');
    } finally {
      btn.disabled = false;
      btn.textContent = 'Refresh Recommendations';
    }
  }

  document.addEventListener('DOMContentLoaded', () => {
    if (!window.EduPathAuth || !window.EduPathAuth.getToken()) {
      window.location.href = 'login.html';
      return;
    }

    window.EduPathLayout.initLayout({
      activePage: 'career',
      basePath: '..',
      title: 'ML Career Recommendation Engine',
      subtitle: 'Scikit-learn probability ranking combined with MySQL skill gap benchmarking'
    });

    renderInterestChips();

    document.getElementById('interest-chips').addEventListener('click', (e) => {
      const chip = e.target.closest('[data-interest]');
      if (!chip) return;
      const val = chip.dataset.interest;
      if (selectedInterests.has(val)) selectedInterests.delete(val);
      else selectedInterests.add(val);
      renderInterestChips();
    });

    document.getElementById('refresh-recommendations-btn').addEventListener('click', refreshRecommendations);

    document.getElementById('career-cards-grid').addEventListener('click', async (e) => {
      const btn = e.target.closest('.select-career-btn');
      if (!btn) return;
      const roleId = Number(btn.dataset.roleId);
      const roleTitle = btn.dataset.roleTitle;
      const user = window.EduPathAuth.getStoredUser();
      if (!user) return;

      btn.disabled = true;
      try {
        const updated = await window.EduPathAuth.updateDashboardProfile({
          full_name: user.full_name,
          degree: user.degree || '',
          semester: user.semester || '',
          cgpa: user.cgpa || 0,
          target_role_id: roleId,
          skills: user.skills || []
        });
        activeTargetRole = updated.target_role || roleTitle;
        window.EduPathLayout.refreshSidebarStudent(updated);
        window.EduPathLayout.showToast(`Target career set to ${roleTitle}`);
        const recPayload = await window.EduPathAuth.fetchCareerRecommendations();
        renderRecommendations(recPayload);
      } catch (err) {
        window.EduPathLayout.showToast(err.message || 'Unable to set target career');
      } finally {
        btn.disabled = false;
      }
    });

    loadPageData();
  });
})();
