import json

import llm
import score
import search
import database

MAX_STEPS = 15      # so the agent can't go on forever
MAX_SEARCHES = 5    # web searches are heavy, free plan only allows a few a day

# the tools the ai is allowed to use. groq reads the descriptions to decide which one to call
TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "search_jobs",
            "description": "Search the web for jobs for one job title in one place. "
                           "New jobs get saved automatically. Jobs that are too senior, too old or have no date are skipped.",
            "parameters": {
                "type": "object",
                "properties": {
                    "job_title": {"type": "string", "description": "like Python Developer"},
                    "place": {"type": "string", "description": "a city like Bengaluru, or the word remote"},
                },
                "required": ["job_title", "place"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "score_jobs",
            "description": "Score all the new jobs (not scored yet) from 0 to 100 against the person's resume.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_good_jobs",
            "description": "Get the saved jobs that have a score of min_score or more.",
            "parameters": {
                "type": "object",
                "properties": {
                    "min_score": {"type": "integer", "description": "like 75"},
                },
                "required": ["min_score"],
            },
        },
    },
]


def tool_search_jobs(conn, profile, job_title, place, searches_done):
    if len(searches_done) >= MAX_SEARCHES:
        return "No searches left in this run. Don't call search_jobs again."

    key = (job_title + " | " + place).lower()
    if key in searches_done:
        return "You already searched this. Try a different job title or place."
    searches_done.append(key)

    print(f"   searching the web for {job_title} - {place} (takes 15-40 sec)...")
    jobs = search.search_jobs(job_title, place, profile)
    if llm.search_limit_over:
        return "Web search limit is over for today. Don't call search_jobs again."

    new_jobs, skipped, already_have = search.save_found_jobs(conn, jobs, profile)

    result = "Found " + str(len(new_jobs)) + " new jobs"
    if len(new_jobs) > 0:
        result += ": " + "; ".join(new_jobs)
    result += ". Skipped " + str(len(skipped))
    if len(skipped) > 0:
        result += ": " + "; ".join(skipped[:5])
    result += ". Already had " + str(already_have) + "."
    result += " Searches left: " + str(MAX_SEARCHES - len(searches_done)) + "."
    return result


def tool_score_jobs(conn, profile):
    scored = score.score_jobs(conn, profile)
    if len(scored) == 0:
        if llm.ai_limit_over:
            return "Can't score, the AI limit is over for today."
        return "There were no new jobs to score."
    return "Scored " + str(len(scored)) + " jobs: " + "; ".join(scored)


def tool_get_good_jobs(conn, min_score):
    jobs = database.get_good_jobs(conn, min_score)
    if len(jobs) == 0:
        return "No saved jobs with score " + str(min_score) + " or more yet."

    result = str(len(jobs)) + " jobs with score " + str(min_score) + " or more: "
    for job in jobs[:15]:
        result += f"#{job['id']} {job['title']} @ {job['company']} ({job['location']}) = {job['score']}; "
    return result


def run_tool(name, args, conn, profile, searches_done):
    if name == "search_jobs":
        return tool_search_jobs(conn, profile, args.get("job_title", ""), args.get("place", ""), searches_done)
    if name == "score_jobs":
        return tool_score_jobs(conn, profile)
    if name == "get_good_jobs":
        try:
            min_score = int(args.get("min_score", 75))
        except:
            min_score = 75
        return tool_get_good_jobs(conn, min_score)
    return "There is no tool called " + name


def run_agent(conn, profile, goal):
    places = ", ".join(profile["locations"])
    if profile["remote_ok"]:
        places += ", remote"

    system_prompt = f"""You are a job hunting agent. You work for this person:

{score.candidate_text(profile)}
Job titles they want: {", ".join(profile["job_titles"])}
Places they want: {places}

Use the tools to reach the goal the user gives you.

How to work:
1. First call get_good_jobs to see what is already saved.
2. Then search, score the new jobs, and check get_good_jobs again.
3. If a search finds nothing good, try something different: a similar job title (like Django Developer for a Python person), another city, or remote.
4. You can do at most {MAX_SEARCHES} searches. Stop when the goal is reached or when no searches are left.
5. When you stop, don't call a tool. Just write a short summary: how many good jobs were found, with their # numbers, and what you tried.
"""

    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": "Goal: " + goal},
    ]
    searches_done = []

    print("Goal:", goal)

    for step in range(1, MAX_STEPS + 1):
        message = llm.ask_ai_with_tools(messages, TOOLS)
        if message is None:
            print("Agent stopped, Groq didn't answer.")
            return

        if message.content:
            print()
            print("Agent:", message.content.strip())

        # no tool call means the agent thinks it is done
        if not message.tool_calls:
            return

        # put the agent's tool calls in the history, so next time it knows what it asked for
        calls = []
        for call in message.tool_calls:
            calls.append({
                "id": call.id,
                "type": "function",
                "function": {"name": call.function.name, "arguments": call.function.arguments},
            })
        messages.append({"role": "assistant", "content": message.content, "tool_calls": calls})

        # run every tool it asked for and give it the results back
        for call in message.tool_calls:
            name = call.function.name
            try:
                args = json.loads(call.function.arguments)
            except:
                args = {}

            print()
            print(f"[step {step}] Agent runs: {name} {args}")
            result = run_tool(name, args, conn, profile, searches_done)
            print("   result:", result)

            messages.append({"role": "tool", "tool_call_id": call.id, "content": result})

    print()
    print("Agent used all", MAX_STEPS, "steps and stopped.")
