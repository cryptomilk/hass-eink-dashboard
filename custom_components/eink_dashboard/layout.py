# Copyright 2026 Andreas Schneider
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Shared dashboard editing and authenticated WebSocket commands."""

from __future__ import annotations

import hashlib
import json
from typing import TYPE_CHECKING, Any

import probatio as vol
from homeassistant.components import websocket_api

from .battery import build_entity_state, resolve_battery_level
from .const import (
    DEFAULT_HEIGHT,
    DEFAULT_WIDTH,
    DOMAIN,
    MAX_WIDGETS,
    WidgetType,
    default_list_row_height,
    resolve_device_preset,
)
from .data import get_loaded_entry

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

    from .const import Widget
    from .data import EinkDashboardConfigEntry


def layout_snapshot(
    hass: HomeAssistant, entry: EinkDashboardConfigEntry
) -> dict[str, Any]:
    """Build the same editor data for both transports."""
    widgets = entry.runtime_data.widgets
    width = entry.options.get("width", DEFAULT_WIDTH)
    height = entry.options.get("height", DEFAULT_HEIGHT)

    device_model = entry.options.get("device_model", "custom")
    preset = resolve_device_preset(entry.options)

    battery_entity_id = entry.options.get("battery_entity_id")
    states: dict = {}
    if battery_entity_id:
        entity_state = build_entity_state(hass, battery_entity_id)
        if entity_state is not None:
            states[battery_entity_id] = entity_state
    device_battery_level, _ = resolve_battery_level(
        battery_entity_id,
        states,
        entry.runtime_data.battery_sensor,
    )

    return {
        "widgets": widgets,
        "display": {
            "width": width,
            "height": height,
            "display_levels": preset.display_levels,
            "row_height": default_list_row_height(entry.options),
        },
        "device": {
            "name": entry.title,
            "model": device_model,
            "model_label": preset.label,
            "orientation": entry.options.get("orientation", "portrait"),
            "area_id": entry.options.get("area_id"),
            "has_webhooks": bool(entry.options.get("webhook_urls", [])),
            "device_battery_level": device_battery_level,
        },
    }


def validate_widgets(body: Any) -> list[Widget]:
    """Validate a replacement widget list before persisting it."""
    if not isinstance(body, list):
        raise ValueError("Body must be a list")

    if len(body) > MAX_WIDGETS:
        raise ValueError("Too many widgets")

    valid_types = {t.value for t in WidgetType}
    # Field values may be any JSON type, including nested objects
    # (e.g. the entity widget's per-role "fonts" overrides).
    _allowed_field_types = (
        str,
        int,
        float,
        bool,
        list,
        dict,
        type(None),
    )
    for widget in body:
        if not isinstance(widget, dict):
            raise ValueError("Each widget must be an object")
        if (
            not isinstance(widget.get("type"), str)
            or widget["type"] not in valid_types
        ):
            raise ValueError(f"Invalid widget type: {widget.get('type')}")
        for key, val in widget.items():
            if key != "type" and not isinstance(val, _allowed_field_types):
                raise ValueError(f"Invalid value type for field '{key}'")

    return body


class LayoutConflictError(Exception):
    """The layout changed since the caller read it."""


def revision(widgets: list[Widget]) -> str:
    """Identify widget content independently of JSON key order."""
    encoded = json.dumps(widgets, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(encoded.encode()).hexdigest()


async def save_layout(
    entry: EinkDashboardConfigEntry,
    widgets: list[Widget],
    expected_revision: str | None = None,
) -> str | None:
    """Check the revision under the editor lock, persist and refresh."""
    data = entry.runtime_data
    async with data.layout_lock:
        if data.entity is None:
            return None
        if (
            expected_revision is not None
            and revision(data.widgets) != expected_revision
        ):
            raise LayoutConflictError
        await data.store.async_save(widgets)
        data.widgets = widgets
        await data.entity.async_request_refresh(widgets)
        return revision(widgets)


@websocket_api.websocket_command(
    {
        vol.Required("type"): "eink_dashboard/get_layout",
        vol.Required("entry_id"): str,
    }
)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_get_layout(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Read a layout and the revision needed for a guarded edit."""
    entry = get_loaded_entry(hass, msg["entry_id"])
    if entry is None or entry.domain != DOMAIN:
        connection.send_error(msg["id"], "not_found", "Dashboard not found")
        return
    result = layout_snapshot(hass, entry)
    result["revision"] = revision(entry.runtime_data.widgets)
    result["widget_types"] = [t.value for t in WidgetType]
    result["max_widgets"] = MAX_WIDGETS
    connection.send_result(msg["id"], result)


@websocket_api.websocket_command(
    {
        vol.Required("type"): "eink_dashboard/set_layout",
        vol.Required("entry_id"): str,
        vol.Required("widgets"): [dict],
        vol.Required("expected_revision"): str,
    }
)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_set_layout(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Replace widgets only if the submitted revision is still current."""
    entry = get_loaded_entry(hass, msg["entry_id"])
    if entry is None or entry.domain != DOMAIN:
        connection.send_error(msg["id"], "not_found", "Dashboard not found")
        return
    try:
        widgets = validate_widgets(msg["widgets"])
    except ValueError as err:
        connection.send_error(msg["id"], "invalid_layout", str(err))
        return
    try:
        current = await save_layout(entry, widgets, msg["expected_revision"])
    except LayoutConflictError:
        connection.send_error(
            msg["id"], "conflict", "Read the layout again before saving"
        )
        return
    if current is None:
        connection.send_error(msg["id"], "not_ready", "Display is loading")
        return
    connection.send_result(
        msg["id"], {"revision": current, "count": len(widgets)}
    )
