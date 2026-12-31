#!/usr/bin/env python3
"""Prove WebKit runner selection never sends pull requests to the owner's Mac."""

import json
import os
from pathlib import Path
import subprocess
import sys
import unittest


ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "Scripts" / "select-webkit-runner.py"
TRUSTED = {
    "QUARTZ_EVENT_NAME": "push",
    "QUARTZ_REPOSITORY": "QuartzBrowser/Quartz",
    "QUARTZ_ACTOR": "culpen90",
    "QUARTZ_TRIGGERING_ACTOR": "culpen90",
    "QUARTZ_REF": "refs/heads/main",
    "QUARTZ_USE_SELF_HOSTED": "true",
    "QUARTZ_WEBKIT_RUNNER": "",
    "QUARTZ_HOSTED_RUNNER": "xcode-27",
}
SELF_HOSTED = ["self-hosted", "macOS", "ARM64", "quartz-mac"]


def select(**overrides):
    environment = os.environ.copy()
    environment.update(TRUSTED)
    environment.update(overrides)
    result = subprocess.run(
        [sys.executable, str(SCRIPT)],
        cwd=ROOT,
        env=environment,
        text=True,
        capture_output=True,
        check=True,
        timeout=10,
    )
    return json.loads(result.stdout)


class SelectWebKitRunnerTests(unittest.TestCase):
    def test_default_stays_on_github_hosted_macos(self):
        self.assertEqual(select(QUARTZ_USE_SELF_HOSTED=""), "xcode-27")
        self.assertEqual(select(QUARTZ_USE_SELF_HOSTED="false"), "xcode-27")

    def test_owner_main_push_can_use_the_mac_when_enabled(self):
        self.assertEqual(select(), SELF_HOSTED)

    def test_owner_workflow_dispatch_and_tag_push_can_use_the_mac(self):
        self.assertEqual(select(QUARTZ_EVENT_NAME="workflow_dispatch", QUARTZ_REF="refs/heads/beta"), SELF_HOSTED)
        self.assertEqual(select(QUARTZ_EVENT_NAME="push", QUARTZ_REF="refs/tags/v1.1.0"), SELF_HOSTED)

    def test_pull_request_events_never_select_the_self_hosted_mac(self):
        pull_request_cases = [
            {"QUARTZ_EVENT_NAME": "pull_request"},
            {"QUARTZ_EVENT_NAME": "pull_request", "QUARTZ_ACTOR": "culpen90", "QUARTZ_REF": "refs/pull/12/merge"},
            {"QUARTZ_EVENT_NAME": "pull_request", "QUARTZ_ACTOR": "external-contributor"},
            {"QUARTZ_EVENT_NAME": "pull_request_target"},
            {"QUARTZ_EVENT_NAME": "pull_request", "QUARTZ_WEBKIT_RUNNER": "quartz-mac"},
            {"QUARTZ_EVENT_NAME": "pull_request", "QUARTZ_WEBKIT_RUNNER": "self-hosted"},
            {"QUARTZ_EVENT_NAME": "pull_request", "QUARTZ_USE_SELF_HOSTED": "true", "QUARTZ_REPOSITORY": "someone/Quartz"},
        ]
        for case in pull_request_cases:
            with self.subTest(**case):
                runner = select(**case)
                self.assertEqual(runner, "xcode-27")
                self.assertNotIn("self-hosted", json.dumps(runner))
                self.assertNotIn("quartz-mac", json.dumps(runner))

    def test_untrusted_actors_refs_and_repositories_stay_hosted(self):
        cases = [
            {"QUARTZ_ACTOR": "someone-else"},
            {"QUARTZ_TRIGGERING_ACTOR": "someone-else"},
            {"QUARTZ_REPOSITORY": "fork-owner/Quartz"},
            {"QUARTZ_EVENT_NAME": "push", "QUARTZ_REF": "refs/heads/beta"},
            {"QUARTZ_EVENT_NAME": "schedule"},
            {"QUARTZ_WEBKIT_RUNNER": "quartz-mac", "QUARTZ_ACTOR": "someone-else"},
        ]
        for case in cases:
            with self.subTest(**case):
                self.assertEqual(select(**case), "xcode-27")

    def test_hosted_override_still_applies_to_untrusted_events(self):
        self.assertEqual(
            select(QUARTZ_EVENT_NAME="pull_request", QUARTZ_WEBKIT_RUNNER="macos-15"),
            "macos-15",
        )

    def test_trusted_override_can_target_the_mac(self):
        self.assertEqual(select(QUARTZ_USE_SELF_HOSTED="", QUARTZ_WEBKIT_RUNNER="quartz-mac"), SELF_HOSTED)

    def test_assert_safe_rejects_untrusted_self_hosted_execution(self):
        environment = os.environ.copy()
        environment.update(TRUSTED)
        environment.update({
            "QUARTZ_EVENT_NAME": "pull_request",
            "GITHUB_EVENT_NAME": "pull_request",
            "RUNNER_ENVIRONMENT": "self-hosted",
        })
        result = subprocess.run(
            [sys.executable, str(SCRIPT), "--assert-safe"],
            cwd=ROOT,
            env=environment,
            text=True,
            capture_output=True,
            timeout=10,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("pull_request events cannot use a self-hosted runner", result.stderr + result.stdout)


if __name__ == "__main__":
    unittest.main()
