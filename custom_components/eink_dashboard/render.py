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

"""Dashboard rendering orchestrator and shared utility helpers.

Thin wrapper around the SVG pipeline in ``svg_render.py``.
``render_dashboard()`` rasterises each widget SVG individually,
pastes onto a canvas, and applies rotation plus e-ink
optimisation.  Shared helpers (``_load_font``,
``_compute_metrics``, ``_fmt_temp``, etc.) live here to avoid
circular imports — ``svg_render.py`` imports them lazily at call
time.
"""

from __future__ import annotations

import functools
import io
import logging
from dataclasses import dataclass
from datetime import date, datetime
from typing import TYPE_CHECKING, Any

from babel import UnknownLocaleError
from babel.dates import format_date
from PIL import Image, ImageFont

from .conditions import check_conditions
from .const import (
    DEFAULT_ROW_H,
    DEFAULT_USE_SYSTEM_FONTS,
    PADDING,
    CalendarDateLabel,
    DisplayConfig,
    FontWeight,
    NumberFormat,
    Widget,
)
from .fonts import font_path, pixel_font_size, text_font_family
from .optimize import optimize_for_eink
from .svg_render import (
    _SVG_RENDERERS,
    _svg_to_png,
    render_widget_svg,
)

if TYPE_CHECKING:
    from collections.abc import Mapping

    from .widget_config import WidgetBase

_LOGGER = logging.getLogger(__name__)


def _load_font(
    size: int,
    medium: bool = False,
    bold: bool = False,
    family: str | None = None,
) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    """Load a bundled font at the given size.

    Args:
        size: Font size in pixels (clamped to a minimum of 1).  Snapped
            to the TRMNL pixel grid when pixel fonts are active, so
            measurements match the size the SVG renders at.
        medium: When True, load Roboto or Inter Medium when available.
        bold: When True, load the selected font's bold weight. Takes
            precedence over ``medium``.
        family: Optional family override; otherwise the family that
            draws text at ``size`` in the current render context is used
            (Inter for TRMNL text above the large-text limit).

    Returns:
        A FreeTypeFont loaded from the TTF file, or the PIL built-in
        default font if the TTF is not found.
    """
    return _load_font_cached(
        max(1, round(pixel_font_size(size))),
        medium,
        bold,
        family or text_font_family(size),
    )


@functools.cache
def _load_font_cached(
    size: int, medium: bool, bold: bool, family: str
) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    """Load a font at the given size (unclamped, cached).

    Separated from _load_font so that size=0 and size=1 produce distinct
    cache entries instead of colliding after the clamp.
    """
    ttf_path = font_path(size, bold=bold, medium=medium, family=family)
    if ttf_path.exists():
        return ImageFont.truetype(str(ttf_path), size)
    return ImageFont.load_default(size)


# SVG ``font-weight`` value for each resolved FontWeight.  MEDIUM
# uses the numeric form and BOLD the keyword form to match the
# literals the widget templates have always emitted.
_FONT_WEIGHT_SVG: dict[FontWeight, str] = {
    FontWeight.REGULAR: "400",
    FontWeight.MEDIUM: "500",
    FontWeight.BOLD: "bold",
}


def _font_weight_svg(weight: FontWeight) -> str:
    """Return the SVG ``font-weight`` value for a resolved weight.

    Args:
        weight: Resolved font weight.

    Returns:
        ``"400"``, ``"500"``, or ``"bold"``.
    """
    return _FONT_WEIGHT_SVG[weight]


def _load_role_font(
    size: int, weight: FontWeight
) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    """Load the face matching a resolved size and weight.

    Every widget that measures text with PIL must use this rather
    than ``_load_font`` directly, so the measured advance width
    matches the face the SVG renders — otherwise right-aligned
    values, unit offsets, and width truncation drift.

    Args:
        size: Font size in pixels.
        weight: Resolved font weight.

    Returns:
        The selected family's face for ``weight``, or the PIL
        built-in default font when the TTF is unavailable.
    """
    return _load_font(
        size,
        medium=weight is FontWeight.MEDIUM,
        bold=weight is FontWeight.BOLD,
    )


def resolve_font(
    widget: WidgetBase,
    role: str,
    default_size: int,
    default_weight: FontWeight = FontWeight.REGULAR,
    *,
    scale: float = 1.0,
) -> tuple[int, FontWeight]:
    """Resolve one text role's font size and weight for a widget.

    Reads the optional ``fonts`` widget key — a mapping of role name
    to ``{"size": int, "weight": str}`` — and falls back to the
    widget's own derived defaults.  A role with no explicit ``size``
    is multiplied by ``scale`` (the display-level ``font_scale``);
    an explicit size is absolute and never scaled, so a role pinned
    to a pixel value stays put when the global scale changes.

    Args:
        widget: Widget config dict; may carry a ``fonts`` mapping.
        role: Role name, e.g. ``"value"``, ``"name"``, ``"unit"``.
        default_size: The widget's auto-derived pixel size for this
            role, used when the role has no explicit size.
        default_weight: The role's default weight, used when the
            role has no explicit weight.
        scale: Multiplier applied to ``default_size`` when the role
            has no explicit size.

    Returns:
        ``(size, weight)`` — the resolved pixel size (>= 1) and the
        resolved weight.  A missing or unrecognised ``weight`` falls
        back to ``default_weight``; a non-numeric ``size`` falls back
        to the scaled default.
    """
    fonts = widget.get("fonts")
    entry = fonts.get(role) if isinstance(fonts, dict) else None
    if not isinstance(entry, dict):
        entry = {}
    raw_size = entry.get("size")
    if raw_size is None:
        size = max(1, round(default_size * scale))
    else:
        try:
            size = max(1, int(float(raw_size)))
        except (TypeError, ValueError):
            size = max(1, round(default_size * scale))
    raw_weight = entry.get("weight")
    if raw_weight is None:
        weight = default_weight
    else:
        try:
            weight = FontWeight(str(raw_weight))
        except ValueError:
            weight = default_weight
    return size, weight


def _fmt_temp(
    value: str | float | int,
    number_format: str,
    language: str,
) -> str:
    """Format a temperature value, omitting the decimal when it is zero.

    Returns '--' for non-numeric values such as the HA unavailable
    sentinel '--'.

    Args:
        value: Numeric temperature as string, float, or int.
        number_format: NumberFormat value controlling the decimal
            separator.
        language: BCP 47 language code used when ``number_format``
            is ``"language"`` to infer the correct separator.

    Returns:
        Locale-formatted temperature string, or ``"--"`` for
        non-numeric input.
    """
    try:
        n = float(value)
    except (ValueError, TypeError):
        return "--"
    raw = str(int(n)) if n == int(n) else format(n, "f")
    return format_number(raw, number_format, language)


# Languages that use a comma as the decimal separator and a dot as
# the thousands separator (German/Spanish/Italian style: 1.234,56).
_DECIMAL_COMMA_LANGUAGES: frozenset[str] = frozenset(
    {
        "af",
        "bg",
        "da",
        "de",
        "el",
        "et",
        "eu",
        "hr",
        "hu",
        "id",
        "it",
        "ka",
        "lt",
        "lv",
        "mk",
        "ms",
        "nl",
        "pl",
        "pt",
        "ro",
        "sk",
        "sl",
        "sq",
        "sr",
        "tr",
        "uk",
    }
)

# Languages that use a comma as the decimal separator and a narrow
# non-breaking space (or regular space) as the thousands separator
# (French/Swedish/Czech style: 1 234,56).
_SPACE_COMMA_LANGUAGES: frozenset[str] = frozenset(
    {
        "ar",
        "az",
        "be",
        "bs",
        "cs",
        "fi",
        "fr",
        "hy",
        "kk",
        "ky",
        "mn",
        "nb",
        "nn",
        "ru",
        "sv",
        "tg",
        "tk",
        "uz",
    }
)


def resolve_number_format(number_format: str, language: str) -> str:
    """Resolve ``"language"`` to a concrete NumberFormat value.

    When ``number_format`` is anything other than ``"language"`` or
    ``"system"``, it is returned unchanged.  ``"system"`` is treated
    as ``"comma_decimal"`` (dot decimal, comma thousands) because the
    server has no browser locale.

    Args:
        number_format: A :class:`~const.NumberFormat` string value.
        language: BCP 47 language code (e.g. ``"de"``, ``"fr"``).
            Only the primary subtag is used for lookup.

    Returns:
        A concrete :class:`~const.NumberFormat` value, never
        ``"language"`` or ``"system"``.
    """
    if number_format in (NumberFormat.SYSTEM, NumberFormat.COMMA_DECIMAL):
        return NumberFormat.COMMA_DECIMAL
    if number_format != NumberFormat.LANGUAGE:
        return number_format
    # Resolve "language" using the primary language subtag.
    lang = language.split("-")[0].lower()
    if lang in _SPACE_COMMA_LANGUAGES:
        return NumberFormat.SPACE_COMMA
    if lang in _DECIMAL_COMMA_LANGUAGES:
        return NumberFormat.DECIMAL_COMMA
    return NumberFormat.COMMA_DECIMAL


def format_number(
    value: str,
    number_format: str,
    language: str,
    precision: int | None = None,
) -> str:
    """Format a numeric string according to the given locale settings.

    Non-numeric strings (e.g. ``"on"``, ``"off"``, ``"unavailable"``,
    ``"--"``) are returned unchanged.  When ``precision`` is not
    given, the number of decimal places present in ``value`` is
    preserved, capped at 1, so that ``"8.41"`` becomes one decimal
    place and ``"22"`` stays an integer.

    Thousands grouping is applied for values ≥ 1000, matching HA's
    ``Intl.NumberFormat`` behaviour.

    Args:
        value: Numeric string from HA state or a formatted number.
        number_format: A :class:`~const.NumberFormat` string value.
        language: BCP 47 language code used when ``number_format``
            is ``"language"``.
        precision: Exact number of decimal places to show. When
            ``None``, falls back to the default capped-at-1 rule.
            Negative values are clamped to 0.

    Returns:
        Locale-formatted string, or ``value`` unchanged if not
        numeric.
    """
    try:
        num = float(value)
    except (ValueError, TypeError):
        return value

    if precision is not None:
        decimal_places = max(precision, 0)
    else:
        # Cap at 1 decimal place — e-ink displays are small and extra
        # precision is noise.  Raw HA state strings can have many
        # trailing digits (e.g. "15.600000") that should not be shown.
        decimal_places = min(
            len(value.split(".")[1]) if "." in value else 0,
            1,
        )

    # Round via Python's float formatter so carry (e.g. 9.9995 → 10)
    # is handled correctly, then split on "." for grouping.
    formatted = f"{num:.{decimal_places}f}"
    if "." in formatted:
        int_str_raw, frac_digits = formatted.split(".")
    else:
        int_str_raw, frac_digits = formatted, ""

    resolved = resolve_number_format(number_format, language)

    # Thousands grouping separator per resolved format.
    if resolved == NumberFormat.DECIMAL_COMMA:
        thousands_sep = "."
    elif resolved == NumberFormat.SPACE_COMMA:
        # Narrow non-breaking space (U+202F) as HA frontend uses.
        thousands_sep = " "
    elif resolved == NumberFormat.QUOTE_DECIMAL:
        thousands_sep = "'"
    else:
        # COMMA_DECIMAL, NONE
        thousands_sep = "," if resolved != NumberFormat.NONE else ""

    # Apply thousands grouping to the integer part.
    neg = num < 0
    abs_int = abs(int(int_str_raw))
    if thousands_sep and abs_int >= 1000:
        groups: list[str] = []
        while abs_int >= 1000:
            groups.append(f"{abs_int % 1000:03d}")
            abs_int //= 1000
        groups.append(str(abs_int))
        int_str = thousands_sep.join(reversed(groups))
    else:
        int_str = str(abs_int)

    if neg:
        int_str = "-" + int_str

    # Decimal separator.
    if resolved in (
        NumberFormat.DECIMAL_COMMA,
        NumberFormat.SPACE_COMMA,
    ):
        decimal_sep = ","
    else:
        decimal_sep = "."

    return (int_str + decimal_sep + frac_digits) if frac_digits else int_str


_SENSOR_DEVICE_CLASS_ICONS: dict[str, str] = {
    "temperature": "thermometer",
    "humidity": "water-percent",
    "pressure": "gauge",
    "battery": "battery",
    "power": "flash",
    "energy": "lightning-bolt",
    "gas": "fire",
    "illuminance": "brightness-5",
    "moisture": "water-alert",
    "apparent_power": "flash-auto",
    "aqi": "air-filter",
    "carbon_dioxide": "molecule-co2",
    "carbon_monoxide": "molecule-co",
    "current": "current-ac",
    "data_size": "database",
    "distance": "ruler",
    "duration": "timer-outline",
    "frequency": "sine-wave",
    "irradiance": "sun-wireless",
    "monetary": "currency-usd",
    "nitrogen_dioxide": "smog",
    "ozone": "weather-dust",
    "ph": "ph",
    "pm25": "blur",
    "signal_strength": "signal",
    "speed": "speedometer",
    "voltage": "flash",
    "volume": "cup-water",
    "water": "water",
    "weight": "weight",
    "wind_speed": "weather-windy",
}

# (off_icon, on_icon) — index 0 = normal/closed, index 1 = active/open
_BINARY_SENSOR_DEVICE_CLASS_ICONS: dict[str, tuple[str, str]] = {
    "door": ("door-closed", "door-open"),
    "window": (
        "window-closed-variant",
        "window-open-variant",
    ),
    "garage_door": ("garage", "garage-open"),
    "lock": ("lock", "lock-open"),
    "motion": ("motion-sensor-off", "motion-sensor"),
    "smoke": (
        "smoke-detector-variant",
        "smoke-detector-variant-alert",
    ),
    "battery": ("battery", "battery-alert"),
    "battery_charging": ("battery-charging", "battery-charging"),
    "cold": ("thermometer", "snowflake"),
    "connectivity": ("wifi-off", "wifi"),
    "heat": ("thermometer", "fire-alert"),
    "light": ("brightness-5", "brightness-7"),
    "occupancy": ("home-outline", "home-account"),
    "opening": ("square-outline", "square"),
    "plug": ("power-plug-off", "power-plug"),
    "presence": ("account-outline", "account"),
    "problem": ("check-circle", "alert-circle"),
    "running": ("stop-circle", "play-circle"),
    "safety": ("shield-check", "shield-alert"),
    "sound": ("volume-off", "volume-high"),
    "tamper": ("shield-check", "shield-alert"),
    "update": ("package", "package-up"),
    "vibration": ("crop-portrait", "vibrate"),
    "washing_machine": (
        "washing-machine",
        "washing-machine-alert",
    ),
    "dishwasher": ("dishwasher", "dishwasher-alert"),
}


def _device_class_icon(
    attrs: Mapping[str, Any],
    state: str,
    domain: str = "",
) -> str | None:
    """Resolve an MDI icon name from device_class, state, and domain.

    For binary sensor entities (``domain == "binary_sensor"``), looks
    up the device_class in the binary sensor mapping and returns the
    state-appropriate icon from the (off_icon, on_icon) pair.  If the
    device_class is not in the binary map, returns ``None`` (callers
    fall back to the first-letter label).  For all other domains,
    returns the single icon mapped to the device_class in the sensor
    mapping.

    Args:
        attrs: Entity attributes dict, expected to contain
            "device_class".
        state: Entity state string (e.g. "on", "off", "22.1").
        domain: HA entity domain (e.g. "binary_sensor", "sensor").
            Only "binary_sensor" triggers the binary icon map;
            all other values use the sensor map.

    Returns:
        MDI icon name without the "mdi:" prefix (e.g. "door-open",
        "thermometer"), or None when no mapping exists.
    """
    dc = attrs.get("device_class", "")
    if domain == "binary_sensor":
        pair = _BINARY_SENSOR_DEVICE_CLASS_ICONS.get(dc)
        if pair is not None:
            return pair[1] if state == "on" else pair[0]
        return None
    return _SENSOR_DEVICE_CLASS_ICONS.get(dc)


@dataclass(frozen=True, slots=True)
class WidgetMetrics:
    """Proportional layout dimensions derived from a widget's row height.

    All fields are pixel values computed as fixed ratios of the row height,
    with minimum clamps on fields that would become illegible at small sizes.

    Attributes:
        border: Stroke width for card outlines.
        padding: Inner padding between card edge and content.
        radius: Corner radius for rounded card rectangles.
        icon_dia: Diameter of circular status/category icons.
        icon_inner: Side length of the icon glyph inside a circle.
        font_letter: Font size for single-letter fallback inside icon
            circles.
        font_primary: Font size for main labels and values.
        font_secondary: Font size for secondary text (dates, units).
        divider: Thickness of horizontal divider lines between rows.
        inner_gap: Horizontal gap between icon and adjacent text.
        left_bar: Width of the vertical accent bar on card left edges.
    """

    border: int
    padding: int
    radius: int
    icon_dia: int
    icon_inner: int
    font_letter: int
    font_primary: int
    font_secondary: int
    divider: int
    inner_gap: int
    left_bar: int


def _compute_metrics(row_h: int) -> WidgetMetrics:
    """Compute proportional widget dimensions from a row height.

    Args:
        row_h: Height of a single row in pixels. All layout dimensions
            are derived as fixed ratios of this value.

    Returns:
        A WidgetMetrics instance with all derived pixel sizes.  See
        WidgetMetrics for field descriptions.
    """
    icon_dia = round(row_h * 0.64)
    return WidgetMetrics(
        border=max(2, round(row_h * 0.04)),
        padding=round(row_h * 0.21),
        radius=round(row_h * 0.21),
        icon_dia=icon_dia,
        # Floor division matches the Jinja template formula so that
        # both sides agree when `m_icon_inner` is passed to `card_row`.
        icon_inner=icon_dia * 60 // 100,
        font_letter=icon_dia * 5 // 10,
        font_primary=max(10, round(row_h * 0.32)),
        font_secondary=max(10, round(row_h * 0.25)),
        divider=max(2, round(row_h * 0.07)),
        inner_gap=round(row_h * 0.21),
        left_bar=max(2, round(row_h * 0.07)),
    )


DEFAULT_METRICS: WidgetMetrics = _compute_metrics(DEFAULT_ROW_H)


def _left_bar_width(m: WidgetMetrics, display_levels: int) -> int:
    """Return the rendered width of a left_bar card decoration.

    On 2-level displays (TRMNL) the bar is tripled so the
    dithered dot pattern reads clearly as a solid stripe.

    Args:
        m: Proportional metrics from ``_compute_metrics``.
        display_levels: Quantisation level count from the
            display config.

    Returns:
        Bar width in pixels.
    """
    if display_levels <= 2:
        return max(10, m.left_bar * 3)
    return m.left_bar


def _babel_format_date(d: date, fmt: str, language: str) -> str:
    """Format a date with babel, falling back gracefully on bad locales.

    Tries *language* verbatim first, then just its primary subtag
    (e.g. ``"de"`` from ``"de-XX"``) if that differs, then finally
    English.  Both ``UnknownLocaleError`` (a well-formed tag with no
    CLDR data) and ``ValueError`` (a malformed tag, e.g. ``"123"``)
    are treated as "try the next fallback" rather than propagating.

    Args:
        d: Date to format.
        fmt: Babel format pattern (e.g. ``"EEE"``, ``"MMM"``).
        language: BCP 47 language code (e.g. ``"de"``, ``"fr-CA"``).

    Returns:
        The formatted date string, using the closest locale babel
        could resolve.
    """
    try:
        return format_date(d, format=fmt, locale=language.replace("-", "_"))
    except (UnknownLocaleError, ValueError):
        pass
    primary = language.split("-")[0]
    if primary != language:
        try:
            return format_date(d, format=fmt, locale=primary)
        except (UnknownLocaleError, ValueError):
            pass
    return format_date(d, format=fmt, locale="en")


def _weekday_abbrev(d: date, language: str) -> str:
    """Return a locale-appropriate abbreviated weekday name.

    Uses babel's CLDR data so that weather forecast and calendar
    day labels follow the display language instead of always
    being English (see issue #75).  BCP 47 hyphens are converted
    to babel's underscore-separated locale identifiers.

    Args:
        d: Date whose weekday to format.
        language: BCP 47 language code (e.g. ``"de"``, ``"fr-CA"``).

    Returns:
        Abbreviated weekday name (e.g. ``"Sat"``, ``"Sa."``), or
        the English abbreviation if *language* is not a locale
        babel recognises.
    """
    return _babel_format_date(d, "EEE", language)


def _month_abbrev(d: date, language: str) -> str:
    """Return a locale-appropriate abbreviated month name.

    Args:
        d: Date whose month to format.
        language: BCP 47 language code (e.g. ``"de"``, ``"fr-CA"``).

    Returns:
        Abbreviated month name (e.g. ``"Jun"``, ``"Mai"``), or the
        English abbreviation if *language* is not a locale babel
        recognises.
    """
    return _babel_format_date(d, "MMM", language)


_PROBLEM_DEVICE_CLASSES = {
    "door",
    "window",
    "garage_door",
    "opening",
    "moisture",
    "smoke",
    "problem",
    "safety",
    "tamper",
    "vibration",
}


def _get_today() -> date:
    """Return today's date.

    Thin wrapper around ``date.today()`` so the SVG context builder
    can call this function and tests can patch
    ``custom_components.eink_dashboard.render.date`` to control
    the return value via this scope.

    Returns:
        Today's date as a ``datetime.date`` instance.
    """
    return date.today()


def _parse_days_until(raw: str, today: date) -> int | None:
    """Parse a date string into the number of days from *today*.

    Tries two formats in order: first as an ISO date or datetime
    string (only the first 10 characters — ``YYYY-MM-DD`` — are
    parsed, so full datetime strings like ``"2026-05-03T10:00:00"``
    are accepted), then as a plain integer string (e.g. ``"3"``).
    Returns ``None`` when neither format matches.

    Args:
        raw: Date string from the entity attribute value.
        today: Reference date used to compute the day delta.

    Returns:
        Number of days from *today* to the target date (positive =
        future, negative = past), or ``None`` if *raw* cannot be
        parsed as either an ISO date or an integer.
    """
    try:
        # Slice to 10 chars to handle full ISO datetime strings
        # like "2026-05-03T10:00:00" — mirrors TypeScript's
        # raw.slice(0, 10) in parseDaysUntil().
        target = date.fromisoformat(raw[:10])
        return (target - today).days
    except ValueError:
        pass
    try:
        return int(raw)
    except (ValueError, TypeError):
        return None


# Curated "today"/"tomorrow"/"in {n} days" translations, limited to
# languages where the phrasing is a grammatically simple, invariant
# substitution.  Languages with complex plural/case rules for
# numbers (e.g. Slavic, Baltic, Arabic) are intentionally omitted
# rather than risk shipping incorrect grammar; they fall back to
# English via _relative_day_phrases().
_RELATIVE_DAY_PHRASES: dict[str, tuple[str, str, str]] = {
    "en": ("today", "tomorrow", "in {n} days"),
    "de": ("heute", "morgen", "in {n} Tagen"),
    "fr": ("aujourd'hui", "demain", "dans {n} jours"),
    "es": ("hoy", "mañana", "en {n} días"),
    "it": ("oggi", "domani", "tra {n} giorni"),
    "nl": ("vandaag", "morgen", "over {n} dagen"),
    "pt": ("hoje", "amanhã", "em {n} dias"),
    "da": ("i dag", "i morgen", "om {n} dage"),
    "sv": ("idag", "imorgon", "om {n} dagar"),
    "nb": ("i dag", "i morgen", "om {n} dager"),
}


def _relative_day_phrases(language: str) -> tuple[str, str, str]:
    """Look up the (today, tomorrow, in-N-days) phrases for a language.

    Args:
        language: BCP 47 language code (e.g. ``"de"``, ``"fr-CA"``).
            Only the primary subtag is used for lookup.

    Returns:
        A ``(today, tomorrow, in_n_days_template)`` tuple, where
        ``in_n_days_template`` contains a ``{n}`` placeholder.
        Falls back to the English tuple when *language* has no
        curated translation.
    """
    lang = language.split("-")[0].lower()
    return _RELATIVE_DAY_PHRASES.get(lang, _RELATIVE_DAY_PHRASES["en"])


def _format_relative_date(
    days: int | None, raw: str, language: str = "en"
) -> str:
    """Format a day offset as a human-readable relative label.

    Converts a numeric day offset into the friendly string shown as
    the right-aligned date value in waste schedule rows.  When
    *days* is ``None`` or negative (past dates), *raw* is returned
    verbatim so the original attribute string is visible rather than
    silently blank.

    Args:
        days: Day offset from today (0 = today, 1 = tomorrow,
            positive = future).  ``None`` or negative values pass
            through to *raw*.
        raw: Original attribute value string, returned unchanged
            when *days* cannot be formatted as a relative label.
        language: BCP 47 language code used to translate the
            phrase (see ``_RELATIVE_DAY_PHRASES``).  Defaults to
            English.

    Returns:
        ``"today"``, ``"tomorrow"``, ``"in N days"`` (or their
        translation) for non-negative offsets, or *raw* unchanged
        for ``None`` / negative *days*.
    """
    if days is None or days < 0:
        return raw
    today_phrase, tomorrow_phrase, in_n_days = _relative_day_phrases(language)
    if days == 0:
        return today_phrase
    if days == 1:
        return tomorrow_phrase
    return in_n_days.format(n=days)


def _parse_calendar_dt(
    raw: str,
) -> tuple[date, tuple[int, int] | None]:
    """Parse a calendar event datetime string into date and time parts.

    Handles the two formats returned by HA's ``calendar.get_events``
    service: a date-only string (``YYYY-MM-DD``) for all-day events
    and an ISO 8601 datetime string for timed events.  Any timezone
    offset is stripped so the returned time reflects the local
    wall-clock value as HA presents it to the owner's browser.

    Args:
        raw: Date string (``"YYYY-MM-DD"``) or ISO 8601 datetime
            (``"YYYY-MM-DDTHH:MM:SS"`` or with a timezone offset).

    Returns:
        ``(event_date, (hour, minute))`` for timed events, or
        ``(event_date, None)`` for all-day events.  Falls back to
        today's date on any parse error.
    """
    sep = "T" if "T" in raw else (" " if " " in raw else "")
    if sep:
        date_part, time_part = raw.split(sep, 1)
        # Take only "HH:MM" — drops seconds and any TZ offset.
        time_clean = time_part[:5]
        try:
            event_date = date.fromisoformat(date_part[:10])
            hour = int(time_clean[:2])
            minute = int(time_clean[3:5])
            return event_date, (hour, minute)
        except (ValueError, IndexError):
            pass
    try:
        return date.fromisoformat(raw[:10]), None
    except ValueError:
        return date.today(), None


def _format_calendar_label(
    start: str,
    all_day: bool,
    today: date,
    time_format: str = "24",
    language: str = "en",
    date_label: CalendarDateLabel = CalendarDateLabel.DAY_TIME,
) -> str:
    """Format a calendar event start time as a right-aligned label.

    Produces a short human-readable string for the value column in a
    calendar widget row.  The day part uses relative labels (Today,
    Tomorrow) for events close to today and an abbreviated month+day
    for events further away.  The time part is appended for timed
    events (i.e. not all-day) according to ``time_format``.

    Args:
        start: Event start string as returned by
            ``calendar.get_events`` (``"YYYY-MM-DD"`` for all-day
            or ISO 8601 datetime for timed events).
        all_day: When ``True``, the time part is always omitted.
        today: Reference date used to compute relative labels.
        time_format: ``"24"`` for 24-hour clock (e.g. ``"14:00"``),
            ``"12"`` for 12-hour with AM/PM (e.g. ``"2:00 PM"``).
        language: BCP 47 language code used to translate the
            relative label and localize the weekday/month
            abbreviations. Defaults to English.
        date_label: Which parts to show.  ``DAY_TIME`` (default)
            shows the day and, for timed events, the time;
            ``TIME`` shows only the time (all-day events keep
            their day label); ``DAY`` shows only the day.

    Returns:
        A label such as ``"Today"``, ``"Today 14:00"``,
        ``"Tomorrow"``, ``"Mon 09:30"``, ``"Jun 16"``, or, with
        ``date_label=TIME``, ``"14:00"``.
    """
    event_date, hm = _parse_calendar_dt(start)
    delta = (event_date - today).days
    today_phrase, tomorrow_phrase, _ = _relative_day_phrases(language)
    if delta == 0:
        day_label = today_phrase[:1].upper() + today_phrase[1:]
    elif delta == 1:
        day_label = tomorrow_phrase[:1].upper() + tomorrow_phrase[1:]
    elif 2 <= delta < 7:
        day_label = _weekday_abbrev(event_date, language)
    else:
        month = _month_abbrev(event_date, language)
        day_label = f"{month} {event_date.day}"

    if all_day or hm is None or date_label == CalendarDateLabel.DAY:
        return day_label

    hour, minute = hm
    if time_format == "12":
        ampm = "AM" if hour < 12 else "PM"
        h12 = hour % 12 or 12
        time_label = f"{h12}:{minute:02d} {ampm}"
    else:
        time_label = f"{hour}:{minute:02d}"
    if date_label == CalendarDateLabel.TIME:
        return time_label
    return f"{day_label} {time_label}"


def _is_event_now(start: str, end: str, now: datetime) -> bool:
    """Return True when a calendar event is currently in progress.

    For all-day events the comparison is date-only (the event is
    current when today falls within ``[start_date, end_date)``).
    For timed events both boundaries are reconstructed as naive
    ``datetime`` objects after stripping any timezone offset, so
    that local wall-clock time is used throughout.

    Args:
        start: Event start string (``"YYYY-MM-DD"`` or ISO 8601
            datetime).
        end: Event end string in the same format as ``start``.
        now: Current local date and time (timezone-naive).

    Returns:
        ``True`` when ``now`` falls within ``[start, end)``.
    """
    start_date, start_hm = _parse_calendar_dt(start)
    end_date, end_hm = _parse_calendar_dt(end)

    if start_hm is None or end_hm is None:
        # All-day: current when today is in [start_date, end_date).
        return start_date <= now.date() < end_date

    start_naive = datetime(
        start_date.year,
        start_date.month,
        start_date.day,
        start_hm[0],
        start_hm[1],
    )
    end_naive = datetime(
        end_date.year,
        end_date.month,
        end_date.day,
        end_hm[0],
        end_hm[1],
    )
    # Strip tz info if caller accidentally passed an aware datetime.
    now_naive = now.replace(tzinfo=None)
    return start_naive <= now_naive < end_naive


def render_dashboard(
    widget_list: list[Widget],
    config: DisplayConfig,
) -> bytes:
    """Render widgets to PNG bytes for e-ink display.

    Rasterises each widget SVG individually at its intrinsic size,
    pastes the results onto a white canvas, then applies rotation
    and e-ink optimisation.  Per-widget rasterisation is ~3x faster
    than composing one large SVG because resvg's cost scales with
    document complexity and pixmap area.

    Args:
        widget_list: Widget configuration dicts.  Each must have a
            ``"type"`` key matching a registered SVG renderer.
        config: Display config with ``width``, ``height``, ``rotation``,
            entity ``states``, and optionally ``font_dir`` (a directory
            of extra font files for resvg to fall back to) and
            ``use_system_fonts`` (also load fonts installed on the
            host).  Defaults to 600×800 if dimensions are absent.

    Returns:
        PNG image bytes ready for delivery to the e-ink display.
    """
    config = {"width": 600, "height": 800, **config}
    w = config["width"]
    h = config["height"]

    font_dir = config.get("font_dir")
    extra_font_dirs = [font_dir] if font_dir else None
    use_system_fonts = config.get("use_system_fonts", DEFAULT_USE_SYSTEM_FONTS)

    # Use an RGB canvas for color e-ink displays so per-widget SVGs
    # are composited in full colour before colour dithering.
    color_scheme = config.get("color_scheme")
    canvas_mode = "RGB" if color_scheme else "L"
    canvas_fill: int | tuple[int, int, int] = (
        (255, 255, 255) if color_scheme else 255
    )
    img = Image.new(canvas_mode, (w, h), canvas_fill)

    for widget in widget_list:
        widget_type = widget.get("type")
        if widget_type is None:
            _LOGGER.warning(
                "render_dashboard: widget has no type: %r",
                widget,
            )
            continue
        if widget_type not in _SVG_RENDERERS:
            _LOGGER.warning(
                "render_dashboard: unknown widget type %r, skipping",
                widget_type,
            )
            continue
        visibility = widget.get("visibility")
        # Both None (absent) and [] (empty) mean "always visible".
        if visibility:
            states = config.get("states", {})
            if not check_conditions(visibility, states):
                _LOGGER.debug(
                    "render_dashboard: visibility conditions not"
                    " met for widget type=%s, skipping",
                    widget_type,
                )
                continue
        wx = widget.get("x", PADDING)
        wy = widget.get("y", 0)
        _LOGGER.debug(
            "render_dashboard: SVG rendering type=%s at (%d,%d)",
            widget_type,
            wx,
            wy,
        )
        svg = render_widget_svg(widget, config)
        png = _svg_to_png(
            svg,
            extra_font_dirs=extra_font_dirs,
            use_system_fonts=use_system_fonts,
        )
        wimg = Image.open(io.BytesIO(png))
        # Use alpha channel as mask so transparent widget areas
        # do not overwrite the canvas or previously-rendered
        # widgets underneath.
        if wimg.mode == "RGBA":
            mask = wimg.getchannel("A")
        else:
            mask = None
            _LOGGER.warning(
                "expected RGBA from resvg, got %s — pasting opaquely",
                wimg.mode,
            )
        img.paste(wimg.convert(canvas_mode), (wx, wy), mask)

    extrema = img.convert("L").getextrema()
    _LOGGER.debug(
        "render_dashboard: pre-optimize pixel range min=%d max=%d",
        extrema[0],
        extrema[1],
    )

    rotation = config.get("rotation", 0)
    if rotation:
        img = img.rotate(rotation, expand=True)

    img = optimize_for_eink(img, config)

    _LOGGER.debug(
        "render_dashboard: post-optimize mode=%s size=%s",
        img.mode,
        img.size,
    )

    buf = io.BytesIO()
    img.save(buf, "PNG")
    return buf.getvalue()
