#!/usr/bin/env python3
"""PreToolUse hook that stops accidental changes to other clusters during development.

kubectl/helm commands that change a cluster must name a kind-onceops-* context.
Text that the shell cannot run is removed first, and everything that is left is checked, so
a form this file does not know is blocked rather than missed.
It catches mistakes. It is not a security boundary against deliberate bypass.
"""

import json
import re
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
VALUE_FLAGS = (*CONTEXT_FLAGS, "-n", "--namespace", "--kubeconfig", "-s", "--server", "-v")
DEV_CONTEXT = re.compile(r"kind-onceops-[a-z0-9-]+")
# These only read or print their arguments.
TEXT_COMMANDS = {"cat", "echo", "gh", "git", "grep", "ls", "man", "printf", "rg", "type", "which"}
# These run a quoted string or their input as a command.
SHELLS = {"bash", "eval", "sh", "ssh", "su", "trap", "watch", "zsh"}
PIPED_TO_SHELL = re.compile(r"\|\s*(?:sudo\s+)?(?:\S*/)?(?:(?:ba|z)?sh|ssh)\b")
HEREDOC = re.compile(r"^(.*)<<-?[ \t]*(['\"]?)(\w+)\2(.*)\n((?s:.*?))^[ \t]*\3$", re.M)
SUBSTITUTION = re.compile(r"(?<!\\)(?:\$\(|`)")
# In this order: an escaped character, quoted text, a comment.
QUOTED = re.compile(r"\\(.)|'([^']*)'|\"((?:\\.|[^\"\\])*)\"|(?<![^\s;&|()])#[^\n]*", re.S)
SEPARATOR = re.compile(r"[;&|()\n`]")


def commands(text: str) -> list[list[str]]:
    """The simple commands the shell would run, without the text it would not."""
    text = text.replace("\\\n", " ")
    if PIPED_TO_SHELL.search(text):  # printed text is what runs, so nothing counts as text
        words = [re.sub(r"['\"]", " ", part).split() for part in SEPARATOR.split(text)]
        return [[word for word in part if word not in TEXT_COMMANDS] for part in words]
    inner: list[str] = []  # quoted text that the shell runs after all

    def heredoc(match: re.Match[str]) -> str:
        before, quote, _, after, body = match.groups()
        if runs_strings(before):
            inner.append(body)
        elif not quote and (found := SUBSTITUTION.search(body)):
            inner.append(body[found.start() :])
        return f"{before} {after}"

    text = HEREDOC.sub(heredoc, text)
    out, position = "", 0
    for match in QUOTED.finditer(text):
        out += text[position : match.start()]
        position = match.end()
        escaped, single, double = match.groups()
        if escaped is not None:
            out += "_" if SEPARATOR.match(escaped) else escaped
            continue
        content = single if single is not None else double
        if content is None:  # a comment
            continue
        if runs_strings(out):
            inner.append(content)
        elif double is not None and (found := SUBSTITUTION.search(content)):
            inner.append(content[found.start() :])
        out += content if re.fullmatch(r"[\w./:=@%+,-]+", content) else "_"
    out += text[position:]
    outer = [part.split() for part in SEPARATOR.split(out)]
    return outer + [command for part in inner for command in commands(part)]


def runs_strings(text: str) -> bool:
    """Whether the command at the end of the text runs strings that are given to it."""
    return not SHELLS.isdisjoint(names(SEPARATOR.split(text)[-1].split()))


def names(command: list[str]) -> list[str]:
    return [word.rsplit("/", 1)[-1] for word in command]


def needs_context(command: list[str]) -> bool:
    tool = next((name for name in names(command) if name in READ_ONLY), None)
    if tool is None:
        return False
    position = names(command).index(tool)
    if not TEXT_COMMANDS.isdisjoint(names(command[:position])):
        return False
    context, args, words = "", [], iter(command[position + 1 :])
    for word in words:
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
        stop = blocked(json.load(sys.stdin)["tool_input"]["command"])
    except Exception:  # only exit code 2 blocks, so a failure here must not pass
        print("Blocked: the hook input could not be read.", file=sys.stderr)
        return 2
    if stop:
        print(
            "Blocked: commands that change a cluster must include "
            "--context kind-onceops-<name> (--kube-context for helm). "
            "If this is only text, put it in single quotes or in <<'EOF'.",
            file=sys.stderr,
        )
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
