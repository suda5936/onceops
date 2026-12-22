#!/usr/bin/env python3
"""PreToolUse hook that stops accidental changes to other clusters during development.

kubectl/helm commands that change a cluster must name a kind-onceops-* context.
It catches mistakes. It is not a security boundary against deliberate bypass.
"""

import json
import re
import shlex
import sys

# Anything not listed here needs a context, so a new or unknown subcommand is blocked.
READ_ONLY = {
    "kubectl": {
        *("api-resources", "api-versions", "auth can-i", "auth whoami", "cluster-info"),
        *("completion", "config", "describe", "diff", "events", "explain", "get", "help"),
        *("kustomize", "logs", "options", "port-forward", "rollout history", "rollout status"),
        *("top", "version", "wait"),
    },
    "helm": {
        *("completion", "dependency", "env", "get", "help", "history", "lint", "list", "ls"),
        *("package", "pull", "repo", "search", "show", "status", "template", "version"),
    },
}
CONTEXT_FLAGS = ("--context", "--kube-context")
VALUE_FLAGS = (*CONTEXT_FLAGS, "-n", "--namespace", "--kubeconfig", "-s", "--server")
DEV_CONTEXT = re.compile(r"kind-onceops-[a-z0-9-]+")
# A here-document is text, unless a shell reads it.
HEREDOC = re.compile(r"^(?!.*\b(?:ba|z)?sh\b)(.*<<-?\s*(['\"]?)(\w+)\2.*\n)(?s:.*?)^\s*\3$", re.M)


def commands(text: str) -> list[list[str]]:
    """Split like the shell does. Quoted text stays one word, so it is not taken for a command."""
    text = HEREDOC.sub(r"\1", text.replace("\\\n", " ")).replace("`", "\n")
    lexer = shlex.shlex(text, posix=True, punctuation_chars="();<>|&\n")
    lexer.whitespace, lexer.whitespace_split, lexer.commenters = " \t\r", True, ""
    try:
        words = list(lexer)
    except ValueError:
        words = text.split()
    found: list[list[str]] = [[]]
    for previous, word in zip(["", *words], words, strict=False):
        if word and set(word) <= set("();<>|&\n"):
            found.append([])
        elif " " in word and (previous == "-c" or "$(" in word):
            found += [*commands(word), []]
        else:
            found[-1].append(word)
    return found


def needs_context(command: list[str]) -> bool:
    names = [word.rsplit("/", 1)[-1] for word in command]
    tool = next((name for name in names if name in READ_ONLY), None)
    if tool is None:
        return False
    context, args, words = "", [], iter(command[names.index(tool) + 1 :])
    for word in words:
        if word.startswith("#"):
            break
        flag, _, value = word.partition("=")
        if flag in VALUE_FLAGS:
            value = value or next(words, "")
            context = value if flag in CONTEXT_FLAGS else context
        elif not word.startswith("-"):
            args.append(word)
    read_only = not args or args[0] in READ_ONLY[tool] or " ".join(args[:2]) in READ_ONLY[tool]
    return not read_only and not DEV_CONTEXT.fullmatch(context)


def blocked(command: str) -> bool:
    return any(needs_context(c) for c in commands(command))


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
