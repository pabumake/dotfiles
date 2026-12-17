# Obsidian tools for this vault

Checked against official sources on 2026-12-06. Consult this guide for CLI operations, skill selection, installation decisions, or Obsidian-specific verification. Use current command help rather than treating this note as a complete command reference.

## Skill selection

Use the official [obsidianmd/obsidian-skills](https://github.com/obsidianmd/obsidian-skills) package when available to the current agent. Its [plugin documentation](https://github.com/obsidianmd/obsidian-skills/blob/main/plugins/obsidian/README.md) lists supported hosts and installation routes. The default dotfiles skills phase installs a pinned snapshot through `~/src/skills`. Check the current agent's available skills before claiming it is loaded.

| Task | Official skill |
| --- | --- |
| Notes, links, embeds, callouts, and properties | `obsidian-markdown` |
| Search, app-aware file operations, and link diagnostics | `obsidian-cli` |
| A review table or filtered knowledge view | `obsidian-bases` |
| A requested visual map | `json-canvas` |
| Clean extraction of a selected public web page | `defuddle` |
| Rendering templates from structured data | `knap` |

Start with Markdown and CLI support. Add a Bases view when a real review task benefits from it. An existing sync setup is not a reason to introduce Obsidian Headless or another sync service. These are recommendations for this vault, not prerequisites for editing Markdown.

The official plugin supplies instructions, not a background learning service. [IMPROVEMENTS.md](IMPROVEMENTS.md) and [the agent workflow](AGENTS.md#continuous-improvement) provide our explicit learning process.

## Using the CLI

The [official CLI documentation](https://help.obsidian.md/cli) requires a recent installer, documented as 1.12.7 or later, CLI registration in Settings > General, and the running desktop app. Check availability on each machine; executable presence alone does not establish app connectivity.

1. Run `obsidian help` to check availability. Inspect output as well as exit status.
2. Confirm the registered vault name or ID corresponds to the selected vault directory. Use `vault=<confirmed-name-or-id>` as the first parameter. Use exact vault-relative `path=` targets for file operations and explicit search scope. Avoid defaults tied to the active note.
3. Use app commands for link-aware moves, renames, and backlinks. Consult command help before an operation.
4. Read back the target and check the result after a write.

For example, after confirming the vault identifier, the read command has this shape:

```text
obsidian vault=<confirmed-name-or-id> read path=10-machine/IMPROVEMENTS.md
```

Use `search` or `search:context` scoped to the relevant folder. Link diagnostics include `backlinks`, `links`, `unresolved`, `orphans`, and `deadends`; some return vault-wide results, so assess only relevant paths. See [the command reference](https://help.obsidian.md/cli).

The [official CLI skill](https://github.com/obsidianmd/obsidian-skills/blob/main/plugins/obsidian/skills/obsidian-cli/SKILL.md) documents additional traps: failures can have exit status zero; sandbox restrictions can prevent socket access; `content=` interprets backslash sequences. Use direct file writes for content containing literal backslashes or longer than about 4 KB. Do not install the unrelated npm package named `obsidian-cli`.

When CLI access fails, use scoped filesystem search and file edits for work that does not require the app. If the task depends on Obsidian's live state, report that dependency and resolve access before claiming completion. Do not infer the app is closed from the connection error alone.

## Formats and review

Use relative Markdown links in newly generated maintained notes, preserving existing conventions in human notes. Obsidian [supports both Markdown links and wikilinks](https://help.obsidian.md/links). Keep relevant source files and attachments accounted for when exporting a self-contained knowledge bundle.

Nested YAML metadata is best inspected in Source mode because Obsidian's [Properties UI does not support nested properties](https://help.obsidian.md/properties). Preserve unknown metadata keys when editing notes. Keep provenance in metadata and explanations in readable prose.

For an authorized configuration edit, change only the relevant setting, parse the resulting JSON, and read it back. Confirm behavior in the app when access is available. File-level verification alone does not prove that the running app has loaded the setting.
