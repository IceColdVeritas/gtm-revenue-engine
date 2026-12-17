"""The revenue lifecycle as data (docs/architecture.md, sections 3.1 and 3.2).

config/lifecycle.toml holds the stages, the steps C1-C7 with their SLAs, and the allowed
transitions. This module reads that file, checks it, and answers which stage changes are allowed.
The layout of the file and these three functions: tests/acceptance/CONTRACT.md, section 3.2.
"""

import tomllib

DEFAULT_PATH = "config/lifecycle.toml"


def load(path=DEFAULT_PATH):
    """Read the lifecycle file and return it as a dict. A relative path is read from the current
    folder."""
    with open(path, "rb") as handle:
        return tomllib.load(handle)


def allowed_transitions(data=None):
    """The allowed stage changes, as a frozenset of (from, to) pairs; "" as from marks an entry.
    Reads the default file when no data is given."""
    if data is None:
        data = load()
    return frozenset((edge["from"], edge["to"]) for edge in data["transitions"])


def validate(data):
    """Check the lifecycle data and return a list of problems, one message each; [] when it is
    valid.

    A problem is:
    - a stage whose "entry", "exit" or "owner" is missing or blank;
    - a step whose "from", or any stage in its "to" list, is not a defined stage id;
    - a transition whose "to", or a non-empty "from", is not a defined stage id.
    Blank means nothing is left after str.strip() (spaces, tabs and line ends count as blank).
    """
    problems = []
    ids = {stage["id"] for stage in data["stages"]}

    for stage in data["stages"]:
        for key in ("entry", "exit", "owner"):
            value = stage.get(key)
            if not isinstance(value, str) or not value.strip():
                problems.append(f"stage {stage['id']}: {key} is missing or blank")

    for step in data["steps"]:
        for stage_id in [step["from"], *step["to"]]:
            if stage_id not in ids:
                problems.append(f"step {step['id']}: {stage_id!r} is not a defined stage")

    for edge in data["transitions"]:
        if edge["from"] and edge["from"] not in ids:
            problems.append(f"transition {edge['from']!r} -> {edge['to']!r}: {edge['from']!r} is not a defined stage")
        if edge["to"] not in ids:
            problems.append(f"transition {edge['from']!r} -> {edge['to']!r}: {edge['to']!r} is not a defined stage")

    return problems
