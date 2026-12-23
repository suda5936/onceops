#!/usr/bin/env python3
"""PreToolUse hook that stops accidental changes to other clusters during development.

kubectl/helm commands that change a cluster must name a kind-onceops-* context.

Quotes are not interpreted, so they cannot hide a command: quoted text is checked like code.
Only the arguments and quoted here-documents of commands that just read or print are taken as
text, and only while nothing else in the same call runs code. A command whose subcommand cannot
be read from the call is blocked too. So some harmless text and reads are blocked.
It catches mistakes. It is not a security boundary: it does not see what a script file, make,
or git itself (rebase --exec, aliases) runs, or a tool name that is put together from pieces.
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
# These only read or print their arguments. "for" lists words.
TEXT_COMMANDS = {"cat", "echo", "for", "gh", "git", "grep", "printf", "rg"}
# These take names, never code.
LOOKUPS = {"ls", "man", "type", "which"}
# These can run text that another part of the call printed or wrote to a file.
RUNNERS = {
    *("bash", "dash", "eval", "ksh", "node", "perl", "python", "python3", "ruby", "sh"),
    *("source", "ssh", "su", "uv", "xargs", "zsh"),
}
# $(which kubectl) stands for the tool itself.
LOCATED = re.compile(r"(?:\$\(|`)\s*(?:which|command -v|type -p)\s+(kubectl|helm)\s*[)`]")
# The command starts after these.
PREFIX = re.compile(r"!|\{|do|elif|else|if|then|time|until|while|\w+=.*")
SEPARATOR = re.compile(r"[;&|()\n`]")
HEREDOC = re.compile(r"(?<!<)<<(?!<)-?[ \t]*(['\"]?)(\w+)\1")


def blocked(call: str) -> bool:
    call = LOCATED.sub(r" \1 ", call.replace("\\\n", " "))
    parts = split(join_single_quotes(drop_text_heredocs(call)))
    if any(map(runs_code, parts)):  # it may run the text, so nothing is taken as text
        return any(needs_context(p) for p in split(call) if base(program(p)) not in LOOKUPS)
    return any(needs_context(p) for p in parts if not is_text(p) and not p[0].startswith("#"))


def split(call: str) -> list[list[str]]:
    # Leave "$" where a substitution was, so that the command around it is seen as incomplete.
    call = re.sub(r"(?:(?<=[\s\"'=])|^)`", " $`", call)
    call = re.sub(r"\\(\w)", r"\1", call.replace("\\n", "\n").replace("\\t", " "))
    call = re.sub(r"\\?['\"]", " ", call)
    parts = SEPARATOR.split(re.sub(r"\\.", " ", call))
    return [part.split() for part in parts if part.strip()]


def drop_text_heredocs(call: str) -> str:
    """Remove here-documents that a text command reads. The rest stays and is checked."""
    lines, kept = call.split("\n"), []
    while lines:
        line = lines.pop(0)
        kept.append(line)
        for match in HEREDOC.finditer(line):
            quote, end = match.groups()
            size = next((i for i, body in enumerate(lines) if body.strip() == end), None)
            if size is None:
                break
            body, lines = lines[:size], lines[size + 1 :]
            runs = not quote and re.search(r"\$\(|`", "\n".join(body))
            if runs or not is_text(SEPARATOR.split(line[: match.start()])[-1].split()):
                kept += body
    return "\n".join(kept)


def join_single_quotes(call: str) -> str:
    """Keep a single-quoted argument of a text command in one part.

    Only when no other quoting is present, because only then the quotes surely pair up.
    """
    if re.search(r"[\"\\#]|<<", call):
        return call

    def join(match: re.Match[str]) -> str:
        before = SEPARATOR.split(call[: match.start()])[-1].split()
        return SEPARATOR.sub(" ", match[0]) if is_text(before) else match[0]

    return re.sub(r"'[^']*'", join, call)


def program(part: list[str]) -> str:
    return next((word for word in part if not PREFIX.fullmatch(word)), "")


def is_text(part: list[str]) -> bool:
    return base(program(part)) in TEXT_COMMANDS | LOOKUPS


def runs_code(part: list[str]) -> bool:
    if is_text(part):
        return False
    if "/" in program(part) or program(part).startswith((".", "$")):
        return True
    return any(base(w) in RUNNERS or w.endswith(".sh") or w.startswith("./") for w in part)


def base(word: str) -> str:
    return word.rsplit("/", 1)[-1]


def needs_context(part: list[str]) -> bool:
    found = [i for i, word in enumerate(part) if tool(word) in READ_ONLY]
    return any(may_write(part, i, end) for i, end in zip(found, [*found[1:], None], strict=False))


def tool(word: str) -> str:
    return base(word.rsplit("=", 1)[-1])


def may_write(part: list[str], position: int, end: int | None) -> bool:
    """Whether the tool at this position may change a cluster that is not a development one."""
    words = part[position + 1 : end]
    if words and not words[0].isascii() and not words[0].startswith("-"):
        return False  # a sentence about the tool
    context, args, flags = "", [], []
    rest = iter(words)
    for word in rest:
        if word.startswith("#"):
            break
        flag, _, value = word.partition("=")
        if flag in VALUE_FLAGS:
            value = value or next(rest, "")
            context = value if flag in CONTEXT_FLAGS else context
        (flags if word.startswith("-") else args).append(word)
    if DEV_CONTEXT.fullmatch(context):
        return False
    if args:
        reads = READ_ONLY[tool(part[position])]
        return args[0] not in reads and " ".join(args[:2]) not in reads
    if {"-h", "--help", "--version"} & {*flags}:
        return False
    # No subcommand here. The name alone is harmless, unless something else completes it.
    stored = any("=" in word for word in part[max(position - 1, 0) : position + 1])
    return bool(flags) or stored or base(program(part)) == "xargs"


def main() -> int:
    try:
        stop = blocked(json.load(sys.stdin)["tool_input"]["command"])
    except Exception:  # only exit code 2 blocks, so a failure here must not pass
        print("Blocked: the hook input could not be read.", file=sys.stderr)
        return 2
    if stop:
        print(
            "Blocked: commands that change a cluster must include "
            "--context kind-onceops-<name> (--kube-context for helm) right after the tool name. "
            "If this is only text, pass it in a here-document with a quoted delimiter "
            "(<<'EOF') to cat, git, or gh, in a call that runs nothing else.",
            file=sys.stderr,
        )
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
