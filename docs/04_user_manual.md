# NexusForge — User Manual
### Version 1.0 | June 2026

---

## Welcome to NexusForge

NexusForge is your team's enterprise AI agent platform. It lets you chat with AI models that can read, write, and modify code files on your behalf, run shell commands, browse the web, generate documentation, and much more — all running within your own infrastructure.

---

## Table of Contents
1. Getting Started
2. The Interface Tour
3. Working with Sessions
4. Using the AI Chat
5. Understanding Tool Execution
6. Managing AI Providers
7. Configuring Capabilities
8. Team Workspaces
9. Analytics & Monitoring
10. Admin Guide
11. Keyboard Shortcuts

---

## 1. Getting Started

### First Login
After installation, navigate to `http://localhost:4200` (or your configured URL). Log in with the credentials your administrator provided.

**Default admin account:** Set during installation via `ADMIN_USERNAME` and `ADMIN_PASSWORD` environment variables.

### Setting Up Your First Provider
Before you can use AI features, you need at least one LLM provider configured:

1. Click the **Settings gear icon** (⚙) in the top navigation
2. Go to **Providers → Add Provider**
3. Select your provider type (OpenAI, Anthropic, etc.)
4. Enter your API key and click **Test Connection**
5. If the test passes, click **Save**

### Configuring the Model Pipeline
NexusForge uses three model slots:

| Slot | Purpose | Recommended |
|---|---|---|
| **Aux Model** | Fast, cheap — metadata, summarization | GPT-4o-mini, Claude Haiku |
| **Main Model** | Primary chat and code generation | GPT-4o, Claude Sonnet |
| **Expert Model** | Complex reasoning, large refactors | o3, Claude Opus, Gemini 2.5 Pro |

Configure these under **Settings → Models → Pipeline**.

---

## 2. The Interface Tour

### Sidebar (Left Panel)
- **Home** — Recent sessions and quick-create button
- **Sessions** — All your sessions, searchable and filterable
- **Workspaces** — Team workspace switcher
- **Analytics** — Usage dashboards
- **Settings** — Providers, models, capabilities, account

### Header (Top Bar)
- Current workspace name + switcher
- Global search (Cmd/Ctrl + K)
- Notifications bell
- User avatar + profile menu

### Main Content Area
Contextual to what you've selected — session chat, settings panel, analytics dashboard, etc.

---

## 3. Working with Sessions

### Creating a Session
1. Click **New Session** (+) in the sidebar or press **Cmd/Ctrl + N**
2. Give your session a title (e.g., "Refactor authentication module")
3. Optionally select a **working directory** — the folder the AI will have access to
4. Optionally choose a **session template** for preset configurations
5. Click **Create**

### Session Templates
Templates preset the system prompt, model choices, and enabled capabilities for common task types:

- **Code Review** — reads your changed files, suggests improvements
- **Documentation Writer** — generates docstrings and README content
- **Bug Investigation** — reads error logs and traces the root cause
- **Test Generator** — creates unit test stubs from your source code
- **Custom** — blank slate with your own system prompt

### Renaming & Organizing Sessions
- **Right-click** any session in the sidebar for rename, archive, delete options
- **Tags** can be added from the session header (click the tag icon)
- Use the **search bar** at the top of the sidebar to find sessions by title or tag
- **Archive** sessions you're done with to keep the sidebar clean

### Forking Sessions
If you want to explore a different approach from a conversation mid-point:
1. Hover over any message in the chat
2. Click the **Fork** icon (branch icon)
3. A new session is created with history up to that point
4. Explore your alternate path without affecting the original

---

## 4. Using the AI Chat

### Sending Messages
Type your message in the input box at the bottom and press **Enter** or click the send button. Use **Shift+Enter** for multi-line messages.

### Message Tips
- Be specific: "Refactor `getUserById` in `src/services/user.service.ts` to return a Result type" works better than "refactor the user service"
- Reference files: The AI knows your working directory — mention filenames by name
- Ask for plans first: "Explain what changes you'd make before making them"

### Editing Messages
- Hover over any of your messages and click the **pencil icon** to edit
- After editing, the AI generates a new response from that point
- The original exchange is preserved in the branch history

### Code Blocks in Responses
AI code blocks have:
- **Language badge** (top-left) — e.g., Python, TypeScript
- **Copy button** (top-right) — copies code to clipboard
- **Apply to file** button (if AI references a file) — opens the diff viewer

### Stopping a Response
Click the **Stop** button (square icon) in the input area to halt streaming mid-response.

---

## 5. Understanding Tool Execution

When the AI needs to perform actions (read files, run commands, search the web), it uses **tools**. You'll see these in the **Tool Timeline** — a collapsible panel below the AI's response.

### Tool Timeline
Each entry shows:
- **Tool icon + name** (e.g., 📄 Read File, 🔨 Shell Command)
- **Status badge**: Running (blue pulse), Success (green), Error (red)
- **Duration** (e.g., 42ms)
- **Expand arrow** — click to see input parameters and output

### Tool Approval
For potentially dangerous operations (e.g., deleting files, running shell commands), NexusForge pauses and asks for your approval:

```
⚠️ Shell Command Approval Required
Command: rm -rf dist/
Directory: /projects/my-app
                    [Reject]  [Approve]
```

Review the command carefully before approving. The session is paused until you respond.

### Safe Mode
Enable **Safe Mode** from the session header to require approval for ALL tool calls, not just dangerous ones. Useful when exploring a new codebase.

### File Changes
When the AI writes or modifies a file:
1. A **diff viewer** appears showing the before/after
2. You can review changes, optionally edit them, then confirm
3. Changes are applied atomically — either all succeed or none do

---

## 6. Managing AI Providers

### Supported Providers
- OpenAI (GPT-4, o3, etc.)
- Anthropic (Claude models)
- Google Gemini / Vertex AI
- Mistral, Groq, DeepSeek, Perplexity, OpenRouter
- Ollama (local models — no API key needed)
- Any OpenAI-compatible API (custom base URL)

### Adding a Provider
1. **Settings → Providers → Add Provider**
2. Select the provider type
3. Enter a display name (e.g., "Company OpenAI Account")
4. Enter your API key (stored encrypted; never shown again)
5. Click **Test Connection** — this fetches available models and verifies the key
6. Click **Save**

### Provider Health
A green/red indicator on each provider card shows connectivity status. Click **Test** to run an on-demand health check.

### API Key Security
- Keys are encrypted with AES-256 before being stored in the database
- Keys are never returned to the frontend after initial entry
- To update a key: open the provider, click **Edit**, enter a new key

---

## 7. Configuring Capabilities

Capabilities are modular features that give the AI new skills. They appear under **Settings → Capabilities**.

### Built-in Capabilities

| Capability | What It Does |
|---|---|
| **Code Agent** | Read, write, create, delete files; run shell commands |
| **Web Research** | Search the web, fetch and parse pages |
| **Git Agent** | Generate commit messages, PR descriptions, changelogs |
| **SQL Agent** | Query databases, introspect schemas |
| **Test Generator** | Create unit and integration test stubs |
| **Documentation Writer** | Generate docstrings, README sections, API docs |
| **Diagram Generator** | Output Mermaid/PlantUML diagrams |
| **API Explorer** | Parse OpenAPI specs, generate example requests |
| **Data Analyst** | Analyze CSV/JSON data, produce chart descriptions |
| **Code Reviewer** | Analyze diffs, suggest improvements |

### Enabling/Disabling a Capability
Toggle the switch on any capability card. Changes take effect immediately for new sessions.

### Capability Configuration
Some capabilities require additional setup. Click **Configure** on a capability card:
- **Web Research**: Enter Google API key and CSE ID for web search
- **SQL Agent**: Enter database connection strings
- **Git Agent**: Configure git author identity

### Capability Hot-Reload
If your administrator has added new capability files to the server, click **Reload Capabilities** (under Settings → Capabilities) to pick them up without restarting.

---

## 8. Team Workspaces

Workspaces let teams organize sessions, share templates, and manage access separately.

### Switching Workspaces
Use the **workspace switcher** dropdown in the header.

### Creating a Workspace (Admin/Team Lead)
1. Click your workspace name → **Manage Workspaces → New Workspace**
2. Give it a name and optionally a default working directory
3. Add members and assign roles
4. Configure which capabilities are available in this workspace

### Workspace Roles
| Role | Capabilities |
|---|---|
| **Admin** | Full access, manage members, all settings |
| **Team Lead** | Create templates, view all sessions in workspace, manage capabilities |
| **Developer** | Create/manage own sessions, use all enabled capabilities |
| **Viewer** | Read-only access to shared sessions, no tool execution |

### Shared Sessions
Mark any session as **Shared** (session header → Share icon) to make it visible to all workspace members. Shared sessions are read-only for non-owners.

---

## 9. Analytics & Monitoring

### Usage Dashboard
Navigate to **Analytics** in the sidebar:

- **Token Usage** — Bar chart of tokens consumed over time, split by model
- **Cost Estimate** — Approximate cost based on provider pricing
- **Active Sessions** — Heatmap of session activity by hour/day
- **Top Tools** — Most-used tool calls

### Filtering
Use the date picker and workspace filter to narrow analytics to a specific period or team.

### Audit Log (Admin)
**Admin → Audit Log** shows every action performed in the system:
- User logins/logouts
- Session creation and deletion
- All AI tool executions
- File modifications
- Settings changes

Filter by user, action type, or date range. Export to CSV or JSON for compliance review.

---

## 10. Admin Guide

### User Management
**Admin → Users → Invite User**
- Enter email and assign role
- User receives a setup link
- Existing users can be deactivated without deleting their history

### System Health
**Admin → System Health** shows:
- Backend API status
- Database connection status
- Provider connectivity
- Active WebSocket connections
- Queue depth for pending agent tasks

### Backup & Restore
- **SQLite**: Back up the `.db` file
- **PostgreSQL**: Use `pg_dump nexusforge > backup.sql`
- Sessions, messages, and settings are all in the database
- Provider API keys are encrypted — keep your `SECRET_KEY` env var backed up separately

### Rate Limiting
Configure per-user rate limits via environment variables:
```bash
MAX_SESSIONS_PER_USER=100
MAX_MESSAGES_PER_HOUR=500
MAX_TOOL_CALLS_PER_SESSION=200
```

---

## 11. Keyboard Shortcuts

| Action | macOS | Windows/Linux |
|---|---|---|
| New Session | ⌘N | Ctrl+N |
| Search Sessions | ⌘K | Ctrl+K |
| Send Message | Enter | Enter |
| New Line in Message | ⇧Enter | Shift+Enter |
| Stop Generation | Esc | Esc |
| Toggle Sidebar | ⌘\ | Ctrl+\ |
| Open Settings | ⌘, | Ctrl+, |
| Copy Last Code Block | ⌘⇧C | Ctrl+Shift+C |
| Fork Conversation | ⌘⇧F | Ctrl+Shift+F |
| Toggle Dark Mode | ⌘⇧D | Ctrl+Shift+D |
| Toggle Safe Mode | ⌘⇧S | Ctrl+Shift+S |

---

## Troubleshooting

**"Provider connection failed"**
→ Check your API key is correct and the provider's API is reachable from your server. If using a corporate proxy, set `HTTP_PROXY` env var on the backend.

**"Tool execution timed out"**
→ Shell commands have a configurable timeout (default 60s). Increase `MAX_SHELL_TIMEOUT_SECONDS` env var for long-running tasks.

**"Session not found"**
→ Sessions are scoped to your user and workspace. Check you're in the right workspace (workspace switcher in header).

**AI seems to have forgotten earlier context**
→ Long sessions may exceed the model's context window. Use the **Summarize Context** button (session header) to condense history and free up context space.

**"Capability not showing up"**
→ Click **Reload Capabilities** in Settings → Capabilities. If still missing, check the capability YAML file is valid (no syntax errors) and the backend logs.
