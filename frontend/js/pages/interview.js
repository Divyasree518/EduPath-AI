/* EduPath AI - AI Interview Preparation Assistant Controller */
(function () {
  let modesConfig = null;
  let activeSession = null;
  let currentIdx = 0;

  function escapeHtml(text) {
    return String(text ?? '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }

  function setStatusBanner(msg, isError) {
    const banner = document.getElementById('iv-status-banner');
    const text = document.getElementById('iv-status-text');
    banner.style.display = 'flex';
    banner.style.background = isError ? '#fef2f2' : 'var(--accent-light)';
    banner.style.color = isError ? '#991b1b' : 'var(--primary)';
    text.textContent = msg;
  }

  function clearStatusBanner() {
    document.getElementById('iv-status-banner').style.display = 'none';
  }

  function renderRadarChart(rubric) {
    const values = rubric
      ? [
          rubric.technical_correctness || 0,
          rubric.concept_understanding || 0,
          rubric.relevance || 0,
          rubric.completeness || 0,
          rubric.clarity || 0,
          rubric.communication_quality || 0,
        ]
      : [0, 0, 0, 0, 0, 0];

    window.EduPathCharts.createOrReplace('interviewRadarChart', {
      type: 'radar',
      data: {
        labels: ['Technical', 'Concepts', 'Relevance', 'Complete', 'Clarity', 'Comms'],
        datasets: [
          {
            label: 'Rubric Score',
            data: values,
            backgroundColor: window.EduPathCharts.PALETTE.purpleSoft,
            borderColor: window.EduPathCharts.PALETTE.purple,
            borderWidth: 2,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        scales: { r: { beginAtZero: true, max: 100, ticks: { stepSize: 25, backdropColor: 'transparent' } } },
        plugins: { legend: { display: false } },
      },
    });
  }

  function renderTopicChart(topicStats) {
    const labels = (topicStats || []).map((t) => t.topic);
    const scores = (topicStats || []).map((t) => t.average_score);
    window.EduPathCharts.createOrReplace('interviewTopicChart', {
      type: 'bar',
      data: {
        labels,
        datasets: [
          {
            label: 'Topic Score (%)',
            data: scores,
            backgroundColor: window.EduPathCharts.PALETTE.purple,
            borderRadius: 6,
          },
        ],
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        scales: {
          y: { beginAtZero: true, max: 100, ticks: { stepSize: 25 } },
          x: { ticks: { font: { size: 10 } } },
        },
        plugins: { legend: { display: false } },
      },
    });
  }

  function populateTopicDropdown() {
    const mode = document.getElementById('iv-mode-select').value;
    const topicGroup = document.getElementById('iv-topic-group');
    const topicSelect = document.getElementById('iv-topic-select');

    if (!modesConfig) return;

    if (mode === 'technical') {
      topicGroup.style.display = 'block';
      topicSelect.innerHTML =
        '<option value="">Balanced Mix Across Topics</option>' +
        modesConfig.technical_topics
          .map((t) => `<option value="${escapeHtml(t)}">${escapeHtml(t)}</option>`)
          .join('');
    } else if (mode === 'hr') {
      topicGroup.style.display = 'block';
      topicSelect.innerHTML =
        '<option value="">Balanced Mix Across HR Topics</option>' +
        modesConfig.hr_topics
          .map((t) => `<option value="${escapeHtml(t)}">${escapeHtml(t)}</option>`)
          .join('');
    } else {
      topicGroup.style.display = 'none';
      topicSelect.innerHTML = '<option value="">Auto-selected from context</option>';
    }
  }

  function renderHistory(sessions) {
    const countEl = document.getElementById('iv-history-count');
    const listEl = document.getElementById('iv-history-list');
    countEl.textContent = `${sessions.length} session${sessions.length === 1 ? '' : 's'}`;

    if (!sessions.length) {
      listEl.innerHTML = '<p style="font-size:12.5px;color:var(--text-muted);">No interview sessions recorded yet.</p>';
      return;
    }

    listEl.innerHTML = sessions
      .map((s) => {
        const scoreTag =
          s.overall_score !== null && s.overall_score !== undefined
            ? `Score: <strong>${s.overall_score}/100</strong>`
            : `${s.answered_count}/${s.question_count} answered`;
        const statusBadge = s.status === 'completed' ? 'Completed' : 'In Progress';
        return `
          <div class="activity-item" style="cursor:pointer;" data-session-id="${s.id}">
            <div class="activity-dot"></div>
            <div style="flex:1;">
              <div class="activity-title">${escapeHtml(s.mode_label)} — ${escapeHtml(s.target_career || 'General')}</div>
              <div class="activity-meta">${escapeHtml(s.difficulty)} • ${scoreTag} • ${statusBadge}</div>
            </div>
          </div>`;
      })
      .join('');

    listEl.querySelectorAll('[data-session-id]').forEach((el) => {
      el.addEventListener('click', () => loadSessionById(Number(el.dataset.sessionId)));
    });
  }

  function renderQuestionEvaluation(ev) {
    const card = document.getElementById('evaluation-result-card');
    if (!ev) {
      card.style.display = 'none';
      renderRadarChart(null);
      return;
    }

    card.style.display = 'block';
    document.getElementById('eval-score-badge').textContent = `Score: ${ev.score}/100`;
    document.getElementById('eval-source-badge').textContent = ev.is_ai_evaluated ? 'Gemini AI' : 'Rule-Based Fallback';
    document.getElementById('eval-disclaimer-text').textContent = ev.evaluation_disclaimer || '';

    document.getElementById('eval-covered-chips').innerHTML = ev.covered_concepts.length
      ? ev.covered_concepts.map((c) => `<span class="skill-chip matched">${escapeHtml(c)}</span>`).join('')
      : '<span style="font-size:12px;color:var(--text-muted);">None matched directly</span>';

    document.getElementById('eval-missing-chips').innerHTML = ev.missing_concepts.length
      ? ev.missing_concepts.map((c) => `<span class="skill-chip missing">${escapeHtml(c)}</span>`).join('')
      : '<span class="badge badge-success">All key concepts addressed</span>';

    document.getElementById('eval-strengths-list').innerHTML = (ev.strengths || [])
      .map((s) => `<li>${escapeHtml(s)}</li>`)
      .join('');

    document.getElementById('eval-weaknesses-list').innerHTML = (ev.weaknesses || [])
      .map((w) => `<li>${escapeHtml(w)}</li>`)
      .join('');

    document.getElementById('eval-explanation-text').textContent = ev.correct_answer_explanation || '';
    document.getElementById('eval-suggestions-list').innerHTML = (ev.improvement_suggestions || [])
      .map((sg) => `<li>${escapeHtml(sg)}</li>`)
      .join('');

    renderRadarChart(ev.rubric_scores);
  }

  function renderActiveQuestion() {
    if (!activeSession || !activeSession.questions.length) return;
    if (currentIdx < 0) currentIdx = 0;
    if (currentIdx >= activeSession.questions.length) currentIdx = activeSession.questions.length - 1;

    const q = activeSession.questions[currentIdx];
    const total = activeSession.question_count;
    const pct = total > 0 ? Math.round((activeSession.answered_count / total) * 100) : 0;

    document.getElementById('iv-session-meta').textContent = `${activeSession.mode_label} • ${activeSession.target_career || 'General'}`;
    document.getElementById('iv-gen-source-badge').textContent =
      activeSession.generation_source === 'gemini' ? 'Gemini Generated' : 'Rule-Based Questions';
    document.getElementById('iv-progress-label').textContent =
      `Question ${currentIdx + 1} of ${total} • ${activeSession.answered_count} answered`;
    document.getElementById('iv-session-progress-bar').style.width = `${pct}%`;

    document.getElementById('q-category-badge').textContent = q.interview_category;
    document.getElementById('q-topic-badge').textContent = q.topic;
    document.getElementById('q-difficulty-badge').textContent = q.difficulty.toUpperCase();
    document.getElementById('q-prompt-text').textContent = q.question_text;

    const criteriaBox = document.getElementById('q-criteria-box');
    criteriaBox.style.display = 'none';
    document.getElementById('toggle-criteria-btn').textContent = 'Show Evaluation Criteria';
    criteriaBox.innerHTML =
      `<strong>Evaluation Criteria:</strong> ${(q.evaluation_criteria || []).map(escapeHtml).join(' • ')}` +
      `<br/><strong>Expected Concepts:</strong> ${(q.expected_concepts || []).map(escapeHtml).join(', ')}`;

    const input = document.getElementById('interview-answer-input');
    input.value = q.answer ? q.answer.answer_text : '';
    const words = input.value.trim() ? input.value.trim().split(/\s+/).length : 0;
    document.getElementById('answer-word-count').textContent = `${words} words`;

    document.getElementById('prev-question-btn').disabled = currentIdx === 0;
    document.getElementById('next-question-btn').disabled = currentIdx >= total - 1;

    renderQuestionEvaluation(q.evaluation);
  }

  function renderCompletionView(payload) {
    const session = payload.session;
    const fb = payload.feedback;

    document.getElementById('iv-empty-state').style.display = 'none';
    document.getElementById('iv-session-panel').style.display = 'none';
    document.getElementById('iv-completion-panel').style.display = 'flex';

    document.getElementById('final-score-val').textContent = `${fb.overall_score}/100`;
    document.getElementById('final-eval-source-label').textContent = fb.is_ai_evaluated
      ? 'Evaluated via Gemini AI'
      : 'Rule-Based Rubric Fallback';
    document.getElementById('final-answered-val').textContent = `${fb.answered_count} / ${fb.total_questions}`;
    document.getElementById('final-mode-label').textContent = `${session.mode_label} (${session.difficulty})`;
    document.getElementById('final-eval-note').textContent = fb.evaluation_note || '';

    document.getElementById('final-strong-chips').innerHTML = fb.strong_areas.length
      ? fb.strong_areas.map((a) => `<span class="skill-chip matched">${escapeHtml(a)}</span>`).join('')
      : '<span style="font-size:12px;color:var(--text-muted);">Continue practicing to reach >=70% topic accuracy</span>';

    const weakOrRevise = fb.suggested_topics_to_revise.length ? fb.suggested_topics_to_revise : fb.weak_areas;
    document.getElementById('final-weak-chips').innerHTML = weakOrRevise.length
      ? weakOrRevise.map((w) => `<span class="skill-chip missing">${escapeHtml(w)}</span>`).join('')
      : '<span class="badge badge-success">No weak topics flagged</span>';

    document.getElementById('final-recommendations-list').innerHTML = (fb.personalized_recommendations || [])
      .map((r) => `<li>${escapeHtml(r)}</li>`)
      .join('');

    renderTopicChart(fb.performance_by_topic || []);

    const lastEvalQ = [...session.questions].reverse().find((q) => q.evaluation);
    if (lastEvalQ) {
      renderRadarChart(lastEvalQ.evaluation.rubric_scores);
    }

    document.getElementById('final-questions-breakdown').innerHTML = session.questions
      .map((q) => {
        const ev = q.evaluation;
        if (!ev) {
          return `
            <div style="padding:14px;border:1px solid var(--border-color);border-radius:12px;background:var(--bg-subtle);">
              <div style="font-size:12px;color:var(--text-muted);">Q${q.question_index} • ${escapeHtml(q.topic)} • Skipped</div>
              <div style="font-weight:600;margin-top:4px;">${escapeHtml(q.question_text)}</div>
            </div>`;
        }
        return `
          <div style="padding:14px;border:1px solid var(--border-color);border-radius:12px;">
            <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:6px;">
              <strong style="font-size:13.5px;color:var(--primary);">Q${q.question_index}: ${escapeHtml(q.topic)}</strong>
              <span class="badge ${ev.score >= 70 ? 'badge-purple' : 'badge-navy'}">${ev.score}/100</span>
            </div>
            <p style="font-size:13px;margin:0 0 8px;">${escapeHtml(q.question_text)}</p>
            <div style="font-size:12px;color:var(--text-secondary);margin-bottom:6px;">
              <strong>Your Answer:</strong> ${escapeHtml(q.answer ? q.answer.answer_text : '')}
            </div>
            <div style="font-size:12px;color:var(--text-secondary);">
              <strong>Guide:</strong> ${escapeHtml(ev.correct_answer_explanation)}
            </div>
          </div>`;
      })
      .join('');
  }

  async function loadSessionById(sessionId) {
    try {
      clearStatusBanner();
      const session = await window.EduPathAuth.fetchInterviewSession(sessionId);
      activeSession = session;
      currentIdx = 0;

      if (session.status === 'completed') {
        const fbData = await window.EduPathAuth.fetchInterviewFeedback(sessionId);
        renderCompletionView(fbData);
      } else {
        document.getElementById('iv-empty-state').style.display = 'none';
        document.getElementById('iv-completion-panel').style.display = 'none';
        document.getElementById('iv-session-panel').style.display = 'flex';
        renderActiveQuestion();
      }
    } catch (err) {
      setStatusBanner(err.message || 'Unable to load interview session.', true);
    }
  }

  async function refreshHistory() {
    try {
      const data = await window.EduPathAuth.fetchInterviewHistory();
      renderHistory(data.sessions || []);
    } catch (err) {
      setStatusBanner(err.message || 'Unable to load interview history.', true);
    }
  }

  async function initPage() {
    if (!window.EduPathAuth || !window.EduPathAuth.getToken()) {
      window.location.href = 'login.html';
      return;
    }

    window.EduPathLayout.initLayout({
      activePage: 'interview',
      basePath: '..',
      title: 'AI Interview Preparation Assistant',
      subtitle: 'Practice Technical, HR, Resume & Career interviews with Gemini & rubric feedback',
    });

    renderRadarChart(null);

    try {
      const [statusInfo, modes, userProfile] = await Promise.all([
        window.EduPathAuth.fetchInterviewModelStatus(),
        window.EduPathAuth.fetchInterviewModes(),
        window.EduPathAuth.fetchDashboardProfile(),
      ]);

      modesConfig = modes;
      if (statusInfo) {
        document.getElementById('iv-engine-badge').textContent = statusInfo.gemini_configured
          ? 'Gemini + Fallback'
          : 'Rule-Based Engine';
      }

      const careerSelect = document.getElementById('iv-career-select');
      if (modes && modes.careers) {
        careerSelect.innerHTML = modes.careers
          .map((c) => `<option value="${c.id}">${escapeHtml(c.title)}</option>`)
          .join('');
      }
      if (userProfile) {
        window.EduPathAuth.setSession(window.EduPathAuth.getToken(), userProfile);
        window.EduPathLayout.refreshSidebarStudent(userProfile);
        if (
          userProfile.target_role_id &&
          [...careerSelect.options].some((o) => Number(o.value) === Number(userProfile.target_role_id))
        ) {
          careerSelect.value = String(userProfile.target_role_id);
        }
      }
      populateTopicDropdown();
      await refreshHistory();
    } catch (err) {
      if (err && err.status === 401) {
        window.location.href = 'login.html';
        return;
      }
      setStatusBanner(err.message || 'Failed to load interview configuration.', true);
    }
  }

  document.addEventListener('DOMContentLoaded', () => {
    initPage();

    document.getElementById('iv-mode-select').addEventListener('change', populateTopicDropdown);

    document.getElementById('interview-setup-form').addEventListener('submit', async (e) => {
      e.preventDefault();
      clearStatusBanner();
      const btn = document.getElementById('start-interview-btn');
      btn.disabled = true;
      btn.textContent = 'Generating Questions...';
      try {
        const payload = {
          interview_type: document.getElementById('iv-mode-select').value,
          focus_topic: document.getElementById('iv-topic-select').value || null,
          target_role_id: document.getElementById('iv-career-select').value || null,
          difficulty: document.getElementById('iv-difficulty-select').value,
          question_count: Number(document.getElementById('iv-count-select').value),
        };
        const session = await window.EduPathAuth.startInterviewSession(payload);
        activeSession = session;
        currentIdx = 0;

        document.getElementById('iv-empty-state').style.display = 'none';
        document.getElementById('iv-completion-panel').style.display = 'none';
        document.getElementById('iv-session-panel').style.display = 'flex';
        renderActiveQuestion();
        await refreshHistory();
        window.EduPathLayout.showToast(`Started ${session.mode_label}`);
      } catch (err) {
        setStatusBanner(err.message || 'Could not start interview session.', true);
      } finally {
        btn.disabled = false;
        btn.textContent = 'Start Interview';
      }
    });

    document.getElementById('toggle-criteria-btn').addEventListener('click', () => {
      const box = document.getElementById('q-criteria-box');
      const open = box.style.display === 'none';
      box.style.display = open ? 'block' : 'none';
      document.getElementById('toggle-criteria-btn').textContent = open
        ? 'Hide Evaluation Criteria'
        : 'Show Evaluation Criteria';
    });

    document.getElementById('interview-answer-input').addEventListener('input', (e) => {
      const words = e.target.value.trim() ? e.target.value.trim().split(/\s+/).length : 0;
      document.getElementById('answer-word-count').textContent = `${words} words`;
    });

    document.getElementById('prev-question-btn').addEventListener('click', () => {
      if (currentIdx > 0) {
        currentIdx -= 1;
        renderActiveQuestion();
      }
    });

    document.getElementById('next-question-btn').addEventListener('click', () => {
      if (activeSession && currentIdx < activeSession.questions.length - 1) {
        currentIdx += 1;
        renderActiveQuestion();
      }
    });

    document.getElementById('submit-answer-btn').addEventListener('click', async () => {
      if (!activeSession) return;
      const q = activeSession.questions[currentIdx];
      const answerText = document.getElementById('interview-answer-input').value.trim();
      const btn = document.getElementById('submit-answer-btn');

      clearStatusBanner();
      btn.disabled = true;
      btn.textContent = 'Evaluating...';
      try {
        const res = await window.EduPathAuth.submitInterviewAnswer(activeSession.id, q.id, answerText);
        activeSession.questions[currentIdx] = res.question;
        activeSession.answered_count = res.answered_count;
        activeSession.all_answered = res.all_answered;
        renderActiveQuestion();
        await refreshHistory();
        window.EduPathLayout.showToast(`Evaluated: ${res.question.evaluation.score}/100`);
      } catch (err) {
        setStatusBanner(err.message || 'Unable to submit answer.', true);
      } finally {
        btn.disabled = false;
        btn.textContent = 'Submit Answer';
      }
    });

    document.getElementById('complete-interview-btn').addEventListener('click', async () => {
      if (!activeSession) return;
      const btn = document.getElementById('complete-interview-btn');
      clearStatusBanner();
      btn.disabled = true;
      btn.textContent = 'Finalizing...';
      try {
        const result = await window.EduPathAuth.completeInterviewSession(activeSession.id);
        activeSession = result.session;
        renderCompletionView(result);
        await refreshHistory();
        window.EduPathLayout.showToast(`Interview completed: ${result.feedback.overall_score}/100`);
      } catch (err) {
        setStatusBanner(err.message || 'Could not complete interview.', true);
      } finally {
        btn.disabled = false;
        btn.textContent = 'Complete Interview';
      }
    });

    document.getElementById('new-session-btn').addEventListener('click', () => {
      document.getElementById('iv-completion-panel').style.display = 'none';
      document.getElementById('iv-session-panel').style.display = 'none';
      document.getElementById('iv-empty-state').style.display = 'block';
    });
  });
})();
