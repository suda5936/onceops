#!/usr/bin/env python3
"""PreToolUse hook that stops accidental changes to other clusters during development.

kubectl/helm commands that change a cluster must name a kind-onceops-* context.
It catches mistakes. It is not a security boundary against deliberate bypass.
"""

import json
import re
import sys

KUBECTL_WRITE = (
    "annotate|apply|autoscale|cordon|cp|create|debug|delete|drain|edit|exec|expose|label|patch|"
    "replace|rollout|run|scale|set|taint|uncordon"
)
HELM_WRITE = "install|rollback|uninstall|upgrade"
WRITE = re.compile(rf"\bkubectl\b.*\s({KUBECTL_WRITE})\b|\bhelm\b.*\s({HELM_WRITE})\b", re.S)
CONTEXT = re.compile(r"--(?:kube-)?context[= ]\s*['\"]?kind-onceops-[a-z0-9-]+")


def blocked(command: str) -> bool:
    parts = re.split(r"&&|\|\||[;|\n]", command.replace("\\\n", " "))
    return any(WRITE.search(part) and not CONTEXT.search(part) for part in parts)


def main() -> int:
    try:
        command = json.load(sys.stdin)["tool_input"]["command"]
    except (ValueError, KeyError, TypeError):
        print("Blocked: the hook input could not be read.", file=sys.stderr)
        return 2
    if blocked(command):
        print(
            "Blocked: commands that change a cluster must include "
            "--context kind-onceops-<name> (--kube-context for helm).",
            file=sys.stderr,
        )
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
