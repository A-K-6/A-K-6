"""Generate both public portfolio data and the marked README sections."""
import json
import re
import subprocess
import textwrap
from concurrent.futures import ThreadPoolExecutor
from html import escape
from pathlib import Path
from urllib.parse import quote

names = {
    "time-left": ("Time Left", "⏳"), "featherclip": ("FeatherClip", "🪶"),
    "Daad": ("Daad", "☎️"), "v2ray_scrapper": ("V2Ray Scrapper", "🌐"),
    "NetMonitor": ("NetMonitor", "📡"), "obsidian-finance": ("Obsidian Finance", "🧾"),
    "rust-embedding-runtime": ("Rust Embedding Runtime", "🧠"),
    "codebase-memory-mcp": ("Codebase Memory MCP", "🔎"),
    "v2ray_scrapper_repo": ("V2Ray configurations", "📋"),
}
groups = ["Start here", "More tools", "Lab", "Archive"]
feed = "v2ray_scrapper_repo"


def fetch(path):
    return json.loads(subprocess.check_output(["gh", "api", path]))


def collect():
    repos = []
    for page in range(1, 1000):
        batch = fetch(f"users/A-K-6/repos?type=owner&per_page=100&page={page}")
        repos.extend(r for r in batch if not r["private"] and "showcase" in r["topics"]
                     and r["name"] not in ("A-K-6", "A-K-6.github.io"))
        if len(batch) < 100:
            break
    order = list(names)
    repos.sort(key=lambda r: (order.index(r["name"]) if r["name"] in names else len(order),
                              r["name"].lower()))
    with ThreadPoolExecutor(4) as pool:
        items = list(pool.map(project, repos))
    by_id = {p["repo"]: p for p in items}
    cli = by_id.get("v2ray_scrapper")
    if cli and feed in by_id and cli["group"] == by_id[feed]["group"] == 1:
        cli["feed"] = by_id[feed]["url"]
        items.remove(by_id[feed])
    return sorted(items, key=lambda p: p["group"])


def summary(body):
    for line in (body or "").splitlines():
        line = re.sub(r"^[#*+> -]+", "", line).replace("**", "").replace("`", "").strip()
        line = re.sub(r"\[([^]]+)\]\([^)]+\)", r"\1", line)
        line = re.split(r"(?<=\.)\s+", line, maxsplit=1)[0]
        if len(line) >= 16 and not re.search(r"https?://|<|\|", line):
            return textwrap.shorten(line, width=155, placeholder="…")
    return ""


# Condense existing long descriptions only until their authors change them.
short_copy = {
    "This tool actively scrapes V2Ray subscription links, validates them, tests their real-world latency using the Xray core, and exposes the working servers via a REST API. It ensures you always have a fresh list of high-speed, functional proxies.": "Collect, test and serve proxy subscriptions with a single Go CLI.",
    "NetMonitor is a high-performance, real-time network monitoring tool for Linux that leverages the power of eBPF for deep packet insights and Rust for a modern, secure Terminal User Interface (TUI).": "Watch Linux network traffic in real time from the terminal with eBPF."
}


def project(r):
    slug = r["name"]
    title, icon = names.get(slug, (slug.replace("-", " ").replace("_", " "), "🔧"))
    topics = r["topics"]
    group = 3 if r["archived"] else 2 if "experimental" in topics else 0 if "featured" in topics else 1
    url = r["html_url"]
    if not r["fork"] and (r["homepage"] or "").startswith("https://a-k-6.github.io/"):
        url = r["homepage"]
    item = dict(repo=slug, name=title, icon=icon, url=url, group=group,
                description=" ".join((r["description"] or "").split()))
    item["description"] = short_copy.get(item["description"], item["description"])
    if group == 3 or slug == feed:
        return item
    path = "repos/A-K-6/" + slug
    releases = [x for x in fetch(path + "/releases?per_page=100")
                if x["published_at"] and not x["draft"]]
    if releases:
        rel = max(releases, key=lambda x: x["published_at"])
        tag = rel["tag_name"]
        sha = fetch(path + "/commits/" + quote(tag, safe=""))["sha"]
        item["release"] = dict(date=rel["published_at"], tag=tag, url=rel["html_url"],
                               note=summary(rel["body"]), sha=sha)
    try:
        head = fetch(path + "/commits?per_page=1")[0]
    except subprocess.CalledProcessError:
        if r["size"] == 0:
            return item
        raise
    item["commit"] = dict(date=head["commit"]["committer"]["date"], sha=head["sha"],
                          url=head["html_url"])
    return item


def md(text):
    return re.sub(r"([\\*\[\]_`~])", r"\\\1", escape(text, quote=False))


def render(items, original):
    rows = []
    for i, label in enumerate(groups):
        selected = [p for p in items if p["group"] == i]
        if selected:
            rows.extend([f"## {label}", ""])
        for p in selected:
            row = f'{p["icon"]} **[{md(p["name"])}]({p["url"]})**'
            if p["description"]:
                row += " — " + md(p["description"])
            if "feed" in p:
                row += f' [Updated configurations ↗]({p["feed"]})'
            rows.append("- " + row)
        if selected:
            rows.append("")
    updates = []
    for key, title, count in [("commit", "**Recent code updates**", 3),
                              ("release", "## Latest releases", 4)]:
        recent = sorted((p for p in items if key in p), key=lambda p:p[key]["date"], reverse=True)
        if recent:
            updates.extend([title, ""])
        for p in recent[:count]:
            x = p[key]
            label = md(p["name"] + " " + x.get("tag", "")).strip()
            note = " — " + md(x["note"]) if x.get("note") else ""
            updates.append(f'- {x["date"][:10]} · [{label}]({x["url"]}){note}')
        updates.append("")
    for key, lines in [("projects", rows), ("updates", updates)]:
        start, end = [f"<!-- {key}:{side} -->" for side in ("start", "end")]
        if original.count(start) != 1 or original.count(end) != 1:
            raise ValueError("Check README markers")
        original = original[:original.index(start)] + "\n".join([start, ""] + lines + [end]) + original.split(end)[1]
    return original


if __name__ == "__main__":
    items = collect()
    path = Path("README.md")
    path.write_text(render(items, path.read_text()))
    Path("projects.json").write_text(json.dumps(items, ensure_ascii=False, indent=2) + "\n")
