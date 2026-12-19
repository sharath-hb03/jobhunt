import llm
import database

RULES = """
Give each job a score from 0 to 100 for how well it fits the candidate:
90-100 = almost perfect, has nearly all the skills and the right experience level
70-89 = good fit, few things missing
50-69 = some match but big gaps
below 50 = wrong role, wrong level or most skills missing
If the job needs a lot more experience than the candidate has, give below 40.
location_ok is false if the candidate can't work there (other city and not remote, or remote only for another country).
Be honest, don't say a senior job fits a junior.

Reply with only json:
{"results": [{"job": 1, "score": 75, "reason": "one short sentence", "missing_skills": ["max 5"], "location_ok": true}]}
"""


def candidate_text(profile):
    places = ", ".join(profile["locations"])
    if profile["remote_ok"]:
        places = places + " or remote"

    text = "CANDIDATE\n"
    text += "Current title: " + str(profile.get("current_title")) + "\n"
    text += "Experience: " + str(profile["years_experience"]) + " years\n"
    text += "Skills: " + ", ".join(profile.get("skills", [])) + "\n"
    text += "Looking for: " + ", ".join(profile["job_titles"]) + "\n"
    text += "Lives in: " + str(profile.get("city")) + ", " + str(profile.get("country")) + "\n"
    text += "Wants to work in: " + places + "\n"
    text += "Education: " + str(profile.get("education")) + "\n"
    text += "About: " + str(profile.get("summary")) + "\n\n"
    return text


def job_text(number, job):
    text = "JOB " + str(number) + "\n"
    text += "Title: " + job["title"] + "\n"
    text += "Company: " + job["company"] + "\n"
    text += "Location: " + job["location"] + "\n"
    text += "Experience asked: " + job["experience"] + "\n"
    text += "Skills asked: " + job["skills"] + "\n"
    text += "Salary: " + job["salary"] + "\n"
    text += "About the job: " + job["summary"] + "\n\n"
    return text


def score_jobs(conn, profile, limit=40):
    # returns the list of jobs it scored, the agent uses it
    scored = []

    jobs = database.get_jobs(conn, "new")
    if len(jobs) == 0:
        print("No new jobs to score. Run: python main.py fetch")
        return scored

    jobs = jobs[:limit]
    print("Scoring", len(jobs), "jobs...")

    # 8 jobs in one request, free plan only gives 100 requests a day
    for i in range(0, len(jobs), 8):
        batch = jobs[i:i + 8]

        prompt = candidate_text(profile)
        for n in range(len(batch)):
            prompt += job_text(n + 1, batch[n])
        prompt += RULES

        result = llm.ask_ai(prompt)
        if llm.ai_limit_over:
            print("Stopping. Scores done so far are saved, run score again later.")
            return scored
        if result is None or "results" not in result:
            print("Groq gave a bad answer, these jobs will be tried again next time")
            continue

        for r in result["results"]:
            try:
                n = int(r.get("job", 0))
                score = int(r.get("score", 0))
            except:
                continue
            if n < 1 or n > len(batch):
                continue

            job = batch[n - 1]
            why = r.get("reason", "")
            if r.get("location_ok") == False:
                score = min(score, 30)
                why = "Location doesn't work for you. " + why

            missing = ", ".join(r.get("missing_skills", []))
            database.save_score(conn, job["id"], score, why, missing)
            print(f"  [{score}] {job['title']} @ {job['company']}")
            scored.append(f"#{job['id']} {job['title']} @ {job['company']} = {score}")

    print()
    print("Done. See the best ones: python main.py list")
    return scored
