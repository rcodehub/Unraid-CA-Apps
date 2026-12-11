#!/usr/bin/env python3
"""Pull each app's Unraid template from its own repository into templates/.

For every app in apps.json: read its latest GitHub release, take the template and icon as they
are at that release's tag (or the template attached to the release, for apps whose publish
workflow fills it in, e.g. "asset": "unraid-template.xml"), and write templates/<name>.xml and templates/<name>.png with
  <Date>        = the release's publish date (America/New_York),
  <TemplateURL> and <Icon> pointing at this repository.
Only published releases are copied, never unreleased work on an app's main branch. Apps
without a release yet are skipped. Nothing is written when nothing changed.

usage: pull_templates.py [apps.json] [templates dir]   (GITHUB_TOKEN, if set, raises API limits)
"""
import json
import os
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

CA_RAW = "https://raw.githubusercontent.com/rcodehub/Unraid-CA-Apps/main/templates"
NAME_RE = re.compile(r"[a-z0-9][a-z0-9-]*")
REPO_RE = re.compile(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+")
PATH_RE = re.compile(r"[A-Za-z0-9_.][A-Za-z0-9_./-]*")
MAX_BYTES = 2 * 1024 * 1024


def fetch(url):
    headers = {"User-Agent": "Unraid-CA-Apps-template-pull"}
    token = os.environ.get("GITHUB_TOKEN")
    if token and url.startswith("https://api.github.com/"):
        headers["Authorization"] = f"Bearer {token}"
        headers["Accept"] = "application/vnd.github+json"
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=30) as resp:
        data = resp.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError(f"{url} is too large")
    return data


def latest_release(repo, get=fetch):
    """(tag, publish date YYYY-MM-DD in New York, {asset name: download URL}) of the latest
    release, or None."""
    try:
        data = json.loads(get(f"https://api.github.com/repos/{repo}/releases/latest"))
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        raise
    published = datetime.fromisoformat(data["published_at"].replace("Z", "+00:00"))
    assets = {a["name"]: a["browser_download_url"] for a in data.get("assets") or []
              if str(a.get("browser_download_url", "")).lower().startswith(f"https://github.com/{repo}/releases/download/".lower())}
    return data["tag_name"], published.astimezone(ZoneInfo("America/New_York")).strftime("%Y-%m-%d"), assets


def stamp(xml, name, date):
    """The template as this repository serves it."""
    for tag, value in (("Date", date), ("TemplateURL", f"{CA_RAW}/{name}.xml"), ("Icon", f"{CA_RAW}/{name}.png")):
        new, count = re.subn(rf"<{tag}>.*?</{tag}>|<{tag}\s*/>", f"<{tag}>{value}</{tag}>", xml, count=1, flags=re.S)
        if not count:  # add it before </Container>
            new = re.sub(r"(\s*)</Container>", rf"\1  <{tag}>{value}</{tag}>\1</Container>", xml, count=1)
        xml = new
    root = ET.fromstring(xml.encode("utf-8"))  # must still be a valid template
    if root.tag != "Container" or not (root.findtext("Name") or "").strip():
        raise ValueError("not an Unraid template (no <Container> with a <Name>)")
    return xml


def check_app(app):
    if not (NAME_RE.fullmatch(app.get("name", "")) and REPO_RE.fullmatch(app.get("repo", ""))
            and PATH_RE.fullmatch(app.get("template", "")) and ".." not in app["template"]
            and (not app.get("icon") or (PATH_RE.fullmatch(app["icon"]) and ".." not in app["icon"]))
            and (not app.get("asset") or PATH_RE.fullmatch(app["asset"]) and "/" not in app["asset"])):
        raise ValueError(f"bad entry in apps.json: {app}")


def pull(app, out_dir, get=fetch):
    """Update one app's files. Returns 'updated', 'unchanged' or 'no release'."""
    check_app(app)
    release = latest_release(app["repo"], get)
    if release is None:
        return "no release"
    tag, date, assets = release
    raw = f"https://raw.githubusercontent.com/{app['repo']}/{tag}"
    if app.get("asset"):
        if app["asset"] not in assets:
            raise ValueError(f"release {tag} has no attached {app['asset']}")
        source = get(assets[app["asset"]])
    else:
        source = get(f"{raw}/{app['template']}")
    xml = stamp(source.decode("utf-8"), app["name"], date)
    files = {out_dir / f"{app['name']}.xml": xml.encode("utf-8")}
    if app.get("icon"):
        icon = get(f"{raw}/{app['icon']}")
        if not icon.startswith(b"\x89PNG\r\n\x1a\n"):
            raise ValueError(f"{app['icon']} is not a PNG")
        files[out_dir / f"{app['name']}.png"] = icon
    changed = False
    for path, data in files.items():
        if not path.exists() or path.read_bytes() != data:
            path.write_bytes(data)
            changed = True
    return f"updated to {tag}" if changed else f"unchanged ({tag})"


def main(argv):
    apps_file = Path(argv[1] if len(argv) > 1 else "apps.json")
    out_dir = Path(argv[2] if len(argv) > 2 else "templates")
    apps = json.loads(apps_file.read_text(encoding="utf-8"))["apps"]
    failed = 0
    for app in apps:
        try:
            print(f"{app.get('name')}: {pull(app, out_dir)}")
        except Exception as e:  # one broken app must not stop the others
            failed += 1
            print(f"::error::{app.get('name')}: {e}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
