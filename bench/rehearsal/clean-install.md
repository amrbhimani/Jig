# Clean install and the plugin's own cost

## Install from the marketplace, clean config

Run on 2026-12-16 with Claude Code 2.1.302, `CLAUDE_CONFIG_DIR` set to a new empty folder (no other plugins, skills, CLAUDE.md or MCP servers), from an empty working folder:

```bash
claude plugin marketplace add amrbhimani/Jig
claude plugin install jig@jig
claude mcp list
```

| Step | Result |
|---|---|
| Marketplace add (clones the public repo) and install | passed, 4 s together |
| `claude plugin list` | `jig@jig` 0.1.0, enabled |
| `claude mcp list` | `plugin:jig:jig` connected in 6 s (`uvx` from the pinned commit; uv's cache was warm, so a first install on a new machine takes longer) |
| Inventory (`claude plugin details`) | 20 skills (15 skills, 5 commands), 4 agents, 2 hooks, 1 MCP server |

**Dropped: a `/jig:new-part` session in the clean config.** A headless `claude` started from this session cannot authenticate (the API key the desktop app passes to child processes returns "Credit balance is too low", and the clean config has no login), and the owner chose not to log one in. The builder-token and "go" to checked-part targets therefore stand as measured on the build machine (`results.md`); the clean-install figure below is an **estimate** only.

## What the plugin itself costs

Measured without a model call, from `claude plugin details` (its estimates) and the engine's own tool schemas (characters / 4):

| Item | Before | After the cuts |
|---|---|---|
| Always-on skill listing, every session | ~3,183 | ~2,627 by the estimator; ~2,420 if the five commands leave the listing as the docs say (the estimator does not model `disable-model-invocation`) |
| Builder start: agent prompt + preloaded skills (stage-build, part-format, ftc-parts) | ~5,900 | ~5,900 |
| Builder start: engine tool schemas | ~2,200 (build, measure, check, render) | ~1,380 (build, measure, check) |
| All 31 engine tool schemas, if a session loads them all | ~9,360 | ~9,360 |
| Planner's hand-over to the builder (run 2, builder 4) | ~170 | ~170 |

The cuts:

- The five commands (`new-part`, `audit`, `show`, `import-robot`, `send-to-fusion`) have `disable-model-invocation: true`. The user types them; the planner skill still triggers on a plain description of a problem. This also stops the model starting an import or a send to Fusion on its own.
- Skills loaded only by an agent's `skills:` (the four stage checklists) or by the planner's own steps (`jig-brief`, `jig-pipeline`, `jig-part-format`) have one-line descriptions. They cannot take `disable-model-invocation`, because the docs say a skill with it cannot be preloaded into a subagent.
- The builder no longer has `render`: its checklist never uses it.

## The builder target, honestly

The rehearsal builders' context ended at 83 to 87k tokens per one-part build loop. About 50k of that was there before the first step: the in-session harness (a general-purpose subagent with every tool of this machine and its long skill list) plus the files the builder was told to read. The plugin's own share of that start, from the table above, is about 8 to 9k (listing, agent prompt, preloaded skills, tool schemas, hand-over). The rest of a build, about 33k, is the work itself: the brief, the part file it writes and the engine's JSON replies.

So in a clean install the builder would end near 8 to 9k (plugin) + Claude Code's own subagent system prompt and five file tools (not measured here) + about 33k of work, plausibly 45 to 55k. That is still **above the ~34k target**. The cuts above take off about 1k. The work share is the lever left: shorter engine replies from `check` (it returns every requirement's detail; the builder needs only the failed ones) and fewer `measure` calls. Both are engine changes and are on the list for integrate-2. These figures are an estimate, not a measurement: the clean run was dropped.
