"""The phones that are told. Registered by the app when it signs in and switched off when it signs out; the role check
at the door already keeps a `viewer` from reaching anything but its two archives, so these are the operator's alone."""

from __future__ import annotations

from fastapi import APIRouter, Request, Response, status

from .. import store
from ..contract import DeviceIn, DeviceOut, Problem
from . import deps

router = APIRouter(tags=["devices"])


@router.post("/devices", response_model=DeviceOut, status_code=status.HTTP_201_CREATED)
async def register(request: Request, body: DeviceIn) -> DeviceOut:
    """The same token again is the same device: its row is refreshed, and a switched-off one is switched back on."""
    async with deps.connection(request.app.state.pool) as conn:
        row = await store.register_device(
            conn, token=body.token.lower(), environment=body.environment, app_version=body.app_version
        )
    return DeviceOut(id=row["id"], environment=row["environment"], app_version=row["app_version"], last_seen_at=row["last_seen_at"])


@router.delete("/devices/{device_id}", status_code=status.HTTP_204_NO_CONTENT, responses={404: {"model": Problem}})
async def unregister(request: Request, device_id: int) -> Response:
    async with deps.connection(request.app.state.pool) as conn:
        if not await store.device_exists(conn, device_id):
            raise deps.not_found(f"there is no device {device_id}")
        await store.disable_device(conn, device_id, "signed out in the app")
    return Response(status_code=status.HTTP_204_NO_CONTENT)
