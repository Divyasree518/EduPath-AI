-- EduPath AI - Career Roles & Required Skills Seed Script
-- Run after database/schema.sql (or run `python -m database.seed_careers`)

USE edupath_ai;

INSERT INTO career_roles (title, category, description, avg_salary_range, demand_trend)
VALUES
  ('Python Developer', 'Software Development', 'Builds backend services, automation pipelines, CLI tools, and REST APIs in Python.', '$90k - $130k', 'High (+24% YoY)'),
  ('Java Developer', 'Enterprise Software', 'Develops scalable enterprise microservices, APIs, and distributed applications in Java.', '$95k - $138k', 'Steady (+18% YoY)'),
  ('Full Stack Developer', 'Web Engineering', 'Designs and ships end-to-end web applications spanning modern UIs, backend APIs, and databases.', '$95k - $140k', 'High (+27% YoY)'),
  ('Data Analyst', 'Data & Analytics', 'Transforms raw datasets into dashboards, KPI reports, and actionable business insights.', '$80k - $115k', 'High (+25% YoY)'),
  ('Data Scientist', 'Data Science', 'Applies statistical modeling, experimentation, and machine learning to solve predictive business problems.', '$110k - $148k', 'High (+30% YoY)'),
  ('Machine Learning Engineer', 'Artificial Intelligence', 'Builds, optimizes, and deploys production machine learning pipelines and scalable inference APIs.', '$120k - $160k', 'Very High (+35% YoY)'),
  ('AI Engineer', 'Artificial Intelligence', 'Architects LLM-powered applications, NLP systems, RAG pipelines, and multimodal AI agents.', '$122k - $165k', 'Very High (+44% YoY)'),
  ('Software Engineer', 'Software Engineering', 'Designs reliable software architectures, algorithms, and high-throughput backend or platform systems.', '$108k - $150k', 'High (+22% YoY)'),
  ('Cybersecurity Analyst', 'Security', 'Monitors security telemetry, performs vulnerability assessments, and secures networks and applications.', '$95k - $138k', 'Very High (+33% YoY)'),
  ('Cloud Engineer', 'Cloud & DevOps', 'Provisions cloud infrastructure, automates CI/CD pipelines, and manages containerized workloads.', '$112k - $154k', 'Very High (+36% YoY)')
ON DUPLICATE KEY UPDATE
  category = VALUES(category),
  description = VALUES(description),
  avg_salary_range = VALUES(avg_salary_range),
  demand_trend = VALUES(demand_trend);

-- Seed Required Skills for all 10 Career Roles
INSERT INTO role_skills (role_id, skill_name, required_level, importance)
SELECT id, 'Python', 90, 'core' FROM career_roles WHERE title = 'Python Developer'
UNION ALL SELECT id, 'Flask', 80, 'core' FROM career_roles WHERE title = 'Python Developer'
UNION ALL SELECT id, 'Django', 75, 'core' FROM career_roles WHERE title = 'Python Developer'
UNION ALL SELECT id, 'SQL', 78, 'core' FROM career_roles WHERE title = 'Python Developer'
UNION ALL SELECT id, 'REST APIs', 82, 'core' FROM career_roles WHERE title = 'Python Developer'
UNION ALL SELECT id, 'Git', 80, 'core' FROM career_roles WHERE title = 'Python Developer'
UNION ALL SELECT id, 'Java', 90, 'core' FROM career_roles WHERE title = 'Java Developer'
UNION ALL SELECT id, 'Spring Boot', 85, 'core' FROM career_roles WHERE title = 'Java Developer'
UNION ALL SELECT id, 'SQL', 82, 'core' FROM career_roles WHERE title = 'Java Developer'
UNION ALL SELECT id, 'REST APIs', 82, 'core' FROM career_roles WHERE title = 'Java Developer'
UNION ALL SELECT id, 'Data Structures', 82, 'core' FROM career_roles WHERE title = 'Java Developer'
UNION ALL SELECT id, 'Git', 78, 'core' FROM career_roles WHERE title = 'Java Developer'
UNION ALL SELECT id, 'JavaScript', 88, 'core' FROM career_roles WHERE title = 'Full Stack Developer'
UNION ALL SELECT id, 'HTML', 85, 'core' FROM career_roles WHERE title = 'Full Stack Developer'
UNION ALL SELECT id, 'CSS', 82, 'core' FROM career_roles WHERE title = 'Full Stack Developer'
UNION ALL SELECT id, 'React', 84, 'core' FROM career_roles WHERE title = 'Full Stack Developer'
UNION ALL SELECT id, 'Node.js', 80, 'core' FROM career_roles WHERE title = 'Full Stack Developer'
UNION ALL SELECT id, 'SQL', 78, 'core' FROM career_roles WHERE title = 'Full Stack Developer'
UNION ALL SELECT id, 'Git', 80, 'core' FROM career_roles WHERE title = 'Full Stack Developer'
UNION ALL SELECT id, 'SQL', 90, 'core' FROM career_roles WHERE title = 'Data Analyst'
UNION ALL SELECT id, 'Python', 78, 'core' FROM career_roles WHERE title = 'Data Analyst'
UNION ALL SELECT id, 'Pandas', 82, 'core' FROM career_roles WHERE title = 'Data Analyst'
UNION ALL SELECT id, 'Statistics', 82, 'core' FROM career_roles WHERE title = 'Data Analyst'
UNION ALL SELECT id, 'Tableau', 78, 'core' FROM career_roles WHERE title = 'Data Analyst'
UNION ALL SELECT id, 'Power BI', 78, 'core' FROM career_roles WHERE title = 'Data Analyst'
UNION ALL SELECT id, 'Python', 88, 'core' FROM career_roles WHERE title = 'Data Scientist'
UNION ALL SELECT id, 'Pandas', 88, 'core' FROM career_roles WHERE title = 'Data Scientist'
UNION ALL SELECT id, 'NumPy', 85, 'core' FROM career_roles WHERE title = 'Data Scientist'
UNION ALL SELECT id, 'Scikit-learn', 85, 'core' FROM career_roles WHERE title = 'Data Scientist'
UNION ALL SELECT id, 'SQL', 85, 'core' FROM career_roles WHERE title = 'Data Scientist'
UNION ALL SELECT id, 'Statistics', 88, 'core' FROM career_roles WHERE title = 'Data Scientist'
UNION ALL SELECT id, 'Python', 92, 'core' FROM career_roles WHERE title = 'Machine Learning Engineer'
UNION ALL SELECT id, 'Scikit-learn', 88, 'core' FROM career_roles WHERE title = 'Machine Learning Engineer'
UNION ALL SELECT id, 'Machine Learning', 88, 'core' FROM career_roles WHERE title = 'Machine Learning Engineer'
UNION ALL SELECT id, 'Deep Learning', 82, 'core' FROM career_roles WHERE title = 'Machine Learning Engineer'
UNION ALL SELECT id, 'TensorFlow', 80, 'core' FROM career_roles WHERE title = 'Machine Learning Engineer'
UNION ALL SELECT id, 'PyTorch', 80, 'core' FROM career_roles WHERE title = 'Machine Learning Engineer'
UNION ALL SELECT id, 'SQL', 75, 'core' FROM career_roles WHERE title = 'Machine Learning Engineer'
UNION ALL SELECT id, 'Python', 90, 'core' FROM career_roles WHERE title = 'AI Engineer'
UNION ALL SELECT id, 'NLP', 85, 'core' FROM career_roles WHERE title = 'AI Engineer'
UNION ALL SELECT id, 'spaCy', 80, 'core' FROM career_roles WHERE title = 'AI Engineer'
UNION ALL SELECT id, 'Gemini API', 82, 'core' FROM career_roles WHERE title = 'AI Engineer'
UNION ALL SELECT id, 'Deep Learning', 82, 'core' FROM career_roles WHERE title = 'AI Engineer'
UNION ALL SELECT id, 'LangChain', 78, 'core' FROM career_roles WHERE title = 'AI Engineer'
UNION ALL SELECT id, 'REST APIs', 78, 'core' FROM career_roles WHERE title = 'AI Engineer'
UNION ALL SELECT id, 'Data Structures', 90, 'core' FROM career_roles WHERE title = 'Software Engineer'
UNION ALL SELECT id, 'Algorithms', 90, 'core' FROM career_roles WHERE title = 'Software Engineer'
UNION ALL SELECT id, 'Python', 82, 'core' FROM career_roles WHERE title = 'Software Engineer'
UNION ALL SELECT id, 'Java', 80, 'core' FROM career_roles WHERE title = 'Software Engineer'
UNION ALL SELECT id, 'System Design', 84, 'core' FROM career_roles WHERE title = 'Software Engineer'
UNION ALL SELECT id, 'SQL', 80, 'core' FROM career_roles WHERE title = 'Software Engineer'
UNION ALL SELECT id, 'Git', 84, 'core' FROM career_roles WHERE title = 'Software Engineer'
UNION ALL SELECT id, 'Linux', 88, 'core' FROM career_roles WHERE title = 'Cybersecurity Analyst'
UNION ALL SELECT id, 'Network Security', 88, 'core' FROM career_roles WHERE title = 'Cybersecurity Analyst'
UNION ALL SELECT id, 'Cybersecurity', 90, 'core' FROM career_roles WHERE title = 'Cybersecurity Analyst'
UNION ALL SELECT id, 'Python', 76, 'core' FROM career_roles WHERE title = 'Cybersecurity Analyst'
UNION ALL SELECT id, 'SIEM', 80, 'core' FROM career_roles WHERE title = 'Cybersecurity Analyst'
UNION ALL SELECT id, 'Penetration Testing', 80, 'core' FROM career_roles WHERE title = 'Cybersecurity Analyst'
UNION ALL SELECT id, 'AWS', 88, 'core' FROM career_roles WHERE title = 'Cloud Engineer'
UNION ALL SELECT id, 'Docker', 88, 'core' FROM career_roles WHERE title = 'Cloud Engineer'
UNION ALL SELECT id, 'Kubernetes', 84, 'core' FROM career_roles WHERE title = 'Cloud Engineer'
UNION ALL SELECT id, 'Linux', 86, 'core' FROM career_roles WHERE title = 'Cloud Engineer'
UNION ALL SELECT id, 'CI/CD', 85, 'core' FROM career_roles WHERE title = 'Cloud Engineer'
UNION ALL SELECT id, 'Python', 76, 'core' FROM career_roles WHERE title = 'Cloud Engineer'
ON DUPLICATE KEY UPDATE
  required_level = VALUES(required_level),
  importance = VALUES(importance);
