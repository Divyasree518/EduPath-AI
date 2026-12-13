-- EduPath AI - MySQL Database Schema
-- Compatible with MySQL 8.0+ / MySQL Workbench

CREATE DATABASE IF NOT EXISTS edupath_ai
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE edupath_ai;

-- 1. Career Roles Catalog
CREATE TABLE IF NOT EXISTS career_roles (
  id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  title VARCHAR(120) NOT NULL UNIQUE,
  category VARCHAR(80) NOT NULL,
  description TEXT NOT NULL,
  preferred_skills JSON NULL,
  education_requirement VARCHAR(180) NULL,
  experience_requirement VARCHAR(120) NULL,
  avg_salary_range VARCHAR(60) NULL,
  demand_trend VARCHAR(60) NULL,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 2. Required Skills per Career Role
CREATE TABLE IF NOT EXISTS role_skills (
  id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  role_id INT UNSIGNED NOT NULL,
  skill_name VARCHAR(100) NOT NULL,
  required_level TINYINT UNSIGNED NOT NULL,
  importance ENUM('core', 'recommended', 'optional') NOT NULL DEFAULT 'core',
  CONSTRAINT uq_role_skill UNIQUE (role_id, skill_name),
  CONSTRAINT fk_role_skills_role
    FOREIGN KEY (role_id) REFERENCES career_roles(id)
    ON DELETE CASCADE
    ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 3. Student / User Profiles
CREATE TABLE IF NOT EXISTS users (
  id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  full_name VARCHAR(120) NOT NULL,
  email VARCHAR(190) NOT NULL UNIQUE,
  password_hash VARCHAR(255) NULL,
  degree VARCHAR(120) NULL,
  semester VARCHAR(40) NULL,
  cgpa DECIMAL(4, 2) NOT NULL DEFAULT 0.00,
  skills JSON NULL,
  target_role_id INT UNSIGNED NULL,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  CONSTRAINT fk_users_target_role
    FOREIGN KEY (target_role_id) REFERENCES career_roles(id)
    ON DELETE SET NULL
    ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 4. Uploaded & Analyzed Resumes
CREATE TABLE IF NOT EXISTS resumes (
  id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  user_id INT UNSIGNED NOT NULL,
  target_role_id INT UNSIGNED NULL,
  file_name VARCHAR(255) NOT NULL,
  stored_filename VARCHAR(255) NULL,
  file_size INT UNSIGNED NULL,
  mime_type VARCHAR(120) NULL,
  extracted_text LONGTEXT NULL,
  detected_skills JSON NULL,
  missing_skills JSON NULL,
  ats_score DECIMAL(5, 2) NOT NULL DEFAULT 0.00,
  feedback_summary TEXT NULL,
  analysis_result JSON NULL,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  INDEX idx_resumes_user (user_id),
  CONSTRAINT fk_resumes_user
    FOREIGN KEY (user_id) REFERENCES users(id)
    ON DELETE CASCADE
    ON UPDATE CASCADE,
  CONSTRAINT fk_resumes_target_role
    FOREIGN KEY (target_role_id) REFERENCES career_roles(id)
    ON DELETE SET NULL
    ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 5. Student Performance & Career Predictions
CREATE TABLE IF NOT EXISTS predictions (
  id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  user_id INT UNSIGNED NOT NULL,
  prediction_type ENUM('performance', 'career_fit') NOT NULL DEFAULT 'performance',
  current_cgpa DECIMAL(4, 2) NULL,
  attendance_pct DECIMAL(5, 2) NULL,
  weekly_study_hours DECIMAL(5, 2) NULL,
  assignment_completion_pct DECIMAL(5, 2) NULL,
  predicted_gpa DECIMAL(4, 2) NULL,
  placement_probability DECIMAL(5, 2) NULL,
  risk_level ENUM('low', 'moderate', 'high') NOT NULL DEFAULT 'low',
  details JSON NULL,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  INDEX idx_predictions_user (user_id),
  CONSTRAINT fk_predictions_user
    FOREIGN KEY (user_id) REFERENCES users(id)
    ON DELETE CASCADE
    ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 6. Skill Gap Analysis Snapshots
CREATE TABLE IF NOT EXISTS skill_gaps (
  id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  user_id INT UNSIGNED NOT NULL,
  role_id INT UNSIGNED NOT NULL,
  skill_name VARCHAR(100) NOT NULL,
  current_level TINYINT UNSIGNED NOT NULL DEFAULT 0,
  target_level TINYINT UNSIGNED NOT NULL,
  gap_score TINYINT UNSIGNED NOT NULL DEFAULT 0,
  priority ENUM('high', 'medium', 'low') NOT NULL DEFAULT 'medium',
  estimated_hours SMALLINT UNSIGNED NOT NULL DEFAULT 0,
  analyzed_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  INDEX idx_skill_gaps_user_role (user_id, role_id),
  CONSTRAINT fk_skill_gaps_user
    FOREIGN KEY (user_id) REFERENCES users(id)
    ON DELETE CASCADE
    ON UPDATE CASCADE,
  CONSTRAINT fk_skill_gaps_role
    FOREIGN KEY (role_id) REFERENCES career_roles(id)
    ON DELETE CASCADE
    ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 7. Personalized Learning Roadmap Milestones
CREATE TABLE IF NOT EXISTS roadmaps (
  id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  user_id INT UNSIGNED NOT NULL,
  role_id INT UNSIGNED NULL,
  phase VARCHAR(100) NOT NULL,
  title VARCHAR(200) NOT NULL,
  topic VARCHAR(100) NOT NULL,
  estimated_hours SMALLINT UNSIGNED NOT NULL DEFAULT 4,
  priority ENUM('high', 'medium', 'low') NOT NULL DEFAULT 'medium',
  is_completed BOOLEAN NOT NULL DEFAULT FALSE,
  resource_notes TEXT NULL,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  INDEX idx_roadmaps_user (user_id),
  CONSTRAINT fk_roadmaps_user
    FOREIGN KEY (user_id) REFERENCES users(id)
    ON DELETE CASCADE
    ON UPDATE CASCADE,
  CONSTRAINT fk_roadmaps_role
    FOREIGN KEY (role_id) REFERENCES career_roles(id)
    ON DELETE SET NULL
    ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 8. AI Mock Interview Practice Records
CREATE TABLE IF NOT EXISTS interviews (
  id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  user_id INT UNSIGNED NOT NULL,
  role_id INT UNSIGNED NULL,
  category VARCHAR(80) NOT NULL,
  difficulty ENUM('easy', 'medium', 'hard') NOT NULL DEFAULT 'medium',
  question_text TEXT NOT NULL,
  user_answer TEXT NULL,
  score DECIMAL(5, 2) NULL,
  feedback TEXT NULL,
  practiced_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  INDEX idx_interviews_user (user_id),
  CONSTRAINT fk_interviews_user
    FOREIGN KEY (user_id) REFERENCES users(id)
    ON DELETE CASCADE
    ON UPDATE CASCADE,
  CONSTRAINT fk_interviews_role
    FOREIGN KEY (role_id) REFERENCES career_roles(id)
    ON DELETE SET NULL
    ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 9. Student Managed Skills (Synced with Profile, Resume, Career Engine & Manual Entry)
CREATE TABLE IF NOT EXISTS user_skills (
  id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  user_id INT UNSIGNED NOT NULL,
  skill_name VARCHAR(100) NOT NULL,
  category VARCHAR(80) NOT NULL,
  proficiency_level TINYINT UNSIGNED NULL,
  source ENUM('manual', 'profile', 'resume', 'career') NOT NULL DEFAULT 'manual',
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  UNIQUE KEY uq_user_skill (user_id, skill_name),
  INDEX idx_user_skills_user (user_id),
  CONSTRAINT fk_user_skills_user
    FOREIGN KEY (user_id) REFERENCES users(id)
    ON DELETE CASCADE
    ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 10. Skill Gap Analysis History Snapshots
CREATE TABLE IF NOT EXISTS skill_gap_analyses (
  id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  user_id INT UNSIGNED NOT NULL,
  role_id INT UNSIGNED NOT NULL,
  match_percentage DECIMAL(5, 2) NOT NULL DEFAULT 0.00,
  total_required_skills SMALLINT UNSIGNED NOT NULL DEFAULT 0,
  matched_count SMALLINT UNSIGNED NOT NULL DEFAULT 0,
  missing_count SMALLINT UNSIGNED NOT NULL DEFAULT 0,
  existing_skills JSON NOT NULL,
  matched_skills JSON NOT NULL,
  partially_matched_skills JSON NOT NULL,
  missing_skills JSON NOT NULL,
  analysis_details JSON NOT NULL,
  analyzed_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  INDEX idx_sg_analyses_user (user_id),
  CONSTRAINT fk_sg_analyses_user
    FOREIGN KEY (user_id) REFERENCES users(id)
    ON DELETE CASCADE
    ON UPDATE CASCADE,
  CONSTRAINT fk_sg_analyses_role
    FOREIGN KEY (role_id) REFERENCES career_roles(id)
    ON DELETE CASCADE
    ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 11. Personalized AI Learning Roadmap Plans
CREATE TABLE IF NOT EXISTS roadmap_plans (
  id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  user_id INT UNSIGNED NOT NULL,
  role_id INT UNSIGNED NULL,
  target_career VARCHAR(120) NOT NULL,
  title VARCHAR(200) NOT NULL,
  proficiency_level ENUM('beginner', 'intermediate', 'advanced') NOT NULL DEFAULT 'beginner',
  duration_weeks SMALLINT UNSIGNED NOT NULL DEFAULT 8,
  daily_study_hours DECIMAL(4, 2) NOT NULL DEFAULT 2.00,
  weekly_study_days TINYINT UNSIGNED NOT NULL DEFAULT 5,
  target_completion_date DATE NULL,
  learning_goals TEXT NULL,
  generation_source ENUM('gemini', 'rule_based') NOT NULL DEFAULT 'rule_based',
  roadmap_summary TEXT NULL,
  weekly_schedule JSON NOT NULL,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  INDEX idx_rm_plans_user (user_id),
  CONSTRAINT fk_rm_plans_user
    FOREIGN KEY (user_id) REFERENCES users(id)
    ON DELETE CASCADE
    ON UPDATE CASCADE,
  CONSTRAINT fk_rm_plans_role
    FOREIGN KEY (role_id) REFERENCES career_roles(id)
    ON DELETE SET NULL
    ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 12. Structured Roadmap Learning Tasks (Levels 1-4)
CREATE TABLE IF NOT EXISTS roadmap_tasks (
  id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  roadmap_id INT UNSIGNED NOT NULL,
  user_id INT UNSIGNED NOT NULL,
  level_number TINYINT UNSIGNED NOT NULL,
  level_name VARCHAR(80) NOT NULL,
  week_number SMALLINT UNSIGNED NOT NULL DEFAULT 1,
  skill_name VARCHAR(120) NOT NULL,
  description TEXT NOT NULL,
  priority ENUM('high', 'medium', 'low') NOT NULL DEFAULT 'medium',
  estimated_hours DECIMAL(5, 2) NOT NULL DEFAULT 4.00,
  learning_objectives JSON NOT NULL,
  prerequisites JSON NOT NULL,
  practical_exercises JSON NOT NULL,
  project_suggestion TEXT NULL,
  completion_criteria TEXT NULL,
  status ENUM('pending', 'in_progress', 'completed') NOT NULL DEFAULT 'pending',
  completed_at TIMESTAMP NULL,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  INDEX idx_rm_tasks_roadmap (roadmap_id),
  INDEX idx_rm_tasks_user (user_id),
  CONSTRAINT fk_rm_tasks_plan
    FOREIGN KEY (roadmap_id) REFERENCES roadmap_plans(id)
    ON DELETE CASCADE
    ON UPDATE CASCADE,
  CONSTRAINT fk_rm_tasks_user
    FOREIGN KEY (user_id) REFERENCES users(id)
    ON DELETE CASCADE
    ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 13. Roadmap Milestones
CREATE TABLE IF NOT EXISTS roadmap_milestones (
  id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  roadmap_id INT UNSIGNED NOT NULL,
  user_id INT UNSIGNED NOT NULL,
  title VARCHAR(200) NOT NULL,
  target_week SMALLINT UNSIGNED NOT NULL DEFAULT 1,
  description TEXT NULL,
  is_achieved BOOLEAN NOT NULL DEFAULT FALSE,
  achieved_at TIMESTAMP NULL,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  INDEX idx_rm_milestones_roadmap (roadmap_id),
  INDEX idx_rm_milestones_user (user_id),
  CONSTRAINT fk_rm_milestones_plan
    FOREIGN KEY (roadmap_id) REFERENCES roadmap_plans(id)
    ON DELETE CASCADE
    ON UPDATE CASCADE,
  CONSTRAINT fk_rm_milestones_user
    FOREIGN KEY (user_id) REFERENCES users(id)
    ON DELETE CASCADE
    ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 14. AI Interview Preparation Sessions
CREATE TABLE IF NOT EXISTS interview_sessions (
  id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  user_id INT UNSIGNED NOT NULL,
  role_id INT UNSIGNED NULL,
  interview_type ENUM('technical', 'hr', 'resume', 'career') NOT NULL,
  target_career VARCHAR(120) NULL,
  focus_topic VARCHAR(120) NULL,
  difficulty ENUM('beginner', 'intermediate', 'advanced') NOT NULL DEFAULT 'intermediate',
  question_count TINYINT UNSIGNED NOT NULL DEFAULT 5,
  generation_source ENUM('gemini', 'rule_based') NOT NULL DEFAULT 'rule_based',
  status ENUM('in_progress', 'completed') NOT NULL DEFAULT 'in_progress',
  overall_score DECIMAL(5, 2) NULL,
  evaluation_source VARCHAR(40) NULL,
  feedback_summary JSON NULL,
  started_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  completed_at TIMESTAMP NULL,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  INDEX idx_iv_sessions_user (user_id),
  CONSTRAINT fk_iv_sessions_user
    FOREIGN KEY (user_id) REFERENCES users(id)
    ON DELETE CASCADE
    ON UPDATE CASCADE,
  CONSTRAINT fk_iv_sessions_role
    FOREIGN KEY (role_id) REFERENCES career_roles(id)
    ON DELETE SET NULL
    ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 15. Interview Questions per Session
CREATE TABLE IF NOT EXISTS interview_questions (
  id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  session_id INT UNSIGNED NOT NULL,
  user_id INT UNSIGNED NOT NULL,
  question_index TINYINT UNSIGNED NOT NULL,
  topic VARCHAR(120) NOT NULL,
  difficulty ENUM('beginner', 'intermediate', 'advanced') NOT NULL DEFAULT 'intermediate',
  interview_category VARCHAR(80) NOT NULL,
  question_text TEXT NOT NULL,
  expected_concepts JSON NOT NULL,
  evaluation_criteria JSON NOT NULL,
  generation_source ENUM('gemini', 'rule_based') NOT NULL DEFAULT 'rule_based',
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  INDEX idx_iv_questions_session (session_id),
  INDEX idx_iv_questions_user (user_id),
  CONSTRAINT fk_iv_questions_session
    FOREIGN KEY (session_id) REFERENCES interview_sessions(id)
    ON DELETE CASCADE
    ON UPDATE CASCADE,
  CONSTRAINT fk_iv_questions_user
    FOREIGN KEY (user_id) REFERENCES users(id)
    ON DELETE CASCADE
    ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 16. Student Submitted Interview Answers
CREATE TABLE IF NOT EXISTS interview_answers (
  id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  session_id INT UNSIGNED NOT NULL,
  question_id INT UNSIGNED NOT NULL,
  user_id INT UNSIGNED NOT NULL,
  answer_text TEXT NOT NULL,
  word_count SMALLINT UNSIGNED NOT NULL DEFAULT 0,
  submitted_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  UNIQUE KEY uq_iv_answer_question_user (question_id, user_id),
  INDEX idx_iv_answers_session (session_id),
  CONSTRAINT fk_iv_answers_session
    FOREIGN KEY (session_id) REFERENCES interview_sessions(id)
    ON DELETE CASCADE
    ON UPDATE CASCADE,
  CONSTRAINT fk_iv_answers_question
    FOREIGN KEY (question_id) REFERENCES interview_questions(id)
    ON DELETE CASCADE
    ON UPDATE CASCADE,
  CONSTRAINT fk_iv_answers_user
    FOREIGN KEY (user_id) REFERENCES users(id)
    ON DELETE CASCADE
    ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 17. Per-Question Answer Evaluations
CREATE TABLE IF NOT EXISTS interview_evaluations (
  id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  session_id INT UNSIGNED NOT NULL,
  question_id INT UNSIGNED NOT NULL,
  answer_id INT UNSIGNED NOT NULL,
  user_id INT UNSIGNED NOT NULL,
  score DECIMAL(5, 2) NOT NULL DEFAULT 0.00,
  rubric_scores JSON NOT NULL,
  strengths JSON NOT NULL,
  weaknesses JSON NOT NULL,
  covered_concepts JSON NOT NULL,
  missing_concepts JSON NOT NULL,
  correct_answer_explanation TEXT NOT NULL,
  improvement_suggestions JSON NOT NULL,
  evaluation_source ENUM('gemini_ai', 'rule_based_fallback') NOT NULL DEFAULT 'rule_based_fallback',
  is_ai_evaluated BOOLEAN NOT NULL DEFAULT FALSE,
  evaluated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE KEY uq_iv_eval_question_user (question_id, user_id),
  INDEX idx_iv_eval_session (session_id),
  CONSTRAINT fk_iv_eval_session
    FOREIGN KEY (session_id) REFERENCES interview_sessions(id)
    ON DELETE CASCADE
    ON UPDATE CASCADE,
  CONSTRAINT fk_iv_eval_question
    FOREIGN KEY (question_id) REFERENCES interview_questions(id)
    ON DELETE CASCADE
    ON UPDATE CASCADE,
  CONSTRAINT fk_iv_eval_answer
    FOREIGN KEY (answer_id) REFERENCES interview_answers(id)
    ON DELETE CASCADE
    ON UPDATE CASCADE,
  CONSTRAINT fk_iv_eval_user
    FOREIGN KEY (user_id) REFERENCES users(id)
    ON DELETE CASCADE
    ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
