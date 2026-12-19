import os
import shutil
from datetime import date

from docx import Document
from pypdf import PdfReader

import llm
import profiles

def read_resume(path):
    text = ""
    if path.lower().endswith(".pdf"):
        reader = PdfReader(path)
        for page in reader.pages:
            text = text + page.extract_text() + "\n"
    elif path.lower().endswith(".docx"):
        doc = Document(path)
        for para in doc.paragraphs:
            text = text + para.text + "\n"
        # some resume templates are made with tables
        for table in doc.tables:
            for row in table.rows:
                for cell in row.cells:
                    text = text + cell.text + " "
                text = text + "\n"
    elif path.lower().endswith(".txt"):
        f = open(path, encoding="utf-8")
        text = f.read()
        f.close()
    else:
        print("Only pdf, docx or txt resumes please")
    return text


def ask(question, default):
    answer = input(question + " [" + default + "]: ").strip()
    if answer == "":
        return default
    return answer


def setup(resume_path, name=None):
    if not os.path.exists(resume_path):
        print("File not found:", resume_path)
        return

    print("Reading resume...")
    text = read_resume(resume_path)
    if len(text) < 200:
        print("Could not get text from this resume. If it's a scanned pdf, try a docx or normal pdf.")
        return

    print("Sending it to Groq...")
    short_text = text[:12000]

    prompt = f"""Read this resume and give me the details. Today's date is {date.today()}.

Reply in json with these keys:
{{
  "name": "full name",
  "email": "",
  "phone": "",
  "city": "city they live in now",
  "country": "country name in english (guess from phone code or city if not written)",
  "years_experience": 0,
  "current_title": "",
  "skills": ["main skills, max 25, most important first"],
  "job_titles": ["3 to 5 job titles this person should search for at their level, like Python Developer, Backend Engineer"],
  "summary": "2-3 lines about the person",
  "education": "highest degree, college, year",
  "links": {{"linkedin": "", "github": "", "portfolio": ""}}
}}

years_experience is total full time work experience in years as a number. Internships count half. "Present" means today. 0 for freshers.
If something is not in the resume leave it empty. Don't make up anything.

Resume:
{short_text}
"""
    profile = llm.ask_ai(prompt)
    if profile is None:
        print("Something went wrong, try again")
        return

    try:
        years = float(profile.get("years_experience", 0))
    except:
        years = 0
    profile["years_experience"] = years

    # sometimes these come back as null
    for key in ["name", "city", "country", "current_title"]:
        if profile.get(key) is None:
            profile[key] = ""

    print()
    print("Name:      ", profile.get("name"))
    print("Title:     ", profile.get("current_title"))
    print("Experience:", years, "years")
    print("Lives in:  ", profile.get("city"), profile.get("country"))
    print("Skills:    ", ", ".join(profile.get("skills", [])))
    print()
    print("Few questions (press enter to keep what's in the brackets)")
    print()

    cities = ask("Which cities do you want to work in? (comma separated)", profile["city"])
    remote = ask("Remote jobs ok? (y/n)", "y")
    titles = ask("Job titles to search for", ", ".join(profile.get("job_titles", [])))
    days = ask("Only jobs posted in the last how many days?", "7")

    profile["locations"] = []
    for city in cities.split(","):
        if city.strip() != "":
            profile["locations"].append(city.strip())

    profile["job_titles"] = []
    for title in titles.split(","):
        if title.strip() != "":
            profile["job_titles"].append(title.strip())

    profile["remote_ok"] = remote.lower() == "y"

    if days.isdigit():
        profile["max_days_old"] = int(days)
    else:
        profile["max_days_old"] = 7

    if name is None:
        name = profile["name"].lower().replace(" ", "_")
        if name == "":
            name = "me"

    folder = profiles.get_folder(name)
    os.makedirs(folder, exist_ok=True)

    # keep a copy of the resume, prep needs the text later
    shutil.copy(resume_path, folder + "/" + os.path.basename(resume_path))
    f = open(folder + "/resume.txt", "w", encoding="utf-8")
    f.write(text)
    f.close()

    profiles.save_profile(name, profile)
    profiles.set_current_profile(name)

    print()
    print("Saved profile:", name)
    print("You can change things later in", folder + "/profile.json")
    print("Next: python main.py fetch")
