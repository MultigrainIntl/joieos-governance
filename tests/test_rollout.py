"""No network, tokens, or repository checkouts. Exercise the actual rollout planner."""
import copy
import unittest
from unittest.mock import patch
from templates import rollout as r


class Host:
    def __init__(self):
        self.repos = [dict(name="demo"+str(i), id=i, owner={"id":123,"login":r.OWNER}) for i in range(30)]
        self.calls = []
        self.rules = {}
        self.active = False
        self.fail = False
        self.default = "main"
        self.caller = sorted(r.CALLERS)[0]

    def __call__(self, path, create=False):
        if path == "user": return {"id":123,"login":r.OWNER}
        if path.startswith("user/repos?"): return self.repos
        _, owner, name, *parts = path.split("/")
        assert owner == r.OWNER
        key = "/".join(parts)
        self.calls.append((name,key,create))
        if create:
            assert key == "rulesets" and create not in self.rules.get(name,[])
            self.rules.setdefault(name,[]).append(copy.deepcopy(create))
            return {"id":len(self.rules[name])}
        if not key:
            return dict(id=int(name[4:]),full_name=owner+"/"+name,default_branch=self.default,
                        disabled=False,archived=False,permissions={"admin":True},allow_squash_merge=True)
        if key == "contents/.github/workflows/joieos-compliance.yml":
            return dict(type="file",sha=self.caller)
        if key.startswith("git/matching-refs/"):
            if name=="demo0" and getattr(self,"used",False):
                return [dict(ref="refs/heads/"+r.TARGET,object={"sha":"merged"}),
                        dict(ref="refs/heads/"+r.PREFIX+"probe",object={"sha":r.ANCHOR})]
            return [dict(ref="refs/heads/"+r.TARGET,object={"sha":r.ANCHOR})] if name=="demo0" else []
        if key.startswith("pulls?"): return [1] if self.active else []
        if key.startswith("rulesets?"):
            return [{"name":rule["name"],"id":i} for i,rule in enumerate(self.rules.get(name,[]),1)]
        if key.startswith("rules/branches/"):
            return [dict(rule,ruleset_id=i) for i,cfg in enumerate(self.rules[name],1)
                    for rule in cfg["rules"] if not getattr(self,"ineffective",False)]
        if key.startswith("rulesets/"):
            if self.fail: raise ValueError("no readback")
            return self.rules[name][int(parts[-1])-1]
        raise AssertionError(path)


class Rollout(unittest.TestCase):
    def setUp(self):
        self.h = Host()
        auth = patch.multiple(r,INVENTORY=r.digest(",".join(sorted(str(i) for i in range(30)))),
                              PILOT=r.digest("0"),NO_WRITE=r.digest("1"),
                              BASELINE_HOLD={r.digest("2"),r.digest("3")})
        auth.start()
        self.addCleanup(auth.stop)

    def test_dry_run(self):
        self.assertEqual(list(r.rollout(self.h).values()).count("candidate"),27)
        self.assertFalse(self.h.rules)

    def test_apply_and_repeat(self):
        self.h.repos.reverse()
        r.rollout(self.h,pilot_only=True)
        for _ in range(2):
            self.assertEqual(list(r.rollout(self.h,apply=True).values()).count("verified"),27)
        self.assertEqual(list(self.h.rules)[0],"demo0")
        self.assertEqual(sum(bool(write) for _,_,write in self.h.calls),54)
        self.assertFalse({"demo1","demo2","demo3"}.intersection(n for n,_,_ in self.h.calls))
        self.assertEqual(r.CONFIG["conditions"],{"ref_name":{"include":["refs/heads/joieos-pilot-target-*"],"exclude":[]}})

    def test_partial_inventory(self):
        self.h.repos.pop()
        with self.assertRaises(ValueError): r.rollout(self.h,pilot_only=True)
        self.assertFalse(self.h.calls)

    def test_identity_change(self):
        self.h.repos[3]["id"]=500
        with self.assertRaises(ValueError): r.rollout(self.h,pilot_only=True)
        self.assertFalse(self.h.calls)

    def test_active_pilot(self):
        self.h.active=True
        r.rollout(self.h, pilot_only=True)
        self.assertFalse(self.h.rules)

    def test_default_collision(self):
        self.h.default=r.TARGET
        r.rollout(self.h, pilot_only=True)
        self.assertFalse(self.h.rules)

    def test_unknown_caller(self):
        self.h.caller="changed"
        r.rollout(self.h,pilot_only=True)
        self.assertFalse(self.h.rules)

    def test_stop_on_readback_failure(self):
        self.h.fail=True
        r.rollout(self.h,pilot_only=True)
        self.assertEqual(list(self.h.rules),["demo0"])

    def test_existing_conflict(self):
        self.h.rules["demo0"]=[dict(r.CONFIG,bypass_actors=[{"actor_id":1}])]
        r.rollout(self.h,pilot_only=True)
        self.assertFalse(any(write for _,_,write in self.h.calls))

    def test_no_other_write_route(self):
        with self.assertRaises(ValueError): r.api("repos/MultigrainIntl/demo0/contents/README.md",True)

    def test_unprepared_bulk(self):
        r.rollout(self.h,apply=True)
        self.assertFalse(self.h.rules)

    def test_only_pilot(self):
        r.rollout(self.h,pilot_only=True)
        self.assertEqual(self.h.rules,{"demo0":[r.creation(123),r.CONFIG]})
        self.assertEqual(r.creation(123)["rules"],[{"type":"creation"}])
        self.assertEqual(r.CONFIG["bypass_actors"],[])

    def test_ineffective(self):
        self.h.ineffective=True
        r.rollout(self.h,pilot_only=True)
        r.rollout(self.h,apply=True)
        self.assertEqual(len(self.h.rules["demo0"]),1)
        self.assertEqual(len(self.h.rules),1)

    def test_owner_mismatch(self):
        self.h.repos[1]["owner"]["id"]=99
        with self.assertRaises(ValueError): r.rollout(self.h,pilot_only=True)
        self.assertFalse(self.h.calls)

    def test_used_pilot_after_verification(self):
        r.rollout(self.h,pilot_only=True)
        self.h.active=self.h.used=True
        self.assertEqual(list(r.rollout(self.h,apply=True).values()).count("verified"),27)
        self.assertEqual(len(self.h.rules["demo0"]),2)

    def test_unprotected_used_pilot(self):
        self.h.used=True
        r.rollout(self.h,pilot_only=True)
        self.assertFalse(self.h.rules)
