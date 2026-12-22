#!/usr/bin/env python3
"""개발 중 실수로 다른 클러스터를 바꾸지 못하게 막는 PreToolUse 훅.

클러스터를 바꾸는 kubectl/helm 명령은 kind-onceops-* 컨텍스트를 명시해야 한다.
실수를 막는 장치이며, 의도적인 우회까지 막는 보안 경계는 아니다.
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
        print("훅 입력을 읽을 수 없어 차단함", file=sys.stderr)
        return 2
    if blocked(command):
        print(
            "차단: 클러스터를 바꾸는 명령에는 --context kind-onceops-<이름>을 명시하세요"
            "(helm은 --kube-context).",
            file=sys.stderr,
        )
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
