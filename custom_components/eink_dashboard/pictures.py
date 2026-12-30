# SPDX-License-Identifier: Apache-2.0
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


"""Opt-in raster sources for Entity and Tile widgets."""

from __future__ import annotations

import asyncio
import base64
import io
import logging
from typing import TYPE_CHECKING, Any

from PIL import Image, ImageOps

from .const import DOMAIN, WidgetType

if TYPE_CHECKING:
    from homeassistant.auth.models import User
    from homeassistant.core import HomeAssistant

    from .const import Widget

_LOGGER = logging.getLogger(__name__)
_MAX_PICTURE_BYTES = 5 * 1024 * 1024


def picture_entity(widget: Widget) -> str | None:
    """Return the image ID only for explicit picture requests.

    Dashboards can have public URLs. Never start publishing pictures for
    existing layouts that show an image timestamp or another attribute.

    Args:
        widget: Entity, Tile or another dashboard widget.

    Returns:
        The selected image entity ID, or None for normal text rendering.
    """
    entity = widget.get("entity")
    if not isinstance(entity, str) or not entity.startswith("image."):
        return None
    if widget.get("type") == WidgetType.ENTITY:
        return entity if widget.get("attribute") == "image" else None
    if widget.get("type") == WidgetType.TILE:
        return entity if widget.get("state_content") == "image" else None
    return None


def _encode_picture(content: bytes) -> str | None:
    """Decode a bounded raster and return a metadata-free PNG as base64.

    Use a fixed set of raster formats to avoid embedding untrusted SVG,
    external links or image metadata in the dashboard and editor.

    Args:
        content: Image bytes from the Home Assistant image integration.

    Returns:
        Encoded PNG data, or None for an oversized source.
    """
    if len(content) > _MAX_PICTURE_BYTES:
        return None
    with Image.open(
        io.BytesIO(content), formats=("PNG", "JPEG", "GIF", "WEBP")
    ) as source:
        if source.width * source.height > 16_000_000:
            return None
        source.thumbnail((1600, 1600))
        raster = ImageOps.exif_transpose(source).convert("RGBA")
        raster.info.clear()
        buf = io.BytesIO()
        raster.save(buf, "PNG")
        if buf.tell() > _MAX_PICTURE_BYTES:
            return None
        return base64.b64encode(buf.getvalue()).decode("ascii")


async def async_fetch_pictures(
    hass: HomeAssistant,
    widgets: list[Widget],
    states: dict[str, Any],
    user: User | None = None,
) -> None:
    """Fetch each selected image once into the current render snapshot.

    Args:
        hass: Home Assistant instance.
        widgets: Widgets in this render or preview.
        states: Fresh, mutable snapshot of entity states.
        user: Preview requester. Scheduled renders use saved layouts.
    """

    ids = {eid for widget in widgets if (eid := picture_entity(widget))}
    if not ids:
        return

    # The standalone SVG design tools run without Home Assistant.
    from homeassistant.auth.permissions.const import POLICY_READ
    from homeassistant.components import image
    from homeassistant.helpers import entity_registry as er

    # Limit simultaneous downloads and decoded source buffers on HA devices.
    slots = asyncio.Semaphore(2)

    async def fetch(entity_id: str) -> None:
        """Leave the widget empty if its source cannot be rendered."""
        if user is not None and not user.permissions.check_entity(
            entity_id, POLICY_READ
        ):
            return
        if (
            entity_id not in states
            or states[entity_id]["state"] == "unavailable"
        ):
            return
        entry = er.async_get(hass).async_get(entity_id)
        # Exclude this dashboard and cycles through other dashboards.
        if entry is not None and entry.platform == DOMAIN:
            return
        try:
            async with slots:
                picture = await image.async_get_image(hass, entity_id)
                encoded = await hass.async_add_executor_job(
                    _encode_picture, picture.content
                )
                states[entity_id]["picture"] = encoded
        except Exception:  # noqa: BLE001
            # Third-party image integrations can raise arbitrary exceptions.
            _LOGGER.warning("Unable to load picture for %s", entity_id)

    await asyncio.gather(*(fetch(eid) for eid in ids))
