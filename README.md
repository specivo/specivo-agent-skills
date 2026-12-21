# Specivo Agent Skills

Drop-in instructions that teach AI coding agents how to use [Specivo](https://github.com/specivo/specivo) — the self-hosted project tracker, wiki, and knowledge base — through its built-in **MCP server**. Load it once and your agent stops re-learning the conventions every session.

Overview with a before/after example, install per agent and an MCP toolset picker: **[specivo.io/agent-skills](https://specivo.io/agent-skills/)**.

The guidance is **project-agnostic** (issues and relations, plans as `precedes` relations, wiki and typed links, context packs, search, metadata and tags, agenda and rescheduling, decisions and glossary, meetings, AI usage) and the **same body ships in several formats**, one per agent ecosystem. It holds conventions and judgement; parameters come from the server's own tool help.

## The integration is the MCP server — these files are just wrappers

Specivo exposes an HTTP **MCP** server (tools `mcp__specivo__*` / `specivo_*`). That protocol is client-agnostic: Claude Code, Codex, Cursor, Hermes, Windsurf, Cline, and anything else that speaks MCP can talk to it with `Authorization: Bearer <key>`. The files in this repo are thin, per-client wrappers around one shared set of conventions — they don't add capability, they make agents *use the tools well*.

The server also serves version-matched guidance. Call `specivo_setup_guide(format="generic")` for plain Markdown, or choose the `claude` or `cursor` format. Follow the tool help for the server you are connected to.

## Layout

```
shared/conventions.md   ← single source of truth (vendor-neutral body)
claude/SKILL.md         ← Claude Agent Skills (YAML frontmatter + body)
cursor/.cursorrules     ← Cursor rules
codex/AGENTS.md         ← Codex / generic AGENTS.md
scripts/build.py        ← regenerates the three wrappers from shared/conventions.md
```

Edit **`shared/conventions.md`**, then run `python scripts/build.py` to regenerate the wrappers. `python scripts/build.py --check` fails if they're out of date (handy in CI).

## Install

### Claude Code / Claude apps

Claude auto-discovers a skill as a folder whose `SKILL.md` sits at its root. Link (or copy) the `claude/` folder into a skills directory:

```bash
# global
ln -s "$(pwd)/claude" ~/.claude/skills/specivo
# or per-project
ln -s "$(pwd)/claude" /path/to/project/.claude/skills/specivo
```

Claude decides when to load it from the `description` in the frontmatter — nothing else to configure.

### GitHub Copilot CLI

Copilot CLI uses the same Agent Skills format, so the `claude/` folder works there too — install it as a plugin skill or drop it into Copilot's skills directory (see the Copilot CLI docs for the current path).

### Codex CLI

Codex has no skill-triggering system; it loads `AGENTS.md` every turn. Either:

1. **Reference `codex/AGENTS.md`** from your project's `AGENTS.md` (recommended — no duplication):
   ```markdown
   ## Specivo
   When working with Specivo issues, wiki, search, or any `specivo_*` MCP tool,
   follow the conventions in /absolute/path/to/specivo-agent-skills/codex/AGENTS.md.
   ```
2. Or paste the body of `codex/AGENTS.md` directly into your `AGENTS.md` (always on, costs context every turn).

### Cursor

Copy `cursor/.cursorrules` to the root of your project (or paste its body into your existing `.cursorrules`). Cursor includes it on every turn in that workspace.

### Hermes Agent

Nothing to do: the [Specivo plugin for Hermes](https://github.com/specivo/hermes-agent-specivo) bundles `claude/SKILL.md` as `specivo:specivo`.

### Windsurf / Gemini CLI / generic LLMs

Paste the body of `shared/conventions.md` into whatever instruction or system-prompt mechanism your agent supports. It's vendor-neutral — it's about how to use the tools, not about any specific model.

## Connecting the MCP server

1. Run a Specivo instance.
2. In Specivo, open **Your profile → API keys** and create a key.
3. Point each agent's MCP config at `https://<your-specivo>/mcp/` with `Authorization: Bearer <key>`. That URL loads only the `core` toolset; add `?toolsets=core,planning,meetings,knowledge` (or `?toolsets=all`) for the tools beyond issues and the wiki. Clients with their own tool search, such as Claude Code, can use `all`.

**Use your personal key** for the agents you work with, and the same key for the AI usage reporter. Specivo links the reporter's usage to the issue your agent marked over MCP only when both belong to the same account, and AI subscriptions can only be managed with a personal key. The agent's changes are then recorded under your name; Specivo records which client (Claude Code, Codex, ...) opened each agent session.

A service account per agent still makes sense for unattended automation (a bot, CI) that you want to scope or revoke on its own. Usage reported under your key is then not linked to the issues that account works on.

Example (Codex CLI, `~/.codex/config.toml`):

```toml
[mcp_servers.specivo]
enabled = true
url = "https://your-specivo.example.com/mcp/?toolsets=core,planning,meetings,knowledge"

[mcp_servers.specivo.http_headers]
Authorization = "Bearer spv_your_api_key_here"
```

## AI usage reporting (optional)

Specivo can show what AI work cost per issue. The [ai-usage reporter](https://github.com/specivo/ai-usage-reporter) reads the token logs of Claude Code, Codex, Gemini CLI, OpenCode and Hermes and pushes them to Specivo from each tool's hooks (`ai-usage init`, then `ai-usage hooks install --tool all`; see its README). Use the same personal API key as your MCP config. Specivo then files each agent session's usage under the issue the agent marked over MCP (moved to In Progress or assigned to itself).

The skill teaches agents to mark each issue when they start on it (In Progress, assigned to themselves) and not to log their own time. It does this only after you opt in, so agents without the reporter don't change issue states for nothing. Add this line to your global `~/.claude/CLAUDE.md`, `~/.codex/AGENTS.md` or project rules:

```markdown
Specivo AI usage reporting: on
```

Remove the line (or change `on` to `off`) to turn it off. Cursor has no reporter hook, so leave it out there. Hermes runs the reporter itself (the plugin's `usage_report` setting).

## Updating

Use the 0.20.0 skill release with Specivo 0.20.0. If your server is older, keep the previous skill until you upgrade the server. See the [changelog](CHANGELOG.md) for what changed.

The skill tells agents to call `specivo_setup_guide` once per session and to read a tool's own help (`specivo_setup_guide(tool=...)`) for its current parameters.

## Contributing

Found a pattern that trips agents up, or a convention worth codifying? Open an issue or PR against **`shared/conventions.md`** (then run `scripts/build.py`). After a change, refresh the Hermes plugin's copy there with `make skill`. One rule: keep it project-agnostic — the skill intentionally knows nothing about any specific deployment.

## License

[MIT](LICENSE). Use it, fork it, ship it.
