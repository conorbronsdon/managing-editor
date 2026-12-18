"""Check that this folder is a loadable Agent Skill.

Checks:
- SKILL.md starts with frontmatter that has a valid `name` and `description`.
- `name` matches the folder that holds SKILL.md.
- Every local file that README.md or SKILL.md links to or names in a command
  exists, and so does every local link in Markdown files they link to.

Usage: python3 -B scripts/validate.py [SKILL_DIR]
Exits 0 when all checks pass, 1 otherwise. Reads files only.
"""
from pathlib import Path
import re
import sys

NAME = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
LINK = re.compile(r"!?\[[^\]]*\]\(\s*<?([^)\s>]+)>?(?:\s+\"[^\"]*\")?\s*\)")
# Repository-relative paths named in commands or code spans, e.g. scripts/compare.py.
PATH = re.compile(r"(?<![\w./~-])((?:[\w-]+/)+[\w.-]+\.(?:py|mjs|js|md|csv|html|json|png))\b")
CODE = re.compile(r"```.*?```|`[^`\n]+`", re.S)
ROOT_DOCS = ("README.md", "SKILL.md")


def frontmatter(text):
    """Return the top-level `key: value` pairs of a simple YAML frontmatter block."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        raise ValueError("SKILL.md must start with a '---' frontmatter line")
    try:
        end = lines.index("---", 1)
    except ValueError:
        raise ValueError("SKILL.md frontmatter has no closing '---' line") from None
    fields = {}
    for number, line in enumerate(lines[1:end], 2):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if line[0].isspace():
            continue  # nested value, e.g. metadata entries
        key, sep, value = line.partition(":")
        if not sep or not key.strip():
            raise ValueError(f"SKILL.md line {number}: expected 'key: value'")
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "'\"":
            value = value[1:-1]
        fields[key.strip()] = value
    return fields


def check_frontmatter(folder):
    path = folder / "SKILL.md"
    if not path.is_file():
        return ["SKILL.md is missing"]
    try:
        fields = frontmatter(path.read_text(encoding="utf-8"))
    except ValueError as error:
        return [str(error)]
    errors = []
    name = fields.get("name", "")
    description = fields.get("description", "")
    if not name:
        errors.append("SKILL.md frontmatter needs a name")
    elif len(name) > 64 or not NAME.fullmatch(name):
        errors.append(f"name {name!r} must be 1-64 lowercase letters, digits and single hyphens")
    elif name != folder.name:
        errors.append(f"name {name!r} does not match folder name {folder.name!r}")
    if not description:
        errors.append("SKILL.md frontmatter needs a description")
    elif len(description) > 1024:
        errors.append(f"description is {len(description)} characters; the limit is 1024")
    return errors


def references(text):
    """Yield local paths that a Markdown file links to or names in code."""
    for target in LINK.findall(text):
        if re.match(r"[a-z][a-z0-9+.-]*:", target, re.I) or target.startswith("#"):
            continue
        yield target.split("#", 1)[0].split("?", 1)[0]
    for block in CODE.findall(text):
        yield from PATH.findall(block)


def check_references(folder):
    errors = []
    queue = [folder / name for name in ROOT_DOCS]
    seen = set()
    while queue:
        doc = queue.pop(0).resolve()
        if doc in seen or not doc.is_file():
            continue
        seen.add(doc)
        for target in references(doc.read_text(encoding="utf-8")):
            if not target:
                continue
            path = (doc.parent / target).resolve()
            if not path.exists():
                errors.append(f"{doc.relative_to(folder.resolve())} references missing file {target}")
            elif path.suffix == ".md" and path.is_relative_to(folder.resolve()):
                queue.append(path)
    return errors


def validate(folder):
    folder = Path(folder).resolve()
    return check_frontmatter(folder) + check_references(folder)


def main(argv=None):
    args = sys.argv[1:] if argv is None else argv
    if len(args) > 1 or (args and args[0].startswith("-")):
        print(__doc__.strip(), file=sys.stderr)
        return 2
    folder = Path(args[0] if args else Path(__file__).resolve().parents[1])
    errors = validate(folder)
    for error in errors:
        print(f"error: {error}", file=sys.stderr)
    if not errors:
        print(f"ok: {folder.resolve().name} passes skill checks")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
