import os
import json


def get_folder(name):
    return "profiles/" + name


def save_profile(name, profile):
    os.makedirs(get_folder(name), exist_ok=True)
    f = open(get_folder(name) + "/profile.json", "w", encoding="utf-8")
    json.dump(profile, f, indent=2)
    f.close()


def load_profile(name):
    path = get_folder(name) + "/profile.json"
    if not os.path.exists(path):
        return None
    f = open(path, encoding="utf-8")
    profile = json.load(f)
    f.close()
    return profile


def get_current_profile():
    if not os.path.exists("profiles/current.txt"):
        return None
    f = open("profiles/current.txt", encoding="utf-8")
    name = f.read().strip()
    f.close()
    return name


def set_current_profile(name):
    os.makedirs("profiles", exist_ok=True)
    f = open("profiles/current.txt", "w", encoding="utf-8")
    f.write(name)
    f.close()


def get_all_profiles():
    names = []
    if not os.path.exists("profiles"):
        return names
    for name in os.listdir("profiles"):
        if os.path.exists("profiles/" + name + "/profile.json"):
            names.append(name)
    return names
