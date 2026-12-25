#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Deploy selected files to chinaselection-01/ssmug-site via GitHub Contents API.
Usage: python3 geo-pipeline/deploy_files.py "commit message" rel1 rel2 ...
"""
import base64
import json
import subprocess
import sys
import time

ROOT = "/Users/mapingyuan/WorkBuddy/2026-10-17-20-16-17/ssmug-site"
REPO = "chinaselection-01/ssmug-site"
GH = "/opt/homebrew/bin/gh"


def api(method, path, payload=None, retries=5):
    cmd = [GH, "api", "-X", method, "repos/" + REPO + "/contents/" + path]
    if payload is not None:
        cmd += ["--input", "-"]
    last = ""
    for attempt in range(retries):
        r = subprocess.run(cmd, input=json.dumps(payload) if payload else None,
                           text=True, capture_output=True)
        if r.returncode == 0:
            return json.loads(r.stdout) if r.stdout.strip() else {}
        last = r.stderr.strip()
        if "404" in last or "Not Found" in last:
            raise RuntimeError("NOT_FOUND " + last)
        time.sleep(2 + attempt * 2)
    raise RuntimeError("gh api %s %s failed after %d retries: %s" % (method, path, retries, last))


def main():
    msg = sys.argv[1]
    files = sys.argv[2:]
    for rel in files:
        rel = rel.lstrip("/")
        b64 = base64.b64encode(open(ROOT + "/" + rel, "rb").read()).decode()
        payload = {"message": msg, "content": b64}
        try:
            cur = api("GET", rel)
            if cur.get("sha"):
                payload["sha"] = cur["sha"]
        except RuntimeError as e:
            if "NOT_FOUND" not in str(e):
                raise
        out = api("PUT", rel, payload)
        print("OK", rel, "->", out.get("commit", {}).get("sha", "")[:10])


if __name__ == "__main__":
    main()
