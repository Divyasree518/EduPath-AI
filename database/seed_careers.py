"""Idempotent MySQL migration and seeding for career_roles and role_skills."""

import json
from database.db import execute_query, execute_write
from ml.data.career_catalog import CAREER_CATALOG


def ensure_career_role_columns() -> None:
    """Safely add metadata columns to career_roles if they do not yet exist."""
    cols = {row["Field"] for row in execute_query("DESCRIBE career_roles")}
    alters = [
        ("preferred_skills", "JSON NULL AFTER description"),
        ("education_requirement", "VARCHAR(180) NULL AFTER preferred_skills"),
        ("experience_requirement", "VARCHAR(120) NULL AFTER education_requirement"),
    ]
    for col_name, col_def in alters:
        if col_name not in cols:
            execute_write(f"ALTER TABLE career_roles ADD COLUMN {col_name} {col_def}")


def sync_career_catalog_to_mysql() -> dict[str, int]:
    """Upsert the 10 career roles and their required skills into MySQL without deleting existing rows."""
    ensure_career_role_columns()

    roles_synced = 0
    skills_synced = 0

    for role in CAREER_CATALOG:
        execute_write(
            """
            INSERT INTO career_roles (
                title, category, description, preferred_skills,
                education_requirement, experience_requirement,
                avg_salary_range, demand_trend
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            ON DUPLICATE KEY UPDATE
                category = VALUES(category),
                description = VALUES(description),
                preferred_skills = VALUES(preferred_skills),
                education_requirement = VALUES(education_requirement),
                experience_requirement = VALUES(experience_requirement),
                avg_salary_range = VALUES(avg_salary_range),
                demand_trend = VALUES(demand_trend)
            """,
            (
                role["title"],
                role["category"],
                role["description"],
                json.dumps(role["preferred_skills"]),
                role["education_requirement"],
                role["experience_requirement"],
                role["avg_salary_range"],
                role["demand_trend"],
            ),
        )
        roles_synced += 1

        row = execute_query(
            "SELECT id FROM career_roles WHERE title = %s LIMIT 1",
            (role["title"],),
            fetch_one=True,
        )
        role_id = int(row["id"])

        for skill_name, req_level in role["required_skills"].items():
            execute_write(
                """
                INSERT INTO role_skills (role_id, skill_name, required_level, importance)
                VALUES (%s, %s, %s, 'core')
                ON DUPLICATE KEY UPDATE
                    required_level = VALUES(required_level),
                    importance = VALUES(importance)
                """,
                (role_id, skill_name, int(req_level)),
            )
            skills_synced += 1

    return {"roles_synced": roles_synced, "skills_synced": skills_synced}


if __name__ == "__main__":
    summary = sync_career_catalog_to_mysql()
    print("MySQL Career Catalog Sync:", summary)
