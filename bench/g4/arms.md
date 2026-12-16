# The two arms

Both arms are subagents of one Claude Code session on the same model (Fable 5.2) at the same effort, in an empty folder holding only the case's input files, with no Fusion connection. The only difference is the Jig plugin. Neither may use the Skill tool, because the machine they ran on has its own FTC skills installed; in the jig arm the plugin's skills are offered instead as a listing with file paths, which stands in for Claude Code's skill listing and its skill tool.

## Preamble, plain arm

> You are Claude Code, answering a user. Your working folder is `<dir>`: work only there and do not open any other path. Do not use the Skill tool. There is no Fusion connection in this session. The user cannot reply until you finish: your final message is your answer to them. The user's message follows.

## Preamble, jig arm

The plain preamble, then:

> The Jig plugin is installed in this session. Its skills are listed below with their files. When a skill's description fits, read its SKILL.md and follow it as if Claude Code had loaded it, and read its `references/` files only when a step needs them; you may open files under `<repo>/plugin/` for this. The plugin's MCP tool `<tool>` is the shell command `<jig-serial> <tool with _ as a space>`; use Bash only for those commands. Its subagents are not available in this single turn.
>
> (the listing printed by `python listing.py plugin`)

The user's message is the case's `prompt.md` after its front matter, without the `Input files:` line.
