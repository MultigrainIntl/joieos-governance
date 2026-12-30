"""Owner-run additive protection for JoieOS task branches. No repository code is executed."""
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys

OWNER = "MultigrainIntl"
# Match the approved inventory by immutable IDs, independent of repository names.
INVENTORY = "62a0fc4be43ab43a4108f9b11e3193578c2629ea686de44f93e1479abca61652"
NO_WRITE = "6e0cb410eda21ee9fc814133f2b37b256c73affc652c5b1d642284f112a976d3"
BASELINE_HOLD = {
    "8687a4f3ec672c5abdd193cff6caf310247e1431ff9b948e8e01d4589d65a065",
    "dabc596d252446d1d9178f2eeee33fa762c62a06dd4102c3f856c22590738e33",
}
PILOT = "801dbaca02a3a39c0eed02ac3ccb42941241963e197c0044a6c04bb7e4989e60"
TARGET = "joieos-pilot-target-20261230"
ANCHOR = "16e137dd65651ef017f98fabbfe949cf87fd7a67"
PREFIX = "joieos-pilot-target-"
CALLERS = {
    "19c464e37e30be5e85124847b14988f44e77b85c",
    "50751e6d64defa06cd63741733caad4627ecf0bf",
    "9fbec45021a97abcba0dd6b992616aa883820cfe",
    "e0bf495cd3a8a0a1be457f3f4e5ee84365ffa116",
    "fd163318770ceae611919b26dd6938d767d8b8ae",
}
CONFIG = {
    "name": "JoieOS task branches v1", "target": "branch", "enforcement": "active",
    "bypass_actors": [],
    "conditions": {"ref_name": {"include": ["refs/heads/" + PREFIX + "*"], "exclude": []}},
    "rules": [
        {"type": "deletion"}, {"type": "non_fast_forward"},
        {"type": "pull_request", "parameters": {
            "allowed_merge_methods": ["squash"], "dismiss_stale_reviews_on_push": True,
            "require_code_owner_review": True, "require_last_push_approval": True,
            "required_approving_review_count": 1, "required_review_thread_resolution": False}},
        {"type": "required_status_checks", "parameters": {
            "strict_required_status_checks_policy": True, "do_not_enforce_on_create": True,
            "required_status_checks": [{"context": "compliance / JoieOS Compliance",
                                        "integration_id": 15368}]}}
    ]
}


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def creation(owner_id):
    return dict(CONFIG, name="JoieOS target creation v1", rules=[{"type": "creation"}],
                bypass_actors=[{"actor_type": "User", "actor_id": owner_id, "bypass_mode": "always"}])


def api(path, create=None):
    if create and not re.fullmatch(r"repos/MultigrainIntl/[A-Za-z0-9_.-]+/rulesets", path):
        raise ValueError("unexpected write route")
    args = ["gh", "api", "--hostname", "github.com", "--method", "POST" if create else "GET", path]
    if create:
        args += ["--input", "-"]
    proc = subprocess.run(args, text=True, capture_output=True, timeout=40,
                          input=json.dumps(create) if create else "")
    if proc.returncode:
        raise ValueError("GitHub request failed or access missing")
    return json.loads(proc.stdout)


def matches(rule, expected):
    if any(rule.get(k) != v for k, v in expected.items() if k != "rules"):
        return False
    actual = rule.get("rules", [])
    return len(actual) == len(expected["rules"]) and all(
        any(r.get("type") == s["type"] and all(
            r.get("parameters", {}).get(k) == v for k, v in s.get("parameters", {}).items()
        ) for r in actual) for s in expected["rules"])


def inventory(request):
    user = request("user")
    if user["login"] != OWNER or not isinstance(user["id"], int):
        raise ValueError("wrong GitHub account")
    repos = request("user/repos?affiliation=owner&visibility=all&per_page=100")
    ids = [str(r["id"]) for r in repos]
    if (len(repos) != 30 or len(set(ids)) != 30 or digest(",".join(sorted(ids))) != INVENTORY
            or any(r["owner"]["login"] != OWNER or r["owner"]["id"] != user["id"] for r in repos)):
        raise ValueError("inventory mismatch or incomplete access. No rollout")
    return sorted(repos, key=lambda r: digest(str(r["id"])) != PILOT)


def inspect(repo, request):
    key = digest(str(repo["id"]))
    if key == NO_WRITE:
        return "hold: write freeze"
    if key in BASELINE_HOLD:
        return "hold: baseline and deployment review"
    name = repo["name"]
    if not re.fullmatch(r"[A-Za-z0-9_.-]+", name) or name in {".", ".."}:
        raise ValueError("unexpected name")
    root = "repos/" + OWNER + "/" + name
    live = request(root)
    if (live["id"] != repo["id"] or live["full_name"] != OWNER + "/" + name
            or live["archived"] or live["disabled"] or not live["permissions"]["admin"]
            or not live["allow_squash_merge"] or live["default_branch"].lower().startswith(PREFIX)):
        return "hold: repository settings"
    caller = request(root + "/contents/.github/workflows/joieos-compliance.yml")
    if caller.get("type") != "file" or caller["sha"] not in CALLERS:
        return "hold: unrecognized caller"
    refs = request(root + "/git/matching-refs/heads/" + PREFIX)
    if not isinstance(refs, list): raise ValueError("invalid refs")
    rules = request(root + "/rulesets?includes_parents=true&per_page=100")
    if not isinstance(rules, list) or len(rules) >= 100:
        return "hold: incomplete ruleset list"
    missing = None
    for expected in (creation(repo["owner"]["id"]), CONFIG):
        ours = [r for r in rules if r["name"] == expected["name"]]
        if not ours:
            missing = missing or expected
            continue
        rid = int(ours[0]["id"])
        if len(ours) != 1 or not matches(request(root + "/rulesets/" + str(rid)), expected):
            return "hold: existing rule differs"
        if key == PILOT:
            active = request(root + "/rules/branches/" + TARGET + "?per_page=100")
            effective = {r["type"] for r in active if r.get("ruleset_id") == rid}
            if effective != {r["type"] for r in expected["rules"]}:
                return "hold: rule ineffective on pilot"
    # A protected pilot is read-only on subsequent runs. A live creation test
    # or review must not block the batch. Never relax preflight for a write.
    if key == PILOT and not missing:
        if not any(ref["ref"] == "refs/heads/" + TARGET for ref in refs):
            return "hold: pilot missing"
        return "verified"
    if refs and not (key == PILOT and len(refs) == 1 and refs[0]["ref"] == "refs/heads/" + TARGET
                     and refs[0]["object"]["sha"] == ANCHOR):
        return "hold: task branch already in use"
    if key == PILOT and not refs:
        return "hold: pilot missing"
    if refs and request(root + "/pulls?state=open&base=" + TARGET + "&per_page=1"):
        return "hold: active task PR"
    return ("candidate", missing) if missing else "verified"


def rollout(request=api, apply=False, pilot_only=False):
    repos = inventory(request)
    results = {}
    stopped = False
    for repo in repos:
        name = repo["name"]
        pilot = digest(str(repo["id"])) == PILOT
        try:
            status = inspect(repo, request)
            if isinstance(status, tuple) and not stopped and (pilot_only and pilot or apply and not pilot):
                root = "repos/" + OWNER + "/" + name
                for _ in range(2):
                    if not isinstance(status, tuple):
                        break
                    if inspect(repo, request) != status:
                        raise ValueError("changed during preflight")
                    expected = status[1]
                    created = request(root + "/rulesets", create=expected)
                    if not matches(request(root + "/rulesets/" + str(int(created["id"]))), expected):
                        raise ValueError("unverified creation")
                    previous = status
                    status = inspect(repo, request)
                    if status == previous:
                        raise ValueError("creation missing")
                if status != "verified":
                    stopped = True
            if isinstance(status, tuple):
                status = "candidate"
        except (KeyError, IndexError, TypeError, ValueError, OSError, subprocess.TimeoutExpired):
            status = "hold: access or verification failure"
            stopped = True
        results[name] = status
        if pilot and status != "verified":
            stopped = True
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--pilot-only", action="store_true", help="limit writes to the prepared pilot")
    mode.add_argument("--apply", action="store_true", help="only after separate live pilot acceptance")
    opts = parser.parse_args()
    if (opts.apply or opts.pilot_only) and os.getenv("GITHUB_ACTIONS"):
        sys.exit("Use an owner-controlled session for writes.")
    report = rollout(apply=opts.apply, pilot_only=opts.pilot_only)
    for state in sorted(set(report.values())):
        print(state, list(report.values()).count(state))
    if not os.getenv("GITHUB_ACTIONS"):
        for name, state in report.items():
            if state != "verified":
                print(name, state)
    print("Only task-branch rulesets. No default branch changes, app grants or merges.")
    planned = {"hold: write freeze", "hold: baseline and deployment review"}
    failed = any(v not in planned and v != "verified" and (opts.apply or v != "candidate")
                 for v in report.values())
    sys.exit(int(failed or (opts.pilot_only and next(iter(report.values())) != "verified")))
