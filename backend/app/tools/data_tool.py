"""Data analysis and SQL tools for Data Analyst and SQL Agent capabilities."""
from __future__ import annotations

import csv
import json
import re
import sqlite3
from io import StringIO
from pathlib import Path

from app.tools.base import BaseTool, ExecutionContext, ToolResult
from app.tools.filesystem_tool import resolve_in_workspace

MAX_ROWS = 100
MAX_SAMPLE = 5
MAX_FILE_BYTES = 5 * 1024 * 1024

_FORBIDDEN_SQL = re.compile(
    r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|CREATE|REPLACE|TRUNCATE|ATTACH|DETACH|PRAGMA)\b",
    re.IGNORECASE,
)


class AnalyzeDataTool(BaseTool):
    tool_id = "analyze_data"

    def get_schema(self) -> dict:
        return {
            "name": "analyze_data",
            "description": (
                "Profile a CSV or JSON file in the workspace: columns, row count, "
                "null counts, sample rows, and basic numeric statistics."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "path": {"type": "string", "description": "Relative path to .csv, .json, or .jsonl"},
                },
                "required": ["path"],
            },
        }

    async def execute(self, input: dict, context: ExecutionContext) -> ToolResult:
        path = input.get("path", "")
        try:
            target = resolve_in_workspace(path, context.workspace_path)
            if not target.is_file():
                return ToolResult(success=False, output="", error=f"Not a file: {path}")
            if target.stat().st_size > MAX_FILE_BYTES:
                return ToolResult(success=False, output="",
                                  error=f"File too large (max {MAX_FILE_BYTES // 1024 // 1024}MB)")
            suffix = target.suffix.lower()
            if suffix == ".csv":
                return ToolResult(success=True, output=self._analyze_csv(target))
            if suffix in (".json", ".jsonl"):
                return ToolResult(success=True, output=self._analyze_json(target, suffix))
            return ToolResult(success=False, output="", error="Supported formats: .csv, .json, .jsonl")
        except Exception as e:
            return ToolResult(success=False, output="", error=str(e))

    def _analyze_csv(self, path: Path) -> str:
        text = path.read_text(encoding="utf-8", errors="replace")
        reader = csv.DictReader(StringIO(text))
        rows = list(reader)
        if not reader.fieldnames:
            return "Empty or headerless CSV."
        cols = list(reader.fieldnames)
        lines = [f"File: {path.name}", f"Rows: {len(rows)}", f"Columns ({len(cols)}): {', '.join(cols)}", ""]

        null_counts = {c: 0 for c in cols}
        numeric_vals: dict[str, list[float]] = {c: [] for c in cols}
        for row in rows:
            for c in cols:
                v = (row.get(c) or "").strip()
                if not v:
                    null_counts[c] += 1
                else:
                    try:
                        numeric_vals[c].append(float(v))
                    except ValueError:
                        pass

        lines.append("Null / empty counts:")
        for c in cols:
            lines.append(f"  {c}: {null_counts[c]}")

        numeric_stats = [c for c in cols if len(numeric_vals[c]) >= 2]
        if numeric_stats:
            lines.append("\nNumeric summaries:")
            for c in numeric_stats:
                vals = numeric_vals[c]
                lines.append(
                    f"  {c}: min={min(vals):.4g}, max={max(vals):.4g}, "
                    f"mean={sum(vals)/len(vals):.4g}, n={len(vals)}"
                )

        lines.append("\nSample rows:")
        for row in rows[:MAX_SAMPLE]:
            lines.append(f"  {json.dumps(row, ensure_ascii=False)[:300]}")
        return "\n".join(lines)

    def _analyze_json(self, path: Path, suffix: str) -> str:
        text = path.read_text(encoding="utf-8", errors="replace")
        if suffix == ".jsonl":
            records = [json.loads(line) for line in text.splitlines() if line.strip()]
        else:
            data = json.loads(text)
            records = data if isinstance(data, list) else [data]

        if not records:
            return "No records found."

        lines = [f"File: {path.name}", f"Records: {len(records)}"]
        if isinstance(records[0], dict):
            keys = sorted({k for r in records[:50] if isinstance(r, dict) for k in r})
            lines.append(f"Keys: {', '.join(keys)}")
        lines.append("\nSample records:")
        for rec in records[:MAX_SAMPLE]:
            lines.append(f"  {json.dumps(rec, ensure_ascii=False)[:400]}")
        return "\n".join(lines)


class RunSqlQueryTool(BaseTool):
    """Read-only SQLite queries against .db/.sqlite files in the workspace."""
    tool_id = "run_sql_query"
    requires_approval = False

    def get_schema(self) -> dict:
        return {
            "name": "run_sql_query",
            "description": (
                "Run a read-only SELECT query against a SQLite database file "
                "in the workspace (.db, .sqlite, .sqlite3). Max 100 rows returned."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "database_path": {"type": "string", "description": "Relative path to SQLite file"},
                    "query": {"type": "string", "description": "SELECT or WITH query"},
                },
                "required": ["database_path", "query"],
            },
        }

    async def execute(self, input: dict, context: ExecutionContext) -> ToolResult:
        db_path = input.get("database_path", "")
        query = input.get("query", "").strip()
        if not query:
            return ToolResult(success=False, output="", error="Empty query")
        if _FORBIDDEN_SQL.search(query):
            return ToolResult(success=False, output="",
                              error="Only read-only SELECT/WITH queries are allowed")
        try:
            target = resolve_in_workspace(db_path, context.workspace_path)
            if target.suffix.lower() not in (".db", ".sqlite", ".sqlite3"):
                return ToolResult(success=False, output="",
                                  error="database_path must be a .db/.sqlite/.sqlite3 file")
            if not target.is_file():
                return ToolResult(success=False, output="", error=f"Database not found: {db_path}")

            conn = sqlite3.connect(f"file:{target}?mode=ro", uri=True)
            conn.row_factory = sqlite3.Row
            try:
                cur = conn.execute(query)
                rows = cur.fetchmany(MAX_ROWS + 1)
                truncated = len(rows) > MAX_ROWS
                rows = rows[:MAX_ROWS]
                if not rows:
                    return ToolResult(success=True, output="Query returned 0 rows.")
                cols = rows[0].keys()
                lines = [" | ".join(cols), "-" * 40]
                for row in rows:
                    lines.append(" | ".join(str(row[c]) for c in cols))
                if truncated:
                    lines.append(f"\n(showing first {MAX_ROWS} rows)")
                return ToolResult(success=True, output="\n".join(lines),
                                  metadata={"row_count": len(rows)})
            finally:
                conn.close()
        except Exception as e:
            return ToolResult(success=False, output="", error=str(e))
