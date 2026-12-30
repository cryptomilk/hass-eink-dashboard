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

from __future__ import annotations

import datetime as dt
import io
from datetime import timedelta
from typing import TYPE_CHECKING, Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.template import TemplateError
from PIL import Image
from pytest_homeassistant.common import MockConfigEntry

from custom_components.eink_dashboard.const import (
    DEFAULT_UPDATE_INTERVAL,
    DOMAIN,
)
from custom_components.eink_dashboard.data import EinkDashboardRuntimeData
from custom_components.eink_dashboard.image import (
    PUSH_MAX_IMAGE_BYTES,
    EinkDashboardImage,
    async_setup_entry,
)

if TYPE_CHECKING:
    from collections.abc import Callable

    from homeassistant.core import HomeAssistant


def _make_entry(
    options: dict[str, Any] | None = None,
) -> MockConfigEntry:
    return MockConfigEntry(
        domain=DOMAIN,
        title="Test Dashboard",
        options=options or {"width": 200, "height": 100},
    )


def _png_from_bytes(data: bytes) -> Image.Image:
    return Image.open(io.BytesIO(data))


@pytest.fixture(autouse=True)
def _patch_eink_image_hass():
    """Set entity.hass after EinkDashboardImage.__init__.

    Verified against HA core: Entity.hass is a class-level attribute
    initialised to None; ImageEntity.__init__ receives hass but does
    not store it (only passes it to get_async_client).  The entity
    platform sets self.hass during add_to_platform_start — tests that
    instantiate EinkDashboardImage directly need this workaround so
    that self.hass.is_stopping does not raise AttributeError.
    """
    _orig_init = EinkDashboardImage.__init__

    def _new_init(
        self: EinkDashboardImage, hass: object, entry: object
    ) -> None:
        _orig_init(self, hass, entry)
        self.hass = hass  # type: ignore[assignment]

    with patch.object(EinkDashboardImage, "__init__", _new_init):
        yield


@pytest.fixture
def make_entity(
    hass: HomeAssistant,
) -> Callable[
    [dict[str, Any] | None], tuple[EinkDashboardImage, MockConfigEntry]
]:
    """Build an EinkDashboardImage backed by a registered config entry.

    Returns a factory that creates a MockConfigEntry (registered via
    add_to_hass), seeds entry.runtime_data, and constructs an
    EinkDashboardImage with async_write_ha_state mocked.
    """

    def _make(
        options: dict[str, Any] | None = None,
    ) -> tuple[EinkDashboardImage, MockConfigEntry]:
        entry = _make_entry(options)
        entry.add_to_hass(hass)
        entry.runtime_data = EinkDashboardRuntimeData(
            store=MagicMock(), widgets=[]
        )
        entity = EinkDashboardImage(hass, entry)
        entity.async_write_ha_state = MagicMock()
        return entity, entry

    return _make


class TestEinkDashboardImage:
    async def test_attributes_set_from_entry(
        self, make_entity: Callable[..., Any]
    ) -> None:
        entity, entry = make_entity()

        assert entity._attr_name == "Test Dashboard"
        assert entity._attr_unique_id == entry.entry_id
        assert entity._attr_content_type == "image/png"

    async def test_device_info_set_from_entry(
        self, make_entity: Callable[..., Any]
    ) -> None:
        entity, entry = make_entity()

        assert entity._attr_device_info == DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)}
        )

    async def test_async_image_returns_none_before_refresh(
        self, make_entity: Callable[..., Any]
    ) -> None:
        entity, _entry = make_entity()

        result = await entity.async_image()
        assert result is None

    async def test_refresh_renders_png(
        self, make_entity: Callable[..., Any]
    ) -> None:
        entity, _entry = make_entity()

        await entity._async_refresh(None)

        result = await entity.async_image()
        assert result is not None
        img = _png_from_bytes(result)
        assert img.size == (200, 100)
        assert img.mode == "L"

    async def test_refresh_enriches_entity_icons(
        self, make_entity: Callable[..., Any]
    ) -> None:
        # _async_refresh must resolve icons.json-derived icons before
        # rendering, so widgets referencing entities without an
        # explicit "icon" attribute (e.g. moon phase) still get one.
        entity, _entry = make_entity()

        with patch.object(
            EinkDashboardImage,
            "_async_enrich_entity_icons",
            AsyncMock(),
        ) as mock_enrich:
            await entity._async_refresh(None)

        mock_enrich.assert_called_once()

    async def test_refresh_wires_resolved_icon_into_render_config(
        self, make_entity: Callable[..., Any], hass: HomeAssistant
    ) -> None:
        # End-to-end check that an icon resolved from icons.json by
        # the real _enrich_entity_icons codepath actually reaches the
        # states dict passed to render_dashboard, not just that the
        # wrapper method was called.
        er.async_get(hass).async_get_or_create(
            "sensor",
            "moon",
            "unique_1",
            suggested_object_id="phase",
            translation_key="phase",
        )
        hass.states.async_set("sensor.phase", "full_moon")
        entity, _entry = make_entity()
        moon_icons = {
            "moon": {
                "sensor": {
                    "phase": {
                        "default": "mdi:weather-night",
                        "state": {"full_moon": "mdi:moon-full"},
                    }
                }
            }
        }

        with (
            patch(
                "custom_components.eink_dashboard.async_get_icons",
                AsyncMock(return_value=moon_icons),
            ),
            patch(
                "custom_components.eink_dashboard.image.render_dashboard",
                return_value=b"fake-png-bytes",
            ) as mock_render,
        ):
            await entity._async_refresh(None)

        _widgets, config = mock_render.call_args.args
        assert (
            config["states"]["sensor.phase"]["attributes"]["icon"]
            == "mdi:moon-full"
        )

    async def test_refresh_updates_timestamp(
        self, make_entity: Callable[..., Any]
    ) -> None:
        entity, _entry = make_entity()

        assert entity._attr_image_last_updated is None
        await entity._async_refresh(None)
        assert entity._attr_image_last_updated is not None

    async def test_refresh_skips_write_when_unchanged(
        self, make_entity: Callable[..., Any]
    ) -> None:
        entity, _entry = make_entity()

        await entity._async_refresh(None)
        entity.async_write_ha_state.reset_mock()

        await entity._async_refresh(None)
        entity.async_write_ha_state.assert_not_called()

    async def test_added_to_hass_sets_up_interval(
        self, hass: HomeAssistant, make_entity: Callable[..., Any]
    ) -> None:
        entity, _entry = make_entity()

        unsub = MagicMock()
        with patch(
            "custom_components.eink_dashboard.image.async_track_time_interval",
            return_value=unsub,
        ) as mock_track:
            await entity.async_added_to_hass()
            mock_track.assert_called_once()
            args = mock_track.call_args
            assert args[0][0] is hass
            assert args[0][2] == timedelta(seconds=DEFAULT_UPDATE_INTERVAL)

    async def test_remove_from_hass_cancels_interval(
        self, make_entity: Callable[..., Any]
    ) -> None:
        entity, _entry = make_entity()

        unsub = MagicMock()
        with patch(
            "custom_components.eink_dashboard.image.async_track_time_interval",
            return_value=unsub,
        ):
            await entity.async_added_to_hass()

        await entity.async_will_remove_from_hass()
        unsub.assert_called_once()

    async def test_set_widgets_affects_render(
        self, make_entity: Callable[..., Any]
    ) -> None:
        entity, _entry = make_entity()

        entity.set_widgets(
            [
                {
                    "type": "heading",
                    "x": 10,
                    "y": 10,
                    "heading": "Hello",
                }
            ]
        )
        await entity._async_refresh(None)

        result = await entity.async_image()
        assert result is not None
        img = _png_from_bytes(result)
        has_dark = any(
            img.getpixel((x, y)) < 128  # type: ignore[operator]
            for x in range(10, 100)
            for y in range(10, 40)
        )
        assert has_dark

    async def test_build_states_from_hass(
        self, hass: HomeAssistant, make_entity: Callable[..., Any]
    ) -> None:
        hass.states.async_set(
            "sensor.temp", "22", {"unit_of_measurement": "°C"}
        )

        entity, _entry = make_entity()

        states = entity._build_states()
        assert "sensor.temp" in states
        assert states["sensor.temp"]["state"] == "22"
        assert (
            states["sensor.temp"]["attributes"]["unit_of_measurement"] == "°C"
        )

    async def test_fetch_forecasts_merges_into_states(
        self, make_entity: Callable[..., Any]
    ) -> None:
        forecast_data = [
            {"datetime": "2025-05-04", "temperature": 18, "templow": 8},
        ]
        entity, _entry = make_entity()
        entity.set_widgets([{"type": "weather", "entity": "weather.home"}])

        states = {
            "weather.home": {
                "state": "sunny",
                "attributes": {"temperature": 20},
            }
        }
        # ServiceRegistry uses __slots__; patch the class, not the
        # instance.
        with patch(
            "homeassistant.core.ServiceRegistry.async_call",
            AsyncMock(
                return_value={
                    "weather.home": {"forecast": forecast_data},
                }
            ),
        ) as mock_call:
            await entity._async_fetch_forecasts(states)

        assert (
            states["weather.home"]["attributes"]["forecast"] == forecast_data
        )
        mock_call.assert_called_once_with(
            "weather",
            "get_forecasts",
            {"entity_id": "weather.home", "type": "daily"},
            blocking=True,
            return_response=True,
        )

    async def test_fetch_forecasts_skips_missing_entity(
        self, make_entity: Callable[..., Any]
    ) -> None:
        entity, _entry = make_entity()
        entity.set_widgets([{"type": "weather", "entity": "weather.missing"}])

        states: dict[str, Any] = {}
        with patch(
            "homeassistant.core.ServiceRegistry.async_call", AsyncMock()
        ) as mock_call:
            await entity._async_fetch_forecasts(states)

        mock_call.assert_not_called()

    async def test_fetch_forecasts_handles_service_error(
        self, make_entity: Callable[..., Any]
    ) -> None:
        entity, _entry = make_entity()
        entity.set_widgets([{"type": "weather", "entity": "weather.home"}])

        states = {
            "weather.home": {
                "state": "sunny",
                "attributes": {"temperature": 20},
            }
        }
        with patch(
            "homeassistant.core.ServiceRegistry.async_call",
            AsyncMock(side_effect=Exception("service unavailable")),
        ):
            await entity._async_fetch_forecasts(states)

        assert "forecast" not in states["weather.home"]["attributes"]

    async def test_fetch_calendar_events_sorted_by_start(
        self, make_entity: Callable[..., Any]
    ) -> None:
        # CalDAV returns recurring occurrences before single events,
        # so the service response is not chronological.  Events must
        # be sorted by start before the widget truncates them.
        backend_order = [
            {
                "start": "2026-10-08T19:00:00+02:00",
                "end": "2026-10-08T19:45:00+02:00",
                "summary": "Recurring",
            },
            {
                "start": "2026-10-06T16:00:00+02:00",
                "end": "2026-10-06T18:00:00+02:00",
                "summary": "Tomorrow",
            },
            {
                "start": "2026-10-08",
                "end": "2026-10-09",
                "summary": "All day",
            },
            {
                "start": "2026-10-08T16:00:00+02:00",
                "end": "2026-10-08T18:00:00+02:00",
                "summary": "Afternoon",
            },
        ]
        entity, _entry = make_entity()
        entity.set_widgets([{"type": "calendar", "entity": "calendar.home"}])

        states = {"calendar.home": {"state": "off", "attributes": {}}}
        with patch(
            "homeassistant.core.ServiceRegistry.async_call",
            AsyncMock(
                return_value={"calendar.home": {"events": backend_order}},
            ),
        ):
            await entity._async_fetch_calendar_events(states)

        summaries = [
            e["summary"]
            for e in states["calendar.home"]["attributes"]["events"]
        ]
        assert summaries == ["Tomorrow", "All day", "Afternoon", "Recurring"]

    async def test_fetch_calendar_events_handles_service_error(
        self, make_entity: Callable[..., Any]
    ) -> None:
        entity, _entry = make_entity()
        entity.set_widgets([{"type": "calendar", "entity": "calendar.home"}])

        states = {"calendar.home": {"state": "off", "attributes": {}}}
        with patch(
            "homeassistant.core.ServiceRegistry.async_call",
            AsyncMock(side_effect=Exception("service unavailable")),
        ):
            await entity._async_fetch_calendar_events(states)

        assert "events" not in states["calendar.home"]["attributes"]

    async def test_fetch_forecasts_skips_entity_lists(
        self, make_entity: Callable[..., Any]
    ) -> None:
        # A week calendar widget stores its entity as a list, which
        # must not crash the forecast scan with an unhashable type.
        entity, _entry = make_entity()
        entity.set_widgets(
            [
                {
                    "type": "week_calendar",
                    "entity": ["calendar.home", "calendar.work"],
                }
            ]
        )

        states = {"calendar.home": {"state": "off", "attributes": {}}}
        await entity._async_fetch_forecasts(states)

        assert "forecast" not in states["calendar.home"]["attributes"]

    async def test_fetch_week_calendar_events(
        self, make_entity: Callable[..., Any]
    ) -> None:
        # A week calendar widget stores sorted events under
        # "week_events", leaving the upcoming-events "events" key to
        # regular calendar widgets, and requests a window spanning
        # every possible week start (six days back, seven ahead).
        backend_order = [
            {
                "start": "2026-10-21T10:00:00+02:00",
                "end": "2026-10-21T11:00:00+02:00",
                "summary": "Later",
            },
            {
                "start": "2026-10-19T10:00:00+02:00",
                "end": "2026-10-19T11:00:00+02:00",
                "summary": "Earlier",
            },
        ]
        entity, _entry = make_entity()
        entity.set_widgets(
            [{"type": "week_calendar", "entity": "calendar.home"}]
        )

        states = {"calendar.home": {"state": "off", "attributes": {}}}
        mock_call = AsyncMock(
            return_value={"calendar.home": {"events": backend_order}},
        )
        with patch("homeassistant.core.ServiceRegistry.async_call", mock_call):
            await entity._async_fetch_week_calendar_events(states)

        attrs = states["calendar.home"]["attributes"]
        assert [e["summary"] for e in attrs["week_events"]] == [
            "Earlier",
            "Later",
        ]
        assert "events" not in attrs
        data = mock_call.call_args.args[2]
        start = dt.datetime.fromisoformat(data["start_date_time"])
        end = dt.datetime.fromisoformat(data["end_date_time"])
        # Compare local dates: across a DST change the aware
        # difference is 13 days plus or minus an hour.
        assert end.date() - start.date() == dt.timedelta(days=13)
        assert start.time() == dt.time.min
        assert end.time() == dt.time.min

    async def test_fetch_hourly_forecasts_for_meteogram(
        self, make_entity: Callable[..., Any]
    ) -> None:
        # A METEOGRAM widget triggers an hourly (not daily) forecast
        # fetch, stored under a separate "forecast_hourly" key.
        forecast_data = [
            {"datetime": "2025-05-04T10:00:00", "temperature": 18},
        ]
        entity, _entry = make_entity()
        entity.set_widgets([{"type": "meteogram", "entity": "weather.home"}])

        states = {
            "weather.home": {
                "state": "sunny",
                "attributes": {"temperature": 20},
            }
        }
        with patch(
            "homeassistant.core.ServiceRegistry.async_call",
            AsyncMock(
                return_value={
                    "weather.home": {"forecast": forecast_data},
                }
            ),
        ) as mock_call:
            await entity._async_fetch_forecasts(states)

        assert (
            states["weather.home"]["attributes"]["forecast_hourly"]
            == forecast_data
        )
        assert "forecast" not in states["weather.home"]["attributes"]
        mock_call.assert_called_once_with(
            "weather",
            "get_forecasts",
            {"entity_id": "weather.home", "type": "hourly"},
            blocking=True,
            return_response=True,
        )

    async def test_fetch_forecasts_daily_and_hourly_for_same_entity(
        self, make_entity: Callable[..., Any]
    ) -> None:
        # WEATHER and METEOGRAM widgets on the same entity fetch both
        # daily and hourly forecasts without clobbering each other.
        daily_data = [{"datetime": "2025-05-04", "temperature": 18}]
        hourly_data = [
            {"datetime": "2025-05-04T10:00:00", "temperature": 17},
        ]
        entity, _entry = make_entity()
        entity.set_widgets(
            [
                {"type": "weather", "entity": "weather.home"},
                {"type": "meteogram", "entity": "weather.home"},
            ]
        )

        states = {
            "weather.home": {
                "state": "sunny",
                "attributes": {"temperature": 20},
            }
        }

        def _get_forecasts(
            _domain: str, _service: str, data: dict[str, Any], **_kwargs: Any
        ) -> dict[str, Any]:
            forecast = daily_data if data["type"] == "daily" else hourly_data
            return {"weather.home": {"forecast": forecast}}

        with patch(
            "homeassistant.core.ServiceRegistry.async_call",
            AsyncMock(side_effect=_get_forecasts),
        ) as mock_call:
            await entity._async_fetch_forecasts(states)

        assert states["weather.home"]["attributes"]["forecast"] == (daily_data)
        assert states["weather.home"]["attributes"]["forecast_hourly"] == (
            hourly_data
        )
        assert mock_call.call_count == 2

    async def test_fetch_hourly_forecasts_skips_missing_entity(
        self, make_entity: Callable[..., Any]
    ) -> None:
        # A METEOGRAM widget referencing an entity absent from states
        # never triggers a service call.
        entity, _entry = make_entity()
        entity.set_widgets(
            [{"type": "meteogram", "entity": "weather.missing"}]
        )

        states: dict[str, Any] = {}
        with patch(
            "homeassistant.core.ServiceRegistry.async_call", AsyncMock()
        ) as mock_call:
            await entity._async_fetch_forecasts(states)

        mock_call.assert_not_called()

    async def test_fetch_hourly_forecasts_handles_service_error(
        self, make_entity: Callable[..., Any]
    ) -> None:
        # A failing hourly service call is swallowed; no crash and no
        # forecast_hourly key is added.
        entity, _entry = make_entity()
        entity.set_widgets([{"type": "meteogram", "entity": "weather.home"}])

        states = {
            "weather.home": {
                "state": "sunny",
                "attributes": {"temperature": 20},
            }
        }
        with patch(
            "homeassistant.core.ServiceRegistry.async_call",
            AsyncMock(side_effect=Exception("service unavailable")),
        ):
            await entity._async_fetch_forecasts(states)

        assert "forecast_hourly" not in states["weather.home"]["attributes"]

    async def test_custom_update_interval(
        self, make_entity: Callable[..., Any]
    ) -> None:
        entity, _entry = make_entity(
            {"width": 200, "height": 100, "update_interval": 30}
        )

        with patch(
            "custom_components.eink_dashboard.image.async_track_time_interval",
            return_value=MagicMock(),
        ) as mock_track:
            await entity.async_added_to_hass()
            args = mock_track.call_args
            assert args[0][2] == timedelta(seconds=30)

    async def test_rotation_applied(
        self, make_entity: Callable[..., Any]
    ) -> None:
        entity, _entry = make_entity(
            {"width": 200, "height": 100, "rotation": 90}
        )

        await entity._async_refresh(None)

        result = await entity.async_image()
        assert result is not None
        img = _png_from_bytes(result)
        assert img.size == (100, 200)

    async def test_template_in_text_widget_is_resolved(
        self, hass: HomeAssistant, make_entity: Callable[..., Any]
    ) -> None:
        entity, _entry = make_entity()
        entity.set_widgets(
            [
                {
                    "type": "heading",
                    "x": 10,
                    "y": 10,
                    "heading": "{{ states('sensor.temp') }}",
                }
            ]
        )

        with patch(
            "custom_components.eink_dashboard.image.Template"
        ) as MockTemplate:
            instance = MockTemplate.return_value
            instance.is_static = False
            instance.async_render.return_value = "22"
            await entity._async_refresh(None)
            MockTemplate.assert_called_once_with(
                "{{ states('sensor.temp') }}", hass
            )
            instance.async_render.assert_called_once_with(parse_result=False)

        result = await entity.async_image()
        assert result is not None
        img = _png_from_bytes(result)
        has_dark = any(
            img.getpixel((x, y)) < 128  # type: ignore[operator]
            for x in range(10, 60)
            for y in range(10, 40)
        )
        assert has_dark

    async def test_static_text_skips_template_render(
        self, hass: HomeAssistant, make_entity: Callable[..., Any]
    ) -> None:
        entity, _entry = make_entity()
        entity.set_widgets(
            [
                {
                    "type": "heading",
                    "x": 10,
                    "y": 10,
                    "heading": "Hello",
                }
            ]
        )

        with patch(
            "custom_components.eink_dashboard.image.Template"
        ) as MockTemplate:
            instance = MockTemplate.return_value
            instance.is_static = True
            await entity._async_refresh(None)
            instance.async_render.assert_not_called()
            MockTemplate.assert_called_once_with("Hello", hass)

    async def test_template_error_falls_back_to_raw(
        self, make_entity: Callable[..., Any]
    ) -> None:
        entity, _entry = make_entity()
        entity.set_widgets(
            [
                {
                    "type": "heading",
                    "x": 10,
                    "y": 10,
                    "heading": "{{ bad }}",
                }
            ]
        )

        with patch(
            "custom_components.eink_dashboard.image.Template"
        ) as MockTemplate:
            instance = MockTemplate.return_value
            instance.is_static = False
            instance.async_render.side_effect = TemplateError("undefined")
            await entity._async_refresh(None)

        result = await entity.async_image()
        assert result is not None
        img = _png_from_bytes(result)
        has_dark = any(
            img.getpixel((x, y)) < 128  # type: ignore[operator]
            for x in range(10, 100)
            for y in range(10, 40)
        )
        assert has_dark

    async def test_non_text_widget_unaffected_by_templates(
        self, make_entity: Callable[..., Any]
    ) -> None:
        entity, _entry = make_entity()
        entity.set_widgets([{"type": "separator", "y": 50}])

        with patch(
            "custom_components.eink_dashboard.image.Template"
        ) as MockTemplate:
            await entity._async_refresh(None)
            MockTemplate.assert_not_called()

    async def test_optimize_options_forwarded_to_render(
        self, make_entity: Callable[..., Any]
    ) -> None:
        from custom_components.eink_dashboard.render import render_dashboard

        entity, _entry = make_entity(
            {
                "width": 200,
                "height": 100,
                "optimize": True,
                "display_levels": 4,
                "exposure": 1.5,
                "saturation": 0.8,
            }
        )

        with patch(
            "custom_components.eink_dashboard.image.render_dashboard",
            wraps=render_dashboard,
        ) as mock_render:
            await entity._async_refresh(None)
            config = mock_render.call_args[0][1]
            assert config["optimize"] is True
            assert config["display_levels"] == 4
            assert config["exposure"] == 1.5
            assert config["saturation"] == 0.8

    async def test_locale_options_forwarded_to_render(
        self, make_entity: Callable[..., Any]
    ) -> None:
        # Locale values returned by _async_get_locale are placed in the
        # config dict passed to render_dashboard.
        from custom_components.eink_dashboard.render import render_dashboard

        entity, _entry = make_entity({"width": 200, "height": 100})

        locale_tuple = (
            "decimal_comma",
            "de",
            "monday",
            "dmy",
            "24",
        )
        with (
            patch(
                "custom_components.eink_dashboard.image._async_get_locale",
                return_value=locale_tuple,
            ),
            patch(
                "custom_components.eink_dashboard.image.render_dashboard",
                wraps=render_dashboard,
            ) as mock_render,
        ):
            await entity._async_refresh(None)
            config = mock_render.call_args[0][1]
            assert config["number_format"] == "decimal_comma"
            assert config["language"] == "de"
            assert config["first_weekday"] == "monday"
            assert config["date_format"] == "dmy"
            assert config["time_format"] == "24"

    async def test_time_zone_forwarded_to_render(
        self, hass: HomeAssistant, make_entity: Callable[..., Any]
    ) -> None:
        # HA's configured time zone is passed to render_dashboard so
        # graph time labels show local time.
        from custom_components.eink_dashboard.render import render_dashboard

        hass.config.time_zone = "Europe/Berlin"
        entity, _entry = make_entity({"width": 200, "height": 100})
        with patch(
            "custom_components.eink_dashboard.image.render_dashboard",
            wraps=render_dashboard,
        ) as mock_render:
            await entity._async_refresh(None)
            config = mock_render.call_args[0][1]
            assert config["time_zone"] == "Europe/Berlin"


class TestImagePlatformSetup:
    async def test_async_setup_entry(self, hass: HomeAssistant) -> None:
        entry = _make_entry()
        entry.add_to_hass(hass)
        widgets = [{"type": "separator", "y": 50}]
        entry.runtime_data = EinkDashboardRuntimeData(
            store=MagicMock(), widgets=widgets
        )

        async_add_entities = MagicMock()
        await async_setup_entry(hass, entry, async_add_entities)

        async_add_entities.assert_called_once()
        entities = async_add_entities.call_args[0][0]
        assert len(entities) == 1
        assert isinstance(entities[0], EinkDashboardImage)
        assert entry.runtime_data.entity is entities[0]
        assert entities[0]._widgets == widgets


_WEBHOOK_URL = "https://trmnl.com/api/x"
_WEBHOOK_OPTS = {
    "width": 200,
    "height": 100,
    "webhook_urls": [{"name": "Test", "url": _WEBHOOK_URL}],
}


class TestWebhookPush:
    async def test_push_skipped_on_initial_render(
        self, make_entity: Callable[..., Any]
    ) -> None:
        entity, _entry = make_entity(_WEBHOOK_OPTS)

        with (
            patch(
                "custom_components.eink_dashboard.image"
                ".async_get_clientsession",
                return_value=MagicMock(),
            ),
            patch(
                "custom_components.eink_dashboard.image.async_push_image",
                new_callable=AsyncMock,
            ) as mock_push,
        ):
            await entity._async_refresh(None)
            mock_push.assert_not_called()

    async def test_push_fires_on_image_change(
        self, make_entity: Callable[..., Any]
    ) -> None:
        entity, _entry = make_entity(_WEBHOOK_OPTS)

        # Initial render (push skipped).
        await entity._async_refresh(None)

        mock_session = MagicMock()
        with (
            patch(
                "custom_components.eink_dashboard.image"
                ".async_get_clientsession",
                return_value=mock_session,
            ),
            patch(
                "custom_components.eink_dashboard.image.async_push_image",
                new_callable=AsyncMock,
            ) as mock_push,
            patch(
                "custom_components.eink_dashboard.image.render_dashboard",
                return_value=b"changed-image",
            ),
        ):
            await entity._async_refresh(None)
            mock_push.assert_called_once_with(
                mock_session,
                _WEBHOOK_URL,
                b"changed-image",
            )

    async def test_push_fires_for_each_webhook(
        self, make_entity: Callable[..., Any]
    ) -> None:
        entity, _entry = make_entity(
            {
                "width": 200,
                "height": 100,
                "webhook_urls": [
                    {"name": "Device 1", "url": "https://trmnl.com/api/1"},
                    {"name": "Device 2", "url": "https://trmnl.com/api/2"},
                ],
            }
        )

        # Initial render (push skipped).
        await entity._async_refresh(None)

        mock_session = MagicMock()
        with (
            patch(
                "custom_components.eink_dashboard.image"
                ".async_get_clientsession",
                return_value=mock_session,
            ),
            patch(
                "custom_components.eink_dashboard.image.async_push_image",
                new_callable=AsyncMock,
            ) as mock_push,
            patch(
                "custom_components.eink_dashboard.image.render_dashboard",
                return_value=b"changed-image",
            ),
        ):
            await entity._async_refresh(None)
            assert mock_push.call_count == 2
            pushed_urls = {call.args[1] for call in mock_push.call_args_list}
            assert pushed_urls == {
                "https://trmnl.com/api/1",
                "https://trmnl.com/api/2",
            }

    async def test_push_does_not_fire_when_unchanged(
        self, make_entity: Callable[..., Any]
    ) -> None:
        entity, _entry = make_entity(_WEBHOOK_OPTS)

        with (
            patch(
                "custom_components.eink_dashboard.image"
                ".async_get_clientsession",
                return_value=MagicMock(),
            ),
            patch(
                "custom_components.eink_dashboard.image.async_push_image",
                new_callable=AsyncMock,
            ) as mock_push,
        ):
            await entity._async_refresh(None)
            mock_push.reset_mock()
            await entity._async_refresh(None)
            mock_push.assert_not_called()

    async def test_push_does_not_fire_without_webhook_urls(
        self, make_entity: Callable[..., Any]
    ) -> None:
        entity, _entry = make_entity({"width": 200, "height": 100})

        # Initial render (push skipped).
        await entity._async_refresh(None)

        with (
            patch(
                "custom_components.eink_dashboard.image.render_dashboard",
                return_value=b"changed-image",
            ),
            patch(
                "custom_components.eink_dashboard.image.async_push_image",
                new_callable=AsyncMock,
            ) as mock_push,
        ):
            await entity._async_refresh(None)
            mock_push.assert_not_called()

    async def test_push_does_not_fire_with_empty_webhook_urls(
        self, make_entity: Callable[..., Any]
    ) -> None:
        entity, _entry = make_entity(
            {"width": 200, "height": 100, "webhook_urls": []}
        )

        # Initial render (push skipped).
        await entity._async_refresh(None)

        with (
            patch(
                "custom_components.eink_dashboard.image.render_dashboard",
                return_value=b"changed-image",
            ),
            patch(
                "custom_components.eink_dashboard.image.async_push_image",
                new_callable=AsyncMock,
            ) as mock_push,
        ):
            await entity._async_refresh(None)
            mock_push.assert_not_called()

    async def test_push_skipped_when_image_too_large(
        self, make_entity: Callable[..., Any]
    ) -> None:
        entity, _entry = make_entity(_WEBHOOK_OPTS)

        # Initial render (push skipped).
        await entity._async_refresh(None)

        oversized = b"x" * (PUSH_MAX_IMAGE_BYTES + 1)
        with (
            patch(
                "custom_components.eink_dashboard.image.render_dashboard",
                return_value=oversized,
            ),
            patch(
                "custom_components.eink_dashboard.image.async_push_image",
                new_callable=AsyncMock,
            ) as mock_push,
            patch(
                "custom_components.eink_dashboard.image._LOGGER"
            ) as mock_log,
        ):
            await entity._async_refresh(None)
            mock_push.assert_not_called()
            mock_log.warning.assert_called_once()

    async def test_push_rate_limited(
        self, make_entity: Callable[..., Any]
    ) -> None:
        entity, _entry = make_entity(_WEBHOOK_OPTS)

        # Initial render (push skipped).
        await entity._async_refresh(None)
        entity._last_push = 1.0

        with (
            patch(
                "custom_components.eink_dashboard.image.render_dashboard",
                return_value=b"changed-image",
            ),
            patch(
                "custom_components.eink_dashboard.image"
                ".async_get_clientsession",
                return_value=MagicMock(),
            ),
            patch(
                "custom_components.eink_dashboard.image.async_push_image",
                new_callable=AsyncMock,
            ) as mock_push,
            patch("custom_components.eink_dashboard.image.time") as mock_time,
        ):
            mock_time.monotonic.return_value = 30.0
            await entity._async_refresh(None)
            mock_push.assert_not_called()
            assert entity._last_push == 1.0

    async def test_push_skipped_when_image_blank(
        self, make_entity: Callable[..., Any]
    ) -> None:
        entity, _entry = make_entity(_WEBHOOK_OPTS)

        # Initial render (push skipped).
        await entity._async_refresh(None)

        blank_png = io.BytesIO()
        Image.new("L", (200, 100), 255).save(blank_png, "PNG")
        blank_bytes = blank_png.getvalue()

        with (
            patch(
                "custom_components.eink_dashboard.image.render_dashboard",
                return_value=blank_bytes,
            ),
            patch(
                "custom_components.eink_dashboard.image.async_push_image",
                new_callable=AsyncMock,
            ) as mock_push,
        ):
            await entity._async_refresh(None)
            mock_push.assert_not_called()
            assert entity._rendered == blank_bytes


def _picture(left: str = "black") -> bytes:
    """Return a two-tone, wide PNG with a transparent right half."""
    image = Image.new("RGBA", (40, 20))
    image.paste(left, (0, 0, 20, 20))
    stream = io.BytesIO()
    image.save(stream, "PNG")
    return stream.getvalue()


async def test_picture_widgets(hass: HomeAssistant, make_entity) -> None:
    """Render the image in both widgets and refresh it once per render."""
    # A 2:1 source fits centered in each square, with transparent margins.
    from homeassistant.components.image import Image as Source

    dashboard, _ = make_entity()
    hass.states.async_set("image.comic", "2026-12-01T10:00:00+00:00")
    widgets = [
        {"type": "entity", "attribute": "image", "x": 0},
        {"type": "tile", "state_content": "image", "x": 100},
    ]
    for widget in widgets:
        widget.update(entity="image.comic", y=0, w=100, h=100)
    with patch("homeassistant.components.image.async_get_image") as fetch:
        fetch.return_value = Source("image/png", _picture())
        await dashboard.async_request_refresh(widgets)
        rendered = _png_from_bytes(await dashboard.async_image()).convert("L")
        for x in (0, 100):
            assert rendered.getpixel((x + 25, 50)) == 0
            assert rendered.getpixel((x + 75, 50)) == 255
            assert rendered.getpixel((x + 25, 10)) == 255
        fetch.assert_awaited_once_with(hass, "image.comic")
        fetch.return_value = Source("image/png", _picture("white"))
        await dashboard.async_request_refresh()
        updated = _png_from_bytes(await dashboard.async_image()).convert("L")
        assert updated.getpixel((25, 50)) == 255
        assert fetch.await_count == 2


async def test_picture_source_selection(hass: HomeAssistant) -> None:
    """Skip dashboards, missing sources and ordinary text widgets."""
    # A dashboard reference must not trigger another image read.
    from custom_components.eink_dashboard.pictures import async_fetch_pictures

    entry = er.async_get(hass).async_get_or_create("image", DOMAIN, "screen")
    states = {
        source: {"state": "unknown", "attributes": {}}
        for source in (entry.entity_id, "image.private", "sensor.other")
    }
    states["image.offline"] = {"state": "unavailable"}
    widgets = [
        {"type": "entity", "attribute": "image", "entity": eid}
        for eid in (
            entry.entity_id,
            "image.missing",
            "image.offline",
            "sensor.other",
        )
    ]
    widgets.extend(
        [
            {"type": "tile", "entity": "image.private"},
            {"type": "entity", "entity": "image.private", "attribute": "name"},
        ]
    )
    with patch("homeassistant.components.image.async_get_image") as fetch:
        await async_fetch_pictures(hass, widgets, states)
        fetch.assert_not_awaited()


async def test_picture_failure_is_local(hass: HomeAssistant) -> None:
    """A broken source leaves its area transparent without hiding others."""
    # Do not embed malformed bytes, including arbitrary SVG from a provider.
    from homeassistant.components.image import Image as Source
    from homeassistant.exceptions import HomeAssistantError

    from custom_components.eink_dashboard.pictures import async_fetch_pictures
    from custom_components.eink_dashboard.svg_render import render_widget_svg

    states = {
        eid: {"state": "unknown"}
        for eid in ("image.error", "image.svg", "image.ok")
    }
    widgets = [
        {"type": "tile", "state_content": "image", "entity": eid}
        for eid in states
    ]

    async def get_image(hass, entity_id):
        """Return a different provider result for each widget."""
        if entity_id == "image.error":
            raise HomeAssistantError("missing")
        if entity_id == "image.svg":
            return Source("image/svg+xml", b"<svg/>")
        return Source("image/png", _picture())

    with patch("homeassistant.components.image.async_get_image", get_image):
        await async_fetch_pictures(hass, widgets, states)
    config = {"width": 100, "height": 100, "states": states}
    svgs = [render_widget_svg(widget, config) for widget in widgets]
    assert ["<image " in svg for svg in svgs] == [False, False, True]
