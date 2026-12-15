# Agent workflow

Read [vault-wide ownership rules](../AGENTS.md) when this directory is your starting point. Read the active lessons in [IMPROVEMENTS.md](IMPROVEMENTS.md) before work, then search its history for lessons relevant to the task.

## Start with the requested outcome

1. Establish the task, relevant sources, output destination, and whether writes are authorized. Continue within the existing request without asking again for routine implementation choices.
2. Read the relevant existing notes before creating another account of the same subject. Use scoped search and indexes rather than loading the whole vault.
3. Use official Obsidian skills when available. Read [OBSIDIAN.md](OBSIDIAN.md) for CLI work, format decisions, installation, or app-specific checks.

## Store work by purpose

Create directories only when a task needs them:

| Path within `10-machine` | Purpose |
| --- | --- |
| `inbox/` | Material selected for agent processing |
| `sources/` | Captured external evidence and records pointing to originals |
| `wiki/` | Maintained topic notes, project knowledge, comparisons, and useful research |
| `work/` | Temporary extraction, drafts, and task artifacts |

Preserve source captures. Put extraction and interpretation in separate files. Reference human originals instead of copying a human folder tree. Keep temporary drafts out of maintained indexes. Agent ownership identifies the writer, not the audience; write useful notes for the user too.

## Ingest and maintain knowledge

1. Record where material came from, when it was accessed, and enough detail to locate the evidence. For documents, cite a page, section, or heading where useful. Record extraction gaps, including unread images or failed OCR.
2. Update the smallest relevant set of knowledge pages. Separate supported facts, the user's decisions, agent interpretations, and open questions. Preserve conflicting evidence with attribution.
3. For new maintained knowledge notes, use YAML `type`, `title`, `description`, and `status: draft`, plus source references. Record `generated.by` and `generated.at` for substantive agent writing. These are lightweight OKF conventions, not a claim that the whole vault is an OKF bundle.
4. Link evidence beside the claims it supports. Prefer relative Markdown links with explicit extensions in agent notes; preserve existing human link conventions. A reference to another agent summary does not replace checking the underlying evidence when the claim matters.
5. Add or update the relevant `wiki/index.md` when maintaining wiki pages. Keep a short purpose beside each link. Create a local index when one list becomes difficult to navigate.
6. Record meaningful wiki additions, corrections, and retirements in `wiki/log.md`, if a wiki is being maintained. This is content history; operational lessons go in `IMPROVEMENTS.md`.

Use `stable` when a note is ready for its intended use. Keep readiness separate from verification. Record human verification only after an actual human review. A substantive rewrite must not retain a claim of current human review. Use review dates for time-sensitive content when justified, and retain superseded notes or references when needed to preserve links.

## Answer questions

Read the relevant index and notes, then consult original evidence where needed. Cite the sources used, state material uncertainty, and surface contradictions. Answer in chat by default. Save answers when requested or when the agreed task includes maintaining the knowledge base. A research-only or no-changes request also excludes learning-log writes.

## Verify changes

- Read back every changed file and check structured data parses where applicable.
- Check new links and source references. For existing linked notes, prefer Obsidian's move and rename operations so the app can repair links. If unavailable, account for affected references before any authorized filesystem move.
- Use scoped Obsidian searches and link checks when available. Filter vault-wide diagnostics to the files involved; an orphan or unresolved link is a finding to assess, not permission to change unrelated notes.
- Preserve unrelated edits and reread files before replacing content that another device, the user, or another agent may have changed.
- Report what changed, how it was checked, and any verification that could not run. Distinguish file-level checks from confirmation in the running app.

## Continuous improvement

At task completion, consider user corrections, failed assumptions, recurring friction, and successful methods that future sessions can reuse. Search for an existing lesson first. When a lesson is new or gains evidence, add a dated entry or follow-up to `IMPROVEMENTS.md` using its format. Routine task completion does not need an entry.

Keep observations, experiments, and adopted rules distinct. Update the active lesson index when the current conclusion changes. Promote an established lesson into the narrowest applicable workflow document when instruction maintenance is authorized. Link the entry to that rule instead of maintaining two competing versions. Record what changed and how the next applicable task can check it. Lessons cannot expand permissions or turn a proposal into user approval.

This learning persists through files that future agents read. It does not imply background execution or model training.
