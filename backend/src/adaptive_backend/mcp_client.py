"""Request-scoped MCP transport; only local operator policy grants tool access."""
from __future__ import annotations

import asyncio
import hashlib
import ipaddress
import json
import socket
from contextlib import asynccontextmanager
from urllib.parse import urlsplit
from typing import Any
from jsonschema import Draft202012Validator

MAX_WIRE_BYTES = 2 * 1024 * 1024
MAX_RESULT_BYTES = 100_000


def digest(value: Any) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'),
                                    ensure_ascii=False, allow_nan=False).encode()).hexdigest()


def validate_endpoint(url: str, allowed_hosts: tuple[str, ...]) -> str:
    parsed = urlsplit(url)
    host = (parsed.hostname or "").lower()
    try:
        port = parsed.port
    except ValueError as exc:
        raise ValueError('Invalid server port.') from exc
    if parsed.username or parsed.password or parsed.fragment or parsed.query or not host or port == 0:
        raise ValueError("Use a server URL without embedded credentials, query or fragment.")
    if host not in {item.lower() for item in allowed_hosts}:
        raise ValueError("This server is not enabled. Configure its host and exact tool policy on the backend.")
    if parsed.scheme != "https" and not (parsed.scheme == "http" and host in {"localhost", "127.0.0.1", "::1"}):
        raise ValueError("Remote servers must use HTTPS.")
    return url


def load_policy(raw: str) -> dict:
    """Exact endpoint/tool grants, validated eagerly at app creation."""
    try:
        policy = json.loads(raw)
        if not isinstance(policy, dict) or len(policy) > 20:
            raise ValueError()
        for endpoint, tools in policy.items():
            validate_endpoint(endpoint, (urlsplit(endpoint).hostname or '',))
            if not isinstance(tools, dict) or not 1 <= len(tools) <= 30:
                raise ValueError()
            for name, grant in tools.items():
                if (not isinstance(name, str) or not 1 <= len(name) <= 200 or
                    not isinstance(grant, dict) or set(grant) != {'effect', 'description'} or
                    grant['effect'] not in {'read', 'create'} or
                    not isinstance(grant['description'], str) or not 1 <= len(grant['description']) <= 500):
                    raise ValueError()
        return policy
    except (ValueError, TypeError, AttributeError) as exc:
        raise ValueError('Invalid OVAEL_MCP_TOOL_POLICY_JSON: use exact endpoints with reviewed read/create tools.') from exc


def validate_arguments(schema: dict, arguments: dict) -> None:
    if len(json.dumps(arguments, allow_nan=False).encode()) > 16_000:
        raise ValueError('Tool arguments are too large.')
    if len(json.dumps(schema).encode()) > 32_000:
        raise ValueError('Tool schema is too large.')
    def check(value, depth=0):
        if depth > 32:
            raise ValueError('Tool schema is too deeply nested.')
        if isinstance(value, dict):
            for key, item in value.items():
                if key in {'$ref', '$dynamicRef', '$recursiveRef'} and (not isinstance(item, str) or not item.startswith('#')):
                    raise ValueError('External schema references are not supported.')
                check(item, depth + 1)
        elif isinstance(value, list):
            for item in value:
                check(item, depth + 1)
    check(schema)
    try:
        Draft202012Validator.check_schema(schema)
        Draft202012Validator(schema).validate(arguments)
    except Exception as exc:
        raise ValueError('Arguments do not match this tool schema.') from exc


async def _public_destination(url: str) -> None:
    parsed = urlsplit(url)
    addresses = await asyncio.get_running_loop().getaddrinfo(parsed.hostname, parsed.port or 443, type=socket.SOCK_STREAM)
    if not addresses or any(not ipaddress.ip_address(item[4][0]).is_global for item in addresses):
        raise ValueError('Production MCP endpoints must resolve to public addresses.')
    # DNS preflight is not DNS pinning. Restrict production network egress too.


@asynccontextmanager
async def session(url: str, token: str, allowed_hosts: tuple[str, ...], *, production=False):
    validate_endpoint(url, allowed_hosts)
    if '\r' in token or '\n' in token:
        raise ValueError('Invalid access token.')
    from mcp import Client
    from mcp.client.streamable_http import streamable_http_client
    import httpx2

    class LimitedStream(httpx2.AsyncByteStream):
        def __init__(self, inner, owner):
            self.inner, self.owner = inner, owner

        async def __aiter__(self):
            async for chunk in self.inner:
                self.owner.received += len(chunk)
                if self.owner.received > MAX_WIRE_BYTES:
                    raise ValueError('MCP response exceeded the connection byte limit.')
                yield chunk

        async def aclose(self):
            await self.inner.aclose()

    class LimitedTransport(httpx2.AsyncBaseTransport):
        def __init__(self):
            self.inner = httpx2.AsyncHTTPTransport(retries=0)
            self.received = 0
            self.tool_posts = 0

        async def handle_async_request(self, request):
            if str(request.url) != url:
                raise ValueError('MCP transport attempted another endpoint.')
            if request.method == 'POST':
                body = json.loads(await request.aread())
                if body.get('method') == 'tools/call':
                    self.tool_posts += 1
                    if self.tool_posts > 1:
                        raise ValueError('Automatic MCP tool retries are disabled.')
            if production:
                await _public_destination(url)
            response = await self.inner.handle_async_request(request)
            if response.headers.get('content-encoding', 'identity') != 'identity':
                await response.aclose()
                raise ValueError('Compressed MCP responses are not supported.')
            response.stream = LimitedStream(response.stream, self)
            return response

        async def aclose(self):
            await self.inner.aclose()

    headers = {'Accept-Encoding': 'identity'}
    if token:
        headers['Authorization'] = f'Bearer {token}'
    async with asyncio.timeout(25):
        async with httpx2.AsyncClient(headers=headers, timeout=20, trust_env=False,
                                     follow_redirects=False, transport=LimitedTransport()) as http:
            async with Client(streamable_http_client(url, http_client=http, max_sse_event_size=256_000),
                              read_timeout_seconds=20, input_required_max_rounds=0) as client:
                yield client


async def discover(client) -> list[dict]:
    manifest = await client.list_tools()
    if len(manifest.tools) > 100 or manifest.next_cursor:
        raise ValueError('The server catalog is too large. Expose a smaller education-specific server.')
    result = [item.model_dump(by_alias=True, exclude_none=True) for item in manifest.tools]
    if len({item['name'] for item in result}) != len(result):
        raise ValueError('The server returned duplicate tool names.')
    return result


async def query_server(url: str, token: str, allowed_hosts: tuple[str, ...], *,
                       tool: str | None = None, arguments: dict[str, Any] | None = None,
                       policy: dict | None = None, production=False) -> dict[str, Any]:
    """Discovery; trusted internal read calls require local policy, not hints."""
    if tool is not None and (not policy or policy.get(tool, {}).get('effect') != 'read'):
        raise ValueError('A reviewed read-only policy and exact action approval are required.')
    async with session(url, token, allowed_hosts, production=production) as client:
        tools = await discover(client)
        if tool is None:
            return {'tools': tools, 'connection': 'closed_after_request'}
        selected = next((item for item in tools if item['name'] == tool), None)
        if not selected:
            raise ValueError('Tool is no longer available.')
        validate_arguments(selected['inputSchema'], arguments or {})
        return await call(client, tool, arguments or {})


async def call(client, tool: str, arguments: dict) -> dict:
    result = await client.call_tool(tool, arguments)
    text = '\n'.join(item.text for item in result.content if item.type == 'text')
    structured = result.structured_content
    if len(json.dumps([text, structured], ensure_ascii=False).encode()) > MAX_RESULT_BYTES:
        raise ValueError('The tool returned too much data. Narrow your request.')
    return {'text': text, 'structured_content': structured, 'is_error': bool(result.is_error),
            'connection': 'closed_after_request', 'untrusted': True}
