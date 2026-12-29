"""Authenticated activation-only workspace dashboard. No timers, delivery or external I/O."""
from datetime import date
import json
from typing import Annotated, Literal
from uuid import UUID

from fastapi import Body, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field, model_validator

import foundation


class Input(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)


Label = Annotated[str, Field(pattern=r'^[\p{L}\p{N}][\p{L}\p{N} ._&-]{0,27}$')]
Version = Annotated[int, Field(strict=True, ge=0, lt=2147483647)]
Lane = Annotated[int, Field(strict=True, ge=0, le=5)]


class Filter(Input):
    bucket: Literal['all','open','unscheduled','overdue','today','upcoming','done'] = 'open'
    lane: Lane | None = None
    high: bool = Field(default=False,strict=True)


class Queue(Filter):
    person: UUID | None = None
    offset: int = Field(default=0,strict=True,ge=0,le=1000000)


class Saved(Filter):
    name: Label


class Change(Input):
    config: Version


class Views(Change):
    op: Literal['views']
    previous: list[Saved] = Field(max_length=6)
    views: list[Saved] = Field(max_length=6)

    @model_validator(mode='after')
    def unique(self):
        if len({v.name.casefold() for v in self.views}) != len(self.views):
            raise ValueError('Duplicate name')
        return self


class Configure(Change):
    op: Literal['configure']
    lanes: list[Label] = Field(min_length=3,max_length=6)
    fields: dict[Annotated[str,Field(pattern=r'^[A-Za-z][A-Za-z0-9_]{0,23}$')],
                 Literal['text','number','date']] = Field(max_length=5)
    pin: Literal['contacts','enquiries','team','controls']

    @model_validator(mode='after')
    def unique(self):
        for values in (self.lanes,self.fields):
            if len({v.casefold() for v in values}) != len(values):
                raise ValueError('Duplicate name')
        return self


class Restrict(Change):
    op: Literal['access']
    member: UUID
    epoch: UUID
    disabled: list[Literal['schedule','move','complete','assign']] = Field(max_length=4)


class Item(Change):
    id: UUID
    revision: Version
    version: Version


class Schedule(Item):
    op: Literal['schedule']
    task: Literal['Call','Email','Review','Prepare quote','Check documents']
    due: date
    urgent: bool = Field(strict=True)


class Move(Item):
    op: Literal['move']
    lane: Lane


class Complete(Item):
    op: Literal['complete']


def install(api):
    @api.post('/api/desk/queue')
    async def queue(request: Request, selection: Queue):
        async with foundation.transaction(request, read_only=True) as db:
            result = await db.fetchval('SELECT crm.desk_queue($1,$2,$3,$4,$5)', selection.bucket,
                                       selection.lane,selection.high,selection.person,selection.offset)
            if not result:
                raise HTTPException(403)
            return json.loads(result)

    @api.post('/api/desk/change',status_code=204)
    async def change(request: Request, item: Annotated[Views | Configure | Restrict | Schedule | Move | Complete,
                                                       Body(discriminator='op')]):
        async with foundation.transaction(request) as db:
            if not await db.fetchval('SELECT crm.desk_change($1::jsonb)', item.model_dump_json()):
                raise HTTPException(409)
