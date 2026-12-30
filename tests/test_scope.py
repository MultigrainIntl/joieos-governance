"""Run the workflow's actual shell step on disposable Git commits, offline."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import textwrap
import unittest


workflow = (Path(__file__).resolve().parents[1] / '.github/workflows/compliance.yml').read_text()
step = workflow.split('      - name: Enforce task scope from the trusted target\n')[1]
script = textwrap.dedent(step.split('        run: |\n', 1)[1].split('\n      - name:', 1)[0])


class Scope(unittest.TestCase):
    def git(self, *args):
        return subprocess.check_output(['git', *args], cwd=self.root, text=True).strip()

    def save(self, path, content):
        dest = self.root / path
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(content)
        self.git('add', '-A')
        self.git('commit', '-qm', 'test')
        return self.git('rev-parse', 'HEAD')

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.git('init', '-q')
        self.git('config', 'user.email', 'test@example.invalid')
        self.git('config', 'user.name', 'Test')
        self.base = self.save('readme', 'base')
        self.task = 'joieos-pilot-work-example'

    def policy(self, file='allowed'):
        return self.save('.github/joieos-scope.json', json.dumps(dict(branch=self.task, files=[file])))

    def run_gate(self, expected, **values):
        env = dict(os.environ, BASE=self.base, HEAD_SHA=self.git('rev-parse', 'HEAD'),
                   TARGET='main', SOURCE='feature', SAME_REPO='true', REQUIRED='false',
                   GITHUB_EVENT_NAME='pull_request', GITHUB_REF_NAME='feature')
        env.update(values)
        result = subprocess.run(['bash','-e','-c',script], cwd=self.root, env=env,
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0 if expected else 1, result.stderr)
        if not expected:
            self.assertIn('CONTROL-SCOPE-001:', result.stderr)

    def test_unrelated_work(self):
        self.save('other', 'ok')
        for event in ('push','workflow_dispatch','pull_request'):
            self.run_gate(True,GITHUB_EVENT_NAME=event)

    def test_candidate_cannot_seed_policy(self):
        self.policy()
        self.run_gate(False)
        self.run_gate(False, HEAD_SHA=self.base)
        self.run_gate(False, GITHUB_EVENT_NAME='push')

    def test_task_without_policy(self):
        self.run_gate(False, SOURCE=self.task)
        self.run_gate(False, TARGET='joieos-pilot-target-example')
        self.run_gate(False, REQUIRED='true')
        for event in ('push','workflow_dispatch'):
            self.run_gate(False, GITHUB_EVENT_NAME=event, GITHUB_REF_NAME=self.task)

    def test_bound_task(self):
        self.base = self.policy()
        self.save('allowed','ok')
        self.run_gate(True, SOURCE=self.task)
        self.run_gate(False, SOURCE=self.task, SAME_REPO='false')
        self.save('other','no')
        self.run_gate(False, SOURCE=self.task)

    def test_ownership_files_reserved(self):
        for path in ('CODEOWNERS','.github/CODEOWNERS','docs/CODEOWNERS'):
            self.base = self.policy(path)
            self.save(path, '* @example')
            self.run_gate(False, SOURCE=self.task)
