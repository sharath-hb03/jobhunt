import os
from datetime import date

import llm
import profiles


def make_interview_guide(job, profile_name):
    folder = profiles.get_folder(profile_name)

    resume_text = ""
    if os.path.exists(folder + "/resume.txt"):
        f = open(folder + "/resume.txt", encoding="utf-8")
        resume_text = f.read()
        f.close()

    # free plan has a token limit per minute, so only first 5000 characters of the resume
    short_resume = resume_text[:5000]

    prompt = f"""Today is {date.today()}. Help this candidate get ready for an interview for this job.

JOB
Title: {job['title']}
Company: {job['company']}
Location: {job['location']}
Link: {job['url']}
About the job: {job['summary']}
Skills asked: {job['skills']}
Experience asked: {job['experience']}

First open the job link and read the full job description (if it doesn't open, search for the job).
Then search for interview experiences at {job['company']} for this kind of role (Glassdoor, AmbitionBox, LeetCode discuss, blogs) to see what they really ask.

Then write the guide in markdown with these sections:

## 1. The role in simple words
What this job is day to day, and the 5-6 skills that matter most.

## 2. Interview process
The rounds, based on what you found. If you found nothing for this company, say so and give the usual rounds for this kind of role.

## 3. Technical questions
12 questions they will most likely ask. Mix easy and hard. Give a short correct answer for each (3-6 lines, code only if really needed).

## 4. Questions about your resume
6 questions about the candidate's own projects and experience, with answers using only facts from the resume.

## 5. HR / behavioral questions
6 common ones (why this company, a challenge you faced, a mistake you made, etc) with answers in STAR format from the candidate's real experience.
Also write a full 60 second "tell me about yourself" answer.

## 6. Gaps to work on
Skills the job wants that the resume doesn't show. For each one: what to study and how to answer honestly if they ask.

## 7. Questions to ask them
5 good questions.

Rules: don't make up experience the candidate doesn't have. Keep answers short and easy to say out loud.

CANDIDATE RESUME
{short_resume}
"""

    print("Making interview guide for", job["title"], "@", job["company"])
    print("Groq will read the job post and look up interview experiences, takes 30-60 sec...")

    answer, search_results = llm.search_web(prompt, max_tokens=5000)
    if answer is None or answer.strip() == "":
        print("Didn't get anything back, try again later")
        return

    os.makedirs(folder + "/interview_prep", exist_ok=True)
    file_path = folder + "/interview_prep/job_" + str(job["id"]) + ".md"

    f = open(file_path, "w", encoding="utf-8")
    f.write("# Interview guide: " + job["title"] + " at " + job["company"] + "\n\n")
    f.write("Job link: " + job["url"] + "  \n")
    f.write("Made on: " + str(date.today()) + "\n\n")
    f.write("_Written by AI, double check the technical answers._\n\n")
    f.write(answer)
    f.close()

    print("Saved:", file_path)
