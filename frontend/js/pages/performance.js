/* EduPath AI - ML-Based Student Performance Predictor Controller */
(function () {
  function escapeHtml(val) {
    return String(val ?? '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  function setStatusBanner(mode, msg) {
    const banner = document.getElementById('perf-status-banner');
    const txt = document.getElementById('perf-status-text');
    if (mode === 'hidden') {
      banner.style.display = 'none';
      return;
    }
    banner.style.display = 'flex';
    banner.className = `status-banner ${mode}`;
    txt.textContent = msg;
  }

  function showFormError(msg) {
    const errEl = document.getElementById('perf-form-error');
    if (!msg) {
      errEl.style.display = 'none';
      errEl.textContent = '';
      return;
    }
    errEl.style.display = 'block';
    errEl.textContent = msg;
  }

  function syncSliderLabels() {
    document.getElementById('perf-attendance-val').textContent = `${document.getElementById('perf-attendance').value}%`;
    document.getElementById('perf-assignments-val').textContent = `${document.getElementById('perf-assignments').value}%`;
    document.getElementById('perf-internal-val').textContent = `${document.getElementById('perf-internal').value}%`;
    document.getElementById('perf-study-val').textContent = `${document.getElementById('perf-study').value} hrs`;
  }

  function renderModelStatus(status) {
    const badge = document.getElementById('perf-model-badge');
    const body = document.getElementById('perf-model-diagnostics');
    if (!status || !status.model_available) {
      badge.textContent = 'Model Unavailable';
      badge.className = 'badge badge-warning';
      body.innerHTML = '<div>Trained regression pipeline not found.</div>';
      return;
    }
    const m = status.evaluation_metrics || {};
    badge.textContent = status.selected_model || 'ML Ready';
    badge.className = 'badge badge-purple';
    body.innerHTML = `
      <div><strong>Selected Model:</strong> ${escapeHtml(status.selected_model)} (${escapeHtml(status.model_version)})</div>
      <div><strong>Dataset Size:</strong> ${status.dataset_rows || 0} academic records</div>
      <div><strong>Test MAE:</strong> ${m.mae ?? 'N/A'} pts &bull; <strong>RMSE:</strong> ${m.rmse ?? 'N/A'} pts</div>
      <div><strong>Test R² Score:</strong> ${m.r2_score ?? 'N/A'} (5-Fold CV R²: ${m.cv_5fold_r2_mean ?? 'N/A'})</div>
    `;
  }

  function renderPredictionDetail(pred) {
    if (!pred) {
      document.getElementById('perf-empty-state').style.display = 'block';
      document.getElementById('perf-results-panel').style.display = 'none';
      return;
    }

    document.getElementById('perf-empty-state').style.display = 'none';
    document.getElementById('perf-results-panel').style.display = 'flex';

    document.getElementById('pred-score-val').textContent = `${Number(pred.predicted_score).toFixed(1)}/100`;
    document.getElementById('pred-gpa-equiv').textContent = `Est. GPA: ${Number(pred.predicted_gpa).toFixed(2)} / 10`;
    document.getElementById('pred-category-val').textContent = pred.performance_category || '--';
    document.getElementById('pred-model-ver').textContent = `${pred.model_algorithm || 'ML'} • ${pred.model_version || ''}`;

    const riskMap = {
      low: { label: 'Low Risk', badge: 'On Track', cls: 'badge-success' },
      moderate: { label: 'Moderate Risk', badge: 'Watchlist', cls: 'badge-warning' },
      high: { label: 'High Risk', badge: 'Needs Support', cls: 'badge-danger' }
    };
    const rInfo = riskMap[pred.risk_level] || riskMap.moderate;
    document.getElementById('pred-risk-val').textContent = rInfo.label;
    const riskBadge = document.getElementById('pred-risk-badge');
    riskBadge.textContent = rInfo.badge;
    riskBadge.className = `badge ${rInfo.cls}`;

    document.getElementById('pred-disclaimer-box').textContent =
      pred.estimate_disclaimer || 'Predictions are statistical estimates, not guaranteed results.';

    // Influencing Factors Chart
    const factors = pred.important_factors || [];
    window.EduPathCharts.createOrReplace('perfFactorChart', {
      type: 'bar',
      data: {
        labels: factors.map((f) => f.label),
        datasets: [
          {
            label: 'Model Weight (%)',
            data: factors.map((f) => f.importance_pct),
            backgroundColor: window.EduPathCharts.PALETTE.purple,
            borderRadius: 6
          }
        ]
      },
      options: {
        indexAxis: 'y',
        responsive: true,
        maintainAspectRatio: false,
        scales: { x: { beginAtZero: true }, y: { grid: { display: false } } },
        plugins: { legend: { display: false } }
      }
    });

    // Improvement Areas & Suggestions
    const areas = pred.improvement_areas || [];
    const areasEl = document.getElementById('perf-improvement-areas');
    if (areas.length > 0) {
      areasEl.innerHTML = `<div style="font-size:12px;font-weight:700;color:var(--text-secondary);margin-bottom:6px;">Areas Requiring Improvement</div><div class="skill-chip-list">${areas
        .map((a) => `<span class="skill-chip missing">${escapeHtml(a)}</span>`)
        .join('')}</div>`;
    } else {
      areasEl.innerHTML = '<span class="badge badge-success">No critical risk indicators flagged</span>';
    }

    const suggestions = pred.suggestions || [];
    document.getElementById('perf-suggestions-list').innerHTML = suggestions
      .map(
        (s) => `
        <div class="activity-item">
          <div class="activity-dot"></div>
          <div class="activity-meta" style="color:var(--text-primary);">${escapeHtml(s)}</div>
        </div>`
      )
      .join('');
  }

  function renderHistory(historyList) {
    document.getElementById('perf-history-count').textContent = `${historyList.length} log${historyList.length === 1 ? '' : 's'}`;
    const listEl = document.getElementById('perf-history-list');
    const canvas = document.getElementById('perfHistoryChart');
    const chartEmpty = document.getElementById('perf-history-chart-empty');

    if (!historyList.length) {
      listEl.innerHTML = '<div style="font-size:12.5px;color:var(--text-muted);text-align:center;padding:12px;">No predictions saved yet.</div>';
      canvas.style.display = 'none';
      chartEmpty.style.display = 'flex';
      chartEmpty.innerHTML = '<div class="empty-state-title">No historical predictions</div><p class="empty-state-text">Run your first performance prediction to build a historical chart.</p>';
      return;
    }

    canvas.style.display = 'block';
    chartEmpty.style.display = 'none';

    const chronological = [...historyList].reverse();
    window.EduPathCharts.createOrReplace('perfHistoryChart', {
      type: 'line',
      data: {
        labels: chronological.map((item) =>
          item.created_at ? new Date(item.created_at).toLocaleDateString() : `#${item.id}`
        ),
        datasets: [
          {
            label: 'Predicted Academic Score (/100)',
            data: chronological.map((item) => item.predicted_score),
            borderColor: window.EduPathCharts.PALETTE.navy,
            backgroundColor: window.EduPathCharts.PALETTE.purpleSoft,
            fill: true,
            tension: 0.3,
            pointRadius: 5,
            pointBackgroundColor: window.EduPathCharts.PALETTE.purple
          }
        ]
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        scales: { y: { min: 0, max: 100 }, x: { grid: { display: false } } },
        plugins: { legend: { position: 'bottom' } }
      }
    });

    listEl.innerHTML = historyList
      .slice(0, 6)
      .map((item) => {
        const dt = item.created_at ? new Date(item.created_at).toLocaleDateString() : '';
        return `
          <div class="activity-item" style="justify-content:space-between;align-items:center;">
            <div>
              <div class="activity-title">Score: ${Number(item.predicted_score).toFixed(1)}/100 (${escapeHtml(item.performance_category || '')})</div>
              <div class="activity-meta">Risk: ${escapeHtml(item.risk_level)} • Att: ${item.attendance_pct ?? '--'}% • ${escapeHtml(dt)}</div>
            </div>
            <button type="button" class="btn btn-secondary btn-sm view-perf-btn" data-id="${item.id}">View</button>
          </div>`;
      })
      .join('');
  }

  function validateAndBuildPayload() {
    const cgpaStr = document.getElementById('perf-cgpa').value.trim();
    const prevSemStr = document.getElementById('perf-prev-sem').value.trim();
    const subjStr = document.getElementById('perf-subject-marks').value.trim();

    const payload = {
      attendance_pct: Number(document.getElementById('perf-attendance').value),
      assignment_completion_pct: Number(document.getElementById('perf-assignments').value),
      internal_marks_pct: Number(document.getElementById('perf-internal').value),
      weekly_study_hours: Number(document.getElementById('perf-study').value)
    };

    if (cgpaStr !== '') {
      const val = Number(cgpaStr);
      if (Number.isNaN(val) || val < 0 || val > 10) {
        throw new Error('Previous CGPA must be between 0 and 10.');
      }
      payload.previous_cgpa = val;
    }

    if (prevSemStr !== '') {
      const val = Number(prevSemStr);
      if (Number.isNaN(val) || val < 0 || val > 10) {
        throw new Error('Previous Semester GPA must be between 0 and 10.');
      }
      payload.previous_semester_gpa = val;
    }

    if (subjStr !== '') {
      const parts = subjStr.split(',').map((s) => s.trim()).filter(Boolean);
      const nums = parts.map((p) => Number(p));
      if (nums.some((n) => Number.isNaN(n) || n < 0 || n > 100)) {
        throw new Error('Subject-wise marks must be comma-separated numbers between 0 and 100.');
      }
      payload.subject_marks = nums;
    }

    return payload;
  }

  async function loadPage() {
    setStatusBanner('loading', 'Loading ML performance model and prediction history...');
    try {
      const [modelStatus, userProfile, history] = await Promise.all([
        window.EduPathAuth.fetchPerformanceModelStatus(),
        window.EduPathAuth.fetchDashboardProfile(),
        window.EduPathAuth.fetchPerformanceHistory()
      ]);

      if (userProfile) {
        window.EduPathAuth.setSession(window.EduPathAuth.getToken(), userProfile);
        window.EduPathLayout.refreshSidebarStudent(userProfile);
        if (userProfile.cgpa > 0) {
          document.getElementById('perf-cgpa').value = Number(userProfile.cgpa).toFixed(2);
        }
      }

      renderModelStatus(modelStatus);
      renderHistory(history);
      if (history.length > 0) {
        renderPredictionDetail(history[0]);
      } else {
        renderPredictionDetail(null);
      }
      setStatusBanner('hidden', '');
    } catch (err) {
      if (err && err.status === 401) {
        window.location.href = 'login.html';
        return;
      }
      setStatusBanner('error', err.message || 'Unable to load performance predictor.');
    }
  }

  document.addEventListener('DOMContentLoaded', () => {
    if (!window.EduPathAuth || !window.EduPathAuth.getToken()) {
      window.location.href = 'login.html';
      return;
    }

    window.EduPathLayout.initLayout({
      activePage: 'performance',
      basePath: '..',
      title: 'Student Performance Predictor',
      subtitle: 'Scikit-learn academic score estimation, risk indicators & study insights'
    });

    syncSliderLabels();
    ['perf-attendance', 'perf-assignments', 'perf-internal', 'perf-study'].forEach((id) => {
      document.getElementById(id).addEventListener('input', syncSliderLabels);
    });

    document.getElementById('performance-form').addEventListener('submit', async (e) => {
      e.preventDefault();
      showFormError(null);

      let payload;
      try {
        payload = validateAndBuildPayload();
      } catch (valErr) {
        showFormError(valErr.message);
        return;
      }

      const btn = document.getElementById('predict-performance-btn');
      btn.disabled = true;
      btn.textContent = 'Running ML Prediction...';
      setStatusBanner('loading', 'Predicting academic score and saving to MySQL...');

      try {
        const result = await window.EduPathAuth.predictPerformance(payload);
        renderPredictionDetail(result);
        const history = await window.EduPathAuth.fetchPerformanceHistory();
        renderHistory(history);
        setStatusBanner('hidden', '');
        window.EduPathLayout.showToast(`Predicted score: ${Number(result.predicted_score).toFixed(1)}/100`);
      } catch (err) {
        setStatusBanner('error', err.message || 'Prediction failed.');
        showFormError(err.message || 'Prediction failed.');
      } finally {
        btn.disabled = false;
        btn.textContent = 'Predict Performance';
      }
    });

    document.getElementById('perf-history-list').addEventListener('click', async (e) => {
      const btn = e.target.closest('.view-perf-btn');
      if (!btn) return;
      try {
        const detail = await window.EduPathAuth.fetchPerformanceDetail(Number(btn.dataset.id));
        renderPredictionDetail(detail);
      } catch (err) {
        window.EduPathLayout.showToast(err.message || 'Unable to load prediction detail');
      }
    });

    loadPage();
  });
})();
