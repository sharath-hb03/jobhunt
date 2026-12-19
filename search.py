import random
from datetime import date, datetime

import llm
import database

# job sites people use in each country, so groq knows where to look
JOB_SITES = {
    "india": "LinkedIn, Naukri, Indeed, Foundit, Instahyre, Glassdoor, Wellfound",
    "united states": "LinkedIn, Indeed, Glassdoor, Dice, Wellfound, ZipRecruiter",
    "united kingdom": "LinkedIn, Indeed, Reed, Totaljobs, Glassdoor",
    "germany": "LinkedIn, StepStone, Indeed, XING",
    "canada": "LinkedIn, Indeed, Glassdoor, Job Bank",
    "australia": "LinkedIn, Seek, Indeed",
}

def get_first_number(text):
    # "3-5 years" -> 3
    number = ""
    for ch in text:
        if ch.isdigit():
            number = number + ch
        elif number != "":
            break
    if number == "":
        return None
    return int(number)


def get_days_old(date_text):
    try:
        posted = datetime.strptime(date_text[:10], "%Y-%m-%d")
        return (datetime.now() - posted).days
    except:
        return None


def check_job(job, profile):
    years = profile["years_experience"]
    wanted = " ".join(profile["job_titles"]).lower()

    title = job.get("title", "").lower()
    for ch in "-,()/|":
        title = title.replace(ch, " ")
    words = title.split()

    if years < 3:
        senior_words = ["senior", "sr", "sr.", "lead", "principal", "staff", "head", "director", "vp", "architect", "manager"]
    elif years < 6:
        senior_words = ["principal", "staff", "head", "director", "vp"]
    else:
        senior_words = []

    for word in senior_words:
        # if they are looking for manager jobs themself then dont skip those
        if word in words and word not in wanted:
            return "too senior (" + word + ")"

    if years >= 2 and ("intern" in words or "internship" in words):
        return "internship"

    needed = get_first_number(job.get("experience", ""))
    if needed is not None and needed > years + 2:
        return "needs " + str(needed) + "+ years"

    # we only want latest jobs, if we don't know the date it could be an old closed job
    days = get_days_old(job.get("posted", ""))
    if days is None:
        return "no posted date"
    if days > profile["max_days_old"]:
        return "posted " + str(days) + " days ago"

    return ""


def search_jobs(job_title, place, profile):
    if place == "remote":
        where = "as remote jobs that people living in " + profile["country"] + " can apply for"
    else:
        where = "in " + place

    sites = JOB_SITES.get(profile["country"].lower(), "LinkedIn, Indeed, Glassdoor")
    days = profile["max_days_old"]
    years = profile["years_experience"]

    prompt = f"""Today is {date.today()}. Search the web for the latest job openings for "{job_title}" {where}, posted in the last {days} days.
The person has around {years} years of experience, so junior / mid level jobs are better, but don't leave out a job only because of that.
Look on job sites like {sites} and on company career pages too. Do at least 3 different searches.

Rules:
- Newest jobs first. Look for "posted today", "1 day ago", "3 days ago" etc.
- For "posted" give the date it was posted as YYYY-MM-DD. If the page says "3 days ago", count back from today. If you really can't tell, leave it empty.
- Only real single job posts. No "500 python jobs in X" pages, no salary pages, no ads.
- Use the exact link you found. Never make up a link.
- Up to 12 jobs.
- Always reply with the json, even if you found only 1 or 2 jobs. Don't ask me anything.

Reply with only json:
{{"jobs": [{{"title": "", "company": "", "location": "", "url": "", "site": "LinkedIn / Naukri / company site / ...", "posted": "YYYY-MM-DD", "experience": "like 0-2 years or empty", "skills": ["skills they ask for"], "salary": "empty if not shown", "summary": "1-2 lines about the job"}}]}}
"""

    answer, search_results = llm.search_web(prompt)
    if answer is None:
        return []

    data = llm.get_json(answer)
    if data is None or "jobs" not in data:
        print("  Could not understand Groq's answer")
        return []

    jobs = []
    for job in data["jobs"]:
        url = job.get("url", "")
        # check the link was really in the search results, ai sometimes makes up links
        short_url = url.replace("https://", "").replace("http://", "").replace("www.", "")
        short_url = short_url.split("?")[0].rstrip("/")
        if short_url == "" or short_url not in search_results:
            print("  Skipping", job.get("title"), "- link looks made up")
            continue
        jobs.append(job)
    return jobs


def save_found_jobs(conn, jobs, profile):
    # checks every job and saves it. returns what happened so fetch and the agent can show it
    new_jobs = []
    skipped = []
    already_have = 0

    for job in jobs:
        if job.get("title", "") == "" or job.get("company", "") == "":
            continue

        if database.job_exists(conn, job):
            already_have += 1
            continue

        reason = check_job(job, profile)
        if reason != "":
            database.add_job(conn, job, "filtered", reason)
            skipped.append(job["title"] + " @ " + job["company"] + " (" + reason + ")")
            print(f"  - skipped: {job['title']} @ {job['company']} ({reason})")
        else:
            database.add_job(conn, job, "new")
            new_jobs.append(job["title"] + " @ " + job["company"])
            print(f"  + {job['title']} @ {job['company']} ({job.get('location', '')})")

    return new_jobs, skipped, already_have


def fetch_jobs(conn, profile, how_many=3):
    # make every title + city combo, then pick a few random ones
    searches = []
    for job_title in profile["job_titles"]:
        for city in profile["locations"]:
            searches.append([job_title, city])
        if profile["remote_ok"]:
            searches.append([job_title, "remote"])

    random.shuffle(searches)
    searches = searches[:how_many]

    new_jobs = 0
    skipped = 0
    already_have = 0

    for i in range(len(searches)):
        job_title = searches[i][0]
        place = searches[i][1]
        print(f"[{i + 1}/{len(searches)}] Searching the web: {job_title} - {place} (takes 15-40 sec)")

        jobs = search_jobs(job_title, place, profile)

        found, not_good, had = save_found_jobs(conn, jobs, profile)
        new_jobs += len(found)
        skipped += len(not_good)
        already_have += had

        if llm.search_limit_over:
            break

    print()
    print("New jobs:", new_jobs, "| skipped:", skipped, "| already had:", already_have)
    if new_jobs > 0:
        print("Next: python main.py score")
