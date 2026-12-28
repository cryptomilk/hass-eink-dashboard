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

"""Authenticated layout API and public image HTTP views."""

from __future__ import annotations

import logging

from aiohttp import web
from homeassistant.components.http import HomeAssistantView

from .data import get_loaded_entry
from .layout import layout_snapshot, save_layout, validate_widgets

_LOGGER = logging.getLogger(__name__)


class EinkLayoutView(HomeAssistantView):
    """Authenticated API view to read and write the widget layout."""

    url = "/api/eink_dashboard/{entry_id}/layout"
    name = "api:eink_dashboard:layout"
    requires_auth = True

    async def get(self, request: web.Request, entry_id: str) -> web.Response:
        """Return the current widget list and display config as JSON."""
        hass = request.app["hass"]
        entry = get_loaded_entry(hass, entry_id)
        if entry is None:
            raise web.HTTPNotFound()

        return web.json_response(layout_snapshot(hass, entry))

    async def post(self, request: web.Request, entry_id: str) -> web.Response:
        """Validate and persist a new widget list, then trigger a refresh."""
        hass = request.app["hass"]
        entry = get_loaded_entry(hass, entry_id)
        if entry is None:
            raise web.HTTPNotFound()

        try:
            body = await request.json()
        except ValueError:
            raise web.HTTPBadRequest(text="Invalid JSON") from None

        try:
            widgets = validate_widgets(body)
        except ValueError as err:
            raise web.HTTPBadRequest(text=str(err)) from err
        if await save_layout(entry, widgets) is None:
            raise web.HTTPServiceUnavailable()

        return web.json_response({"status": "ok"})


class EinkPublicImageView(HomeAssistantView):
    """Unauthenticated view serving the rendered PNG with ETag/304 support."""

    url = "/api/eink_dashboard/{entry_id}/image.png"
    name = "api:eink_dashboard:image"
    requires_auth = False

    async def get(self, request: web.Request, entry_id: str) -> web.Response:
        """Serve the latest rendered PNG, honouring If-None-Match."""
        hass = request.app["hass"]
        entry = get_loaded_entry(hass, entry_id)
        if entry is None:
            raise web.HTTPNotFound()

        entity = entry.runtime_data.entity
        if entity is None:
            raise web.HTTPServiceUnavailable()
        image_bytes = await entity.async_image()
        if image_bytes is None:
            raise web.HTTPServiceUnavailable()

        # Battery arrives on every poll, even when returning 304.
        battery_str = request.query.get("batteryLevel")
        if battery_str is not None:
            try:
                level = max(0, min(100, int(float(battery_str))))
            except (ValueError, TypeError):
                level = None
            if level is not None:
                sensor = entry.runtime_data.battery_sensor
                if sensor is not None:
                    is_charging = request.query.get("isCharging") == "1"
                    sensor.update_battery(level, is_charging)
                    _LOGGER.info(
                        "E-Ink device request: battery=%d%%, charging=%s",
                        level,
                        is_charging,
                    )

        etag = entity.etag

        if_none_match = request.headers.get("If-None-Match")
        if (
            etag is not None
            and if_none_match is not None
            and if_none_match in ("*", etag)
        ):
            _LOGGER.info("ETag hit (%s), returning 304", etag)
            resp = web.Response(status=304)
            resp.headers["ETag"] = etag
            resp.headers["Cache-Control"] = "no-cache"
            return resp

        _LOGGER.info(
            "Serving image: %d bytes, etag=%s", len(image_bytes), etag
        )
        response = web.Response(
            body=image_bytes,
            content_type="image/png",
        )
        response.headers["Cache-Control"] = "no-cache"
        if etag is not None:
            response.headers["ETag"] = etag
        return response
