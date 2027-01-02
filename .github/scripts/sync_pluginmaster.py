#!/usr/bin/env python3
"""Sync selected pluginmaster.json entries from upstream repositories.

Rules live in .github/pluginmaster-sync.json:

    {
      "rules": [
        {
          "id": "slappy-grabby-cn",
          "upstream": "https://raw.githubusercontent.com/extrant/DalamudPlugins/main/pluginmaster.json",
          "match": {"Name": "Slappy & Grabby 国服版"}
        }
      ]
    }

For each rule the matching upstream entry is compared with the local entry.
When any key or value differs, the local entry is replaced with the upstream
entry verbatim (all keys and values), except keys listed in "ignoreFields",
which are stripped from the synced entry and never written locally.

Add another rule to sync another plugin.
"""

import json
import os
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CONFIG_PATH = ROOT / ".github" / "pluginmaster-sync.json"
TARGET_PATH = ROOT / "pluginmaster.json"

MAX_ATTEMPTS = 3
TIMEOUT_SECONDS = 30


def log(message):
    print(message, flush=True)


def fetch_json(url):
    headers = {"User-Agent": "DalamudPlugins-pluginmaster-sync"}
    last_error = None
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            request = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
                return json.loads(response.read().decode("utf-8-sig"))
        except Exception as error:
            last_error = error
            log("[warn] fetch attempt %d/%d failed for %s: %s" % (attempt, MAX_ATTEMPTS, url, error))
            if attempt < MAX_ATTEMPTS:
                time.sleep(attempt * 2)
    raise RuntimeError("failed to fetch %s: %s" % (url, last_error))


def matches(entry, fields):
    return isinstance(entry, dict) and all(entry.get(key) == value for key, value in fields.items())


def find_one(entries, fields, label):
    indexes = [index for index, entry in enumerate(entries) if matches(entry, fields)]
    if len(indexes) > 1:
        raise RuntimeError("%s: expected at most one entry matching %s, found %d" % (label, fields, len(indexes)))
    return indexes[0] if indexes else None


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def main():
    config = json.loads(CONFIG_PATH.read_text(encoding="utf-8-sig"))
    raw_target = TARGET_PATH.read_bytes().decode("utf-8-sig")
    newline = "\r\n" if "\r\n" in raw_target else "\n"
    local = json.loads(raw_target)
    if not isinstance(local, list):
        raise RuntimeError("%s: expected a JSON array" % TARGET_PATH)

    changes = []

    for rule in config.get("rules", []):
        rule_id = rule.get("id") or rule.get("upstream")
        upstream_url = rule["upstream"]
        match_fields = rule["match"]
        local_match_fields = rule.get("localMatch") or match_fields

        upstream_entries = fetch_json(upstream_url)
        if not isinstance(upstream_entries, list):
            raise RuntimeError("%s: expected a JSON array" % upstream_url)
        upstream_index = find_one(upstream_entries, match_fields, "%s upstream" % rule_id)
        if upstream_index is None:
            log("[skip] %s: upstream has no entry matching %s" % (rule_id, match_fields))
            continue
        upstream_entry = upstream_entries[upstream_index]
        ignore_fields = rule.get("ignoreFields") or []
        if ignore_fields:
            upstream_entry = {
                key: value for key, value in upstream_entry.items() if key not in ignore_fields
            }

        local_index = find_one(local, local_match_fields, "%s local" % rule_id)
        old_version = local[local_index].get("AssemblyVersion") if local_index is not None else None
        new_version = upstream_entry.get("AssemblyVersion")

        if local_index is not None and canonical(local[local_index]) == canonical(upstream_entry):
            log("[ok] %s: up to date (%s)" % (rule_id, new_version))
            continue

        if local_index is None:
            local.append(upstream_entry)
            action = "added"
        else:
            local[local_index] = upstream_entry
            action = "updated"

        name = upstream_entry.get("Name") or rule_id
        changes.append({"name": name, "version": new_version})
        log("[changed] %s: %s %s -> %s" % (rule_id, action, old_version, new_version))

    subject = ""
    if changes:
        parts = []
        for change in changes:
            if change["version"]:
                parts.append("%s to %s" % (change["name"], change["version"]))
            else:
                parts.append(change["name"])
        subject = ("sync " + ", ".join(parts)).replace("\n", " ").replace("\r", " ")

        text = json.dumps(local, ensure_ascii=False, indent=2) + "\n"
        if newline != "\n":
            text = text.replace("\n", newline)
        TARGET_PATH.write_bytes(text.encode("utf-8"))
        log("[write] %s updated (%d rule(s) changed)" % (TARGET_PATH, len(changes)))
    else:
        log("[done] no changes")

    github_output = os.environ.get("GITHUB_OUTPUT")
    if github_output:
        with open(github_output, "a", encoding="utf-8") as stream:
            stream.write("changed=%s\n" % ("true" if changes else "false"))
            if changes:
                stream.write("subject=%s\n" % subject)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as error:
        log("[error] %s" % error)
        sys.exit(1)
