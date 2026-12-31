#!/usr/bin/env python3
"""Choose the WebKit CI runner for one GitHub Actions event.

Pull requests and every other untrusted event stay on GitHub-hosted runners.
The owner's Mac is eligible only when QUARTZ_USE_SELF_HOSTED is true and the
event is a trusted owner action in QuartzBrowser/Quartz.
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import sys


TRUSTED_REPOSITORY = "QuartzBrowser/Quartz"
TRUSTED_ACTOR = "culpen90"
DEFAULT_HOSTED_RUNNER = "xcode-27"
SELF_HOSTED_LABELS = ["self-hosted", "macOS", "ARM64", "quartz-mac"]
SELF_HOSTED_ALIASES = {"quartz-mac", "self-hosted", "self-hosted-mac"}
GITHUB_HOSTED_LABEL = re.compile(
    r"^(?:ubuntu|macos|windows)(?:-[A-Za-z0-9._]+)*$|^xcode-27(?:-xlarge)?$"
)


def env(name, default=""):
    return os.environ.get(name, default).strip()


def is_github_hosted_label(label):
    return bool(GITHUB_HOSTED_LABEL.fullmatch(label))


def is_self_hosted_label(label):
    lowered = label.lower()
    if lowered in SELF_HOSTED_ALIASES or "quartz-mac" in lowered:
        return True
    if lowered.startswith("self-hosted"):
        return True
    return not is_github_hosted_label(label)


def is_trusted_event(event_name, repository, actor, triggering_actor, ref):
    if repository != TRUSTED_REPOSITORY:
        return False
    if actor != TRUSTED_ACTOR or triggering_actor != TRUSTED_ACTOR:
        return False
    if event_name in {"pull_request", "pull_request_target", "pull_request_review", "pull_request_review_comment"}:
        return False
    if event_name == "push":
        return ref == "refs/heads/main" or ref.startswith("refs/tags/")
    if event_name == "workflow_dispatch":
        return True
    return False


def expand_runner(label):
    if label in SELF_HOSTED_ALIASES or label == "quartz-mac":
        return list(SELF_HOSTED_LABELS)
    return label


def select_runner(
    *,
    event_name,
    repository,
    actor,
    triggering_actor,
    ref,
    use_self_hosted,
    override,
    default_hosted=DEFAULT_HOSTED_RUNNER,
):
    trusted = is_trusted_event(event_name, repository, actor, triggering_actor, ref)
    override = (override or "").strip()
    default_hosted = (default_hosted or DEFAULT_HOSTED_RUNNER).strip() or DEFAULT_HOSTED_RUNNER

    if not trusted:
        if override and is_github_hosted_label(override):
            return override
        return default_hosted

    if override:
        return expand_runner(override)
    if use_self_hosted.lower() == "true":
        return list(SELF_HOSTED_LABELS)
    return default_hosted


def runner_from_environment():
    return select_runner(
        event_name=env("QUARTZ_EVENT_NAME") or env("GITHUB_EVENT_NAME"),
        repository=env("QUARTZ_REPOSITORY") or env("GITHUB_REPOSITORY"),
        actor=env("QUARTZ_ACTOR") or env("GITHUB_ACTOR"),
        triggering_actor=env("QUARTZ_TRIGGERING_ACTOR") or env("GITHUB_TRIGGERING_ACTOR") or env("GITHUB_ACTOR"),
        ref=env("QUARTZ_REF") or env("GITHUB_REF"),
        use_self_hosted=env("QUARTZ_USE_SELF_HOSTED"),
        override=env("QUARTZ_WEBKIT_RUNNER"),
        default_hosted=env("QUARTZ_HOSTED_RUNNER") or DEFAULT_HOSTED_RUNNER,
    )


def write_github_output(runner):
    output_path = env("GITHUB_OUTPUT")
    if not output_path:
        return
    encoded = json.dumps(runner, separators=(",", ":"))
    with Path(output_path).open("a", encoding="utf-8") as handle:
        handle.write(f"runner={encoded}\n")
        handle.write(f"self_hosted={'true' if isinstance(runner, list) else 'false'}\n")


def assert_safe_execution(runner):
    runner_environment = env("RUNNER_ENVIRONMENT") or env("QUARTZ_RUNNER_ENVIRONMENT")
    event_name = env("QUARTZ_EVENT_NAME") or env("GITHUB_EVENT_NAME")
    trusted = is_trusted_event(
        event_name,
        env("QUARTZ_REPOSITORY") or env("GITHUB_REPOSITORY"),
        env("QUARTZ_ACTOR") or env("GITHUB_ACTOR"),
        env("QUARTZ_TRIGGERING_ACTOR") or env("GITHUB_TRIGGERING_ACTOR") or env("GITHUB_ACTOR"),
        env("QUARTZ_REF") or env("GITHUB_REF"),
    )
    selected_self_hosted = isinstance(runner, list) or (
        isinstance(runner, str) and is_self_hosted_label(runner)
    )
    if event_name in {"pull_request", "pull_request_target"} and (
        runner_environment == "self-hosted" or selected_self_hosted
    ):
        raise SystemExit("error: pull_request events cannot use a self-hosted runner")
    if runner_environment == "self-hosted" and not trusted:
        raise SystemExit("error: self-hosted runners may execute only trusted owner events")
    if selected_self_hosted and not trusted:
        raise SystemExit("error: untrusted events cannot select a self-hosted runner")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--assert-safe",
        action="store_true",
        help="Fail if this job is running untrusted work on a self-hosted runner.",
    )
    arguments = parser.parse_args(argv)
    runner = runner_from_environment()
    if arguments.assert_safe:
        assert_safe_execution(runner)
        print("self-hosted execution is allowed for this event" if isinstance(runner, list) else "hosted runner required")
        return 0
    write_github_output(runner)
    json.dump(runner, sys.stdout, separators=(",", ":"))
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
