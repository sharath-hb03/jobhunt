import sys

import database
import profiles
import resume
import search
import score
import prep
import agent

HELP = """
How to use:
  python main.py setup my_resume.pdf     make a profile from a resume (pdf, docx or txt)
  python main.py fetch                   search the web for jobs (add a number for more searches, like: fetch 5)
  python main.py score                   give the new jobs a score
  python main.py list                    show the best jobs with apply links
  python main.py list applied            show jobs with a status (applied, interview, rejected, offer, skipped, filtered, all)
  python main.py show 5                  show everything about job 5
  python main.py status 5 applied        change the status of job 5
  python main.py prep 5                  make an interview guide for job 5
  python main.py run                     fetch + score + list
  python main.py agent                   AI agent finds jobs on its own (default goal: 10 jobs with score 75+)
  python main.py agent find 5 remote jobs with score 80+     same, with your own goal
  python main.py profiles                show all profiles
  python main.py use rohan_verma         switch to another profile
"""

STATUSES = ["applied", "interview", "rejected", "offer", "skipped", "scored"]


def print_job(job):
    score = job["score"]
    if score is None:
        score = "--"

    print(f"#{job['id']}  [{score}] {job['title']} - {job['company']}")

    details = job["location"]
    if job["site"]:
        details += " | " + job["site"]
    if job["posted"]:
        details += " | posted " + job["posted"]
    if job["experience"]:
        details += " | " + job["experience"]
    if job["salary"]:
        details += " | " + job["salary"]
    if job["status"] not in ["new", "scored", "filtered"]:
        details += " | " + job["status"].upper() + " on " + job["updated"]
    print("     " + details)

    if job["why"]:
        print("     why: " + job["why"])
    if job["missing_skills"]:
        print("     missing: " + job["missing_skills"])
    if job["skip_reason"]:
        print("     skipped because: " + job["skip_reason"])
    print("     apply: " + job["url"])
    print()


def show_list(conn, status):
    jobs = database.get_jobs(conn, status)
    if len(jobs) == 0:
        print("No jobs with status:", status)

    # only show top 20
    for job in jobs[:20]:
        print_job(job)

    counts = database.count_jobs(conn)
    print("Total:", counts)
    if "new" in counts:
        print(counts["new"], "jobs not scored yet -> python main.py score")


def get_job_id():
    if len(sys.argv) < 3 or not sys.argv[2].isdigit():
        print("Give the job number, like: python main.py", sys.argv[1], "5")
        exit()
    return int(sys.argv[2])


# windows terminal crashes on some job titles without this
sys.stdout.reconfigure(encoding="utf-8")

if len(sys.argv) < 2:
    print(HELP)
    exit()

command = sys.argv[1]

# these 3 commands don't need a profile
if command == "setup":
    if len(sys.argv) < 3:
        print("Give the resume file, like: python main.py setup my_resume.pdf")
        exit()
    resume.setup(sys.argv[2])
    exit()

if command == "profiles":
    current = profiles.get_current_profile()
    for name in profiles.get_all_profiles():
        if name == current:
            print("*", name, "(using this one)")
        else:
            print(" ", name)
    exit()

if command == "use":
    if len(sys.argv) < 3 or profiles.load_profile(sys.argv[2]) is None:
        print("No such profile. See them with: python main.py profiles")
        exit()
    profiles.set_current_profile(sys.argv[2])
    print("Now using profile:", sys.argv[2])
    exit()

# everything else needs a profile
name = profiles.get_current_profile()
if name is None:
    print("No profile yet. First run: python main.py setup my_resume.pdf")
    exit()

profile = profiles.load_profile(name)
conn = database.connect(profiles.get_folder(name) + "/jobs.db")

if command == "fetch":
    how_many = 3
    if len(sys.argv) > 2 and sys.argv[2].isdigit():
        how_many = int(sys.argv[2])
    search.fetch_jobs(conn, profile, how_many)

elif command == "score":
    score.score_jobs(conn, profile)

elif command == "list":
    status = "scored"
    if len(sys.argv) > 2:
        status = sys.argv[2]
    print("Profile:", name)
    print()
    show_list(conn, status)

elif command == "show":
    job = database.get_job(conn, get_job_id())
    if job is None:
        print("No job with that number")
    else:
        for key in job.keys():
            if job[key] is not None and job[key] != "":
                print(key.ljust(15), job[key])

elif command == "status":
    job_id = get_job_id()
    if len(sys.argv) < 4 or sys.argv[3] not in STATUSES:
        print("Status should be one of:", ", ".join(STATUSES))
        exit()
    if database.get_job(conn, job_id) is None:
        print("No job with that number")
        exit()
    database.change_status(conn, job_id, sys.argv[3])
    print("Job", job_id, "is now", sys.argv[3])
    if sys.argv[3] == "interview":
        print("All the best! Get ready with: python main.py prep", job_id)

elif command == "prep":
    job = database.get_job(conn, get_job_id())
    if job is None:
        print("No job with that number")
    else:
        prep.make_interview_guide(job, name)

elif command == "run":
    search.fetch_jobs(conn, profile)
    print()
    score.score_jobs(conn, profile)
    print()
    show_list(conn, "scored")

elif command == "agent":
    goal = "Find 10 jobs with score 75 or more"
    if len(sys.argv) > 2:
        goal = " ".join(sys.argv[2:])
    agent.run_agent(conn, profile, goal)
    print()
    print("See all the jobs with: python main.py list")

else:
    print("Unknown command:", command)
    print(HELP)
