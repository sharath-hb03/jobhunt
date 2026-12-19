import sqlite3
from datetime import date


def connect(path):
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row  # so we can do job["title"]
    conn.execute("""
        CREATE TABLE IF NOT EXISTS jobs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT,
            company TEXT,
            location TEXT,
            url TEXT,
            site TEXT,
            posted TEXT,
            experience TEXT,
            salary TEXT,
            skills TEXT,
            summary TEXT,
            status TEXT,
            skip_reason TEXT,
            score INTEGER,
            why TEXT,
            missing_skills TEXT,
            updated TEXT
        )
    """)
    return conn


def job_exists(conn, job):
    # same link, or same company with same title = we already have it
    sql = "SELECT id FROM jobs WHERE url = ? OR (lower(company) = lower(?) AND lower(title) = lower(?))"
    row = conn.execute(sql, (job.get("url", ""), job.get("company", ""), job.get("title", ""))).fetchone()
    if row:
        return True
    return False


def add_job(conn, job, status, skip_reason=""):
    skills = job.get("skills", "")
    if type(skills) == list:
        skills = ", ".join(skills)

    sql = """INSERT INTO jobs (title, company, location, url, site, posted, experience, salary, skills, summary, status, skip_reason, updated)
             VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)"""
    values = (
        job.get("title", ""),
        job.get("company", ""),
        job.get("location", ""),
        job.get("url", ""),
        job.get("site", ""),
        job.get("posted", ""),
        job.get("experience", ""),
        job.get("salary", ""),
        skills,
        job.get("summary", ""),
        status,
        skip_reason,
        str(date.today()),
    )
    conn.execute(sql, values)
    conn.commit()


def get_jobs(conn, status):
    if status == "all":
        sql = "SELECT * FROM jobs WHERE status != 'filtered' ORDER BY score DESC"
        return conn.execute(sql).fetchall()
    sql = "SELECT * FROM jobs WHERE status = ? ORDER BY score DESC"
    return conn.execute(sql, (status,)).fetchall()


def get_job(conn, job_id):
    return conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()


def get_good_jobs(conn, min_score):
    # scored jobs you haven't applied to or skipped yet
    sql = "SELECT * FROM jobs WHERE status = 'scored' AND score >= ? ORDER BY score DESC"
    return conn.execute(sql, (min_score,)).fetchall()


def save_score(conn, job_id, score, why, missing_skills):
    sql = "UPDATE jobs SET score = ?, why = ?, missing_skills = ?, status = 'scored' WHERE id = ?"
    conn.execute(sql, (score, why, missing_skills, job_id))
    conn.commit()


def change_status(conn, job_id, status):
    sql = "UPDATE jobs SET status = ?, updated = ? WHERE id = ?"
    conn.execute(sql, (status, str(date.today()), job_id))
    conn.commit()


def count_jobs(conn):
    rows = conn.execute("SELECT status, COUNT(*) FROM jobs GROUP BY status").fetchall()
    counts = {}
    for row in rows:
        counts[row[0]] = row[1]
    return counts
