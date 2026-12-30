"""Run the embedded workflow with a simulated GitHub service. No credentials or network."""
import contextlib
import io
import os
from pathlib import Path
import tempfile
import textwrap
import unittest
from unittest.mock import patch
from test_rollout import Host, r

template = Path("templates/owner-rollout.yml").read_text()
code = textwrap.dedent(template.split("<<'PY'\n")[1].rsplit("\n          PY",1)[0])


class Owner(unittest.TestCase):
    def setUp(self):
        self.h = Host()
        self.owner = 179162371
        for repo in self.h.repos:
            repo["owner"]["id"] = self.owner
        self.lib = dict(vars(r), PILOT=r.digest("0"), NO_WRITE=r.digest("1"),
                        BASELINE_HOLD={r.digest("2"),r.digest("3")}, api=self.request)
        self.test_hash = r.digest(",".join(sorted(str(i) for i in [0,*range(4,30)])))
        self.missing = False

    def request(self, path, create=None):
        if path == "user":
            return {"id":self.owner,"login":r.OWNER}
        if self.missing and "rules/branches/" in path and "demo4/" in path:
            return []
        return self.h(path,create)

    def simulate(self, mode="pilot", approved="false"):
        source = code.replace("720dc8728f917d5a884f1c7d703e640f2fa5cbe39cdaa72c444eff0b3578fb3b",self.test_hash)
        with tempfile.NamedTemporaryFile() as out, patch.dict(os.environ,MODE=mode,APPROVED=approved,
                GH_TOKEN="github_pat_"+"mock", GITHUB_STEP_SUMMARY=out.name), patch("time.sleep"), \
                patch("runpy.run_path",return_value=self.lib), patch.multiple(r,PILOT=self.lib["PILOT"],
                NO_WRITE=self.lib["NO_WRITE"],BASELINE_HOLD=self.lib["BASELINE_HOLD"]), \
                contextlib.redirect_stdout(io.StringIO()):
            exec(source,{})

    def test_single_repository(self):
        self.h.repos = self.h.repos[:1]
        self.simulate()
        self.assertEqual(self.h.rules,{"demo0":[r.creation(self.owner),r.CONFIG]})

    def test_full(self):
        self.simulate()
        self.assertEqual(set(self.h.rules),{"demo0"})
        for _ in range(2):
            self.simulate("batch","true")
        self.assertEqual(len(self.h.rules),27)
        self.assertEqual(sum(map(len,self.h.rules.values())),54)
        self.assertFalse({"demo1","demo2","demo3"} & set(self.h.rules))

    def test_unaccepted(self):
        self.simulate()
        with self.assertRaises(SystemExit): self.simulate("batch")
        self.assertEqual(len(self.h.rules),1)

    def test_unprotected(self):
        with self.assertRaises(SystemExit): self.simulate("batch","true")
        self.assertFalse(self.h.rules)

    def test_unexpected(self):
        with self.assertRaises(SystemExit): self.simulate("other","true")
        self.assertFalse(self.h.rules)

    def test_incomplete(self):
        self.simulate()
        self.h.repos.pop()
        with self.assertRaises(SystemExit): self.simulate("batch","true")
        self.assertEqual(len(self.h.rules),1)

    def test_effective_rules(self):
        self.simulate()
        self.missing=True
        with self.assertRaises(SystemExit): self.simulate("batch","true")
        self.assertEqual(set(self.h.rules),{"demo0","demo4"})

    def test_owner_mismatch(self):
        self.owner=404
        with self.assertRaises(SystemExit): self.simulate()
        self.assertFalse(self.h.rules)
