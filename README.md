# managing-editor

Decide what to publish next, turn a backlog into a realistic calendar, or
review a piece's performance. This portable Agent Skill works from the
material you supply. It requires no account, API key or background service.

## Install

Copy this folder into your client's skills directory as `managing-editor`.
For Codex use `~/.agents/skills/managing-editor`. For Claude Code use
`~/.claude/skills/managing-editor`. Keep SKILL.md and substack.md together.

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
