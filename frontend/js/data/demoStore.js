/* EduPath AI - Shared Demo State & Career Intelligence Catalog */
(function (global) {
  const STORAGE_KEY = 'edupath_ai_demo_state_v1';

  const ROLE_CATALOG = {
    'Machine Learning Engineer': {
      title: 'Machine Learning Engineer',
      matchBase: 92,
      salary: '$118k – $155k',
      demand: 'High (+34% YoY)',
      summary: 'Strong Python, Scikit-learn, and TensorFlow foundation with solid math aptitude.',
      requiredSkills: {
        Python: 90,
        'Scikit-learn': 85,
        'Deep Learning': 80,
        SQL: 75,
        MLOps: 75,
        'Data Structures': 80,
        'System Design': 72
      }
    },
    'Data Scientist': {
      title: 'Data Scientist',
      matchBase: 87,
      salary: '$110k – $145k',
      demand: 'High (+28% YoY)',
      summary: 'Excellent statistical analysis, Pandas/NumPy workflow, and visualization strengths.',
      requiredSkills: {
        Python: 85,
        'Scikit-learn': 82,
        'Deep Learning': 68,
        SQL: 88,
        MLOps: 60,
        'Data Structures': 70,
        'System Design': 62
      }
    },
    'Full Stack AI Developer': {
      title: 'Full Stack AI Developer',
      matchBase: 84,
      salary: '$105k – $142k',
      demand: 'Very High (+41% YoY)',
      summary: 'Ideal blend of web engineering, LLM API integration, and rapid product prototyping.',
      requiredSkills: {
        Python: 82,
        'Scikit-learn': 70,
        'Deep Learning': 65,
        SQL: 80,
        MLOps: 72,
        'Data Structures': 85,
        'System Design': 82
      }
    },
    'MLOps Engineer': {
      title: 'MLOps Engineer',
      matchBase: 79,
      salary: '$122k – $160k',
      demand: 'High (+38% YoY)',
      summary: 'Focuses on CI/CD for models, Docker/Kubernetes serving, and drift monitoring.',
      requiredSkills: {
        Python: 84,
        'Scikit-learn': 74,
        'Deep Learning': 70,
        SQL: 78,
        MLOps: 92,
        'Data Structures': 76,
        'System Design': 88
      }
    }
  };

  function getDefaultState() {
    return {
      student: {
        name: 'Aarav Sharma',
        initials: 'AS',
        degree: 'B.Tech Computer Science & AI',
        semester: 'Semester 6',
        university: 'National Institute of Technology',
        cgpa: 8.64,
        targetRole: 'Machine Learning Engineer',
        skills: {
          Python: 88,
          'Scikit-learn': 82,
          'Deep Learning': 64,
          SQL: 76,
          MLOps: 48,
          'Data Structures': 78,
          'System Design': 58
        },
        academicHistory: [
          { sem: 'Sem 1', gpa: 8.1, core: 79 },
          { sem: 'Sem 2', gpa: 8.25, core: 82 },
          { sem: 'Sem 3', gpa: 8.4, core: 84 },
          { sem: 'Sem 4', gpa: 8.52, core: 86 },
          { sem: 'Sem 5', gpa: 8.64, core: 88 },
          { sem: 'Sem 6 (Est)', gpa: 8.81, core: 90, predicted: true },
          { sem: 'Sem 7 (Proj)', gpa: 8.92, core: 92, predicted: true }
        ]
      },
      scores: {
        resumeATS: 84,
        interviewReadiness: 76,
        academicTrend: 88
      },
      roadmapTasks: [
        {
          id: 'rm-1',
          phase: 'Phase 1: Core Foundations',
          title: 'Master Feature Engineering & Cross-Validation Pipelines',
          topic: 'Scikit-learn',
          hours: 6,
          priority: 'High',
          completed: true,
          resource: 'Build an end-to-end ColumnTransformer + Pipeline notebook on Kaggle tabular data.'
        },
        {
          id: 'rm-2',
          phase: 'Phase 1: Core Foundations',
          title: 'Advanced SQL Window Functions & Query Optimization',
          topic: 'SQL',
          hours: 5,
          priority: 'Medium',
          completed: true,
          resource: 'Solve 15 analytical SQL challenges using RANK, LAG, and CTE optimization.'
        },
        {
          id: 'rm-3',
          phase: 'Phase 2: Deep Learning & NLP',
          title: 'Transformer Embeddings & spaCy Custom NER Pipelines',
          topic: 'Deep Learning',
          hours: 10,
          priority: 'High',
          completed: false,
          resource: 'Fine-tune a lightweight sentence embedding matcher for resume-to-role scoring.'
        },
        {
          id: 'rm-4',
          phase: 'Phase 2: Deep Learning & NLP',
          title: 'PyTorch Training Loops, Regularization & Hyperparameter Tuning',
          topic: 'Deep Learning',
          hours: 12,
          priority: 'High',
          completed: false,
          resource: 'Implement early stopping, learning-rate schedulers, and Optuna tuning.'
        },
        {
          id: 'rm-5',
          phase: 'Phase 3: MLOps & Production',
          title: 'Containerize Flask ML Inference API with Docker',
          topic: 'MLOps',
          hours: 8,
          priority: 'High',
          completed: false,
          resource: 'Package a Scikit-learn model behind a REST endpoint with health checks.'
        },
        {
          id: 'rm-6',
          phase: 'Phase 3: MLOps & Production',
          title: 'Model Versioning & Experiment Tracking with MLflow',
          topic: 'MLOps',
          hours: 6,
          priority: 'Medium',
          completed: false,
          resource: 'Log parameters, ROC-AUC metrics, and model artifacts across 5 training runs.'
        },
        {
          id: 'rm-7',
          phase: 'Phase 4: System Design & Interviews',
          title: 'ML System Design: Recommendation & Ranking Architecture',
          topic: 'System Design',
          hours: 7,
          priority: 'Medium',
          completed: false,
          resource: 'Design a two-stage candidate generation and re-ranking pipeline.'
        }
      ],
      interviewHistory: [
        {
          id: 'int-1',
          question: 'Explain bias-variance tradeoff and how regularization helps.',
          role: 'Machine Learning Engineer',
          score: 84,
          date: 'Yesterday'
        },
        {
          id: 'int-2',
          question: 'How would you handle severe class imbalance in fraud detection?',
          role: 'Data Scientist',
          score: 79,
          date: '3 days ago'
        }
      ],
      activities: [
        {
          id: 'act-1',
          title: 'Resume scanned for Machine Learning Engineer',
          meta: 'ATS Score: 84/100 • 2 hours ago',
          type: 'resume'
        },
        {
          id: 'act-2',
          title: 'Completed "Advanced SQL Window Functions"',
          meta: 'Learning Roadmap • Yesterday',
          type: 'roadmap'
        },
        {
          id: 'act-3',
          title: 'Mock Interview: Bias-Variance Tradeoff',
          meta: 'Evaluated 84% • Yesterday',
          type: 'interview'
        },
        {
          id: 'act-4',
          title: 'Performance Forecast Updated (Sem 6 Est: 8.81)',
          meta: 'Placement Probability: 89% • 2 days ago',
          type: 'performance'
        }
      ]
    };
  }

  function loadState() {
    try {
      const raw = localStorage.getItem(STORAGE_KEY);
      if (!raw) return getDefaultState();
      const parsed = JSON.parse(raw);
      return Object.assign(getDefaultState(), parsed);
    } catch (e) {
      return getDefaultState();
    }
  }

  function saveState(state) {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(state));
    } catch (e) {
      // Ignore storage quota errors in private browsing
    }
  }

  function resetState() {
    const fresh = getDefaultState();
    saveState(fresh);
    return fresh;
  }

  function addActivity(title, meta, type = 'general') {
    const state = loadState();
    state.activities.unshift({
      id: 'act-' + Date.now(),
      title,
      meta: `${meta} • Just now`,
      type
    });
    state.activities = state.activities.slice(0, 8);
    saveState(state);
    return state;
  }

  function computeReadiness(state) {
    const role = ROLE_CATALOG[state.student.targetRole] || ROLE_CATALOG['Machine Learning Engineer'];
    const req = role.requiredSkills;
    const keys = Object.keys(req);
    let ratioSum = 0;
    keys.forEach((k) => {
      const curr = state.student.skills[k] || 40;
      ratioSum += Math.min(1, curr / req[k]);
    });
    const skillFit = Math.round((ratioSum / keys.length) * 100);
    const overall = Math.round(
      skillFit * 0.35 +
        state.scores.resumeATS * 0.25 +
        state.scores.academicTrend * 0.2 +
        state.scores.interviewReadiness * 0.2
    );
    return {
      overall,
      skillFit,
      resumeATS: state.scores.resumeATS,
      academicTrend: state.scores.academicTrend,
      interviewReadiness: state.scores.interviewReadiness
    };
  }

  global.EduPathStore = {
    ROLE_CATALOG,
    loadState,
    saveState,
    resetState,
    addActivity,
    computeReadiness
  };
})(window);
