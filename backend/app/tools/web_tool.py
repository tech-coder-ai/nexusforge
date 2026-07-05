"""Web fetch tool — SSRF-guarded HTTP GET with content extraction."""
from __future__ import annotations

import ipaddress
import socket
from urllib.parse import urlparse

import httpx

from app.tools.base import BaseTool, ExecutionContext, ToolResult

MAX_BODY = 64_000


def _is_private_host(hostname: str) -> bool:
    try:
        for info in socket.getaddrinfo(hostname, None):
            ip = ipaddress.ip_address(info[4][0])
            if ip.is_private or ip.is_loopback or ip.is_link_local:
                return True
        return False
    except Exception:
        return True  # fail closed


class FetchUrlTool(BaseTool):
    tool_id = "fetch_url"

    def get_schema(self) -> dict:
        return {"name": "fetch_url",
                "description": "Fetch a public HTTP(S) URL and return its text content.",
                "parameters": {"type": "object",
                               "properties": {"url": {"type": "string"}},
                               "required": ["url"]}}

    async def execute(self, input: dict, context: ExecutionContext) -> ToolResult:
        url = input.get("url", "")
        parsed = urlparse(url)
        if parsed.scheme not in ("http", "https"):
            return ToolResult(success=False, output="", error="Only http/https allowed")
        if not parsed.hostname or _is_private_host(parsed.hostname):
            return ToolResult(success=False, output="", error="Refusing to fetch private/internal address")
        try:
            async with httpx.AsyncClient(timeout=20, follow_redirects=True,
                                         headers={"User-Agent": "NexusForge/1.0"}) as client:
                resp = await client.get(url)
            content_type = resp.headers.get("content-type", "")
            body = resp.text[:MAX_BODY]
            return ToolResult(success=resp.status_code < 400, output=body,
                              metadata={"status": resp.status_code, "content_type": content_type})
        except Exception as e:
            return ToolResult(success=False, output="", error=str(e))


class WebSearchTool(BaseTool):
    """Web search via DuckDuckGo HTML (no API key required)."""
    tool_id = "web_search"

    def get_schema(self) -> dict:
        return {"name": "web_search",
                "description": "Search the web and return the top results (title, URL, snippet).",
                "parameters": {"type": "object",
                               "properties": {"query": {"type": "string"},
                                              "max_results": {"type": "integer", "default": 5}},
                               "required": ["query"]}}

    async def execute(self, input: dict, context: ExecutionContext) -> ToolResult:
        import re
        from html import unescape
        from urllib.parse import parse_qs, unquote, urlparse

        query = input.get("query", "").strip()
        if not query:
            return ToolResult(success=False, output="", error="Empty query")
        limit = min(int(input.get("max_results", 5)), 10)
        try:
            async with httpx.AsyncClient(timeout=15, follow_redirects=True,
                                         headers={"User-Agent": "Mozilla/5.0 NexusForge/1.0"}) as client:
                resp = await client.post("https://html.duckduckgo.com/html/",
                                         data={"q": query})
            html = resp.text
            results = []
            for m in re.finditer(
                r'<a[^>]*class="result__a"[^>]*href="([^"]+)"[^>]*>(.*?)</a>.*?'
                r'class="result__snippet"[^>]*>(.*?)</(?:a|div)>',
                html, re.S,
            ):
                href, title_html, snippet_html = m.groups()
                # DDG wraps targets in a redirect: /l/?uddg=<encoded>
                if "uddg=" in href:
                    qs = parse_qs(urlparse(href).query)
                    href = unquote(qs.get("uddg", [href])[0])
                title = unescape(re.sub(r"<[^>]+>", "", title_html)).strip()
                snippet = unescape(re.sub(r"<[^>]+>", "", snippet_html)).strip()
                results.append(f"- {title}\n  {href}\n  {snippet[:200]}")
                if len(results) >= limit:
                    break
            if not results:
                return ToolResult(success=True, output="No results found.")
            return ToolResult(success=True, output="\n".join(results))
        except Exception as e:
            return ToolResult(success=False, output="", error=f"Search failed: {e}")


class HttpRequestTool(BaseTool):
    """Generic HTTP request for API exploration — SSRF-guarded like fetch_url."""
    tool_id = "http_request"

    def get_schema(self) -> dict:
        return {"name": "http_request",
                "description": "Make an HTTP request (GET/POST/PUT/DELETE) to a public API and return status + body.",
                "parameters": {"type": "object",
                               "properties": {
                                   "url": {"type": "string"},
                                   "method": {"type": "string", "enum": ["GET", "POST", "PUT", "DELETE"], "default": "GET"},
                                   "headers": {"type": "object"},
                                   "body": {"type": "string", "description": "Request body (JSON string)"}},
                               "required": ["url"]}}

    async def execute(self, input: dict, context: ExecutionContext) -> ToolResult:
        url = input.get("url", "")
        parsed = urlparse(url)
        if parsed.scheme not in ("http", "https"):
            return ToolResult(success=False, output="", error="Only http/https allowed")
        if not parsed.hostname or _is_private_host(parsed.hostname):
            return ToolResult(success=False, output="", error="Refusing private/internal address")
        method = input.get("method", "GET").upper()
        headers = {k: str(v) for k, v in (input.get("headers") or {}).items()
                   if k.lower() not in ("cookie", "authorization")} or None
        try:
            async with httpx.AsyncClient(timeout=20, follow_redirects=True) as client:
                resp = await client.request(method, url, headers=headers,
                                            content=input.get("body"))
            body = resp.text[:16_000]
            return ToolResult(success=resp.status_code < 400,
                              output=f"HTTP {resp.status_code}\n{body}",
                              metadata={"status": resp.status_code})
        except Exception as e:
            return ToolResult(success=False, output="", error=str(e))
