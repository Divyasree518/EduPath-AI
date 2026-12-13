/* EduPath AI - MySQL-Backed AI Skill Gap Analyzer Controller */
(function () {
  let activeAnalysis = null;

  function escapeHtml(val) {
    return String(val ?? '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  function setStatusBanner(mode, msg) {
    const banner = document.getElementById('gap-status-banner');
    const txt = document.getElementById('gap-status-text');
    if (mode === 'hidden') {
      banner.style.display = 'none';
      return;
    }
    banner.style.display = 'flex';
    banner.className = `status-banner ${mode}`;
    txt.textContent = msg;
  }

  function renderStudentSkills(profile) {
    const skills = (profile && profile.skills) || [];
    document.getElementById('student-skill-total').textContent = `${skills.length} skill${skills.length === 1 ? '' : 's'}`;
    const listEl = document.getElementById('student-skills-list');

    if (!skills.length) {
      listEl.innerHTML =
        '<div style="font-size:12px;color:var(--text-muted);padding:10px;text-align:center;">No skills recorded yet. Add your skills above or analyze a resume.</div>';
      return;
    }

    listEl.innerHTML = skills
      .map((sk) => {
        const profText = sk.proficiency_level !== null ? ` • ${sk.proficiency_level}%` : '';
        return `
          <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;padding:8px 10px;border:1px solid var(--border-color);border-radius:10px;background:var(--bg-surface);">
            <div style="min-width:0;">
              <div style="font-size:12.5px;font-weight:700;">${escapeHtml(sk.skill_name)}</div>
              <div style="font-size:11px;color:var(--text-muted);">${escapeHtml(sk.category)} • ${escapeHtml(sk.source)}${profText}</div>
            </div>
            <div style="display:flex;gap:6px;flex-shrink:0;">
              <button type="button" class="btn btn-secondary btn-sm edit-skill-btn" data-id="${sk.id}" data-prof="${sk.proficiency_level ?? ''}" data-name="${escapeHtml(sk.skill_name)}">Level</button>
              <button type="button" class="btn btn-secondary btn-sm delete-skill-btn" data-id="${sk.id}" style="color:var(--danger);">×</button>
            </div>
          </div>`;
      })
      .join('');
  }

  function renderAnalysis(data) {
    activeAnalysis = data;
    if (!data) {
      document.getElementById('gap-empty-state').style.display = 'block';
      document.getElementById('gap-results-panel').style.display = 'none';
      return;
    }

    document.getElementById('gap-empty-state').style.display = 'none';
    document.getElementById('gap-results-panel').style.display = 'flex';

    document.getElementById('gap-match-pct').textContent = `${Number(data.match_percentage).toFixed(1)}%`;
    document.getElementById('gap-role-badge').textContent = data.role_title;
    document.getElementById('gap-matched-count').textContent = String(data.matched_count);
    document.getElementById('gap-total-req-meta').textContent = `of ${data.total_required_skills} required`;
    document.getElementById('gap-missing-count').textContent = String(data.missing_count);

    document.getElementById('gap-calc-formula').textContent = data.calculation_explanation || '';
    const expl = data.explanation || {};
    const explBadge = document.getElementById('gap-expl-source');
    explBadge.textContent = expl.gemini_used ? 'Gemini AI Summary' : 'Rule-Based Summary';
    explBadge.className = `badge ${expl.gemini_used ? 'badge-purple' : 'badge-navy'}`;
    document.getElementById('gap-expl-summary').textContent = expl.overview_summary || '';

    // Matched, Partial & Missing Chips
    const matched = data.matched_skills || [];
    const partial = data.partially_matched_skills || [];
    const missing = data.missing_skills || [];

    document.getElementById('gap-matched-chips').innerHTML = matched.length
      ? matched.map((m) => `<span class="skill-chip matched">${escapeHtml(m.skill_name)}</span>`).join('')
      : '<span style="font-size:12px;color:var(--text-muted);">No required skills matched yet.</span>';

    const partialWrap = document.getElementById('gap-partial-wrap');
    if (partial.length > 0) {
      partialWrap.style.display = 'block';
      document.getElementById('gap-partial-chips').innerHTML = partial
        .map(
          (p) =>
            `<span class="skill-chip" style="background:var(--warning-bg);color:var(--warning);">${escapeHtml(p.skill_name)} (${p.current_level}/${p.required_level}%)</span>`
        )
        .join('');
    } else {
      partialWrap.style.display = 'none';
    }

    document.getElementById('gap-missing-chips').innerHTML = missing.length
      ? missing.map((m) => `<span class="skill-chip missing">${escapeHtml(m.skill_name)}</span>`).join('')
      : '<span class="badge badge-success">All required skills matched!</span>';

    // Chart.js Comparison Bar Chart
    const allComparison = [
      ...matched.map((m) => ({ name: m.skill_name, curr: m.current_level, req: m.required_level })),
      ...partial.map((p) => ({ name: p.skill_name, curr: p.current_level, req: p.required_level })),
      ...missing.map((m) => ({ name: m.skill_name, curr: 0, req: m.required_level }))
    ];

    window.EduPathCharts.createOrReplace('gapComparisonChart', {
      type: 'bar',
      data: {
        labels: allComparison.map((c) => c.name),
        datasets: [
          {
            label: 'Your Verified Level',
            data: allComparison.map((c) => c.curr),
            backgroundColor: window.EduPathCharts.PALETTE.purple,
            borderRadius: 5
          },
          {
            label: 'Role Required Level',
            data: allComparison.map((c) => c.req),
            backgroundColor: window.EduPathCharts.PALETTE.navy,
            borderRadius: 5
          }
        ]
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        scales: { y: { beginAtZero: true, max: 100 }, x: { grid: { display: false } } },
        plugins: { legend: { position: 'bottom' } }
      }
    });

    // Priority-wise Gap Cards
    const pGroups = data.priority_groups || {};
    const priorityDefs = [
      { key: 'high', title: 'High Priority (Essential)', badge: 'badge-danger' },
      { key: 'medium', title: 'Medium Priority (Important)', badge: 'badge-warning' },
      { key: 'low', title: 'Low Priority (Optional)', badge: 'badge-info' }
    ];

    document.getElementById('gap-priority-cards').innerHTML = priorityDefs
      .map((def) => {
        const list = pGroups[def.key] || [];
        const itemsHtml = list.length
          ? list
              .map(
                (item) => `
                <div style="padding:8px 0;border-bottom:1px solid var(--border-color);font-size:12px;">
                  <strong>${escapeHtml(item.skill_name)}</strong>
                  <div style="color:var(--text-muted);">${escapeHtml(item.description)}</div>
                </div>`
              )
              .join('')
          : '<div style="font-size:12px;color:var(--text-muted);padding-top:6px;">None in this priority tier.</div>';

        return `
          <div style="padding:14px;border:1px solid var(--border-color);border-radius:12px;background:var(--bg-subtle);">
            <span class="badge ${def.badge}" style="margin-bottom:8px;">${def.title} (${list.length})</span>
            ${itemsHtml}
          </div>`;
      })
      .join('');

    // Personalized Learning Order & Projects
    const order = data.learning_order || [];
    const orderEl = document.getElementById('gap-learning-order');
    if (!order.length) {
      orderEl.innerHTML = '<div class="empty-state"><div class="empty-state-title">No learning gaps remaining!</div></div>';
    } else {
      orderEl.innerHTML = order
        .map(
          (step) => `
          <div class="activity-item">
            <div class="activity-dot"></div>
            <div>
              <div class="activity-title">Step ${step.step}: ${escapeHtml(step.skill_name)} <span class="badge ${step.priority === 'high' ? 'badge-danger' : step.priority === 'medium' ? 'badge-warning' : 'badge-info'}">${escapeHtml(step.priority)}</span></div>
              <div class="activity-meta"><strong>Why it matters:</strong> ${escapeHtml(step.why_it_matters)}</div>
              <div class="activity-meta"><strong>Practical Project:</strong> ${escapeHtml(step.suggested_project)} (~${step.estimated_hours}h)</div>
            </div>
          </div>`
        )
        .join('');
    }
  }

  function renderHistory(historyList) {
    document.getElementById('gap-history-count').textContent = `${historyList.length} log${historyList.length === 1 ? '' : 's'}`;
    const mount = document.getElementById('gap-history-list');

    if (!historyList.length) {
      mount.innerHTML = '<div style="font-size:12.5px;color:var(--text-muted);text-align:center;padding:12px;">No analyses saved yet.</div>';
      return;
    }

    mount.innerHTML = historyList
      .slice(0, 6)
      .map((item) => {
        const dt = item.analyzed_at ? new Date(item.analyzed_at).toLocaleDateString() : '';
        return `
          <div class="activity-item" style="justify-content:space-between;align-items:center;">
            <div>
              <div class="activity-title">${escapeHtml(item.role_title)} (${Number(item.match_percentage).toFixed(1)}%)</div>
              <div class="activity-meta">Matched ${item.matched_count}/${item.total_required_skills} • ${escapeHtml(dt)}</div>
            </div>
            <button type="button" class="btn btn-secondary btn-sm view-gap-btn" data-id="${item.id}">View</button>
          </div>`;
      })
      .join('');
  }

  async function refreshSkillsAndHistory(loadLatest) {
    const [skillProfile, history] = await Promise.all([
      window.EduPathAuth.fetchStudentSkills(),
      window.EduPathAuth.fetchSkillGapHistory()
    ]);
    renderStudentSkills(skillProfile);
    renderHistory(history);
    if (loadLatest && history.length > 0) {
      const detail = await window.EduPathAuth.fetchSkillGapDetail(history[0].id);
      renderAnalysis(detail);
    }
  }

  async function initPage() {
    setStatusBanner('loading', 'Loading career skill requirements and your verified skills...');
    try {
      const [careers, userProfile] = await Promise.all([
        window.EduPathAuth.fetchSkillGapCareers(),
        window.EduPathAuth.fetchDashboardProfile()
      ]);

      const select = document.getElementById('gap-career-select');
      select.innerHTML = careers
        .map((c) => `<option value="${c.id}">${escapeHtml(c.title)} (${c.total_required_skills} required skills)</option>`)
        .join('');

      if (userProfile) {
        window.EduPathAuth.setSession(window.EduPathAuth.getToken(), userProfile);
        window.EduPathLayout.refreshSidebarStudent(userProfile);
        if (userProfile.target_role_id && [...select.options].some((o) => Number(o.value) === Number(userProfile.target_role_id))) {
          select.value = String(userProfile.target_role_id);
        }
      }

      await refreshSkillsAndHistory(true);
      setStatusBanner('hidden', '');
    } catch (err) {
      if (err && err.status === 401) {
        window.location.href = 'login.html';
        return;
      }
      setStatusBanner('error', err.message || 'Failed to load Skill Gap Analyzer.');
    }
  }

  document.addEventListener('DOMContentLoaded', () => {
    if (!window.EduPathAuth || !window.EduPathAuth.getToken()) {
      window.location.href = 'login.html';
      return;
    }

    window.EduPathLayout.initLayout({
      activePage: 'skill-gap',
      basePath: '..',
      title: 'AI Skill Gap Analyzer',
      subtitle: 'Compare verified skills across resume, profile & career engine against industry roles'
    });

    document.getElementById('add-skill-form').addEventListener('submit', async (e) => {
      e.preventDefault();
      const name = document.getElementById('new-skill-name').value.trim();
      const category = document.getElementById('new-skill-category').value;
      const profRaw = document.getElementById('new-skill-proficiency').value.trim();

      if (!name) return;
      const payload = { skill_name: name };
      if (category) payload.category = category;
      if (profRaw !== '') payload.proficiency_level = Number(profRaw);

      try {
        await window.EduPathAuth.addStudentSkill(payload);
        e.target.reset();
        window.EduPathLayout.showToast(`Added skill: ${name}`);
        await refreshSkillsAndHistory(false);
      } catch (err) {
        window.EduPathLayout.showToast(err.message || 'Unable to add skill');
      }
    });

    document.getElementById('student-skills-list').addEventListener('click', async (e) => {
      const delBtn = e.target.closest('.delete-skill-btn');
      if (delBtn) {
        try {
          await window.EduPathAuth.deleteStudentSkill(Number(delBtn.dataset.id));
          window.EduPathLayout.showToast('Skill removed');
          await refreshSkillsAndHistory(false);
        } catch (err) {
          window.EduPathLayout.showToast(err.message || 'Unable to delete skill');
        }
        return;
      }

      const editBtn = e.target.closest('.edit-skill-btn');
      if (editBtn) {
        const currentProf = editBtn.dataset.prof || '';
        const input = window.prompt(`Enter proficiency (1-100) for ${editBtn.dataset.name}, or leave blank to clear:`, currentProf);
        if (input === null) return;
        const trimmed = input.trim();
        try {
          await window.EduPathAuth.updateStudentSkill(Number(editBtn.dataset.id), {
            proficiency_level: trimmed === '' ? null : Number(trimmed)
          });
          window.EduPathLayout.showToast('Skill proficiency updated');
          await refreshSkillsAndHistory(false);
        } catch (err) {
          window.EduPathLayout.showToast(err.message || 'Invalid proficiency value');
        }
      }
    });

    document.getElementById('analyze-gap-btn').addEventListener('click', async () => {
      const roleId = Number(document.getElementById('gap-career-select').value);
      const btn = document.getElementById('analyze-gap-btn');
      btn.disabled = true;
      btn.textContent = 'Analyzing...';
      setStatusBanner('loading', 'Comparing your skills against MySQL career benchmarks...');

      try {
        const analysis = await window.EduPathAuth.analyzeSkillGap(roleId);
        renderAnalysis(analysis);
        await refreshSkillsAndHistory(false);
        setStatusBanner('hidden', '');
        window.EduPathLayout.showToast(`Skill Match: ${analysis.match_percentage}% for ${analysis.role_title}`);
      } catch (err) {
        setStatusBanner('error', err.message || 'Skill gap analysis failed.');
      } finally {
        btn.disabled = false;
        btn.textContent = 'Analyze Skill Gap';
      }
    });

    document.getElementById('gap-history-list').addEventListener('click', async (e) => {
      const btn = e.target.closest('.view-gap-btn');
      if (!btn) return;
      try {
        const detail = await window.EduPathAuth.fetchSkillGapDetail(Number(btn.dataset.id));
        renderAnalysis(detail);
      } catch (err) {
        window.EduPathLayout.showToast(err.message || 'Unable to load analysis');
      }
    });

    document.getElementById('push-gaps-roadmap-btn').addEventListener('click', async () => {
      if (!activeAnalysis) return;
      try {
        const res = await window.EduPathAuth.pushSkillGapsToRoadmap(activeAnalysis.id);
        window.EduPathLayout.showToast(
          res.added_count > 0 ? `Added ${res.added_count} gap milestone(s) to Learning Roadmap` : 'Gap milestones already exist in Roadmap'
        );
      } catch (err) {
        window.EduPathLayout.showToast(err.message || 'Unable to push gaps to roadmap');
      }
    });

    initPage();
  });
})();
