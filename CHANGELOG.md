# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- **Upside-down orientations**: *Portrait (upside down)* and
  *Landscape (upside down)* turn the image a further 180 degrees, for
  a device mounted the other way round (e.g. so its cable leaves from
  the other side). The canvas size, and so the layout, is unchanged.
- **Calendar widget event label**: a new *Event label* option
  (`date_label`) shows the day and time (default, "Today 14:30"), the
  time only ("14:30") or the day only ("Today"). Time only suits a
  widget that lists a single day under a heading that already names
  it, and leaves more room for the event names.

## [0.10.0] - 2026-12-04

### Added

- **Week Calendar widget**: weekly grid of the current week's events
  from one or more calendar entities. Overlapping events share a
  column, all-day events span a strip under the day headers, and
  events outside the visible hours are stacked as chips. Short
  widgets switch to an agenda layout, and hidden events are shown
  as a "+N" marker.
- **Attribute-based visibility conditions**: `visibility` conditions
  can now check entity attributes.
- **Graph widget**: the title can differ from the first series name.

### Changed

- **Requires Home Assistant 2026.12.0** and `epaper-dithering`
  7.0.1 or newer, matching the version pinned by Home Assistant's
  OpenDisplay integration. Older Home Assistant releases pin
  `epaper-dithering` 6.x, which this version no longer supports.
- Output with a measured palette now has a white background instead
  of the measured paper gray, and pure black text stays solid.

### Fixed

- The integration no longer fails to set up on Home Assistant 2026.12
  with "cannot import name 'BWRY_3_97'".
- Visibility conditions built in the Lovelace editor no longer keep
  the widget hidden regardless of the entity state (#146).
- A cleared name override on the Entity, Tile, and Gauge widgets
  falls back to the entity's friendly name instead of rendering an
  empty label (#110).
- Weather widget shows the precipitation probability when the
  provider reports no precipitation amount.
- Device Battery icon outline is drawn as one solid pixel instead of
  two faint columns (#153).
- Position and size fields in the editor accept any whole pixel
  value, so widgets can reach the edge of displays whose size is not
  a multiple of 8.
- Calendar widgets fetch calendars concurrently, and a failing
  calendar is logged as a warning.

## [0.9.0] - 2026-10-29

### Added

- **Font overrides**: every text widget lets you set the size and
  weight (regular, medium, bold) of its text parts in the widget
  editor.
- **Sharp text on low-resolution displays**: TRMNL displays now use a
  bundled pixel font. Larger text falls back to Inter. See the new
  guide for sharp text on low-resolution displays.
- **"Black text"** and **"Black dividers"** display options.
- **Dither options "None" and "Black and white"**.
- **Custom display resolution** can now be edited in Device settings.
- **Decimal precision**: values follow the precision configured in
  Home Assistant, with an explicit override.
- **List widgets**: row height, hide icon, and divider width options.
- **Graph widget**: configurable axis ticks, tick marks, grid lines,
  and units.
- **Meteogram widget**: day label format and line appearance options.

### Changed

- The `bold_value` option is replaced by font overrides. Existing
  configs are migrated automatically.
- The fallback font for large text on TRMNL displays is now Inter.

### Fixed

- Graph and Meteogram times now use Home Assistant's time zone.
- Graph legend and extrema no longer overlap the x-axis labels, and
  Meteogram grid labels no longer overdraw the plot.
- Meteogram temperature curve is drawn black on 2-level displays.
- Long text in list rows is truncated instead of overlapping the
  value.
- Calendar events are sorted by start time.
- Saving a dashboard layout with certain widget options no longer
  fails.
- Card and editor updates are loaded after an upgrade without a
  manual cache refresh.
- The widget list in the card editor is no longer clipped.

## [0.8.0] - 2026-09-30

### Added

- **Meteogram widget**: hourly temperature curve over a weather
  entity's forecast, colored by a continuous temperature gradient,
  with condition icons, dashed day-boundary markers, an optional
  cloud-coverage band, hour-axis ticks, and optional precipitation
  bars labeled with their amount.
- **`mode`** option on the Weather widget: `"full"` (default),
  `"current"`, or `"forecast"`, to show only current conditions or
  only the forecast strip. Current mode also adds a feels-like
  temperature line, a locale-aware date, and a today min/max
  gradient bar.

### Changed

- `widgets/graph.py` split into a `widgets/graph/` package
  (`colors.py`, `data.py`, `geometry.py`, `series.py`, `context.py`)
  so the Graph and Meteogram widgets can share path-smoothing,
  Y-bounds, and gradient logic instead of duplicating it.

### Fixed

- Weather current-mode min/max bar and the meteogram temperature
  curve now fall back to grayscale on displays without a configured
  color scheme, instead of showing a raw color gradient in the
  Lovelace editor preview.

## [0.7.0] - 2026-08-08

### Added

- **`invert_condition`** option on the Tile and Entity widgets: a
  list of Lovelace condition dicts, same format as `visibility`.
  When the conditions are met the widget renders inverted (solid
  black card, white text/icon) as an e-ink "needs attention" signal.
- **`font_dir`** and **`use_system_fonts`** display settings: use a
  directory of custom font files, or resvg's own system font
  fallback, to render scripts the bundled Roboto font doesn't cover
  (e.g. Hebrew, Arabic, CJK).
- **Localized forecast/calendar day labels**: weekday, month, and
  relative-date ("today"/"tomorrow"/"in N days") labels in the
  Weather forecast and Waste Schedule/Calendar widgets now follow
  the display's configured language instead of always English.
- **Graph widget**: `start_time` to anchor the window to a fixed
  time of day, `state_font_size` to control header text size,
  `show_legend` to hide the per-entity legend independently, and
  `secondary_upper_bound`/`secondary_lower_bound` to pin the
  secondary Y-axis range. Multi-entity headers now show every
  entity's state instead of only the first.
- **`heading_align`** option on the Heading widget to right-align
  the title.
- **Config flow**: the "Copy dashboard YAML" export now isolates
  oversized displays into their own full-width Lovelace section
  instead of squeezing them into a row with much smaller displays.

### Changed

- **Entity widget redesigned**: icon now sits on the left with the
  value/unit as the primary black text and a repositionable,
  alignable gray name, matching the Tile widget's visual priority.
- **`display_levels`** (renamed from `grayscale_levels`; existing
  configs are migrated automatically) now affects widget rendering
  independent of e-ink optimization, and moved out of the collapsed
  "Advanced" section to a top-level Display Settings field.

### Fixed

- **Seeed reTerminal E1003** device preset now declares its correct
  native landscape orientation, fixing a spurious 90° rotation that
  produced a portrait PNG for the default landscape setup. Existing
  dashboards are fixed automatically on upgrade via a config entry
  migration; no manual reconfiguration is needed.
- Entity icons defined via `icons.json` (e.g. the `moon`
  integration's state-dependent icons) are now resolved instead of
  falling back to a plain letter.
- Graph widget legend: a name override on the primary entity is no
  longer dropped, and long names are truncated instead of
  overlapping adjacent entries.

## [0.6.0] - 2026-07-07

### Added

- **Color e-ink palette support**: displays with a `color_scheme`
  configured (BWR, BWY, BWRY, BWGBRY) are now rendered and dithered in
  RGB instead of grayscale.
- **Seeed reTerminal E1002** device preset (800×480, Spectra 6-color /
  BWGBRY).
- **`dither_algorithm`** display setting: choose between
  Floyd-Steinberg, Atkinson, Stucki, and Burkes dithering, powered by
  the new `epaper-dithering` library (replaces Pillow's built-in
  Floyd-Steinberg quantization).
- **`measured_palette`** display setting: use a photographically
  calibrated color/gray palette from `epaper-dithering` instead of the
  idealized default.
- **`exposure`** and **`saturation`** display settings, replacing
  `sharpness` and `contrast` as pre-dithering image adjustments.
- **`hide_name`** option on the Entity and Sensor widgets to show only
  the value with no name label.
- **`bold_value`** option on the Entity, Sensor, Entities, Tile,
  Gauge, Graph, Device Battery, Waste Schedule, and Calendar widgets.
- **Attribute-based data source** for the Graph widget: plot a
  time-series list from an entity attribute (e.g. solar production or
  price forecasts) instead of only recorder state history.

### Changed

- Display settings: `grayscale_levels`, and the new `exposure` /
  `saturation` sliders are now grouped under a collapsed "Advanced"
  section in the config flow.
- Entity, Sensor, and Entities widgets: the state value is now the
  dominant, black, bold-weight element and the name/label is smaller
  and gray, matching at-a-glance e-ink dashboard priorities.
- Tile, Waste Schedule, and Calendar widgets: values render in solid
  black and names in gray (previously the reverse).

### Fixed

- Seeed reTerminal E1001/E1003 presets no longer double-dither:
  `optimize` defaults to off for these devices since HA Core's
  OpenDisplay integration already dithers before sending over BLE; the
  Display Settings UI now explains why the toggle is disabled.
- Graph widget history fetches now go through the recorder's own
  executor, eliminating repeated "detected blocking call" warnings
  from Home Assistant.

### Removed

- `sharpness` and `contrast` display settings, superseded by
  `exposure` and `saturation` (existing configs are migrated
  automatically).

## [0.5.0] - 2026-06-30

### Added

- **Graph widget**: time-series line chart for one or more numeric entities,
  with configurable `hours_to_show`, `smoothing`, axis labels, grid lines,
  `group_by` aggregation, `extrema` markers, `min_bound_range`, and
  multi-entity overlay support.
- **Bar chart mode** for the Graph widget (`chart_type: "bar"`).
- **Color threshold styling** for the Graph widget: segments change color
  based on configurable value thresholds.
- **Gauge widget**: arc-style gauge for a single numeric entity with
  configurable `min`, `max`, and optional color thresholds.
- **Frame widget**: decorative card with rounded corners for visual grouping,
  with no entity data of its own.
- **Calendar widget**: upcoming-events list sourced from HA calendar entities.
- **Custom sensor overrides** for the Weather widget: replace the built-in
  temperature, humidity, or wind sensors with arbitrary entity IDs.
- **`hide_icon`** option on the Entity and Tile widgets to suppress the icon
  circle entirely.
- **`hide_fill`** and **`hide_state`** options on the Sensor widget sparkline.
- **Seeed reTerminal E1001 and E1003** device presets in the config flow.

### Changed

- Widget SVG backgrounds are now transparent, enabling correct compositing
  when widgets overlap or when the dashboard background shows through.

### Fixed

- Config flow: `grayscale_levels` is now coerced to `int` before validation,
  preventing a type error when the value arrives as a string.

### Performance

- Frontend editor skips redundant SVG renders instead of queuing them,
  reducing unnecessary server round-trips during rapid widget edits.

## [0.4.1] - 2026-05-21

### Fixed

* Fixed release pipeline

## [0.4.0] - 2026-05-21

### Added

- **Sensor widget**: single-entity sensor card with optional sparkline history
  graph (`graph: "line"`), configurable `hours_to_show`, `detail` level, and
  fixed Y-axis `limits`.
- **Entities widget**: multi-entity list card with optional title, inline
  divider rows (`type: "divider"`), and section rows (`type: "section"`).
- **Entity widget**: large-value single-entity card showing state and unit,
  mirroring HA's Entity card.
- **Heading widget**: section heading with optional MDI icon and entity badges,
  superseding the deprecated Text widget.
- **Locale-aware number formatting**: per-device decimal and thousands
  separator override (decimal comma, decimal point, or HA default) settable
  in the integration options.
- **Visibility conditions**: all widgets now support a `visibility` list to
  show or hide based on entity state or other HA conditions.
- **Editor drag-and-drop reordering**: widget order can be changed by dragging
  rows in the widget list, replacing the previous up/down arrow buttons.
- **Editor live SVG preview scaling**: the preview panel scales
  proportionally while a widget is being resized.

### Changed

- Row dividers in Entities, Waste Schedule, and Weather widgets now render in
  light gray (`#b4b4b4`) instead of medium gray, improving visual hierarchy on
  16-level grayscale displays.  No change on 2-level (TRMNL) displays.
- Entity and Sensor widget header icon enlarged for better legibility on
  e-ink screens.
- Design tool default dashboard (no `--widget` flag) now previews all key
  widget types: Weather, Tile, Entity, Sensor (with sparkline), Waste
  Schedule, and Device Battery.

### Removed

- Deprecated widget types `text` (use `heading`), `sensor_rows`, and
  `status_icons` removed from the renderer and widget picker.  Existing
  configs that reference these types will no longer render.

### Fixed

- Entity and Sensor header icon circle now has consistent padding from the
  top card border (previously the circle clipped the border line).
- Heading widget had double padding below the title under
  `card_style: "border"`.
- Weather and Device Battery widgets: content soft-padding now applied
  consistently when `card_style: "none"`.
- Widget picker showed raw MDI icon strings instead of glyphs for Entities
  and Sensor card types.
- Waste Schedule, Tile, and Heading icon circle strokes are now widened on
  2-level (TRMNL) displays to prevent dithering artifacts.
- `recorder` integration declared in `after_dependencies` so history data is
  available when the Sensor widget fetches it at startup.
- Translation selector keys for date format settings corrected to lowercase.

## [0.3.0] - 2026-05-16

### Added

- Media Source platform exposing rendered dashboard PNGs in HA's Media Browser,
  enabling delivery to screens running [OpenDisplay](https://opendisplay.org/).
- TRMNL battery level support in the `device_battery` widget.
- Snap-to-widget-edges in the Lovelace editor: hold Shift while dragging a
  widget to align it to the nearest edge of any other widget.
- Design tool: interactive resize handles on the Raw SVG preview panel.
  Corner handles resize width and height; left/right edge handles resize
  width only. A dashed blue outline tracks the widget bounds, and handles
  snap to the widget's actual rendered content area.

### Changed

- Editor resize model: corner handles (nw/ne/sw/se) resize width and
  height; left/right edge handles (w/e) resize width only. Font size
  scales proportionally on corner resize for text and weather widgets.
- Bumped `resvg-py` to 0.3.2 for fontdb caching support.
- Weather widget: main temperature is now rendered in bold.

### Fixed

- Spurious `RuntimeError` logged during HA shutdown when the image
  refresh executor is already stopped is now suppressed.
- `device_battery` widget resize box now matches the rendered content
  width instead of a hardcoded 200 px default.

## [0.2.0] - 2026-05-15

### Added

- SVG rendering pipeline: all widgets are now rendered as Jinja2 SVG templates
  rasterised by `resvg-py`, replacing the PIL drawing infrastructure.
- WebSocket commands `eink_dashboard/render_widget` and
  `eink_dashboard/render_widgets` for fetching server-rendered SVG previews
  from the Lovelace editor.
- Shared SVG macro library (`_macros.svg.j2`) for card borders, dividers, and
  other reusable layout primitives.
- `mdi_svg` and `weather_svg` Jinja2 filters for inlining MDI and weather
  icons directly into SVG templates.
- State circle indicator on `status_icons` widget, controlled by the new
  `show_icon` and `show_state` options.
- Card container (`card_style`) support for the `text` widget.
- Standalone design tool (`tools/design_widget.py`) for iterating on widget
  layouts outside of Home Assistant.
- CI job publishing JUnit test results to GitHub Actions.

### Changed

- Editor canvas preview replaced by server-rendered SVGs; drag and resize
  interactions rewritten accordingly.
- `status_icons` widget redesigned from pill chips to icon-and-text labels.
- Config flow screen-portion selection step restricted to TRMNL devices only.
- TRMNL documentation URL standardised to `trmnl.com`.
- Build tooling migrated from tox to `uv`.

### Removed

- `LINE` widget type.
- PIL drawing infrastructure (`render.py` PIL helpers).
- cairosvg icon build pipeline.

### Fixed

- Widget SVG viewport clipped to the widget's content dimensions, preventing
  overflow into adjacent widgets.
- Card border inset now included in the `device_battery` natural-width
  calculation.
- Weather forecasts are now fetched in the SVG preview WebSocket handlers so
  the editor shows live forecast data.
- Config flow orientation indicator shown in the screen-portion step title.

## [0.1.0] - 2026-05-05

- Initial release.

[0.10.0]: https://github.com/cryptomilk/hass-eink-dashboard/compare/v0.9.0...v0.10.0
[0.9.0]: https://github.com/cryptomilk/hass-eink-dashboard/compare/v0.8.0...v0.9.0
[0.8.0]: https://github.com/cryptomilk/hass-eink-dashboard/compare/v0.7.0...v0.8.0
[0.7.0]: https://github.com/cryptomilk/hass-eink-dashboard/compare/v0.6.0...v0.7.0
[0.6.0]: https://github.com/cryptomilk/hass-eink-dashboard/compare/v0.5.0...v0.6.0
[0.5.0]: https://github.com/cryptomilk/hass-eink-dashboard/compare/v0.4.1...v0.5.0
[0.4.1]: https://github.com/cryptomilk/hass-eink-dashboard/compare/v0.4.0...v0.4.1
[0.4.0]: https://github.com/cryptomilk/hass-eink-dashboard/compare/v0.3.0...v0.4.0
[0.3.0]: https://github.com/cryptomilk/hass-eink-dashboard/compare/v0.2.0...v0.3.0
[0.2.0]: https://github.com/cryptomilk/hass-eink-dashboard/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/cryptomilk/hass-eink-dashboard/releases/tag/v0.1.0
