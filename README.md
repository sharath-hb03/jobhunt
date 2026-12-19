# jobhunt

A python tool that searches the web for jobs that match your resume, gives each job a score and shows the apply links.
It can also make an interview guide for a job.

Works with any resume. More than one person can use it, everyone gets their own profile.
Uses Groq for the AI part (free plan is enough).

## Setup

```
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

Copy `.env.example` to `.env` and put your Groq key in it. Get a free key here: https://console.groq.com/keys

## How to use

```
python main.py setup my_resume.pdf     make a profile from a resume (pdf, docx or txt)
python main.py fetch                   search the web for jobs (3 searches, or "fetch 5" for 5)
python main.py score                   give the new jobs a score out of 100
python main.py list                    best jobs first, with apply links
python main.py list applied            jobs with a status: applied, interview, rejected, offer, skipped, filtered, all
python main.py show 5                  everything about job 5
python main.py status 5 applied        change status of job 5
python main.py prep 5                  interview guide for job 5
python main.py run                     fetch + score + list
python main.py agent                   AI agent finds jobs on its own (goal: 10 jobs with score 75+)
python main.py agent find 5 remote jobs with score 80+     same with your own goal
python main.py profiles                see all profiles
python main.py use rohan_verma         switch profile
```

Interview guides are saved in `profiles/<name>/interview_prep/`.
Your settings (job titles, cities, remote, how old the jobs can be) are in `profiles/<name>/profile.json`, you can change them there.

## How it works

- `setup` sends the resume to Groq and gets back the skills, experience, job titles etc.
- `fetch` uses Groq web search to find jobs on LinkedIn, Naukri, Indeed, company sites and so on.
  If Groq gives a link that wasn't really in the search results, the job is thrown away.
  Only the latest jobs are kept: anything older than 7 days (you can change it in profile.json) or with no posted date is skipped,
  so you don't end up with old closed jobs. Jobs that are too senior or need a lot more experience are skipped too.
- `score` sends 8 jobs at a time to Groq and gets a score, a reason and the missing skills.
- `prep` makes Groq open the job post, look up interview experiences for that company and write the guide.

## Agent mode

`python main.py agent` gives the AI a goal and 3 tools, and it decides by itself what to do:

- `search_jobs(job_title, place)` - web search, new jobs get checked and saved
- `score_jobs()` - scores the new jobs
- `get_good_jobs(min_score)` - shows saved jobs above a score

The agent looks at what's saved, searches, scores, checks how close it is to the goal, and if a search didn't
give good jobs it tries something else (a similar job title, another city, remote). It stops when the goal is
reached, or after 5 searches / 15 steps, and writes a summary.

The loop is in `agent.py`: send the chat + tools to Groq -> Groq says which tool to run -> we run it ->
send back the result -> repeat until Groq answers without calling a tool.

## Groq free plan limits

Free plan gives 200k tokens a day for each model, and one web search uses around 50k-95k tokens. So:

- web search and prep use `openai/gpt-oss-120b`, and `openai/gpt-oss-20b` when the first one is used up
- reading the resume and scoring use `qwen/qwen3.8-27b`

That's around 4-6 searches a day. When the limit is over it just stops, whatever it found is saved.
