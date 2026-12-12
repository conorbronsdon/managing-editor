# managing-editor

Decide what to publish next, turn a backlog into a realistic calendar, or
review a piece's performance. This portable Agent Skill works from the
material you supply. It requires no account, API key or background service.

## Install

Choose the command for your client, then start a new session.

**Codex**

```sh
git clone https://github.com/conorbronsdon/managing-editor.git ~/.agents/skills/managing-editor
```

**Claude Code**

```sh
git clone https://github.com/conorbronsdon/managing-editor.git ~/.claude/skills/managing-editor
```

For other clients that support Agent Skills, copy the folder into your
skills directory as `managing-editor`. Keep [SKILL.md](SKILL.md) and
[substack.md](substack.md) together.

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

[MIT license](LICENSE)
