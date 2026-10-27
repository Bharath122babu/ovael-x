"""Browser-facing outbound MCP boundary; credentials remain request-only."""
from __future__ import annotations

import asyncio
from contextlib import suppress
from typing import Any

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field, SecretStr, model_validator

from .api_v1 import principal
from .mcp_workflow import MCPConflict
from .harness.providers import ModelUnavailable

router = APIRouter(prefix='/v1/connections/servers')


class EndpointIn(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    url: str = Field(min_length=1, max_length=2048)
    token: str = Field(default='', max_length=4096, repr=False)


class PrepareIn(EndpointIn):
    tool: str | None = Field(default=None, min_length=1, max_length=200)
    arguments: dict[str, Any] = Field(default_factory=dict)
    prompt: str | None = Field(default=None, min_length=1, max_length=1000)

    @model_validator(mode='after')
    def one_mode(self):
        if bool(self.tool) == bool(self.prompt) or (self.prompt and self.arguments):
            raise ValueError('Choose either a prompt or an exact tool and arguments.')
        return self


class ExecuteIn(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    token: str = Field(default='', max_length=4096, repr=False)
    arguments: dict[str, Any]
    approved: bool


class AutomaticIn(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    prompt: str = Field(min_length=1, max_length=1000)
    credentials: dict[str, SecretStr] = Field(default_factory=dict, max_length=20, repr=False)

    @model_validator(mode='after')
    def bounded_credentials(self):
        if any(len(key) > 2048 or len(value.get_secret_value()) > 4096 for key, value in self.credentials.items()):
            raise ValueError('Service credentials exceed their length limit.')
        return self


async def during_request(request, operation):
    """Abort network work on client disconnect; always unwind SDK contexts."""
    stopped = asyncio.Event()
    async def disconnected():
        while not stopped.is_set():
            if await request.is_disconnected():
                return
            await asyncio.sleep(.1)
    task = asyncio.create_task(operation)
    monitor = asyncio.create_task(disconnected())
    try:
        done, _ = await asyncio.wait({task, monitor}, timeout=70, return_when=asyncio.FIRST_COMPLETED)
        if task not in done:
            raise HTTPException(status_code=499, detail='Call stopped locally. The remote service may still be working.')
        return await task
    except MCPConflict as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ModelUnavailable as exc:
        raise HTTPException(status_code=503, detail='Prompt planning is unavailable. Select a permitted tool manually.') from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=503, detail='MCP call did not return safely. Check the action status and remote service before retrying.') from exc
    finally:
        # is_disconnected uses an AnyIO cancel scope; an external cancellation
        # can be consumed there. The event also terminates that race safely.
        stopped.set()
        task.cancel()
        monitor.cancel()
        with suppress(asyncio.CancelledError):
            await monitor
        with suppress(asyncio.CancelledError, Exception):
            await task


@router.post('/discover')
async def discover(payload: EndpointIn, request: Request):
    p = principal(request)
    return await during_request(request, request.app.state.services.outbound_mcp.catalog(user_id=p.user_id, **payload.model_dump()))


@router.get('/configured')
def configured(request: Request):
    principal(request)
    return request.app.state.services.outbound_mcp.configured()


@router.post('/automatic')
async def automatic(payload: AutomaticIn, request: Request):
    p = principal(request)
    return await during_request(request, request.app.state.services.outbound_mcp.automatic(
        user_id=p.user_id, prompt=payload.prompt,
        credentials={key:value.get_secret_value() for key,value in payload.credentials.items()}))


@router.post('/prepare')
async def prepare(payload: PrepareIn, request: Request):
    p = principal(request)
    return await during_request(request, request.app.state.services.outbound_mcp.prepare(user_id=p.user_id, **payload.model_dump()))


@router.post('/actions/{invocation_id}/execute')
async def execute(invocation_id: str, payload: ExecuteIn, request: Request):
    p = principal(request)
    if not payload.approved:
        raise HTTPException(status_code=400, detail='Review and approve this exact action first.')
    return await during_request(request, request.app.state.services.outbound_mcp.execute(
        user_id=p.user_id, invocation_id=invocation_id, token=payload.token, arguments=payload.arguments))


@router.get('/actions/{invocation_id}')
def status(invocation_id: str, request: Request):
    p = principal(request)
    try:
        return request.app.state.services.outbound_mcp.status(p.user_id, invocation_id)
    except MCPConflict as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.delete('/actions/{invocation_id}')
def cancel(invocation_id: str, request: Request):
    p = principal(request)
    try:
        return request.app.state.services.outbound_mcp.cancel(p.user_id, invocation_id)
    except MCPConflict as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
