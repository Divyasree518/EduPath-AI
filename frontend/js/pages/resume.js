/* EduPath AI - MySQL & NLP-Backed AI Resume Analyzer Controller */
(function () {
  const MAX_BYTES = 5 * 1024 * 1024;
  const ALLOWED_EXT = ['.pdf', '.docx'];

  let selectedFile = null;
  let activeResumeId = null;

  function escapeHtml(val) {
    return String(val ?? '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  function showValidationError(msg) {
    const el = document.getElementById('file-validation-error');
    if (!msg) {
      el.style.display = 'none';
      el.textContent = '';
      return;
    }
    el.style.display = 'block';
    el.textContent = msg;
  }

  function setStatusBanner(mode, msg) {
    const banner = document.getElementById('resume-status-banner');
    const txt = document.getElementById('resume-status-text');
    if (mode === 'hidden') {
      banner.style.display = 'none';
      return;
    }
    banner.style.display = 'flex';
    banner.className = `status-banner ${mode}`;
    txt.textContent = msg;
  }

  function setUploadProgress(visible, pct, label) {
    const wrap = document.getElementById('upload-progress-wrap');
    wrap.style.display = visible ? 'block' : 'none';
    if (visible) {
      document.getElementById('upload-progress-pct').textContent = `${pct}%`;
      document.getElementById('upload-progress-bar').style.width = `${pct}%`;
      if (label) document.getElementById('upload-progress-label').textContent = label;
    }
  }

  function validateClientFile(file) {
    if (!file) return 'Please choose a PDF or DOCX resume file.';
    const lowerName = (file.name || '').toLowerCase();
    const validExt = ALLOWED_EXT.some((ext) => lowerName.endsWith(ext));
    if (!validExt) {
      return 'Unsupported file type. Only PDF (.pdf) and Word (.docx) resumes are allowed.';
    }
    if (file.size <= 0) {
      return 'The selected file is empty (0 bytes).';
    }
    if (file.size > MAX_BYTES) {
      return 'File exceeds the maximum allowed size of 5 MB.';
    }
    return null;
  }

  function handleSelectedFile(file) {
    showValidationError(null);
    const errMsg = validateClientFile(file);
    if (errMsg) {
      selectedFile = null;
      document.getElementById('resume-file-name').textContent = 'Accepted: .PDF, .DOCX • Max 5 MB';
      document.getElementById('analyze-resume-btn').disabled = !activeResumeId;
      showValidationError(errMsg);
      return;
    }

    selectedFile = file;
    const kb = Math.max(1, Math.round(file.size / 1024));
    document.getElementById('resume-file-name').textContent = `Selected: ${file.name} (${kb} KB)`;
    document.getElementById('analyze-resume-btn').disabled = false;
  }

  function renderBulletList(elementId, items, emptyText) {
    const el = document.getElementById(elementId);
    if (!items || items.length === 0) {
      el.innerHTML = `<li style="color:var(--text-muted);list-style:none;margin-left:-18px;">${escapeHtml(emptyText)}</li>`;
      return;
    }
    el.innerHTML = items.map((item) => `<li>${escapeHtml(item)}</li>`).join('');
  }

  function renderAnalysisDetail(detail) {
    if (!detail || !detail.analysis) {
      document.getElementById('resume-empty-results').style.display = 'block';
      document.getElementById('resume-results-panel').style.display = 'none';
      return;
    }

    document.getElementById('resume-empty-results').style.display = 'none';
    document.getElementById('resume-results-panel').style.display = 'flex';

    const analysis = detail.analysis;
    const extracted = analysis.extracted || {};
    const scoring = analysis.scoring || {};
    const aiFeedback = analysis.ai_feedback || {};

    const overallScore = scoring.overall_score ?? detail.ats_score ?? 0;
    const targetRole = detail.target_role || analysis.target_role || 'Target Role';

    document.getElementById('ats-target-label').textContent = `Target: ${targetRole}`;
    document.getElementById('ats-score-display').textContent = Math.round(overallScore);
    document.getElementById('res-meta-filename').textContent = detail.file_name || '--';
    document.getElementById('res-meta-words').textContent = `${extracted.word_count ?? 0} words`;
    document.getElementById('metric-count-val').textContent = `${scoring.quantified_metrics_count ?? 0} found`;
    document.getElementById('tfidf-fit-val').textContent = `${extracted.role_similarity_pct ?? 0}%`;

    const sourceBadge = document.getElementById('feedback-source-badge');
    sourceBadge.textContent = aiFeedback.gemini_used ? 'Gemini AI Feedback' : 'Rule-Based Feedback';
    sourceBadge.className = `badge ${aiFeedback.gemini_used ? 'badge-purple' : 'badge-navy'}`;

    const gradeBadge = document.getElementById('ats-grade-badge');
    if (overallScore >= 80) {
      gradeBadge.textContent = 'Strong Resume';
      gradeBadge.className = 'badge badge-success';
    } else if (overallScore >= 60) {
      gradeBadge.textContent = 'Competitive';
      gradeBadge.className = 'badge badge-purple';
    } else {
      gradeBadge.textContent = 'Needs Improvement';
      gradeBadge.className = 'badge badge-warning';
    }

    window.EduPathCharts.createOrReplace('resumeAtsGauge', {
      type: 'doughnut',
      data: {
        labels: ['Score', 'Remaining'],
        datasets: [
          {
            data: [overallScore, Math.max(0, 100 - overallScore)],
            backgroundColor: [window.EduPathCharts.PALETTE.purple, '#e2e8f0'],
            borderWidth: 0,
            borderRadius: 6
          }
        ]
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        cutout: '76%',
        plugins: { legend: { display: false }, tooltip: { enabled: false } }
      }
    });

    const secScores = scoring.section_scores || {};
    const secEntries = [
      { label: 'Skills', val: secScores.skills_relevance },
      { label: 'Projects', val: secScores.projects },
      { label: 'Experience', val: secScores.experience },
      { label: 'Education', val: secScores.education },
      { label: 'Certifications', val: secScores.certifications },
      { label: 'Structure', val: secScores.structure }
    ];

    window.EduPathCharts.createOrReplace('resumeSectionChart', {
      type: 'bar',
      data: {
        labels: secEntries.map((s) => `${s.label} (/${s.val ? s.val.max : 0})`),
        datasets: [
          {
            label: 'Section %',
            data: secEntries.map((s) => (s.val && s.val.max ? Math.round((s.val.score / s.val.max) * 100) : 0)),
            backgroundColor: window.EduPathCharts.PALETTE.navy,
            borderRadius: 6
          }
        ]
      },
      options: {
        indexAxis: 'y',
        responsive: true,
        maintainAspectRatio: false,
        scales: { x: { min: 0, max: 100 }, y: { grid: { display: false } } },
        plugins: { legend: { display: false } }
      }
    });

    // Extracted Entities
    document.getElementById('ext-name').textContent = extracted.full_name || 'Not detected';
    document.getElementById('ext-email').textContent = extracted.email || 'Not detected';
    document.getElementById('ext-phone').textContent = extracted.phone || 'Not detected';

    renderBulletList('ext-education-list', extracted.education, 'No education entries detected.');
    renderBulletList('ext-certifications-list', extracted.certifications, 'No certifications detected.');
    renderBulletList('ext-projects-list', extracted.projects, 'No projects section detected.');
    renderBulletList('ext-experience-list', extracted.work_experience, 'No work experience section detected.');

    // Categorized Skills
    const allSkills = extracted.technical_skills || [];
    document.getElementById('detected-count-badge').textContent = `${allSkills.length} found`;

    const groups = [
      { title: 'Programming Languages', list: extracted.programming_languages || [] },
      { title: 'Frameworks & Libraries', list: extracted.frameworks || [] },
      { title: 'Databases', list: extracted.databases || [] },
      {
        title: 'Tools & Core Domains',
        list: allSkills.filter(
          (s) =>
            !(extracted.programming_languages || []).includes(s) &&
            !(extracted.frameworks || []).includes(s) &&
            !(extracted.databases || []).includes(s)
        )
      }
    ];

    document.getElementById('categorized-skills-container').innerHTML = groups
      .map(
        (g) => `
        <div>
          <div style="font-size:11.5px;font-weight:700;color:var(--text-secondary);margin-bottom:5px;">${g.title}</div>
          <div class="skill-chip-list">
            ${
              g.list.length > 0
                ? g.list.map((sk) => `<span class="skill-chip matched">${escapeHtml(sk)}</span>`).join('')
                : '<span style="font-size:12px;color:var(--text-muted);">None detected</span>'
            }
          </div>
        </div>`
      )
      .join('');

    // Missing Skills & Missing Sections
    const missingSkills = scoring.missing_target_skills || detail.missing_skills || [];
    const missingSections = scoring.missing_sections || [];
    document.getElementById('missing-count-badge').textContent = `${missingSkills.length} missing`;

    document.getElementById('missing-keywords-list').innerHTML =
      missingSkills.length > 0
        ? missingSkills.map((s) => `<span class="skill-chip missing">+ ${escapeHtml(s)}</span>`).join('')
        : '<span class="badge badge-success">All target role skills matched!</span>';

    document.getElementById('missing-sections-list').innerHTML =
      missingSections.length > 0
        ? missingSections.map((s) => `<span class="skill-chip missing">${escapeHtml(s)}</span>`).join('')
        : '<span class="badge badge-success">All essential sections present!</span>';

    // Strengths & Weaknesses
    renderBulletList('resume-strengths-list', scoring.strengths, 'No notable strengths recorded.');
    renderBulletList('resume-weaknesses-list', scoring.weaknesses, 'No major weaknesses flagged.');

    // Recommendations & Summary
    const summaryBox = document.getElementById('professional-summary-box');
    summaryBox.innerHTML = `<strong>Suggested Professional Summary:</strong> ${escapeHtml(
      aiFeedback.professional_summary_improvement || 'Tailor your top summary to highlight measurable outcomes.'
    )}`;

    const combinedRecs = [
      ...(aiFeedback.personalized_suggestions || []).map((t) => ({ category: 'Personalized Advice', text: t })),
      ...(aiFeedback.missing_skill_recommendations || []).map((t) => ({ category: 'Skill Addition', text: t })),
      ...(aiFeedback.project_description_improvements || []).map((t) => ({ category: 'Project Impact', text: t })),
      ...(aiFeedback.ats_recommendations || []).map((t) => ({ category: 'ATS Optimization', text: t }))
    ];

    document.getElementById('resume-suggestions-list').innerHTML = combinedRecs
      .map(
        (rec) => `
        <div class="activity-item">
          <div class="activity-dot"></div>
          <div>
            <div class="activity-title">${escapeHtml(rec.category)}</div>
            <div class="activity-meta">${escapeHtml(rec.text)}</div>
          </div>
        </div>`
      )
      .join('');
  }

  async function refreshHistory(selectNewest) {
    try {
      const items = await window.EduPathAuth.fetchResumeHistory();
      document.getElementById('history-count-badge').textContent = `${items.length} file${items.length === 1 ? '' : 's'}`;
      const mount = document.getElementById('resume-history-list');

      if (!items.length) {
        mount.innerHTML =
          '<div style="font-size:12.5px;color:var(--text-muted);text-align:center;padding:12px;">No resumes uploaded yet.</div>';
        return;
      }

      mount.innerHTML = items
        .map((item) => {
          const scoreLabel = item.ats_score !== null ? `${Math.round(item.ats_score)}/100` : 'Unanalyzed';
          const dateLabel = item.created_at ? new Date(item.created_at).toLocaleDateString() : '';
          return `
            <div class="activity-item" style="justify-content:space-between;align-items:center;">
              <div style="min-width:0;flex:1;">
                <div class="activity-title" style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap;">${escapeHtml(item.file_name)}</div>
                <div class="activity-meta">${escapeHtml(scoreLabel)} • ${escapeHtml(item.target_role || 'General')} • ${escapeHtml(dateLabel)}</div>
              </div>
              <div style="display:flex;gap:6px;flex-shrink:0;">
                <button type="button" class="btn btn-secondary btn-sm view-resume-btn" data-id="${item.id}">View</button>
                <button type="button" class="btn btn-secondary btn-sm delete-resume-btn" data-id="${item.id}" style="color:var(--danger);">Delete</button>
              </div>
            </div>`;
        })
        .join('');

      if (selectNewest && items[0]) {
        await loadResumeById(items[0].id);
      }
    } catch (err) {
      if (err && err.status === 401) {
        window.location.href = 'login.html';
        return;
      }
      setStatusBanner('error', err.message || 'Failed to load resume history.');
    }
  }

  async function loadResumeById(resumeId) {
    try {
      const detail = await window.EduPathAuth.fetchResumeDetail(resumeId);
      activeResumeId = detail.id;
      document.getElementById('analyze-resume-btn').disabled = false;
      renderAnalysisDetail(detail);
    } catch (err) {
      window.EduPathLayout.showToast(err.message || 'Unable to load resume details');
    }
  }

  async function runUploadAndAnalyze() {
    const analyzeBtn = document.getElementById('analyze-resume-btn');
    const targetRole = document.getElementById('resume-role-select').value;

    showValidationError(null);
    analyzeBtn.disabled = true;
    analyzeBtn.textContent = 'Analyzing...';

    try {
      let resumeIdToAnalyze = activeResumeId;

      if (selectedFile) {
        setUploadProgress(true, 10, 'Uploading resume securely...');
        const uploaded = await window.EduPathAuth.uploadResumeFile(selectedFile, targetRole, (pct) => {
          setUploadProgress(true, pct, pct < 100 ? 'Uploading file...' : 'Extracting text...');
        });
        resumeIdToAnalyze = uploaded.resume_id;
        activeResumeId = resumeIdToAnalyze;
        selectedFile = null;
      }

      if (!resumeIdToAnalyze) {
        showValidationError('Please select a PDF or DOCX resume to analyze.');
        return;
      }

      setStatusBanner('loading', 'Running spaCy NLP extraction, scoring rubric & AI feedback...');
      const analyzed = await window.EduPathAuth.analyzeResumeRecord(resumeIdToAnalyze, targetRole);
      renderAnalysisDetail(analyzed);
      setStatusBanner('hidden', '');
      setUploadProgress(false, 0, '');
      window.EduPathLayout.showToast(`Resume scored ${Math.round(analyzed.ats_score)}/100 and saved to MySQL`);
      await refreshHistory(false);
    } catch (err) {
      setUploadProgress(false, 0, '');
      setStatusBanner('error', err.message || 'Resume analysis failed.');
      showValidationError(err.message || 'Resume analysis failed.');
    } finally {
      analyzeBtn.disabled = !selectedFile && !activeResumeId;
      analyzeBtn.textContent = 'Analyze Resume';
    }
  }

  document.addEventListener('DOMContentLoaded', () => {
    if (!window.EduPathAuth || !window.EduPathAuth.getToken()) {
      window.location.href = 'login.html';
      return;
    }

    window.EduPathLayout.initLayout({
      activePage: 'resume',
      basePath: '..',
      title: 'AI Resume Analyzer',
      subtitle: 'Secure PDF/DOCX upload, spaCy NLP entity extraction, transparent scoring & AI feedback'
    });

    const user = window.EduPathAuth.getStoredUser();
    if (user && user.target_role) {
      const roleSel = document.getElementById('resume-role-select');
      if ([...roleSel.options].some((o) => o.value === user.target_role)) {
        roleSel.value = user.target_role;
      }
    }

    const dropzone = document.getElementById('resume-dropzone');
    const fileInput = document.getElementById('resume-file-input');
    const browseBtn = document.getElementById('browse-resume-btn');

    browseBtn.addEventListener('click', (e) => {
      e.stopPropagation();
      fileInput.click();
    });
    dropzone.addEventListener('click', () => fileInput.click());
    dropzone.addEventListener('keydown', (e) => {
      if (e.key === 'Enter' || e.key === ' ') fileInput.click();
    });
    dropzone.addEventListener('dragover', (e) => {
      e.preventDefault();
      dropzone.classList.add('dragover');
    });
    dropzone.addEventListener('dragleave', () => dropzone.classList.remove('dragover'));
    dropzone.addEventListener('drop', (e) => {
      e.preventDefault();
      dropzone.classList.remove('dragover');
      handleSelectedFile(e.dataTransfer.files[0]);
    });
    fileInput.addEventListener('change', (e) => handleSelectedFile(e.target.files[0]));

    document.getElementById('analyze-resume-btn').addEventListener('click', runUploadAndAnalyze);

    document.getElementById('resume-history-list').addEventListener('click', async (e) => {
      const viewBtn = e.target.closest('.view-resume-btn');
      if (viewBtn) {
        await loadResumeById(Number(viewBtn.dataset.id));
        return;
      }

      const delBtn = e.target.closest('.delete-resume-btn');
      if (delBtn) {
        const id = Number(delBtn.dataset.id);
        try {
          await window.EduPathAuth.deleteResumeRecord(id);
          if (activeResumeId === id) {
            activeResumeId = null;
            renderAnalysisDetail(null);
          }
          window.EduPathLayout.showToast('Resume deleted');
          await refreshHistory(false);
        } catch (err) {
          window.EduPathLayout.showToast(err.message || 'Unable to delete resume');
        }
      }
    });

    refreshHistory(true);
  });
})();
