"""Check that this folder is a loadable Agent Skill.

Checks:
- SKILL.md starts with frontmatter that has a valid `name` and `description`.
- `name` matches the folder that holds SKILL.md.
- Every local file that README.md or SKILL.md refers to exists inside the
  skill folder, and so does every local reference in Markdown files they link
  to. A reference is a Markdown link or image target (any file), or a path in
  a code span or code block that contains a slash and ends in a file
  extension, such as scripts/compare.py. Bare names in code, such as LICENSE,
  are not checked unless they are also linked. Files outside the folder are
  reported and never read.

Frontmatter is read with a small parser for `key: value` lines, quoted
values, plain values continued on indented lines and block scalars
(`|`, `>`, with `-` or `+`). Other YAML features are not supported.

Usage: python3 -B scripts/validate.py [SKILL_DIR]
Exits 0 when all checks pass, 1 otherwise. Reads files only.
"""
from pathlib import Path
import re
import sys

NAME = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
LINK = re.compile(r"!?\[[^\]]*\]\(\s*<?([^)\s>]+)>?(?:\s+\"[^\"]*\")?\s*\)")
# Repository-relative paths named in commands or code spans, e.g. scripts/compare.py.
# The first segment has no dot, so domains such as example.com/a.git are skipped.
PATH = re.compile(r"(?<![\w./~:-])((?:\.\.?/)*(?:[\w-]+/)+[\w.-]*\w\.[A-Za-z0-9]+)(?![\w/])")
CODE = re.compile(r"```.*?```|`[^`\n]+`", re.S)
ROOT_DOCS = ("README.md", "SKILL.md")


def block_scalar(style, lines):
    """Return a YAML block scalar's value. `style` is e.g. '|', '>-' or '|+'."""
    indent = min((len(l) - len(l.lstrip()) for l in lines if l.strip()), default=0)
    body = [l[indent:] if l.strip() else "" for l in lines]
    while body and not body[-1] and "+" not in style:
        body.pop()
    if style.startswith("|"):
        text = "\n".join(body)
    else:
        text, previous = "", None
        for line in body:
            if previous is None:
                text = line
            elif not line or not previous:
                text += "\n" if not line else line
            else:
                text += " " + line
            previous = line
    if "-" not in style and text:
        text += "\n"
    return text


def frontmatter(text):
    """Return the top-level fields of a simple YAML frontmatter block."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        raise ValueError("SKILL.md must start with a '---' frontmatter line")
    try:
        end = lines.index("---", 1)
    except ValueError:
        raise ValueError("SKILL.md frontmatter has no closing '---' line") from None
    fields = {}
    body = lines[1:end]
    i = 0
    while i < len(body):
        line, number = body[i], i + 2
        i += 1
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if line[0].isspace():
            raise ValueError(f"SKILL.md line {number}: unexpected indentation")
        key, sep, value = line.partition(":")
        if not sep or not key.strip() or (value and not value[0].isspace()):
            raise ValueError(f"SKILL.md line {number}: expected 'key: value'")
        continued = []
        while i < len(body) and (not body[i].strip() or body[i][0].isspace()):
            continued.append(body[i])
            i += 1
        value = value.strip()
        if re.fullmatch(r"[|>][+-]?", value):
            value = block_scalar(value, continued)
        elif value and continued:
            value = " ".join([value] + [l.strip() for l in continued if l.strip()])
        elif not value:
            value = ""  # nested mapping or list, e.g. metadata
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
    root = folder.resolve()
    errors = []
    queue = [(root / name, name) for name in ROOT_DOCS]
    seen = set()
    while queue:
        doc, label = queue.pop(0)
        doc = doc.resolve()
        if doc in seen or not doc.is_file():
            continue
        seen.add(doc)
        if not doc.is_relative_to(root):
            errors.append(f"{label} resolves outside the skill folder")
            continue
        for target in references(doc.read_text(encoding="utf-8")):
            if not target:
                continue
            name = doc.relative_to(root).as_posix()
            path = (doc.parent / target).resolve()
            if not path.is_relative_to(root):
                errors.append(f"{name} references file outside skill folder: {target}")
            elif not path.exists():
                errors.append(f"{name} references missing file {target}")
            elif path.suffix == ".md":
                queue.append((path, path.relative_to(root).as_posix()))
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
