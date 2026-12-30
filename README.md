# managing-editor

An Agent Skill for people who write a newsletter or other regular
publication and plan it themselves. Ask your coding agent to decide what to
publish next, turn a backlog into a calendar that fits your weekly hours, or
review how past pieces performed. It works from the material you supply and
needs no account, API key or background service. An optional offline
planner page ships with it.

## Install

Clone the repository into your agent's skills folder, then start a new
session. The folder must be named `managing-editor`.

**Claude Code** (available in every project)

```sh
git clone https://github.com/conorbronsdon/managing-editor.git ~/.claude/skills/managing-editor
```

To share it with one project instead, run the same command from the project
root with `.claude/skills/managing-editor` as the destination.

**Codex**

```sh
git clone https://github.com/conorbronsdon/managing-editor.git ~/.agents/skills/managing-editor
```

To update later, run `git pull` in that folder. For other clients that
support Agent Skills, copy the folder into your skills directory as
`managing-editor`. Copy the whole folder, since
[SKILL.md](SKILL.md) uses the files beside it.

Then ask, for example: “Use managing-editor. Plan four weekly issues around
these interview notes.”

## Try the optional offline planner

Download [planner.html](planner.html) with GitHub’s **Download raw file**
button and open it in a browser. It is one self-contained file. No server,
installation, model or Substack account is required.

![The offline planner showing the built-in reading-group example: three dated issues, a week over capacity and an issue brief.](assets/planner.png)

1. Explore the reading-group example or choose **Start blank**. Set your
   weekly hours and add an issue. A blank date keeps an idea in the backlog.
2. Enter the reader promise, evidence to gather and next action. A brief is
   ready for review when those fields and its headline are present. Check
   overloaded weeks and add a fallback before committing to a date.
3. **Save plan** downloads private JSON. Use **Open plan** to continue.
   There is no autosave. Confirm your download before closing the tab.
   **Print plan** includes all dated issues and the backlog.
4. **Export brief** creates Markdown. Review it before sharing it with a
   model or colleague. For example, ask Managing Editor to find the weakest
   promise and revise the plan to fit your weekly hours.
5. **Export dates (.ics)** downloads a snapshot of all dated headlines as
   private, all-day events that leave your availability free. Evidence,
   voice labels, other notes and the backlog stay out. Check calendar
   sharing before import. Calendar apps may duplicate repeated imports.
   Changes to your plan don’t sync automatically.

The optional voice register is a reminder. The planner never loads a profile
or connects to a publication. All dates are planning targets. The planner
does not publish, create drafts or schedule posts. Store all files privately.
Plan imports accept up to 100 issues and 3 MiB.

## Try a briefing

> Use managing-editor. My last issue explained how to start a reading group.
> Three readers asked how to keep a meeting going when nobody finishes the
> book. I have two hours to prepare Friday's issue. What should I write?

A useful answer would lead with a 30-minute agenda that works even when
people haven't finished. The writer can test it with one facilitator in
the available time. The three questions support the topic choice. They
provide no evidence about subscription conversion.

Other useful requests include “Plan four weekly issues around these interview
notes”, “Compare these two exports and flag missing denominators” and “Turn
this transcript into two short posts with verified quotes”.

## Try a performance review

```sh
python3 -B scripts/compare.py examples/aggregate.csv --as-of 2026-07-01
```

The sample shows why two posts with four subscriptions over 1,000 total
views yield four subscriptions per 1,000. Two other posts lack usable pairs.
[Use your own aggregate CSV or a rank_posts page](performance.md) with the
optional offline helper. Add `--format markdown` for a short comparison
without identifying fields. The skill works without Python.

## Optional integrations

- [substack-mcp](https://github.com/conorbronsdon/substack-mcp) supplies archive,
  analytics and comment reads. See [the adapter](substack.md).
- [write-like-me](https://github.com/conorbronsdon/write-like-me) supplies your
  own calibrated Markdown profile when you request a voice match.
- [avoid-ai-writing](https://github.com/conorbronsdon/avoid-ai-writing) can
  review a draft separately. Keep the writer's confirmed preferences.

The skill leaves publication, edits and scheduling to separate workflows.
Like other agent instructions, it cannot enforce client permissions. Share
only material that your agent and model provider may process.

## Check the skill

From the repository root, run

```sh
python3 -B scripts/validate.py
```

It checks that the SKILL.md frontmatter has a valid `name` and
`description`, and that `name` matches the folder name. It also checks
every Markdown link and image in README.md, SKILL.md and the Markdown files
they link to, plus paths in code that contain a slash and end in a file
extension, such as `scripts/compare.py`. Each must exist inside the skill
folder. Bare names in code, such as `LICENSE`, are only checked when linked.
Run all Python tests, including the validator's, with
`python3 -B -m unittest discover -s tests`. Python 3.9 or later is enough
and nothing needs installing. The planner tests run with
`node --test tests/planner.test.mjs` on Node 22 or later.

## License

[MIT](LICENSE)
