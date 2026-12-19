import os
import re
import json

from groq import Groq
from dotenv import load_dotenv

load_dotenv()

api_key = os.getenv("GROQ_API_KEY")
if not api_key:
    print("GROQ_API_KEY not found. Put it in the .env file")
    exit()

# max_retries so it waits and tries again when we hit the per minute limit
client = Groq(api_key=api_key, max_retries=4)

# on the free plan every model has its own daily limit.
# so qwen does the normal work and gpt-oss does the web search (only gpt-oss can search)
MODEL = os.getenv("GROQ_MODEL", "qwen/qwen3.8-27b")
SEARCH_MODELS = ["openai/gpt-oss-120b", "openai/gpt-oss-20b"]

used_up_models = []
# 2 different flags, search can be over for today while scoring still works
ai_limit_over = False
search_limit_over = False


def get_json(text):
    # sometimes ai puts ```json around the json or writes something before it
    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end == -1:
        return None
    try:
        return json.loads(text[start:end + 1])
    except:
        return None


def ask_ai(prompt):
    global ai_limit_over
    try:
        response = client.chat.completions.create(
            model=MODEL,
            messages=[{"role": "user", "content": prompt}],
            response_format={"type": "json_object"},
            max_completion_tokens=3000,
        )
    except Exception as e:
        if "per day" in str(e):
            print("Groq daily limit is over for", MODEL, "- try again later")
            ai_limit_over = True
        else:
            print("Groq error:", e)
        return None

    text = response.choices[0].message.content
    return get_json(text)


def ask_ai_with_tools(messages, tools):
    # used by the agent. the ai either answers or asks us to run one of the tools
    global ai_limit_over
    for attempt in range(3):
        try:
            response = client.chat.completions.create(
                model=MODEL,
                messages=messages,
                tools=tools,
                tool_choice="auto",
                max_completion_tokens=1500,
            )
            return response.choices[0].message
        except Exception as e:
            # sometimes the ai writes the tool call wrong, just ask again
            if "tool_use_failed" in str(e):
                print("  (ai wrote a broken tool call, asking again...)")
                continue
            if "per day" in str(e):
                print("Groq daily limit is over for", MODEL, "- try again later")
                ai_limit_over = True
            else:
                print("Groq error:", e)
            return None

    print("AI kept writing broken tool calls")
    return None


def search_web(prompt, max_tokens=4000):
    global search_limit_over
    for model in SEARCH_MODELS:
        if model in used_up_models:
            continue

        try:
            response = client.chat.completions.create(
                model=model,
                messages=[{"role": "user", "content": prompt}],
                tools=[{"type": "browser_search"}],
                reasoning_effort="low",
                max_completion_tokens=max_tokens,
            )
        except Exception as e:
            if "per day" in str(e):
                print("  " + model + " daily limit is over, trying the next model...")
                used_up_models.append(model)
                continue
            print("Groq error:", e)
            return None, ""

        message = response.choices[0].message
        answer = message.content
        if answer is None:
            answer = ""
        # remove the 【1†L2-L5】 marks it puts everywhere
        answer = re.sub("【.*?】", "", answer)

        # keep everything the search gave back, so we can check the links later
        search_results = ""
        if message.executed_tools:
            for tool in message.executed_tools:
                search_results = search_results + str(tool)

        return answer, search_results

    print("All search models are used up for today. Try again later.")
    search_limit_over = True
    return None, ""
