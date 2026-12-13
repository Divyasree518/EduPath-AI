/* EduPath AI - JWT Auth Client & Session Store */
(function (global) {
  const TOKEN_KEY = 'edupath_auth_token';
  const USER_KEY = 'edupath_auth_user';
  const DEFAULT_API_BASE = 'http://127.0.0.1:5000/api';

  function getApiBase() {
    try {
      const override = localStorage.getItem('edupath_api_base');
      if (override) return override.replace(/\/+$/, '');
    } catch (e) {
      // Ignore storage errors
    }
    if (global.EDUPATH_CONFIG && global.EDUPATH_CONFIG.API_BASE_URL) {
      return String(global.EDUPATH_CONFIG.API_BASE_URL).replace(/\/+$/, '');
    }
    if (global.location && global.location.protocol.startsWith('http')) {
      const host = global.location.hostname || '';
      const isLocal = host === 'localhost' || host === '127.0.0.1';
      if (!isLocal || global.location.port === '5000') {
        return `${global.location.origin}/api`;
      }
    }
    return DEFAULT_API_BASE;
  }

  function getToken() {
    try {
      return localStorage.getItem(TOKEN_KEY) || '';
    } catch (e) {
      return '';
    }
  }

  function getStoredUser() {
    try {
      const raw = localStorage.getItem(USER_KEY);
      return raw ? JSON.parse(raw) : null;
    } catch (e) {
      return null;
    }
  }

  function setSession(token, user) {
    try {
      if (token) localStorage.setItem(TOKEN_KEY, token);
      if (user) localStorage.setItem(USER_KEY, JSON.stringify(user));
    } catch (e) {
      // Ignore storage errors
    }
    syncUserIntoDemoStore(user);
  }

  function clearSession() {
    try {
      localStorage.removeItem(TOKEN_KEY);
      localStorage.removeItem(USER_KEY);
    } catch (e) {
      // Ignore storage errors
    }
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

  function syncUserIntoDemoStore(user) {
    if (!user || !global.EduPathStore) return;
    const state = global.EduPathStore.loadState();
    state.student.name = user.full_name || state.student.name;
    state.student.initials = computeInitials(state.student.name);
    if (user.degree) state.student.degree = user.degree;
    if (user.semester) state.student.semester = user.semester;
    if (typeof user.cgpa === 'number' && user.cgpa > 0) state.student.cgpa = user.cgpa;
    if (user.target_role) state.student.targetRole = user.target_role;
    global.EduPathStore.saveState(state);
  }

  async function apiRequest(path, options = {}) {
    const token = getToken();
    const headers = Object.assign({ 'Content-Type': 'application/json' }, options.headers || {});
    if (token) {
      headers.Authorization = `Bearer ${token}`;
    }

    let response;
    try {
      response = await fetch(`${getApiBase()}${path}`, {
        method: options.method || 'GET',
        headers,
        body: options.body ? JSON.stringify(options.body) : undefined,
      });
    } catch (networkErr) {
      throw new Error('Unable to reach the EduPath AI backend server. Ensure Flask is running on http://127.0.0.1:5000.');
    }

    let payload = null;
    try {
      payload = await response.json();
    } catch (parseErr) {
      payload = null;
    }

    if (!response.ok || (payload && payload.success === false)) {
      if (response.status === 401 && path !== '/auth/login') {
        clearSession();
      }
      const errMsg =
        (payload && payload.error && payload.error.message) ||
        (payload && payload.message) ||
        `Request failed with status ${response.status}`;
      const err = new Error(errMsg);
      err.status = response.status;
      err.code = payload && payload.error ? payload.error.code : 'API_ERROR';
      throw err;
    }

    return payload;
  }

  async function register(formData) {
    const res = await apiRequest('/auth/register', {
      method: 'POST',
      body: formData,
    });
    if (res && res.data && res.data.token) {
      setSession(res.data.token, res.data.user);
    }
    return res.data;
  }

  async function login(formData) {
    const res = await apiRequest('/auth/login', {
      method: 'POST',
      body: formData,
    });
    if (res && res.data && res.data.token) {
      setSession(res.data.token, res.data.user);
    }
    return res.data;
  }

  async function fetchCurrentUser() {
    if (!getToken()) return null;
    const res = await apiRequest('/auth/me');
    if (res && res.data && res.data.user) {
      setSession(getToken(), res.data.user);
      return res.data.user;
    }
    return null;
  }

  async function fetchDashboardOverview() {
    if (!getToken()) return null;
    const res = await apiRequest('/dashboard/overview');
    return res ? res.data : null;
  }

  async function fetchDashboardProfile() {
    if (!getToken()) return null;
    const res = await apiRequest('/dashboard/profile');
    return res && res.data ? res.data.user : null;
  }

  async function updateDashboardProfile(formData) {
    const res = await apiRequest('/dashboard/profile', {
      method: 'PUT',
      body: formData,
    });
    if (res && res.data && res.data.user) {
      setSession(getToken(), res.data.user);
      return res.data.user;
    }
    return null;
  }

  async function fetchDashboardActivity() {
    if (!getToken()) return [];
    const res = await apiRequest('/dashboard/activity');
    return res && res.data ? res.data.activities : [];
  }

  async function fetchDashboardProgress() {
    if (!getToken()) return null;
    const res = await apiRequest('/dashboard/progress');
    return res ? res.data : null;
  }

  function uploadResumeFile(file, targetRole, onProgress) {
    return new Promise((resolve, reject) => {
      const token = getToken();
      if (!token) {
        reject(new Error('Please sign in to upload your resume.'));
        return;
      }

      const formData = new FormData();
      formData.append('file', file);
      if (targetRole) formData.append('target_role', targetRole);

      const xhr = new XMLHttpRequest();
      xhr.open('POST', `${getApiBase()}/resume/upload`);
      xhr.setRequestHeader('Authorization', `Bearer ${token}`);

      xhr.upload.addEventListener('progress', (ev) => {
        if (ev.lengthComputable && typeof onProgress === 'function') {
          onProgress(Math.round((ev.loaded / ev.total) * 100));
        }
      });

      xhr.addEventListener('load', () => {
        let payload = null;
        try {
          payload = JSON.parse(xhr.responseText);
        } catch (e) {
          payload = null;
        }
        if (xhr.status >= 200 && xhr.status < 300 && payload && payload.success) {
          resolve(payload.data);
          return;
        }
        if (xhr.status === 401) clearSession();
        const msg =
          (payload && payload.error && payload.error.message) ||
          (payload && payload.message) ||
          `Upload failed (status ${xhr.status})`;
        const err = new Error(msg);
        err.status = xhr.status;
        reject(err);
      });

      xhr.addEventListener('error', () => {
        reject(new Error('Network error while uploading resume. Ensure Flask is running on http://127.0.0.1:5000.'));
      });

      xhr.send(formData);
    });
  }

  async function analyzeResumeRecord(resumeId, targetRole) {
    const res = await apiRequest('/resume/analyze', {
      method: 'POST',
      body: { resume_id: resumeId, target_role: targetRole },
    });
    return res ? res.data : null;
  }

  async function fetchResumeHistory() {
    const res = await apiRequest('/resume/history');
    return res && res.data ? res.data.resumes : [];
  }

  async function fetchResumeDetail(resumeId) {
    const res = await apiRequest(`/resume/${resumeId}`);
    return res ? res.data : null;
  }

  async function deleteResumeRecord(resumeId) {
    const res = await apiRequest(`/resume/${resumeId}`, { method: 'DELETE' });
    return res ? res.data : null;
  }

  async function fetchCareerModelStatus() {
    const res = await apiRequest('/career/model-status');
    return res ? res.data : null;
  }

  async function fetchCareerRoles() {
    const res = await apiRequest('/career/roles');
    return res && res.data ? res.data.roles : [];
  }

  async function fetchCareerRecommendations() {
    const res = await apiRequest('/career/recommendations');
    return res ? res.data : null;
  }

  async function refreshCareerRecommendations(payload) {
    const res = await apiRequest('/career/recommendations', {
      method: 'POST',
      body: payload || {},
    });
    return res ? res.data : null;
  }

  async function fetchPerformanceModelStatus() {
    const res = await apiRequest('/performance/model-status');
    return res ? res.data : null;
  }

  async function predictPerformance(payload) {
    const res = await apiRequest('/performance/predict', {
      method: 'POST',
      body: payload,
    });
    return res ? res.data : null;
  }

  async function fetchPerformanceHistory() {
    const res = await apiRequest('/performance/history');
    return res && res.data ? res.data.predictions : [];
  }

  async function fetchPerformanceDetail(predictionId) {
    const res = await apiRequest(`/performance/${predictionId}`);
    return res ? res.data : null;
  }

  async function fetchSkillGapCareers() {
    const res = await apiRequest('/skill-gap/careers');
    return res && res.data ? res.data.careers : [];
  }

  async function fetchStudentSkills() {
    const res = await apiRequest('/skill-gap/skills');
    return res ? res.data : null;
  }

  async function addStudentSkill(payload) {
    const res = await apiRequest('/skill-gap/skills', { method: 'POST', body: payload });
    return res && res.data ? res.data.skill : null;
  }

  async function updateStudentSkill(skillId, payload) {
    const res = await apiRequest(`/skill-gap/skills/${skillId}`, { method: 'PUT', body: payload });
    return res && res.data ? res.data.skill : null;
  }

  async function deleteStudentSkill(skillId) {
    const res = await apiRequest(`/skill-gap/skills/${skillId}`, { method: 'DELETE' });
    return res ? res.data : null;
  }

  async function analyzeSkillGap(roleId) {
    const res = await apiRequest('/skill-gap/analyze', { method: 'POST', body: { role_id: roleId } });
    return res ? res.data : null;
  }

  async function fetchSkillGapHistory() {
    const res = await apiRequest('/skill-gap/history');
    return res && res.data ? res.data.analyses : [];
  }

  async function fetchSkillGapDetail(analysisId) {
    const res = await apiRequest(`/skill-gap/${analysisId}`);
    return res ? res.data : null;
  }

  async function pushSkillGapsToRoadmap(analysisId) {
    const res = await apiRequest('/skill-gap/push-to-roadmap', {
      method: 'POST',
      body: { analysis_id: analysisId },
    });
    return res ? res.data : null;
  }

  async function fetchRoadmapModelStatus() {
    const res = await apiRequest('/roadmap/model-status');
    return res ? res.data : null;
  }

  async function generateRoadmap(payload) {
    const res = await apiRequest('/roadmap/generate', { method: 'POST', body: payload });
    return res ? res.data : null;
  }

  async function fetchCurrentRoadmap() {
    const res = await apiRequest('/roadmap/current');
    return res ? res.data : null;
  }

  async function fetchRoadmapHistory() {
    const res = await apiRequest('/roadmap/history');
    return res && res.data ? res.data.roadmaps : [];
  }

  async function fetchRoadmapDetail(roadmapId) {
    const res = await apiRequest(`/roadmap/${roadmapId}`);
    return res ? res.data : null;
  }

  async function updateRoadmapTaskStatus(roadmapId, taskId, status) {
    const res = await apiRequest(`/roadmap/${roadmapId}/tasks/${taskId}`, {
      method: 'PUT',
      body: { status },
    });
    return res ? res.data : null;
  }

  async function addOrUpdateRoadmapMilestone(roadmapId, payload) {
    const res = await apiRequest(`/roadmap/${roadmapId}/milestones`, {
      method: 'POST',
      body: payload,
    });
    return res ? res.data : null;
  }

  async function fetchInterviewModelStatus() {
    const res = await apiRequest('/interview/model-status', { auth: false });
    return res ? res.data : null;
  }

  async function fetchInterviewModes() {
    const res = await apiRequest('/interview/modes', { auth: false });
    return res ? res.data : null;
  }

  async function startInterviewSession(payload) {
    const res = await apiRequest('/interview/start', {
      method: 'POST',
      body: payload,
    });
    return res ? res.data : null;
  }

  async function fetchInterviewHistory() {
    const res = await apiRequest('/interview/history');
    return res ? res.data : { sessions: [], total: 0 };
  }

  async function fetchInterviewSession(sessionId) {
    const res = await apiRequest(`/interview/${sessionId}`);
    return res ? res.data : null;
  }

  async function submitInterviewAnswer(sessionId, questionId, answerText) {
    const res = await apiRequest(`/interview/${sessionId}/answer`, {
      method: 'POST',
      body: { question_id: questionId, answer_text: answerText },
    });
    return res ? res.data : null;
  }

  async function completeInterviewSession(sessionId) {
    const res = await apiRequest(`/interview/${sessionId}/complete`, {
      method: 'POST',
    });
    return res ? res.data : null;
  }

  async function fetchInterviewFeedback(sessionId) {
    const res = await apiRequest(`/interview/${sessionId}/feedback`);
    return res ? res.data : null;
  }

  async function logout(redirectUrl) {
    const token = getToken();
    if (token) {
      try {
        await apiRequest('/auth/logout', { method: 'POST' });
      } catch (e) {
        // Always clear local session even if server token already expired
      }
    }
    clearSession();
    if (redirectUrl) {
      global.location.href = redirectUrl;
    }
  }

  global.EduPathAuth = {
    getApiBase,
    getToken,
    getStoredUser,
    setSession,
    clearSession,
    register,
    login,
    fetchCurrentUser,
    fetchDashboardOverview,
    fetchDashboardProfile,
    updateDashboardProfile,
    fetchDashboardActivity,
    fetchDashboardProgress,
    uploadResumeFile,
    analyzeResumeRecord,
    fetchResumeHistory,
    fetchResumeDetail,
    deleteResumeRecord,
    fetchCareerModelStatus,
    fetchCareerRoles,
    fetchCareerRecommendations,
    refreshCareerRecommendations,
    fetchPerformanceModelStatus,
    predictPerformance,
    fetchPerformanceHistory,
    fetchPerformanceDetail,
    fetchSkillGapCareers,
    fetchStudentSkills,
    addStudentSkill,
    updateStudentSkill,
    deleteStudentSkill,
    analyzeSkillGap,
    fetchSkillGapHistory,
    fetchSkillGapDetail,
    pushSkillGapsToRoadmap,
    fetchRoadmapModelStatus,
    generateRoadmap,
    fetchCurrentRoadmap,
    fetchRoadmapHistory,
    fetchRoadmapDetail,
    updateRoadmapTaskStatus,
    addOrUpdateRoadmapMilestone,
    fetchInterviewModelStatus,
    fetchInterviewModes,
    startInterviewSession,
    fetchInterviewHistory,
    fetchInterviewSession,
    submitInterviewAnswer,
    completeInterviewSession,
    fetchInterviewFeedback,
    logout,
    syncUserIntoDemoStore,
  };
})(window);
