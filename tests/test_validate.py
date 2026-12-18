from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
import tempfile
import unittest

from scripts.validate import main, validate

ROOT = Path(__file__).resolve().parents[1]
SKILL = "---\nname: {name}\ndescription: {description}\n---\n\n# Body\n"


class ValidateTests(unittest.TestCase):
    def skill(self, name="demo-skill", folder="demo-skill", description="Does one thing.", readme="# Demo\n", extra=None):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name)
        path = base / folder
        path.mkdir()
        (path / "SKILL.md").write_text(SKILL.format(name=name, description=description))
        (path / "README.md").write_text(readme)
        for rel, text in (extra or {}).items():
            (path / rel).parent.mkdir(parents=True, exist_ok=True)
            (path / rel).write_text(text)
        return path

    def test_this_repository_passes(self):
        self.assertEqual(validate(ROOT), [])
        with redirect_stdout(StringIO()):
            self.assertEqual(main([str(ROOT)]), 0)

    def test_valid_minimal_skill(self):
        self.assertEqual(validate(self.skill()), [])

    def test_name_must_match_folder(self):
        errors = validate(self.skill(folder="other-name"))
        self.assertEqual(len(errors), 1)
        self.assertIn("does not match folder name", errors[0])

    def test_name_format_and_description(self):
        for name in ("Demo", "demo--skill", "-demo", "a" * 65):
            with self.subTest(name=name):
                self.assertTrue(any("lowercase" in e for e in validate(self.skill(name=name, folder="x"))))
        self.assertIn("needs a description", validate(self.skill(description=""))[0])
        self.assertIn("limit is 1024", validate(self.skill(description="a" * 1025))[0])

    def test_missing_or_broken_frontmatter(self):
        path = self.skill()
        (path / "SKILL.md").write_text("# No frontmatter\n")
        self.assertIn("must start with", validate(path)[0])
        (path / "SKILL.md").write_text("---\nname: demo-skill\n")
        self.assertIn("no closing", validate(path)[0])
        (path / "SKILL.md").unlink()
        self.assertEqual(validate(path), ["SKILL.md is missing"])

    def test_quoted_values_are_unquoted(self):
        path = self.skill()
        (path / "SKILL.md").write_text('---\nname: "demo-skill"\ndescription: \'Quoted.\'\n---\n')
        self.assertEqual(validate(path), [])

    def test_missing_link_and_command_paths_are_reported(self):
        readme = (
            "See [guide](docs/guide.md), ![shot](assets/shot.png) and [site](https://example.com).\n"
            "```sh\npython3 scripts/run.py data/in.csv\ngit clone https://example.com/a/b.git ~/.x/y\n```\n"
        )
        errors = validate(self.skill(readme=readme, extra={"docs/guide.md": "[back](../missing.md)\n"}))
        self.assertEqual(sorted(errors), sorted([
            "README.md references missing file assets/shot.png",
            "README.md references missing file scripts/run.py",
            "README.md references missing file data/in.csv",
            "docs/guide.md references missing file ../missing.md",
        ]))

    def test_cli_exit_code(self):
        path = self.skill(readme="[gone](gone.md)\n")
        with redirect_stderr(StringIO()) as err:
            self.assertEqual(main([str(path)]), 1)
        self.assertIn("gone.md", err.getvalue())


if __name__ == "__main__":
    unittest.main()
