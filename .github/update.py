"""Refresh the profile from public projects only. Run from the repository root."""
import json
import re
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import quote

projects = {
    "time-left": "Time Left", "featherclip": "FeatherClip", "Daad": "Daad",
    "v2ray_scrapper": "V2Ray Scrapper", "NetMonitor": "NetMonitor",
    "obsidian-finance": "Obsidian Finance", "rust-embedding-runtime": "Rust Embedding Runtime",
}


def fetch(path):
    return json.loads(subprocess.check_output(["gh", "api", "repos/A-K-6/" + path]))


def activity(repo):
    name = projects[repo]
    url = f"https://github.com/A-K-6/{repo}"
    commit = fetch(repo + "/commits?per_page=1")[0]
    date = commit["commit"]["committer"]["date"]
    change = (date, f"[{name}]({url}/commit/{commit['sha']})")
    releases = []
    for item in fetch(repo + "/releases?per_page=10"):
        if item["draft"] or not item["published_at"]:
            continue
        tag = item["tag_name"]
        if re.fullmatch(r"[a-zA-Z0-9._+-]+", tag):
            releases.append((item["published_at"], f"[{name} {tag}]({url}/releases/tag/{quote(tag)})"))
    return change, max(releases, default=None)


with ThreadPoolExecutor(4) as pool:
    results = list(pool.map(activity, projects))

lines = ["<!-- updates:start -->", "", "**Recent code updates**", ""]
for date, link in sorted((c for c, _ in results), reverse=True)[:3]:
    lines.append(f"- {date[:10]} · {link}")
lines += ["", "## Latest releases", ""]
for date, link in sorted((r for _, r in results if r), reverse=True)[:4]:
    lines.append(f"- {date[:10]} · {link}")
lines += ["", "<!-- updates:end -->"]
path = Path("README.md")
content, count = re.subn(r"<!-- updates:start -->.*?<!-- updates:end -->",
                         lambda _: "\n".join(lines), path.read_text(), flags=re.S)
if count != 1:
    raise ValueError("Expected one profile update block")
path.write_text(content)
