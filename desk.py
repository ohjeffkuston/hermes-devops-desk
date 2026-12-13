#!/usr/bin/env python3
"""Evidence-only DevOps review. No action tools or infrastructure clients."""
import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

HOME = Path(__file__).resolve().parent
MODES = {"kubernetes", "terraform", "cost", "ci", "vulnerability", "incident", "docs"}
LIMIT = 40000

def load_case(path):
    with Path(path).open("rb") as f:
        raw = f.read(LIMIT + 1)
    if len(raw) > LIMIT:
        raise ValueError("Case exceeds 40 KB; provide a smaller, redacted excerpt.")
    case = json.loads(raw)
    if not isinstance(case, dict) or set(case) != {"mode", "question", "evidence"}:
        raise ValueError("Case requires mode, question and evidence.")
    mode, question, evidence = (case[k] for k in ("mode", "question", "evidence"))
    if not isinstance(mode, str) or mode not in MODES or not isinstance(question, str) or not question.strip():
        raise ValueError("Invalid mode or question.")
    if not isinstance(evidence, dict) or not evidence or not all(
        re.fullmatch(r"E[1-9][0-9]*", k) and isinstance(v, str) and v.strip()
        for k, v in evidence.items()
    ):
        raise ValueError("Evidence must map IDs such as E1 to nonempty strings.")
    return case

def messages(case):
    return [
        {"role": "system", "content": (HOME / "SOUL.md").read_text()},
        {"role": "user", "content": "Review this evidence record.\n" + json.dumps(case, ensure_ascii=False)},
    ]

def nonempty(value):
    return isinstance(value, str) and bool(value.strip())

def validate(value, ids):
    keys = {"summary", "findings", "next_checks", "proposed_action", "verification"}
    if not isinstance(value, dict) or set(value) != keys:
        raise ValueError("Response lacks the expected report structure.")
    if not all(nonempty(value[k]) for k in ("summary", "proposed_action")):
        raise ValueError("Empty summary or proposed_action.")
    for k in ("next_checks", "verification"):
        if not isinstance(value[k], list) or not all(map(nonempty, value[k])):
            raise ValueError(f"Invalid {k}.")
    if not isinstance(value["findings"], list):
        raise ValueError("Invalid findings.")
    for f in value["findings"]:
        if not isinstance(f, dict) or set(f) != {"claim", "status", "evidence_ids"} or not nonempty(f["claim"]):
            raise ValueError("Malformed finding.")
        status, cites = f["status"], f["evidence_ids"]
        if status not in ("observed", "hypothesis") or not isinstance(cites, list):
            raise ValueError("Invalid finding status or citations.")
        if not all(isinstance(c, str) and c in ids for c in cites) or (status == "observed" and not cites):
            raise ValueError("Missing or invented evidence citation.")
    return value

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

def request_for(case, base, key, model):
    url = urllib.parse.urlsplit(base)
    if (url.scheme != "https" or not url.hostname or url.username or url.password
            or url.query or url.fragment or not url.path.rstrip("/").endswith("/v1")):
        raise ValueError("DEVOPS_BASE_URL must be a trusted HTTPS API base ending in /v1.")
    if not key.strip() or not model.strip():
        raise ValueError("Set DEVOPS_API_KEY and DEVOPS_MODEL for your provider.")
    body = {"model": model, "messages": messages(case), "max_tokens": 4096, "stream": False}
    return urllib.request.Request(base.rstrip("/") + "/chat/completions",
        data=json.dumps(body).encode(), headers={"Authorization": "Bearer " + key,
        "Content-Type": "application/json"}, method="POST")

def read_response(data, ids):
    try:
        message = data["choices"][0]["message"]
        content = message["content"]
    except (KeyError, TypeError, IndexError) as exc:
        raise ValueError("Provider did not return a chat completion.") from exc
    if message.get("tool_calls") or message.get("function_call") or not isinstance(content, str):
        raise ValueError("Expected a plain text report, not tool calls.")
    # Accept common JSON fencing, never execute or interpret provider output.
    match = re.fullmatch(r"```(?:json)?\s*(.*?)\s*```", content.strip(), re.S)
    if match:
        content = match.group(1)
    return validate(json.loads(content), ids)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case", type=Path)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--preview", action="store_true", help="Render input locally; no API call.")
    group.add_argument("--send", action="store_true", help="Send the supplied evidence to the configured provider.")
    args = parser.parse_args()
    try:
        case = load_case(args.case)
        if args.preview:
            print(json.dumps(messages(case), indent=2, ensure_ascii=False))
            return 0
        req = request_for(case, os.environ.get("DEVOPS_BASE_URL", ""),
            os.environ.get("DEVOPS_API_KEY", ""), os.environ.get("DEVOPS_MODEL", ""))
        with urllib.request.build_opener(NoRedirect()).open(req, timeout=90) as response:
            raw = response.read(1_000_001)
        if len(raw) > 1_000_000:
            raise ValueError("Provider response exceeds 1 MB.")
        report = read_response(json.loads(raw), case["evidence"])
        print(json.dumps(report, indent=2, ensure_ascii=False))
        return 0
    except urllib.error.HTTPError as exc:
        print(f"Provider returned HTTP {exc.code}; not following redirects.", file=sys.stderr)
    except (urllib.error.URLError, OSError, ValueError) as exc:
        print(f"Review failed: {exc}", file=sys.stderr)
    return 1

if __name__ == "__main__":
    sys.exit(main())
