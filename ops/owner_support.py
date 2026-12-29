"""Local-only owner side of the support rehearsal, never mounted in the packaged CRM."""
import json
import os
from pathlib import Path
from typing import Literal
from uuid import UUID

from fastapi import HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict, Field, model_validator

import foundation


class Ticket(BaseModel):
    model_config = ConfigDict(extra='forbid')
    op: Literal['state', 'open', 'close', 'acknowledge']
    member: str | None = Field(default=None, pattern=r'^Member [0-9]{2}$')
    purpose: Literal['display', 'repair', 'restore'] | None = None
    case: UUID | None = None

    @model_validator(mode='after')
    def validate_scope(self):
        fields = {'member', 'purpose'} if self.op == 'open' else set() if self.op == 'state' else {'case'}
        if self.model_fields_set != fields | {'op'} or any(getattr(self, f) is None for f in fields):
            raise ValueError('Invalid ticket')
        return self


def create(trust: foundation.Trust):
    if not isinstance(trust, foundation.Trust) or trust.origin != 'https://workspace.test' or trust.issuer != 'local-test':
        raise ValueError('Local workspace required')
    root = trust.socket.resolve(strict=True)
    if (os.geteuid() == 0 or root.parent != Path('/tmp') or not root.name.startswith('of-pg-')
            or root.stat().st_uid != os.geteuid() or root.stat().st_mode & 0o077):
        raise ValueError('Private local socket required')
    boundary = foundation.create(trust)
    boundary.strict_json_paths += ('/api/owner-support',)
    api = boundary.app
    assets = Path(__file__).parent

    @api.get('/support')
    async def page():
        return FileResponse(assets/'owner/index.html')

    @api.get('/support.js')
    async def script():
        return FileResponse(assets/'owner/support.js')

    @api.get('/style.css')
    async def style():
        return FileResponse(assets/'portal/style.css')

    @api.get('/api/owner-support')
    async def context(request: Request):
        async with foundation.transaction(request, read_only=True) as db:
            view = await db.fetchval("SELECT view_id FROM crm.principal() WHERE fresh AND capability='workspace_owner'")
            if not view:
                raise HTTPException(403)
            return {'view': view}

    @api.post('/api/owner-support')
    async def operate(request: Request, action: Ticket):
        async with foundation.transaction(request) as db:
            raw = await db.fetchval('SELECT continuity.owner_support($1,$2,$3,$4)',
                                    action.op, action.case, action.member, action.purpose)
            if not raw:
                raise HTTPException(403)
            data = json.loads(raw)
            if data.get('conflict'):
                raise HTTPException(409)
            return data

    return boundary
