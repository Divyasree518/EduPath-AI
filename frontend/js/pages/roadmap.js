/* EduPath AI - MySQL & Gemini-Backed Learning Roadmap Controller */
(function () {
  let activeRoadmap = null;
  let activeFilter = 'all';

  function escapeHtml(val) {
    return String(val ?? '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  function setStatusBanner(mode, msg) {
    const banner = document.getElementById('rm-status-banner');
    const txt = document.getElementById('rm-status-text');
    if (mode === 'hidden') {
      banner.style.display = 'none';
      return;
    }
    banner.style.display = 'flex';
    banner.className = `status-banner ${mode}`;
    txt.textContent = msg;
  }

  function renderRoadmap(rm) {
    activeRoadmap = rm;
    const emptyEl = document.getElementById('rm-empty-state');
    const activeEl = document.getElementById('rm-active-panel');

    if (!rm) {
      emptyEl.style.display = 'block';
      activeEl.style.display = 'none';
      return;
    }

    emptyEl.style.display = 'none';
    activeEl.style.display = 'flex';

    const prog = rm.progress || {};
    const pct = prog.completion_percentage ?? 0;

    document.getElementById('rm-pct-val').textContent = `${pct}%`;
    document.getElementById('rm-overall-bar').style.width = `${pct}%`;
    document.getElementById('rm-role-label').textContent = `${rm.target_career} • ${rm.duration_weeks} weeks`;
    document.getElementById('rm-count-val').textContent = `${prog.completed_tasks ?? 0} / ${prog.total_tasks ?? 0}`;
    document.getElementById('rm-hours-left').textContent = `${prog.remaining_hours ?? 0}h left (${prog.completed_hours ?? 0}h done)`;

    document.getElementById('rm-active-title').textContent = rm.title;
    const srcBadge = document.getElementById('rm-source-badge');
    srcBadge.textContent = rm.generation_source === 'gemini' ? 'Gemini AI Personalized' : 'Rule-Based Curriculum';
    srcBadge.className = `badge ${rm.generation_source === 'gemini' ? 'badge-purple' : 'badge-navy'}`;
    document.getElementById('rm-summary-text').textContent = rm.roadmap_summary || '';

    // Level Completion Chart
    const byLevel = prog.by_level || [];
    window.EduPathCharts.createOrReplace('roadmapLevelChart', {
      type: 'bar',
      data: {
        labels: byLevel.map((l) => `L${l.level_number}`),
        datasets: [
          {
            label: 'Completion %',
            data: byLevel.map((l) => l.progress_pct),
            backgroundColor: window.EduPathCharts.PALETTE.purple,
            borderRadius: 5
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

    // Tasks grouped by Level 1-4
    const tasks = (rm.tasks || []).filter((t) => {
      if (activeFilter === 'pending') return t.status === 'pending';
      if (activeFilter === 'in_progress') return t.status === 'in_progress';
      if (activeFilter === 'completed') return t.status === 'completed';
      if (activeFilter === 'high') return t.priority === 'high';
      return true;
    });

    const grouped = {};
    tasks.forEach((t) => {
      if (!grouped[t.level_name]) grouped[t.level_name] = [];
      grouped[t.level_name].push(t);
    });

    const container = document.getElementById('roadmap-phases-container');
    if (Object.keys(grouped).length === 0) {
      container.innerHTML = '<div style="padding:18px;text-align:center;color:var(--text-muted);">No tasks match this filter.</div>';
    } else {
      container.innerHTML = Object.entries(grouped)
        .map(([levelName, list]) => {
          const doneCount = list.filter((t) => t.status === 'completed').length;
          return `
            <div style="display:flex;flex-direction:column;gap:10px;">
              <div style="display:flex;justify-content:space-between;align-items:center;">
                <h4 style="font-size:14px;font-weight:700;color:var(--primary);">${escapeHtml(levelName)}</h4>
                <span class="badge badge-navy">${doneCount}/${list.length} completed</span>
              </div>
              ${list
                .map((t) => {
                  const objs = (t.learning_objectives || []).map((o) => `<li>${escapeHtml(o)}</li>`).join('');
                  const exs = (t.practical_exercises || []).map((ex) => `<li>${escapeHtml(ex)}</li>`).join('');
                  const prereqs = (t.prerequisites || []).join(', ') || 'None';
                  return `
                    <div class="roadmap-task ${t.status === 'completed' ? 'completed' : ''}" style="flex-direction:column;align-items:stretch;">
                      <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:12px;flex-wrap:wrap;">
                        <div style="flex:1;min-width:220px;">
                          <div class="task-title" style="font-weight:700;font-size:13.5px;">${escapeHtml(t.skill_name)} <span style="font-weight:500;color:var(--text-muted);font-size:12px;">(Week ${t.week_number})</span></div>
                          <div style="font-size:12.5px;color:var(--text-secondary);margin-top:3px;">${escapeHtml(t.description)}</div>
                        </div>
                        <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;">
                          <span class="badge ${t.priority === 'high' ? 'badge-danger' : t.priority === 'medium' ? 'badge-warning' : 'badge-info'}">${escapeHtml(t.priority)}</span>
                          <span style="font-size:12px;font-family:var(--font-mono);color:var(--text-muted);">${t.estimated_hours}h</span>
                          <select class="form-control task-status-select" data-task-id="${t.id}" style="width:auto;padding:4px 8px;font-size:12px;">
                            <option value="pending" ${t.status === 'pending' ? 'selected' : ''}>Pending</option>
                            <option value="in_progress" ${t.status === 'in_progress' ? 'selected' : ''}>In Progress</option>
                            <option value="completed" ${t.status === 'completed' ? 'selected' : ''}>Completed</option>
                          </select>
                        </div>
                      </div>
                      <details style="margin-top:8px;font-size:12px;color:var(--text-secondary);">
                        <summary style="cursor:pointer;font-weight:600;color:var(--accent);">Objectives, Exercises, Project &amp; Completion Criteria</summary>
                        <div style="margin-top:8px;padding:10px;border-radius:8px;background:var(--bg-subtle);display:flex;flex-direction:column;gap:6px;">
                          <div><strong>Prerequisites:</strong> ${escapeHtml(prereqs)}</div>
                          <div><strong>Learning Objectives:</strong><ul style="padding-left:18px;margin-top:2px;">${objs}</ul></div>
                          <div><strong>Practical Exercises:</strong><ul style="padding-left:18px;margin-top:2px;">${exs}</ul></div>
                          <div><strong>Project Suggestion:</strong> ${escapeHtml(t.project_suggestion)}</div>
                          <div><strong>Completion Criteria:</strong> ${escapeHtml(t.completion_criteria)}</div>
                        </div>
                      </details>
                    </div>`;
                })
                .join('')}
            </div>`;
        })
        .join('');
    }

    // Weekly Study Schedule
    const weeks = rm.weekly_schedule || [];
    document.getElementById('rm-weekly-schedule').innerHTML = weeks.length
      ? weeks
          .map(
            (w) => `
          <div class="activity-item">
            <div class="activity-dot"></div>
            <div>
              <div class="activity-title">Week ${w.week_number}: ${escapeHtml(w.focus_level)} (${w.allocated_hours}/${w.capacity_hours}h)</div>
              <div class="activity-meta">Topics: ${escapeHtml((w.topics || []).join(', ') || 'Consolidation')}</div>
              ${w.revision_block ? `<div class="activity-meta" style="color:var(--accent);">${escapeHtml(w.revision_block)}</div>` : ''}
              ${w.project_target ? `<div class="activity-meta"><strong>Project Target:</strong> ${escapeHtml(w.project_target)}</div>` : ''}
            </div>
          </div>`
          )
          .join('')
      : '<div style="font-size:12.5px;color:var(--text-muted);">No weekly schedule generated.</div>';

    // Milestones
    const msList = rm.milestones || [];
    document.getElementById('rm-milestones-list').innerHTML = msList.length
      ? msList
          .map(
            (m) => `
          <div class="activity-item" style="justify-content:space-between;align-items:center;">
            <div style="display:flex;align-items:flex-start;gap:10px;">
              <input type="checkbox" class="task-checkbox milestone-toggle" data-ms-id="${m.id}" ${m.is_achieved ? 'checked' : ''} />
              <div>
                <div class="activity-title">${escapeHtml(m.title)} (Week ${m.target_week})</div>
                <div class="activity-meta">${escapeHtml(m.description)}</div>
              </div>
            </div>
            <span class="badge ${m.is_achieved ? 'badge-success' : 'badge-navy'}">${m.is_achieved ? 'Achieved' : 'Pending'}</span>
          </div>`
          )
          .join('')
      : '<div style="font-size:12.5px;color:var(--text-muted);">No milestones yet.</div>';
  }

  function renderHistory(historyList) {
    document.getElementById('rm-history-count').textContent = `${historyList.length} plan${historyList.length === 1 ? '' : 's'}`;
    const mount = document.getElementById('rm-history-list');
    if (!historyList.length) {
      mount.innerHTML = '<div style="font-size:12.5px;color:var(--text-muted);text-align:center;padding:10px;">No roadmaps saved yet.</div>';
      return;
    }
    mount.innerHTML = historyList
      .map((item) => {
        const dt = item.created_at ? new Date(item.created_at).toLocaleDateString() : '';
        return `
          <div class="activity-item" style="justify-content:space-between;align-items:center;">
            <div style="min-width:0;flex:1;">
              <div class="activity-title" style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap;">${escapeHtml(item.target_career)} (${item.completion_percentage}%)</div>
              <div class="activity-meta">${item.duration_weeks}w • ${item.daily_study_hours}h/day • ${escapeHtml(dt)}</div>
            </div>
            <button type="button" class="btn btn-secondary btn-sm resume-rm-btn" data-id="${item.id}">Open</button>
          </div>`;
      })
      .join('');
  }

  async function initPage() {
    setStatusBanner('loading', 'Loading personalized learning roadmap...');
    try {
      const [modelStatus, roles, userProfile, currentData, history] = await Promise.all([
        window.EduPathAuth.fetchRoadmapModelStatus(),
        window.EduPathAuth.fetchCareerRoles(),
        window.EduPathAuth.fetchDashboardProfile(),
        window.EduPathAuth.fetchCurrentRoadmap(),
        window.EduPathAuth.fetchRoadmapHistory()
      ]);

      const engineBadge = document.getElementById('rm-engine-badge');
      engineBadge.textContent = modelStatus && modelStatus.gemini_configured ? 'Gemini AI Active' : 'Rule-Based Ready';

      const careerSelect = document.getElementById('rm-career-select');
      careerSelect.innerHTML = roles
        .map((r) => `<option value="${r.id}">${escapeHtml(r.title)}</option>`)
        .join('');

      if (userProfile) {
        window.EduPathAuth.setSession(window.EduPathAuth.getToken(), userProfile);
        window.EduPathLayout.refreshSidebarStudent(userProfile);
        if (userProfile.target_role_id && [...careerSelect.options].some((o) => Number(o.value) === Number(userProfile.target_role_id))) {
          careerSelect.value = String(userProfile.target_role_id);
        }
      }

      renderHistory(history);
      renderRoadmap(currentData && currentData.has_roadmap ? currentData.roadmap : null);
      setStatusBanner('hidden', '');
    } catch (err) {
      if (err && err.status === 401) {
        window.location.href = 'login.html';
        return;
      }
      setStatusBanner('error', err.message || 'Unable to load roadmap.');
    }
  }

  document.addEventListener('DOMContentLoaded', () => {
    if (!window.EduPathAuth || !window.EduPathAuth.getToken()) {
      window.location.href = 'login.html';
      return;
    }

    window.EduPathLayout.initLayout({
      activePage: 'roadmap',
      basePath: '..',
      title: 'Personalized AI Learning Roadmap',
      subtitle: '4-level adaptive curriculum, realistic weekly schedule & real MySQL progress tracking'
    });

    document.getElementById('roadmap-generator-form').addEventListener('submit', async (e) => {
      e.preventDefault();
      const btn = document.getElementById('generate-roadmap-btn');
      btn.disabled = true;
      btn.textContent = 'Generating Roadmap...';
      setStatusBanner('loading', 'Generating personalized 4-level roadmap and weekly study schedule...');

      try {
        const payload = {
          target_role_id: Number(document.getElementById('rm-career-select').value),
          proficiency_level: document.getElementById('rm-proficiency').value,
          duration_weeks: Number(document.getElementById('rm-duration-weeks').value),
          daily_study_hours: Number(document.getElementById('rm-daily-hours').value),
          weekly_study_days: Number(document.getElementById('rm-weekly-days').value),
          learning_goals: document.getElementById('rm-goals').value.trim()
        };
        const targetDate = document.getElementById('rm-target-date').value;
        if (targetDate) payload.target_completion_date = targetDate;

        const generated = await window.EduPathAuth.generateRoadmap(payload);
        renderRoadmap(generated);
        const history = await window.EduPathAuth.fetchRoadmapHistory();
        renderHistory(history);
        setStatusBanner('hidden', '');
        window.EduPathLayout.showToast(`Generated ${generated.duration_weeks}-week roadmap for ${generated.target_career}`);
      } catch (err) {
        setStatusBanner('error', err.message || 'Failed to generate roadmap.');
      } finally {
        btn.disabled = false;
        btn.textContent = 'Generate Personalized Roadmap';
      }
    });

    document.getElementById('roadmap-filter-tabs').addEventListener('click', (e) => {
      const btn = e.target.closest('[data-filter]');
      if (!btn) return;
      document.querySelectorAll('#roadmap-filter-tabs .tab-btn').forEach((b) => b.classList.remove('active'));
      btn.classList.add('active');
      activeFilter = btn.dataset.filter;
      if (activeRoadmap) renderRoadmap(activeRoadmap);
    });

    document.getElementById('roadmap-phases-container').addEventListener('change', async (e) => {
      const sel = e.target.closest('.task-status-select');
      if (!sel || !activeRoadmap) return;
      try {
        const updated = await window.EduPathAuth.updateRoadmapTaskStatus(
          activeRoadmap.id,
          Number(sel.dataset.taskId),
          sel.value
        );
        renderRoadmap(updated);
        const history = await window.EduPathAuth.fetchRoadmapHistory();
        renderHistory(history);
        window.EduPathLayout.showToast(`Task updated (${updated.progress.completion_percentage}% complete)`);
      } catch (err) {
        window.EduPathLayout.showToast(err.message || 'Unable to update task status');
      }
    });

    document.getElementById('rm-milestones-list').addEventListener('change', async (e) => {
      const cb = e.target.closest('.milestone-toggle');
      if (!cb || !activeRoadmap) return;
      try {
        const updated = await window.EduPathAuth.addOrUpdateRoadmapMilestone(activeRoadmap.id, {
          milestone_id: Number(cb.dataset.msId),
          is_achieved: cb.checked
        });
        renderRoadmap(updated);
        window.EduPathLayout.showToast(cb.checked ? 'Milestone achieved!' : 'Milestone marked pending');
      } catch (err) {
        window.EduPathLayout.showToast(err.message || 'Unable to update milestone');
      }
    });

    document.getElementById('rm-history-list').addEventListener('click', async (e) => {
      const btn = e.target.closest('.resume-rm-btn');
      if (!btn) return;
      try {
        const detail = await window.EduPathAuth.fetchRoadmapDetail(Number(btn.dataset.id));
        renderRoadmap(detail);
      } catch (err) {
        window.EduPathLayout.showToast(err.message || 'Unable to load roadmap');
      }
    });

    const modal = document.getElementById('milestone-modal');
    const closeModal = () => modal.classList.remove('open');
    document.getElementById('open-milestone-modal-btn').addEventListener('click', () => {
      if (!activeRoadmap) return;
      document.getElementById('ms-week').max = activeRoadmap.duration_weeks;
      modal.classList.add('open');
    });
    document.getElementById('close-milestone-modal').addEventListener('click', closeModal);
    document.getElementById('cancel-milestone-modal').addEventListener('click', closeModal);
    modal.addEventListener('click', (e) => {
      if (e.target === modal) closeModal();
    });

    document.getElementById('milestone-form').addEventListener('submit', async (e) => {
      e.preventDefault();
      if (!activeRoadmap) return;
      try {
        const updated = await window.EduPathAuth.addOrUpdateRoadmapMilestone(activeRoadmap.id, {
          title: document.getElementById('ms-title').value.trim(),
          target_week: Number(document.getElementById('ms-week').value),
          description: document.getElementById('ms-desc').value.trim()
        });
        e.target.reset();
        closeModal();
        renderRoadmap(updated);
        window.EduPathLayout.showToast('Custom milestone added');
      } catch (err) {
        window.EduPathLayout.showToast(err.message || 'Unable to add milestone');
      }
    });

    initPage();
  });
})();
