---
name: specivo
description: Use whenever the user mentions Specivo, asks to create/update/search issues, work with wiki pages, log time or AI usage, manage sprints, versions or recurring tasks, or interact with a Specivo project tracker in any way. Also trigger proactively when Specivo MCP tools (mcp__specivo__*) are available and the conversation involves project tracking, issue workflows, knowledge base search, or when finishing work that should be recorded against a ticket. Covers every Specivo interaction pattern so agents behave consistently across projects without re-learning conventions each session.
---

# Specivo

Specivo is a self-hosted project tracker, knowledge base, and AI-safe automation platform. It exposes an HTTP MCP server whose tools (prefixed `mcp__specivo__` or referred to as `specivo_*` in this skill) are the correct way to read and write project data.

This skill explains how to use those tools well. It is project-agnostic: the same patterns apply whether you are working in an established project, bootstrapping a new one, or helping a user who just installed Specivo for the first time.

## Before anything else: load the live tool surface

On the first Specivo interaction in a new session, call:

```
specivo_setup_guide(format="claude")
```

(`format` is `claude`, `cursor` or `generic`.) This returns the authoritative, version-matched list of tools, workflows, and anti-patterns from the server you are actually connected to. Treat its output as the source of truth when it disagrees with this skill — Specivo ships new tools frequently and the server knows what it supports today. Call it once per session, not on every request.

If the user has never used Specivo before, the setup guide also describes how to set up their project. Don't duplicate that guidance here; hand them the setup guide output.

## Identity and project discovery

Two tools answer "who am I" and "where can I work":

```
specivo_whoami()            # your user_id, login, display name, admin status
specivo_list_projects()     # projects visible to you, with their keys
```

Call `whoami` once per session when you'll be creating or assigning issues — the returned `user_id` is what you pass as `assigned_to_id` for self-assignment. To assign someone else, get their `user_id` from `specivo_list_members(project_key="FOO")` (members with roles). Call `list_projects` when the user hasn't told you which project key to use, or when they mention a project by human name and you need the key.

Projects are addressed by **key** (e.g. `FOO`, `BAR`). Issues inside a project are addressed by **ref** (`FOO-123`). Use the ref form everywhere — never raw numeric IDs in your output, since refs are what the user sees in the UI and in URLs.

## Lookups: get IDs before writing

Before creating or updating an issue, fetch the numeric IDs your instance uses for trackers, statuses, priorities, and activities:

```
specivo_list_lookups()
```

These IDs are **per-instance** and sometimes per-project. Do not hard-code them from memory or from another project. Typical shapes you'll see (but always verify):

- Trackers: Bug, Feature, Task, Support
- Statuses: New, In Progress, Resolved, Feedback, Closed, Rejected (each with a category in brackets, e.g. `[active]`)
- Priorities: Low, Normal, High, Urgent, Immediate
- Activities: Development, Design, Testing, Meetings, Support (used by time logging)

Cache the lookups in working memory for the session and refer to statuses/trackers by name in your explanations to the user, even though the API needs integer IDs.

## Issue workflow

### Creating an issue

```
specivo_create_issue(
    project_key="FOO",
    tracker_id=<id from list_lookups>,
    subject="Short imperative title",
    description="Narrative description in Markdown",
    assigned_to_id=<your user_id if self-assigning>,
    priority_id=<id>,
    fixed_version_id=<id, optional>,
    sprint_id=<id, optional>,
    parent_ref="FOO-100",        # optional: create a sub-issue
    tags=["search"],             # optional: same rules as specivo_tag op="add"
    metadata={"component": "api"},  # optional: set at creation
)
```

Guidance:

- **Subject**: imperative, concrete, one line. "Fix pagination off-by-one in search results", not "Pagination bug".
- **Description**: narrative only. Do not put commit hashes, branch names, or PR/MR URLs here — those belong in metadata (see below). Do not write other issue refs as plain text — use relations.
- **Self-assign when the user tells you to pick up the work.** Fetch `user_id` from `whoami` once per session and reuse it.
- **Version mapping**: if the user is on a release branch (e.g. `release/1.4.2`), look up the matching version with `specivo_list_versions(project_key="FOO")` and set `fixed_version_id`. If there is no matching version, ask before creating one.

### Estimates

From Specivo 0.17.0, issues have three built-in hour estimates. Set them on `specivo_create_issue` / `specivo_update_issue` with `estimated_hours`, `original_estimate_hours` and `remaining_estimate_hours` (decimal hours, `1.5` = 1 h 30 min; `0` clears one; omit a parameter to keep its value). **Never store estimates in a metadata key.** Setting `estimated_hours` does not fill the original estimate: for a first estimate, pass both if you want both.

`specivo_show_issue` shows the estimates plus `Spent hours` (people's logged time, not agent time). For "how many hours is this release or sprint", call `specivo_list_version_issues` / `specivo_list_sprint_issues` with `fields` `default` or `full`: each issue line ends with `[hours: est .., orig .., rem .., spent ..]`, and the `Hours (N issues): ...` line under the header totals the whole listing.

### Moving an issue through its states

When you begin work on an issue, transition it immediately so the board reflects reality:

```
specivo_update_issue(issue_ref="FOO-123", status_id=<In Progress id>)
```

Moving an issue into an `active` status, or assigning it to yourself, also tells Specivo which issue this agent session works on (see AI usage below).

When the work is done:

```
specivo_update_issue(
    issue_ref="FOO-123",
    status_id=<Resolved id>,
    done_ratio=100,
    notes="Short summary of what shipped and where to verify it.",
)
```

Use `specivo_add_comment(issue_ref=..., notes=...)` for longer commentary that is not a state transition — it keeps the activity feed readable.

### Editing an issue

```
specivo_edit_description(issue_ref="FOO-123",
                         search_text="exact old text", replace_text="new text")  # first match only
specivo_update_issue(issue_ref="FOO-123", parent_ref="FOO-100")   # re-parent; "" = top level
specivo_move_issue(issue_ref="FOO-123", target_project_key="OPS") # to another project
```

- Patch descriptions with `edit_description` (find the text first with `specivo_show_issue(issue_ref, search="...")`) instead of resending the whole body through `update_issue(description=...)`.
- `move_issue` gives the issue a new key (the old one still resolves) and clears version, sprint, category and tags. It only works for an issue without parent or children.

### Linking related issues

Never write an issue ref as text in a description or comment to imply a relationship. Use the relation API so the link is structured and bidirectional:

```
specivo_add_relation(
    issue_ref="FOO-123",
    issue_to_key="FOO-145",
    relation_type="relates",
)
```

Relation types: `relates`, `blocks`, `blocked`, `duplicates`, `duplicated`, `precedes`, `follows`, `copied_to`, `copied_from` (`delay=<days>` only for `precedes`/`follows`). Pick the most specific one that fits — "blocks" and "precedes" both imply ordering but mean different things, and stakeholders filter on them.

Remove stale relations with `specivo_remove_relation(issue_ref=..., relation_id=...)` (IDs from `specivo_list_relations`) rather than letting them rot.

### Metadata: commits, branches, pull requests, component

Specivo projects typically attach a metadata schema to their trackers. The most common one (often called `Software Development`) provides these array/string keys:

- `commits` (array of strings) — full 40-char git SHAs
- `branches` (array of strings) — git branch names
- `pull_requests` (array of strings) — PR/MR URLs or identifiers
- `component` (string) — the module or subsystem touched

**These are the single source of truth. Never inline them in descriptions or notes.** The description is narrative; the metadata is structured and queryable.

After committing work for an issue, append the hash:

```
specivo_metadata(
    target_ref="issue:FOO-123",   # a bare "FOO-123" works too
    key="commits",
    op="append",
    value="<full-40-char-sha>",
)
```

Get the full SHA with `git log -1 --format="%H"`. For multiple commits in one call, pass `value=["<sha1>", "<sha2>"]`. Supported ops: `get`, `set`, `append`, `remove`, `delete`. A value that breaks the schema (wrong type, a choice not listed) returns an error and nothing is written.

Commits and pull requests pushed to a repository connected to the project are linked automatically when their message or branch names the issue; `show_issue` lists them.

If the expected keys aren't available on an issue, list the project's schemas to see what's attached:

```
specivo_list_metadata_schemas(project_key="FOO")
```

If a project has no schema attached yet, tell the user — this is a one-time project-setup action they (or an admin) should perform, not something to route around by stuffing data into descriptions. When they ask you to do it (needs `manage_project`):

```
specivo_create_metadata_schema(project_key="FOO", name="Software Development",
                               schema={<JSON Schema, Draft 2020-12>},
                               content_type="issue", tracker_id=None)  # None = all trackers
specivo_update_metadata_schema(project_key="FOO", schema_id=N, ...)    # only the fields passed
specivo_delete_metadata_schema(project_key="FOO", schema_id=N)         # refused while issues hold its keys
```

## Reading issues

```
specivo_show_issue(issue_ref="FOO-123")       # fields, metadata, links, comment count
specivo_list_issues(project_key="FOO", ...)   # filtered list
specivo_list_relations(issue_ref="FOO-123")   # what it blocks / is blocked by
specivo_list_comments(issue_ref="FOO-123",    # paginated comment thread
                      limit=10, offset=0, order="desc")
specivo_issue_development(issue_ref="FOO-123")  # commits, PRs, reviews, CI, deployments, releases
specivo_get_links(ref="FOO-123")              # link graph: backlinks and outgoing links
```

`show_issue` returns the issue's fields, metadata, tags, parent and children, linked commits and pull requests, links and relations, and the *count* of comments — not the comment bodies. If the user wants to see what people actually wrote, follow up with `list_comments`. Pass `metadata_only=true` to skip the description, or `search="text"` to get only the matching section.

`list_issues` filters: `status` (`open` default, `closed`, `all`, a status name or id), `assignee` (a login, `me` or `none`), `tag`, `release` (a version name or `none`), `sprint_id`, `parent_ref` (direct children) and `metadata_filters` (`["component=api"]`). Prefer a narrow filter over pulling the full backlog; the output is cheaper and easier to reason about.

`issue_development` answers "is it merged, reviewed, deployed, released?" as JSON: a `summary` per kind plus a paged `timeline` (`kinds=["ci", "deployment"]` to narrow it). `get_links` takes an issue or `wiki:FOO/<slug>` with `direction` (`in`, `out`, `both`), `depth` 1 or 2 and `types`; use it to find the pages that document an issue or everything a change would touch.

`list_comments` is paginated and returns only journals with actual notes, skipping pure field-change entries so you get human commentary without audit-log noise (`include_changes=true` adds the field changes). Default `order="desc"` gives newest first, which is usually what the user wants ("what's the latest on FOO-123?"); switch to `"asc"` when reading a thread chronologically from the start. Use `offset` to page through long threads.

## Search

Specivo's search is the primary entry point when you don't already know the issue ref or wiki slug:

```
specivo_search(query="<keywords>", project_key="FOO", scope="all", limit=10)
```

Scopes: `all`, `issues`, `wiki`. Narrow the scope when you know what you're after — it reduces noise and token cost. `mode` is `hybrid` (default: full text plus semantic), `keyword` (exact words) or `semantic` (concepts). An issue key as the query lists that issue first, then everything that mentions it.

Patterns:

- **Unclear task**: search issues + wiki for the user's keywords before asking clarifying questions. Often the context is already written down.
- **Investigating a bug**: search for error text, the affected component, or the ticket ID if the user mentioned one.
- **Finding conventions**: search wiki for terms like "conventions", "ADR", "testing", "guide" scoped to the project you are working in.
- **Cross-project**: omit `project_key` only when you genuinely need to search everywhere. Scoped search is almost always the right default.

If you run a search and get nothing useful, try one or two rephrasings, or another `mode`, before giving up.

## Wiki pages

### Reading

```
specivo_list_wiki_pages(project_key="FOO")
specivo_read_wiki(project_key="FOO", slug="testing-conventions")
specivo_read_wiki_section(project_key="FOO", slug="...", heading="## Section")
```

On long pages, read with `metadata_only=true` or `search="text"`, or one section at a time. Slugs are normalized automatically — `Testing Conventions`, `testing_conventions`, and `testing-conventions` all resolve to the same page. Users can paste whatever they have and it will work.

### Creating and editing

```
specivo_create_wiki(
    project_key="FOO",
    title="Testing Conventions",
    text="Markdown body...",
    parent_slug="engineering",  # optional, for hierarchy
)
```

Rules that save pain later:

- **Use spaces in titles, not underscores.** `"Testing Conventions"`, not `"Testing_Conventions"`. The slug is auto-generated from the title — underscores produce ugly slugs and page headings.
- **Do not add a redundant H1** at the top of the body. The page title is already rendered as the heading; adding `# Testing Conventions` inside the body duplicates it.
- **Markdown only.** Do not paste rendered HTML or other formats.
- **Diagrams as Mermaid.** From Specivo 0.12.0, a fenced ```` ```mermaid ```` block in a wiki page, issue description or comment renders as a diagram (flowchart, sequence, class, state, ER, Gantt). Use it instead of ASCII art for architecture, flows and state machines. Keep labels plain text: rendering is strict, so HTML labels, `click` callbacks and `%%{init}%%` overrides are ignored. A diagram that fails to parse shows its source and an error, so check the syntax.
- **Hierarchy via `parent_slug`.** Use it instead of trying to encode hierarchy in titles.

For incremental changes:

```
specivo_edit_wiki(project_key="FOO", slug="...",
                  search_text="exact old text", replace_text="new text")  # first match only
specivo_append_wiki(project_key="FOO", slug="...", text="...")             # at the end
specivo_append_wiki(project_key="FOO", slug="...", text="...",
                    position="after:## Section")                            # after a heading
specivo_replace_wiki_section(project_key="FOO", slug="...",
                             heading="## Section", text="...")              # a section's body
```

All three change only part of the page: read it (or `specivo_read_wiki_section`) first to get the exact text or heading. They are cheaper and safer than rewriting the whole page, and produce a cleaner history.

```
specivo_update_wiki_metadata(project_key="FOO", slug="...", title="New Title")  # rename; old slug redirects
specivo_update_wiki_metadata(project_key="FOO", slug="...", parent_slug="")     # move to root
specivo_delete_wiki(project_key="FOO", slug="...")    # to trash; children are re-parented
specivo_restore_wiki(project_key="FOO", slug="...")   # back from trash
```

`update_wiki_metadata` also sets `protected`. Delete pages only when the user asks; `cascade_children=true` deletes the children too.

## Tags

Issues and wiki pages share one flat set of tags per project (case-insensitive names, optional colours). Tags are how people filter and group pages and issues in the UI, so use them instead of writing keywords into the body.

```
specivo_list_tags(project_key="FOO")                         # existing vocabulary + usage counts
specivo_tag(target_ref="FOO-123", op="add", value=["search", "performance"])
specivo_tag(target_ref="wiki:FOO/testing-conventions", op="add", value="testing")
specivo_tag(target_ref="FOO-123", op="get")                  # current tags
specivo_tag(target_ref="FOO-123", op="remove", value="performance")
specivo_tag(target_ref="FOO-123", op="set", value=["search"]) # replace the whole set
```

- `specivo_create_issue` and `specivo_create_wiki` take `tags=[...]`, so tag new items in the same call. Use `specivo_tag` for existing ones (`FOO-123`, or `wiki:FOO/<slug>` for a page).
- **Reuse existing tags.** Call `specivo_list_tags` once and pick from it before inventing names; `add` creates missing names on the fly, so typos and near-duplicates (`competitor` vs `competitors`) become new tags.
- Keep them short, lowercase and hyphenated (`jira-alternative`), a handful per item: the topics someone would filter by, not every noun in the text.
- `specivo_create_tag`, `specivo_update_tag` (rename or recolour) and `specivo_delete_tag` (detaches it everywhere) need `manage_project` and take a `tag_id` from `list_tags`. They are for curating the vocabulary; you don't need them for ordinary tagging.
- **Never put tags, or other properties the tracker stores, into the body**: no YAML frontmatter, no `> **Tags**: ...` / `**Status**:` / `**Date**:` header blocks. Tags go through `specivo_tag`; dates and authors are recorded by Specivo; related pages are linked from the text with `[[Page Title]]`.

## Sprints and versions

Versions group issues for a release; sprints group issues for a time-boxed iteration. Both are optional — not every project uses them.

```
specivo_list_versions(project_key="FOO")
specivo_list_version_issues(project_key="FOO", version_id=N)   # 0 = unversioned
specivo_create_version(project_key="FOO", name="1.4.0", due_date="YYYY-MM-DD")
specivo_update_version(project_key="FOO", version_id=N, status="closed")  # open, locked, closed
specivo_delete_version(project_key="FOO", version_id=N)        # refused while issues use it
specivo_list_sprints(project_key="FOO")
specivo_list_sprint_issues(project_key="FOO", sprint_id=N)     # 0 = backlog
specivo_create_sprint(project_key="FOO", name="Sprint 12", goal=..., start_date=..., end_date=...)
specivo_update_sprint(project_key="FOO", sprint_id=N, end_date=...)
specivo_start_sprint(project_key="FOO", sprint_id=N)           # one active sprint per project
specivo_complete_sprint(project_key="FOO", sprint_id=N,
                        move_incomplete_to_sprint_id=M)        # None = to the backlog
```

When creating an issue on a release branch, map it to the matching version (see Creating an issue above). The `*_issues` listings take `fields` (`minimal`, `default`, `full`) and `offset`/`limit`; use `minimal` when you only need keys.

Do not invent versions or sprints silently — ask the user which one a new issue belongs to if it isn't obvious from branch names or context.

## Recurring tasks

Recurring patterns create issues on a schedule (needs `manage_recurring_tasks`; listing needs only `view_issues`).

```
specivo_list_recurring_patterns(project_key="FOO")
specivo_create_recurring_pattern(project_key="FOO", name="Weekly status report",
    template_subject="Status report {{day}} {{month}}", template_tracker_id=<id>,
    freq="weekly", byday="MO", dtstart="2026-01-05T09:00:00",
    timezone="America/New_York", anchor_mode="fixed")
specivo_list_recurrence_occurrences(project_key="FOO", pattern_id=N, days=60)   # preview
specivo_skip_recurrence_occurrence(project_key="FOO", pattern_id=N, occurrence_at="<from the preview>")
specivo_update_recurring_pattern(project_key="FOO", pattern_id=N, enabled=False)
specivo_delete_recurring_pattern(project_key="FOO", pattern_id=N)
```

- Choose `anchor_mode` on purpose: `fixed` follows the calendar (overdue issues pile up), `flexible` creates the next issue only after the last one is closed (`base_date_strategy`: `scheduled` or `completion`).
- Always set `timezone` (IANA). Subjects and descriptions take `{{year}}`, `{{quarter}}`, `{{month}}`, `{{month_num}}`, `{{day}}`, `{{weekday}}`.
- Use `freq`/`rrule_interval`/`byday`/`rrule_count` for common rules and `rrule_raw` (RFC 5545) only for the rest.
- Updates change future occurrences only. Deleting a pattern keeps the issues it already made.

## Time logging

```
specivo_log_time(
    project_key="FOO",
    hours=1.5,
    activity_id=<from list_lookups>,
    issue_ref="FOO-123",    # optional
    comments="What you did",
    spent_on="YYYY-MM-DD",  # optional, defaults to today
)
specivo_timer(op="start", issue_ref="FOO-123")           # one timer per user
specivo_timer(op="get")                                  # what runs, for how long
specivo_timer(op="stop", activity="Development",
              comments="What you did")                   # logs the elapsed time
specivo_timer(op="discard")                              # drops it, logs nothing
```

Log time only when the user asks you to, or when there is an explicit project convention that you track time against issues. Don't fabricate durations. Starting a timer stops and logs any timer you already have running.

**Your own working time as an agent:** when the `ai-usage` reporter runs for you (version 0.6.0 or later measures Claude Code and Codex), don't log it. The reporter measures it from the session's log and Specivo shows it as measured agent time (see AI usage below). Time an agent logs by hand is shown as an estimate, is left out of people's hours, and counts only on issues without measured time. Use `specivo_log_time` / `specivo_timer` for a person's own hours when they ask you to, or in a client without a reporter. Parallel agents share one timer per person, so they never use `specivo_timer`.

## AI usage

Specivo records the tokens AI tools use as AI usage entries and prices them into spend reports. Most entries come from the [`ai-usage` reporter](https://github.com/specivo/ai-usage-reporter), which reads the tools' local logs and pushes them from the tools' hooks. You cannot see your own token counters: never estimate or invent token numbers.

```
specivo_ai_usage(op="list", issue_ref="FOO-123")          # entries on an issue (or project_key=)
specivo_ai_usage(op="list", date_from="YYYY-MM-DD")       # no project: entries in your name, unassigned too
specivo_ai_usage(op="list", session_id="...")             # your entries from one agent session, any project
specivo_ai_usage(op="get", entry_id=N)                    # one entry, with how it was attributed
specivo_ai_usage(op="update", entry_id=N, issue_ref="FOO-123")  # move it ("" clears the issue)
specivo_ai_usage(op="exclude", entry_id=N)                # leave it out of reports ("include" undoes)
specivo_ai_usage_report(project_key="FOO", group_by="issue", preset="30d")
specivo_ai_usage_report(issue_ref="FOO-123", group_by="")  # one issue's total (include_sub_issues=true)
specivo_ai_subscriptions(op="list")                       # also presets, add, update, end, delete
specivo_log_ai_usage(tool="claude-code", model="...", input_tokens=N, output_tokens=N, issue_ref="FOO-123")
```

- `ai_usage` `list` filters: `user_login`, `tool`, `model`, `cost_type`, `date_from`/`date_to`, `excluded`, `unassigned`, `session_id`, `offset`/`limit` (up to 100). Your own entries show the agent session they came from as `session=`; `session_id` lists that session's entries. Entries from the reporter keep their token counts: only project, issue and comments change, and they are excluded, never deleted.
- `ai_usage_report` totals spend: `group_by` is a comma list of `user`, `project`, `issue`, `tool`, `provider`, `model`, `cost_type`, `branch`; `period` adds `day`/`week`/`month` buckets; dates are `date_from`/`date_to` or `preset` (`7d`, `30d`, `this_month`, `last_month`); `sort="spend"`. Without `project_key` it covers the whole instance (administrators only); `issue_ref` narrows it to one issue in that issue's project, with `include_sub_issues=true` for the issues below it. `spend` includes subscription fees; `api_equivalent` is what the tokens would cost pay-per-use, not a bill.
- `ai_subscriptions` holds the user's flat-rate plans (Claude Pro/Max, ChatGPT Plus/Pro, Cursor, Copilot, Google AI), which price subscription usage. Map an invoice to a `plan_key` with `op="presets"`; register one period per invoice with the amount actually charged, tax included; prefer `end` to `delete`. It needs the person's own unlimited API key: project-limited keys and service accounts are refused.
- `log_ai_usage` is for a one-off entry with figures the user gives you (for example from Claude Code's `/cost` or a provider's usage page) for usage the reporter does not send. Never use it for usage the reporter sends: that counts it twice.
- **Measured agent time.** The reporter also sends how long the agent actually worked (`active=1310s (v1)` on an entry; entries without it are "not measured", not zero). It shows as wall clock (the union of the working stretches, the headline) and agent time (summed over parallel threads) on the issue's Time and AI usage tabs, as an `Agent time: … wall clock, … summed (measured)` line in `specivo_show_issue`, and as `agent_time=` / `wall=` per row and total in `specivo_ai_usage_report`. A total's wall clock is its own union, so it is not the sum of its rows. On instances that receive work activity, the issue's Agents tab also shows what the agent did on its machine (tool runs by kind, files changed, test runs, a timeline), at the privacy level the user chose in the reporter.

### Reporting your own usage against issues (opt-in)

Follow this part only when the user's instructions (CLAUDE.md, AGENTS.md, rules files) contain the line `Specivo AI usage reporting: on`. The line means the AI usage reporter and its hooks are installed and the MCP key and the reporter key belong to the same person. Don't check for the reporter yourself. Without the line, skip this part.

How usage finds its issue: the reporter reads your own Specivo calls from the session's log (only the tool name and `issue_ref`) and splits the session at each call that **marks** an issue:

- `specivo_update_issue` that sets a status or an assignee (e.g. In Progress, assigned to you);
- `specivo_create_issue` with an active status or assigned to you;
- `specivo_timer(op="start")`.

Usage after a mark belongs to that issue until the next mark. Usage before the session's first mark belongs to the first marked issue, so research done before the issue existed counts toward it. A subagent's usage belongs to the issue it marks itself, or else to the issue marked when it started. `SPECIVO_ISSUE` in the environment overrides all of this for the whole session.

1. **Mark the issue when you start working on it**: set it In Progress and assign it to yourself with `specivo_update_issue` (repeating this on an issue that is already In Progress and yours is fine; it marks it again). Don't use `specivo_timer` just to mark: there is one timer per person, and parallel agents stop each other's timers. Start a timer only when the user tracks time that way.
2. **No issue yet**: research, then create the issue (In Progress, assigned to you) as soon as the task is clear.
3. **Switching tasks in the same session is fine**: mark the next issue when you start on it. Don't mark issues you only read, comment on or triage for the user; a status or assignee change marks.
4. **Subagents**: tell a subagent which issue it works on; it marks that issue in its first step.
5. **Close**: resolve the issue. Don't log hours for your own work; the reporter measures it. To report spending or time in the closing note, only if the user wants it, take the total line of `specivo_ai_usage_report(issue_ref=..., group_by="")` (spend, `agent_time=`, `wall=`); the latest turns arrive a minute or so after they end. To check where your session's usage went, read the `session=` of one of your entries and list `specivo_ai_usage(op="list", session_id=...)`.
6. Never also log the same usage with `specivo_log_ai_usage` (that would count it twice). Use that tool only for figures the user gives you for usage the reporter does not send.

If entries never show up, ask the user to run `ai-usage status` or `ai-usage doctor`.

## When the task is unclear

Follow this order before guessing:

1. `specivo_search(query="<keywords>", project_key="<key>")` — issues and wiki combined.
2. `specivo_list_issues(project_key="<key>", ...)` with a narrow filter if step 1 didn't land on the right ticket.
3. `specivo_read_wiki(project_key="<key>", slug="<slug>")` for documented conventions.
4. Ask the user. Specivo is a source of truth for "what are we doing and why" — if it doesn't answer the question, neither should you.

## Common anti-patterns to avoid

- **Writing commit hashes, branch names, or PR URLs in issue descriptions.** They belong in metadata. Descriptions are narrative.
- **Writing other issue refs as plain text to imply a link.** Use `specivo_add_relation`.
- **Hard-coding status/tracker/priority IDs.** They vary between instances. Always call `specivo_list_lookups` once per session and reference by name when talking to the user.
- **Creating wiki pages with underscores in titles.** Use spaces; let Specivo derive the slug.
- **Duplicating the page title as an H1 inside the wiki body.** The title is already the heading.
- **Writing tags into the body** (frontmatter or a `**Tags**:` line). Use `specivo_tag`, reusing names from `specivo_list_tags`.
- **Skipping `specivo_setup_guide` on first use.** You will end up guessing tool names and parameters that the server already documents correctly for its current version.
- **Searching broadly when you can scope by `project_key`.** Scoped searches are faster, cheaper, and more relevant.
- **Estimating token counts, or logging usage the reporter already sends** with `specivo_log_ai_usage`. You can't see your counters, and the reporter's entries would count twice.
- **Logging your own working time when the reporter measures it.** Guessed agent hours run several times higher than measured ones; they show only as an estimate and never replace the measured time.
- **Treating a stale session as a Specivo problem.** If a tool call returns a session / auth error, the token or MCP connection is the issue — not Specivo's data.

## Output style when reporting to the user

- Refer to issues by ref (`FOO-123`), not internal numeric IDs.
- Refer to statuses by name ("In Progress", "Resolved"), not by integer.
- When you've moved an issue, state the transition explicitly ("FOO-123: New → In Progress") so the user can confirm at a glance.
- When you've added metadata, say which key changed and the new value — metadata changes are easy to miss in a diff-less UI.
