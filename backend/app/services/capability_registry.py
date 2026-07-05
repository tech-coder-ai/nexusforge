"""
Capability registry — the plug-and-play heart of NexusForge.

Capabilities are YAML manifests. Built-ins ship in code; user capabilities
live in CAPABILITIES_DIR and hot-reload without a restart.

    capabilities/
      my-capability/
        capability.yaml

Manifest schema:
    id: my-capability          # unique, kebab-case
    name: My Capability
    version: "1.0.0"
    author: You
    description: What it does
    category: coding|research|data|docs|general
    icon: "X"                  # optional single char/emoji
    tools:                     # tool bindings exposed to the agent
      - name: my_tool
        description: ...
        parameters: {...}      # JSON-schema properties
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field

import yaml

from app.core.config import settings
from app.core.logging import get_logger
from app.services.capability_prompts import CAPABILITY_PROMPTS

log = get_logger("capabilities")


@dataclass
class CapabilityManifest:
    id: str
    name: str
    version: str = "1.0.0"
    author: str = "NexusForge"
    description: str = ""
    category: str = "general"
    icon: str | None = None
    tools: list[dict] = field(default_factory=list)
    requires_tools: list[str] = field(default_factory=list)
    system_prompt: str = ""
    config: dict = field(default_factory=dict)
    is_builtin: bool = False


def _skill_capability(
    cap_id: str, name: str, category: str, icon: str, description: str,
    extra_tools: list[dict] | None = None,
) -> CapabilityManifest:
    meta = CAPABILITY_PROMPTS[cap_id]
    tools = list(extra_tools or [])
    return CapabilityManifest(
        id=cap_id, name=name, category=category, icon=icon, description=description,
        tools=tools,
        requires_tools=meta["requires_tools"],
        system_prompt=meta["system_prompt"],
        is_builtin=True,
    )


BUILTIN_CAPABILITIES: list[CapabilityManifest] = [
    CapabilityManifest(
        id="code-agent", name="Code Agent", category="coding", icon="C",
        description="Read, write, and edit files in the workspace; execute shell commands with approval.",
        tools=[
            {"name": "read_file", "description": "Read a file from the workspace"},
            {"name": "write_file", "description": "Write or overwrite a file (requires approval)"},
            {"name": "edit_file", "description": "Apply a targeted string replacement to a file"},
            {"name": "list_directory", "description": "List files and folders"},
            {"name": "run_shell", "description": "Run a shell command (requires approval)"},
        ],
        is_builtin=True,
    ),
    CapabilityManifest(
        id="web-research", name="Web Research", category="research", icon="W",
        description="Search the web and fetch page contents for up-to-date information.",
        tools=[
            {"name": "web_search", "description": "Search the web"},
            {"name": "fetch_url", "description": "Fetch and extract a web page"},
        ],
        is_builtin=True,
    ),
    CapabilityManifest(
        id="git-agent", name="Git Agent", category="coding", icon="G",
        description="Inspect git status, diffs, logs, and create branches/commits with approval.",
        tools=[
            {"name": "git_status", "description": "Show working tree status"},
            {"name": "git_diff", "description": "Show unstaged/staged changes"},
            {"name": "git_log", "description": "Show recent commits"},
            {"name": "git_commit", "description": "Stage and commit (requires approval)"},
        ],
        is_builtin=True,
    ),
    _skill_capability(
        "test-generator", "Test Generator", "coding", "T",
        "Generates unit tests with framework auto-detection; reads source, writes tests, runs them.",
    ),
    _skill_capability(
        "doc-writer", "Doc Writer", "docs", "D",
        "Generates README, API docs, and docstrings from your codebase.",
    ),
    _skill_capability(
        "code-reviewer", "Code Reviewer", "coding", "R",
        "Reviews diffs and files for bugs, security issues, and style problems.",
    ),
    _skill_capability(
        "sql-agent", "SQL Agent", "data", "S",
        "Writes and runs read-only SQL against SQLite databases in the workspace.",
        extra_tools=[{"name": "run_sql_query", "description": "Run a read-only SELECT on SQLite"}],
    ),
    _skill_capability(
        "data-analyst", "Data Analyst", "data", "A",
        "Profiles and analyzes CSV/JSON datasets with statistics and insights.",
        extra_tools=[{"name": "analyze_data", "description": "Profile CSV/JSON files"}],
    ),
    _skill_capability(
        "diagram-generator", "Diagram Generator", "docs", "M",
        "Produces Mermaid flowcharts, sequence, ER, and architecture diagrams.",
    ),
    CapabilityManifest(
        id="api-explorer", name="API Explorer", category="research", icon="P",
        description="Make HTTP requests to explore and test REST APIs.",
        tools=[{"name": "http_request", "description": "Make an HTTP request"}],
        is_builtin=True,
    ),
]


class CapabilityRegistry:
    """Singleton registry. load() at startup; reload() for hot-reload."""

    def __init__(self):
        self._manifests: dict[str, CapabilityManifest] = {}

    def load(self) -> None:
        self._manifests = {c.id: c for c in BUILTIN_CAPABILITIES}
        self._load_user_capabilities()
        log.info("Loaded %d capabilities (%d builtin)",
                 len(self._manifests), len(BUILTIN_CAPABILITIES))

    def reload(self) -> int:
        before = set(self._manifests)
        self.load()
        return len(set(self._manifests) - before)

    def _load_user_capabilities(self) -> None:
        root = settings.capabilities_dir
        if not os.path.isdir(root):
            return
        for entry in sorted(os.listdir(root)):
            manifest_path = os.path.join(root, entry, "capability.yaml")
            if not os.path.isfile(manifest_path):
                continue
            try:
                with open(manifest_path) as f:
                    raw = yaml.safe_load(f) or {}
                if not raw.get("id"):
                    log.warning("Skipping %s: missing 'id'", manifest_path)
                    continue
                self._manifests[raw["id"]] = CapabilityManifest(
                    id=raw["id"],
                    name=raw.get("name", raw["id"]),
                    version=str(raw.get("version", "1.0.0")),
                    author=raw.get("author", "unknown"),
                    description=raw.get("description", ""),
                    category=raw.get("category", "general"),
                    icon=raw.get("icon"),
                    tools=raw.get("tools", []),
                    requires_tools=raw.get("requires_tools", []),
                    system_prompt=raw.get("system_prompt", ""),
                    config=raw.get("config", {}),
                    is_builtin=False,
                )
                log.info("Loaded user capability: %s", raw["id"])
            except Exception as e:
                log.error("Failed to load %s: %s", manifest_path, e)

    def all(self) -> list[CapabilityManifest]:
        return list(self._manifests.values())

    def get(self, cap_id: str) -> CapabilityManifest | None:
        return self._manifests.get(cap_id)


registry = CapabilityRegistry()
