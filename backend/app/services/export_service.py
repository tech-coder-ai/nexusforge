"""Session export — JSON or Markdown transcript (new feature)."""
from __future__ import annotations

import json
from datetime import datetime

from app.models import Message, Session


def export_json(session: Session, messages: list[Message]) -> str:
    return json.dumps({
        "session": {
            "id": session.id,
            "title": session.title,
            "created_at": session.created_at.isoformat(),
            "working_directory": session.working_directory,
            "tags": session.tags,
            "total_tokens_in": session.total_tokens_in,
            "total_tokens_out": session.total_tokens_out,
            "total_cost_usd": session.total_cost_usd,
        },
        "messages": [
            {
                "role": m.role,
                "content": m.content,
                "tool_calls": m.tool_calls,
                "model": m.model_used,
                "created_at": m.created_at.isoformat(),
            }
            for m in messages
        ],
        "exported_at": datetime.utcnow().isoformat() + "Z",
    }, indent=2)


def export_markdown(session: Session, messages: list[Message]) -> str:
    lines = [
        f"# {session.title}",
        "",
        f"- **Created:** {session.created_at:%Y-%m-%d %H:%M UTC}",
        f"- **Directory:** `{session.working_directory or '—'}`",
        f"- **Tokens:** {session.total_tokens_in:,} in / {session.total_tokens_out:,} out",
        f"- **Est. cost:** ${session.total_cost_usd:.4f}",
        "",
        "---",
        "",
    ]
    for m in messages:
        speaker = {"user": "👤 User", "assistant": "🤖 Assistant", "system": "⚙ System"}.get(m.role, m.role)
        lines.append(f"### {speaker}  ·  {m.created_at:%H:%M:%S}")
        lines.append("")
        lines.append(m.content or "*<no text>*")
        for tc in (m.tool_calls or []):
            lines.append("")
            lines.append(f"> **Tool:** `{tc.get('name', '?')}`")
            if tc.get("result"):
                result_preview = str(tc["result"])[:500]
                lines.append(f"> ```\n> {result_preview}\n> ```")
        lines.append("")
    return "\n".join(lines)
