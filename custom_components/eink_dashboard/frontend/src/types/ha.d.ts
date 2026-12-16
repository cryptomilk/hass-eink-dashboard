// Copyright 2026 Andreas Schneider
//
// Licensed under the Apache License, Version 2.0 (the "License");
// you may not use this file except in compliance with the License.
// You may obtain a copy of the License at
//
//     http://www.apache.org/licenses/LICENSE-2.0
//
// Unless required by applicable law or agreed to in writing, software
// distributed under the License is distributed on an "AS IS" BASIS,
// WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
// See the License for the specific language governing permissions and
// limitations under the License.

// Minimal type stubs for Home Assistant frontend APIs.
// Covers only the surface area used by eink-dashboard-card and editor.

/** Minimal state snapshot for a single HA entity. */
export interface HassEntity {
  /** Current state value (e.g. "on", "22.5"). */
  state: string;
  /** Entity attribute bag (friendly_name, unit_of_measurement, …). */
  attributes: Record<string, unknown>;
}

/** HA config entry descriptor passed to card elements. */
export interface ConfigEntry {
  /** Unique config entry ID used as the namespace for WebSocket commands. */
  entry_id: string;
}

/** Subset of the HA frontend `hass` object injected into custom cards. */
export interface HomeAssistant {
  /** Live entity-state map keyed by entity ID. */
  states: Record<string, HassEntity>;
  /** Area registry keyed by area ID. */
  areas: Record<string, { name: string }>;
  /** Make an authenticated REST API call to HA core. */
  callApi<T = unknown>(method: string, path: string, data?: unknown): Promise<T>;
  /** Make an authenticated WebSocket command call to HA core. */
  callWS<T = unknown>(msg: Record<string, unknown>): Promise<T>;
  /** Call a HA service. */
  callService<T = unknown>(
    domain: string,
    service: string,
    data?: Record<string, unknown>,
    target?: unknown,
    notifyOnError?: boolean,
    returnResponse?: boolean,
  ): Promise<T>;
}

export interface HaFormSchema {
  name: string;
  type?: string;
  required?: boolean;
  default?: unknown;
  selector?: Record<string, unknown>;
  schema?: HaFormSchema[];
  /** When true on expandable/grid, child values stay flat in the data object. */
  flatten?: boolean;
  /** Header text shown on an expandable section panel. */
  title?: string;
  /** MDI icon name for an expandable section header (e.g. "mdi:palette"). */
  icon?: string;
  /** When true, the expandable section starts in the open state. */
  expanded?: boolean;
}

export interface HaFormElement extends HTMLElement {
  hass: HomeAssistant | null;
  data: Record<string, unknown>;
  schema: HaFormSchema[];
  computeLabel: (schema: HaFormSchema) => string;
  computeHelper: (schema: HaFormSchema) => string;
}

/** A single option in an `ha-select` dropdown. */
export interface HaSelectOption {
  /** The internal value stored in the config. */
  value: string;
  /** Human-readable label shown in the dropdown. */
  label: string;
}

/** Subset of the `ha-select` custom element API. */
export interface HaSelectElement extends HTMLElement {
  /** The full option list. */
  options: HaSelectOption[];
  /** Currently selected value. */
  value: string;
}

/** Descriptor used when registering a custom Lovelace card. */
export interface CustomCardInfo {
  /** Lovelace card type tag (e.g. "eink-dashboard-card"). */
  type: string;
  /** Human-readable card name shown in the card picker. */
  name: string;
  /** One-line description shown below the name in the card picker. */
  description: string;
}

/** Display dimensions passed to schema builders and the SVG renderer. */
export interface DisplayConfig {
  /** Canvas width in pixels. */
  width: number;
  /** Canvas height in pixels. */
  height: number;
  /**
   * Number of discrete levels the display supports.
   * 2 = black-and-white only; 16 = full grayscale.
   * Used to widen dividers and borders for low-depth displays.
   */
  display_levels?: number;
  /**
   * Default maximum list row height in pixels, scaled to the device's
   * pixel density so rows keep the same physical size.  Used when a
   * list widget has no `row_height`; editor fallback is 56.
   */
  row_height?: number;
}

/** Static device metadata returned by the `eink_dashboard/layout` WebSocket command. */
export interface DeviceInfo {
  /** Friendly device name from the HA device registry. */
  name: string;
  /** Device model identifier. */
  model: string;
  /** Human-readable model label for display. */
  model_label: string;
  /** Current orientation: "portrait", "landscape", "portrait_flipped" or "landscape_flipped". */
  orientation: string;
  /** HA area ID the device is assigned to, or null. */
  area_id: string | null;
  /** True when at least one TRMNL webhook target is configured. */
  has_webhooks: boolean;
  /** Battery percentage (0–100) from HA device registry, or null. */
  device_battery_level: number | null;
}

/** Pixel bounding box for a widget on the canvas. */
export interface WidgetBounds {
  /** Left edge in pixels. */
  x: number;
  /** Top edge in pixels. */
  y: number;
  /** Width in pixels. */
  w: number;
  /** Height in pixels. */
  h: number;
}

/** Widget bounding box with its list position. */
export interface IndexedBounds extends WidgetBounds {
  /** Zero-based index into the widget list. */
  index: number;
}

/** Card decoration style for card-style widgets. */
export type CardStyle = "border" | "left_bar" | "none";

/** Icon circle rendering mode for card-style widgets. */
export type IconStyle = "filled" | "outlined" | "none";

/** Weather widget display mode. */
export type WeatherMode = "full" | "forecast" | "current";

/** Response from the eink_dashboard/render_widgets WebSocket command. */
export interface RenderWidgetsResponse {
  svgs: string[];
}

/** Response from the eink_dashboard/render_widget WebSocket command. */
export interface RenderWidgetResponse {
  svg: string;
}

/** Drag handle for a widget resize corner or edge. */
export interface Handle {
  /** Handle identifier used to map mouse events to resize direction. */
  id: string;
  /** Centre X position in pixels (relative to the widget). */
  cx: number;
  /** Centre Y position in pixels (relative to the widget). */
  cy: number;
}

/** Response from the `eink_dashboard/layout` WebSocket command. */
export interface LayoutResponse {
  /** Current display dimensions and capabilities. */
  display: DisplayConfig;
  /** Ordered widget list stored in HA's persistent store. */
  widgets: Widget[];
  /** Static device descriptor for the display hardware. */
  device: DeviceInfo;
}

// ── Condition types ───────────────────────────────────────────────────────────
// Mirrors HA's validate-condition.ts.  Used by the visibility field on every
// widget type.

/** Discriminant base shared by all structured condition types. */
interface BaseCondition {
  /** Identifies the condition type (e.g. "state", "time"). */
  condition: string;
}

/**
 * Passes when the target entity's state matches (or does not match)
 * the given value(s).  Provide either `state` or `state_not`, not
 * both.  Values that look like entity IDs are resolved to that
 * entity's current state before comparison.
 */
export interface StateCondition extends BaseCondition {
  condition: "state";
  /** Entity ID whose state is tested. */
  entity?: string;
  /** State value(s) the entity must be in. */
  state?: string | string[];
  /** State value(s) the entity must NOT be in. */
  state_not?: string | string[];
}

/**
 * Passes when the target entity's numeric state falls within the
 * specified range.  Both bounds are exclusive.  Bound values that
 * look like entity IDs are resolved to that entity's numeric state.
 */
export interface NumericStateCondition extends BaseCondition {
  condition: "numeric_state";
  /** Entity ID whose numeric state is tested. */
  entity?: string;
  /** Lower exclusive bound — entity state must be strictly above. */
  above?: string | number;
  /** Upper exclusive bound — entity state must be strictly below. */
  below?: string | number;
}

/**
 * Passes when the browser viewport matches the CSS media query.
 * Always passes in server-side rendering (no viewport available).
 */
export interface ScreenCondition extends BaseCondition {
  condition: "screen";
  /** CSS media query string (e.g. "(min-width: 768px)"). */
  media_query?: string;
}

/**
 * Passes when the current time falls within the given range and/or
 * on one of the specified weekdays.  Supports midnight-crossing
 * ranges (e.g. after: "22:00", before: "06:00").
 */
export interface TimeCondition extends BaseCondition {
  condition: "time";
  /** Inclusive start time in HH:MM or HH:MM:SS format. */
  after?: string;
  /** Inclusive end time in HH:MM or HH:MM:SS format. */
  before?: string;
  /**
   * Short weekday names the condition is active on.
   * Valid values: "sun" | "mon" | "tue" | "wed" | "thu" | "fri" | "sat".
   */
  weekdays?: string[];
}

/**
 * Passes when the currently logged-in HA user matches one of the
 * listed user IDs.  Always passes in server-side rendering (no user
 * context available).
 */
export interface UserCondition extends BaseCondition {
  condition: "user";
  /** HA user IDs (not usernames) allowed to see this widget. */
  users?: string[];
}

/**
 * Passes when the current user's person entity is in one of the
 * listed zones.  Always passes in server-side rendering (no person
 * entity context available).
 */
export interface LocationCondition extends BaseCondition {
  condition: "location";
  /** Zone names (state values of the person entity). */
  locations?: string[];
}

/**
 * Passes when the view's column count falls within the given range.
 * Always passes in server-side rendering (no column layout context).
 */
export interface ViewColumnsCondition extends BaseCondition {
  condition: "view_columns";
  /** Minimum column count (inclusive). */
  min?: number;
  /** Maximum column count (inclusive). */
  max?: number;
}

/**
 * Passes when at least one nested condition passes (logical OR).
 * An empty `conditions` list is treated as passing.
 */
export interface OrCondition extends BaseCondition {
  condition: "or";
  /** Nested conditions — any one must be met. */
  conditions?: Condition[];
}

/**
 * Passes only when all nested conditions pass (logical AND).
 * An empty `conditions` list is treated as passing.
 */
export interface AndCondition extends BaseCondition {
  condition: "and";
  /** Nested conditions — all must be met. */
  conditions?: Condition[];
}

/**
 * Passes when none of the nested conditions pass (logical NOT of AND).
 * An empty `conditions` list is treated as passing.
 */
export interface NotCondition extends BaseCondition {
  condition: "not";
  /** Nested conditions — none may be met. */
  conditions?: Condition[];
}

/** Union of all structured condition types. */
export type Condition =
  | StateCondition
  | NumericStateCondition
  | ScreenCondition
  | TimeCondition
  | UserCondition
  | LocationCondition
  | ViewColumnsCondition
  | OrCondition
  | AndCondition
  | NotCondition;

/**
 * Legacy condition format used by older HA conditional cards.
 * Lacks a `condition` discriminant key; treated as a state condition.
 */
export interface LegacyCondition {
  /** Entity ID whose state is tested. */
  entity?: string;
  /** State value(s) the entity must be in. */
  state?: string | string[];
  /** State value(s) the entity must NOT be in. */
  state_not?: string | string[];
}

// ── Font customization ────────────────────────────────────────────────────────

/**
 * Font weight keyword for a text role.
 *
 * Mirrors the `FontWeight` enum in `const.py`; each value maps to a
 * Roboto face (Regular / Medium / Bold) used for both measurement
 * and rasterisation.
 */
export type FontWeight = "regular" | "medium" | "bold";

/**
 * Font override for a single text role within a widget.
 *
 * Both members are optional: an omitted `size` keeps the widget's
 * derived size (scaled by the display-level `font_scale`), and an
 * omitted `weight` keeps the role's default weight.
 */
export interface FontSpec {
  /**
   * Absolute font size in pixels (8–72). Omit to use the widget's
   * derived size, which the display-level `font_scale` multiplies.
   */
  size?: number;
  /**
   * Font weight. Omit to use the role's default (e.g. the entity
   * widget's name defaults to `"medium"`).
   */
  weight?: FontWeight;
}

/**
 * Per-role font overrides for a widget, keyed by role name.
 *
 * Role names are widget-specific (e.g. the entity widget uses
 * `value`, `name`, and `unit`). Unknown roles are ignored.
 */
export type WidgetFonts = Record<string, FontSpec>;

// ── Widget types ──────────────────────────────────────────────────────────────

/**
 * Common fields shared by every widget type.
 *
 * All positional and sizing fields are optional because some widget
 * types auto-compute their dimensions from content.  The editor
 * always writes explicit values when saving.
 */
interface WidgetBase {
  /** Widget type discriminant (matches the WidgetType Python enum). */
  type: string;
  /** Editor-only display name; not rendered in the SVG output. */
  label?: string;
  /** Editor-only note; not rendered in the SVG output. */
  description?: string;
  /** Left edge of the widget in canvas pixels. */
  x?: number;
  /** Top edge of the widget in canvas pixels. */
  y?: number;
  /** Widget width in canvas pixels. */
  w?: number;
  /** Widget height in canvas pixels. */
  h?: number;
  /** Font size override (weather widget only). */
  font_size?: number;
  /**
   * Per-role font size and weight overrides. Role names are
   * widget-specific; see each widget interface for its roles.
   */
  fonts?: WidgetFonts;
  /** Foreground color as a grayscale integer (0 = black, 255 = white). */
  color?: number;
  /**
   * HA conditions that control widget visibility.
   * The widget is hidden when any condition evaluates to false.
   */
  visibility?: (Condition | LegacyCondition)[];
}

/** Decorative rounded-corner border box. */
export interface FrameWidget extends WidgetBase {
  type: "frame";
  /**
   * Border stroke colour as a grayscale integer (0–255).
   * Default: 0 (black).
   */
  color?: number;
  /**
   * Interior fill colour as a grayscale integer (0–255).
   * Absent means transparent — the canvas behind the frame
   * shows through the interior.
   */
  fill_color?: number;
  /** Border stroke width in pixels. Default: 2. */
  border_width?: number;
  /** Corner radius in pixels. Default: 12. */
  border_radius?: number;
}

/** Horizontal or vertical dividing line. */
export interface SeparatorWidget extends WidgetBase {
  type: "separator";
  /** Orientation of the separator. */
  direction?: "horizontal" | "vertical";
  /** Visual style — thin rule or filled rectangle. */
  style?: "line" | "bar";
  /** Length in pixels; omit to span the full canvas dimension. */
  length?: number;
}

/**
 * Weather forecast widget with conditions and temperature.
 *
 * `fonts` roles (weight-only): `temp`, `detail`, `precip`.
 */
export interface WeatherWidget extends WidgetBase {
  type: "weather";
  /** HA weather entity ID. */
  entity?: string;
  /** Number of forecast days to display (0–14). */
  forecast_days?: number;
  /**
   * Optional sensor entity that overrides the weather entity's
   * temperature attribute. When set, the sensor's state is used
   * and always formatted to one decimal place (e.g. 22.0°C).
   */
  temperature_entity?: string;
  /**
   * Optional sensor entity that overrides the weather entity's
   * humidity attribute. When set, the sensor's state value is
   * displayed in the humidity detail chip.
   */
  humidity_entity?: string;
  /** Decorative frame style. */
  card_style?: CardStyle;
  /**
   * Display mode. "full" shows current conditions and the
   * forecast grid; "forecast" hides the current-conditions
   * block and shows only the forecast grid.
   */
  mode?: WeatherMode;
}

/**
 * Full-panel weather layout for a wall-mounted e-ink display.
 *
 * `fonts` roles (weight-only): `headline`, `temperature`, `uv`, `text`.
 */
export interface WeatherWallWidget extends WidgetBase {
  type: "weather_wall";
  entity?: string;
  forecast_days?: number;
  moon_entity?: string;
  temperature_entity?: string;
  uv_hide_below?: number;
  uv_warn_above?: number;
  force_state?: "auto" | "morning" | "evening" | "night";
  font_family?: string;
  palette?: string;
  /** Path to the table built by scripts/build_climatology.py. */
  climatology_file?: string;
}

/**
 * Device battery level indicator in icon or chip layout.
 *
 * `fonts` roles: `label`.
 */
export interface DeviceBatteryWidget extends WidgetBase {
  type: "device_battery";
  /** Visual layout mode for the indicator. */
  layout?: "icon" | "chip";
  /** Decorative frame style. */
  card_style?: CardStyle;
}

/** A single waste-collection type entry in the schedule widget. */
export interface WasteScheduleEntry {
  /** State attribute key on the sensor entity that holds the next date. */
  attribute: string;
  /** Human-readable label shown next to the date (e.g. "Recycling"). */
  label: string;
}

/**
 * Upcoming calendar events from a single HA calendar entity.
 *
 * `fonts` roles: `title`, `primary`, `secondary`, `value`.
 */
export interface CalendarWidget extends WidgetBase {
  type: "calendar";
  /** HA calendar entity ID (e.g. "calendar.family"). */
  entity?: string;
  /** Optional card header text shown above the event list. */
  title?: string;
  /**
   * Maximum number of upcoming events to display.
   * Defaults to 5.
   */
  max_events?: number;
  /**
   * Look-ahead window in days used when fetching events from HA.
   * Defaults to 7.
   */
  days_ahead?: number;
  /** Decorative frame style. */
  card_style?: CardStyle;
  /**
   * Stroke width in pixels of the light-gray dividers between rows,
   * applied on every display type.  ``0`` hides the dividers.
   * Default: 1.
   */
  divider_width?: number;
  /**
   * Maximum row height in pixels.  Rows shrink to fit a short widget
   * but never grow beyond this; when ``h`` is omitted each row is
   * this tall.  Default: the display's density-scaled
   * `DisplayConfig.row_height` (56 px at 212 ppi).
   */
  row_height?: number;
  /**
   * When true, omits the icon circle on every row and starts the
   * row text at the left padding.  Default: false.
   */
  hide_icon?: boolean;
}

/**
 * Weekly calendar grid with one column per day and a time axis,
 * showing the events of one or more HA calendar entities for the
 * current week. The first column follows the dashboard's first-weekday
 * setting.
 *
 * `fonts` roles: `title`, `day`, `hour`, `time`, `event`.
 */
export interface WeekCalendarWidget extends WidgetBase {
  type: "week_calendar";
  /**
   * HA calendar entity IDs (e.g. ["calendar.family"]). Events of all
   * listed calendars are merged. A single ID string is also accepted.
   */
  entity?: string | string[];
  /** Optional header text shown above the grid. */
  title?: string;
  /**
   * First hour (0-23) shown on the time axis. Events that end before
   * it are stacked at the top of their day's column. Defaults to 8.
   */
  start_hour?: number;
  /**
   * Hour (1-24) at which the time axis ends. Events that start after
   * it are stacked at the bottom of their day's column. Defaults to 20.
   */
  end_hour?: number;
}

/**
 * Waste-collection schedule widget with relative dates.
 *
 * `fonts` roles: `title`, `primary`, `secondary`, `value`.
 */
export interface WasteScheduleWidget extends WidgetBase {
  type: "waste_schedule";
  /** Optional card header text. */
  title?: string;
  /** HA sensor entity from waste_collection_schedule integration. */
  entity?: string;
  /** Ordered list of waste types to show. */
  entries?: WasteScheduleEntry[];
  /** Visual layout mode for the schedule entries. */
  layout?: "list" | "card";
  /**
   * When false (default), the widget is blank unless a collection
   * falls within the next 3 days.  When true, always shows all entries.
   */
  show_all?: boolean;
  /** Decorative frame style. */
  card_style?: CardStyle;
  /**
   * Stroke width in pixels of the light-gray dividers between rows,
   * applied on every display type.  ``0`` hides the dividers.
   * Default: 1.
   */
  divider_width?: number;
  /**
   * Maximum row height in pixels.  Rows shrink to fit a short widget
   * but never grow beyond this; when ``h`` is omitted each row is
   * this tall.  Default: the display's density-scaled
   * `DisplayConfig.row_height` (56 px at 212 ppi).
   */
  row_height?: number;
  /**
   * When true, omits the icon circle on every row and starts the
   * row text at the left padding.  Default: false.
   */
  hide_icon?: boolean;
}

/**
 * Single-entity tile card modelled after the HA Tile card.
 *
 * `fonts` roles: `primary`, `secondary`.
 */
export interface TileWidget extends WidgetBase {
  type: "tile";
  /** HA entity ID to display (required at runtime). */
  entity?: string;
  /** Override the entity's friendly name shown as the primary label. */
  name?: string;
  /** Override the icon (MDI name, e.g. "mdi:thermometer"). */
  icon?: string;
  /** When true, suppresses the icon circle and letter fallback. */
  hide_icon?: boolean;
  /** When true, suppresses the secondary state/attribute line. */
  hide_state?: boolean;
  /**
   * Attribute key (or priority-ordered list of keys) to show as the
   * secondary text.  When absent, falls back to state + unit.
   */
  state_content?: string | string[];
  /**
   * Reserved — entity picture URLs require HTTP fetching which resvg
   * does not support.  Accepted in config but ignored in rendering.
   */
  show_entity_picture?: boolean;
  /** Decorative frame style. */
  card_style?: CardStyle;
  /** Icon circle rendering mode (auto-selected when absent). */
  icon_style?: IconStyle;
  /**
   * Exact number of decimal places to show for the secondary
   * state value. Overrides HA's `display_precision` and
   * device-class defaults when set.
   */
  decimals?: number;
  /**
   * HA conditions that trigger inverted rendering (black card,
   * white text) as an e-ink attention signal. Same condition
   * format as `visibility`. The tile renders inverted when the
   * conditions are met.
   */
  invert_condition?: (Condition | LegacyCondition)[];
}

/**
 * A single entity badge displayed to the right of the heading text.
 *
 * Accepts either a plain entity ID string (shorthand for
 * ``{ entity: "...", show_icon: false }``) or a full config object.
 * When the entity is missing from HA states, the badge is silently
 * omitted at render time.
 */
export interface HeadingBadge {
  /** HA entity ID to display as a badge. */
  entity: string;
  /** Override label; unused in current renderer but reserved. */
  name?: string;
  /** MDI icon name override for the badge (e.g. "mdi:thermometer"). */
  icon?: string;
  /**
   * When true, the entity state value is shown next to the badge icon.
   * Default: true.
   */
  show_state?: boolean;
  /**
   * When true, an icon is rendered alongside the badge text.
   * Default: false.
   */
  show_icon?: boolean;
}

/**
 * Section heading modelled after the HA Heading card.
 *
 * Renders an optional MDI icon on the left, a heading text string in
 * the centre, and optional entity badges flowing from the right edge.
 * Use this widget instead of the deprecated TextWidget for section
 * headers.
 *
 * `fonts` roles: `heading`, `badge`.
 */
export interface HeadingWidget extends WidgetBase {
  type: "heading";
  /**
   * Heading text to display.  Supports Jinja2 templates (rendered
   * server-side before SVG generation).
   */
  heading?: string;
  /**
   * Visual style for the heading text.
   * - ``"title"`` — large regular-weight text in black (default).
   * - ``"subtitle"`` — smaller regular text in gray.
   */
  heading_style?: "title" | "subtitle";
  /**
   * Horizontal text alignment.
   * - ``"left"`` — text starts at the icon-derived left edge
   *   (default).
   * - ``"right"`` — text ends at the space left of any badges, or
   *   the right content edge when there are none.  The icon, if
   *   present, stays left-anchored.
   */
  heading_align?: "left" | "right";
  /** MDI icon name rendered to the left of the text (e.g. "mdi:home"). */
  icon?: string;
  /**
   * List of entity IDs or badge config objects.  Each resolves to a
   * small text chip displayed to the right of the heading.
   */
  badges?: (string | HeadingBadge)[];
  /**
   * Icon circle rendering mode.
   * - ``"none"`` — no circle; icon sized to match the heading font
   *   (default).
   * - ``"filled"`` — gray-filled circle.
   * - ``"outlined"`` — white circle with black border.
   */
  icon_style?: IconStyle;
  /** Decorative frame style. */
  card_style?: CardStyle;
}

/**
 * One row entry in an Entities widget.
 *
 * Accepts three shapes:
 * - A plain entity ID string (shorthand for an entity row).
 * - ``{ entity, name?, icon? }`` — entity row. ``name`` is an
 *   optional display name; omitted or blank keeps the friendly name.
 * - ``{ type: "divider" }`` — horizontal separator line.
 * - ``{ type: "section", label? }`` — sub-heading text row.
 */
export type EntitiesRowConfig =
  | string
  | { entity: string; name?: string; icon?: string }
  | { type: "divider" }
  | { type: "section"; label?: string };

/**
 * Multi-entity list card modelled after HA's Entities card
 * (``hui-entities-card.ts``).
 *
 * Renders each entry in the ``entities`` list as a row: entity
 * rows show an icon circle, primary name, and right-aligned state
 * value; divider rows show a gray horizontal line; section rows
 * show a gray sub-heading label.
 *
 * `fonts` roles: `title`, `row_primary`, `row_secondary`, `value`,
 * `section`.
 */
export interface EntitiesWidget extends WidgetBase {
  type: "entities";
  /**
   * Ordered list of row configs (entity, divider, or section).
   *
   * The editor edits each entity row and an optional display name.
   * A plain entity ID is accepted and shown as a row with no
   * override. Divider and section rows are kept, but edited in YAML.
   */
  entities?: EntitiesRowConfig[];
  /** Optional label rendered above the card area. */
  title?: string;
  /** Decorative frame style. */
  card_style?: CardStyle;
  /**
   * Icon circle rendering mode applied to all entity rows.
   * - ``"filled"`` — gray-filled circle (default for active states).
   * - ``"outlined"`` — white circle with black border (default for
   *   inactive states and 2-level displays).
   * - ``"none"`` — no circle; icon glyph rendered without decoration.
   */
  icon_style?: IconStyle;
  /**
   * Exact number of decimal places to show for every row's value.
   * Overrides HA's `display_precision` and device-class defaults
   * when set.
   */
  decimals?: number;
  /**
   * Stroke width in pixels of the light-gray dividers between rows,
   * applied on every display type.  ``0`` hides the dividers.
   * Default: 1.
   */
  divider_width?: number;
  /**
   * Maximum row height in pixels.  Rows shrink to fit a short widget
   * but never grow beyond this; when ``h`` is omitted each row is
   * this tall.  Default: the display's density-scaled
   * `DisplayConfig.row_height` (56 px at 212 ppi).
   */
  row_height?: number;
  /**
   * When true, omits the icon circle on every row and starts the
   * row text at the left padding.  Default: false.
   */
  hide_icon?: boolean;
}

/**
 * Single-entity display with large state value, modelled after
 * HA's Entity card (``hui-entity-card.ts``).
 *
 * `fonts` roles: `value`, `name`, `unit`.
 */
export interface EntityWidget extends WidgetBase {
  type: "entity";
  /** HA entity ID to display. */
  entity: string;
  /** Override display name; falls back to the entity's friendly_name. */
  name?: string;
  /** MDI icon name override (e.g. "mdi:thermometer"). */
  icon?: string;
  /** When true, suppresses the icon circle and letter fallback. */
  hide_icon?: boolean;
  /** When true, suppresses the entity name text in the header row. */
  hide_name?: boolean;
  /**
   * Attribute key to display as the value instead of the entity
   * state.  When set, automatic unit resolution is suppressed.
   */
  attribute?: string;
  /** Unit string override; shown next to the value. */
  unit?: string;
  /** Decorative frame style. */
  card_style?: CardStyle;
  /**
   * Icon circle rendering mode.
   * - ``"filled"`` — gray-filled circle (default for active states).
   * - ``"outlined"`` — white circle with black border (default for
   *   inactive states and 2-level displays).
   * - ``"none"`` — no circle; icon glyph rendered without decoration.
   */
  icon_style?: IconStyle;
  /**
   * Exact number of decimal places to show for the value.
   * Overrides HA's `display_precision` and device-class defaults
   * when set.
   */
  decimals?: number;
  /**
   * Position of the name relative to the value+unit line.
   * Defaults to `"bottom"`.
   */
  name_position?: "top" | "bottom";
  /** Text alignment of the name. Defaults to `"left"`. */
  name_align?: "left" | "right";
  /**
   * HA conditions that trigger inverted rendering (black card,
   * white text) as an e-ink attention signal. Same condition
   * format as `visibility`. The entity renders inverted when the
   * conditions are met.
   */
  invert_condition?: (Condition | LegacyCondition)[];
}

/** Y-axis range limits for the sensor sparkline graph. */
export interface SensorLimits {
  /** Minimum Y-axis value; auto-computed from data when omitted. */
  min?: number;
  /** Maximum Y-axis value; auto-computed from data when omitted. */
  max?: number;
}

/**
 * Single-entity sensor with optional history sparkline graph,
 * modelled after HA's Sensor card (``hui-sensor-card.ts``).
 *
 * `fonts` roles: `name`, `value`, `unit`, `axis`.
 */
export interface SensorWidget extends WidgetBase {
  type: "sensor";
  /** HA entity ID (sensor, counter, input_number, number). */
  entity: string;
  /** Override display name; falls back to the entity's friendly_name. */
  name?: string;
  /** MDI icon name override (e.g. ``"mdi:thermometer"``). */
  icon?: string;
  /** When true, suppresses the icon circle and letter fallback. */
  hide_icon?: boolean;
  /**
   * Enable a history sparkline below the entity info.
   * ``"line"`` renders a polyline graph; ``""`` or absent means no graph.
   */
  graph?: "line" | "";
  /** History window in hours for the graph data. Default: 24. */
  hours_to_show?: number;
  /**
   * Graph detail level.
   * - ``"1"`` — downsampled to ~24 points (default, faster rendering).
   * - ``"2"`` — full recorder resolution.
   */
  detail?: "1" | "2";
  /** Unit string override shown next to the state value. */
  unit?: string;
  /** Fixed Y-axis range; auto-computed from data when omitted. */
  limits?: SensorLimits;
  /**
   * Y-axis minimum for the graph (flat key equivalent of
   * ``limits.min``).  Auto-computed from data when omitted.
   */
  limits_min?: number;
  /**
   * Y-axis maximum for the graph (flat key equivalent of
   * ``limits.max``).  Auto-computed from data when omitted.
   */
  limits_max?: number;
  /**
   * Suppress the filled area polygon below the graph line.
   * When ``true``, only the polyline stroke is rendered.
   * Has no effect when ``graph`` is not ``"line"``.
   */
  hide_fill?: boolean;
  /**
   * Suppress the large state value and unit text in the info
   * section.  The header row (name and icon) is still rendered.
   */
  hide_state?: boolean;
  /** When true, suppresses the entity name text in the header row. */
  hide_name?: boolean;
  /** Decorative frame style. */
  card_style?: CardStyle;
  /**
   * Icon circle rendering mode.
   * - ``"filled"`` — gray-filled circle (default for active states).
   * - ``"outlined"`` — white circle with black border (inactive and
   *   2-level displays).
   * - ``"none"`` — no circle; icon glyph rendered without decoration.
   */
  icon_style?: IconStyle;
  /**
   * Exact number of decimal places to show for the value.
   * Overrides HA's `display_precision` and device-class defaults
   * when set.
   */
  decimals?: number;
}

/** One threshold-based color band on the gauge track. */
export interface GaugeSegment {
  /** Value at which this segment begins. */
  from: number;
  /**
   * Grayscale color for this band.
   * Accepts an integer 0–255, a hex string ``"#rrggbb"``, or an
   * RGB array ``[r, g, b]``.  Non-grayscale colors are converted
   * via luminance on e-ink displays.
   */
  color?: number | string | [number, number, number];
  /** Short label shown when the gauge value falls in this segment. */
  label?: string;
  /**
   * MDI icon override shown when the gauge value falls in this
   * segment (e.g. ``"mdi:thermometer-high"``).
   */
  icon?: string;
}

/**
 * Circular arc gauge showing a sensor value on a 270°, 180°, or
 * 360° track with optional color segments, fill arc or needle
 * indicator, and segment labels.
 *
 * `fonts` roles: `value`, `unit`, `name`, `segment`.
 */
export interface GaugeWidget extends WidgetBase {
  type: "gauge";
  /** HA entity ID (sensor, counter, input_number, number). */
  entity: string;
  /** Override display name; falls back to the entity's friendly_name. */
  name?: string;
  /** MDI icon shown inside the arc (e.g. ``"mdi:thermometer"``). */
  icon?: string;
  /** Minimum value on the gauge track. Default: 0. */
  min?: number;
  /** Maximum value on the gauge track. Default: 100. */
  max?: number;
  /** Unit string override shown next to the center value. */
  unit?: string;
  /**
   * Show the unit next to the value text.  Default: ``true``.
   * Set to ``false`` to suppress the unit label.
   */
  show_unit?: boolean;
  /** Number of decimal places for the displayed value. */
  decimals?: number;
  /**
   * HA attribute name to use instead of the entity state.
   * When omitted, the entity's state value is used.
   */
  attribute?: string;
  /**
   * Render a dot at the current value instead of a fill arc.
   * Default: ``false`` (fill arc mode).
   */
  needle?: boolean;
  /**
   * Arc span of the gauge.
   * - ``"standard"`` — 270° arc with a gap at the bottom (default).
   * - ``"half"`` — 180° semicircle arc.
   * - ``"full"`` — 360° full-circle arc.
   */
  gauge_type?: "standard" | "half" | "full";
  /**
   * Position of the name label.
   * - ``"bottom"`` — below the gauge arc (default).
   * - ``"top"`` — above the gauge arc.
   */
  header_position?: "bottom" | "top";
  /** Decorative frame style. */
  card_style?: CardStyle;
  /**
   * Threshold-based color bands drawn over the gauge track.
   *
   * @remarks The editor UI does not support segment configuration.
   * Segments must be configured via YAML.
   */
  segments?: GaugeSegment[];
}

/**
 * One entity entry in a multi-entity graph widget's ``entities`` list.
 *
 * Used with the ``entities`` field on {@link GraphWidget} when
 * overlaying multiple data series on the same graph.
 */

/**
 * One color threshold entry for the graph widget.
 *
 * Each threshold defines a boundary value and a visual style for data
 * points at or above that value.  On grayscale displays ``color``
 * values are automatically mapped to the nearest available gray level;
 * the ``shade`` key can override this mapping explicitly.
 */
export interface GraphColorThreshold {
  /**
   * Numeric boundary value.  Data at or above this value (up to the
   * next threshold) uses this entry's color or shade.
   */
  value: number;
  /**
   * CSS hex color string (e.g. ``"#ff0000"``).  Mapped to grayscale
   * automatically on non-color displays.  Ignored when ``shade`` is
   * set.
   */
  color?: string;
  /**
   * Explicit grayscale shade override.  Takes precedence over
   * ``color`` on grayscale displays.
   */
  shade?: "black" | "dark" | "medium" | "light";
}

export interface GraphEntityConfig {
  /** HA entity ID whose numeric state history is graphed. */
  entity: string;
  /**
   * Override display name used in the legend.  Falls back to the
   * entity's ``friendly_name`` when omitted.
   */
  name?: string;
  /**
   * Which Y axis this entity's line is scaled against.
   * ``"primary"`` (default) uses the left-side scale shared by all
   * primary entities.  ``"secondary"`` uses a separate right-side
   * scale useful for entities with a different unit or magnitude.
   */
  y_axis?: "primary" | "secondary";
  /**
   * Line style for this entity's graph line.  Defaults to the
   * position-based pattern: ``"solid"`` (1st), ``"dashed"`` (2nd),
   * ``"dotted"`` (3rd).
   */
  line_style?: "solid" | "dashed" | "dotted";
  /**
   * Where this entity's time-series data comes from.  ``"history"``
   * (default) reads from the HA recorder (backward-looking actual
   * values).  ``"attribute"`` reads from a named entity attribute
   * containing a list of timestamped data points, useful for
   * forward-looking forecasts (solar production, energy prices).
   */
  data_source?: "history" | "attribute";
  /**
   * Entity attribute name holding the time-series list.  Required
   * when {@link data_source} is ``"attribute"``.  Example:
   * ``"timeseries"``, ``"forecast"``.
   */
  attribute?: string;
  /**
   * Key for the timestamp in each attribute list entry.  Accepts
   * ISO 8601 strings or Unix timestamps.  Default: ``"timestamp"``.
   */
  attribute_timestamp_key?: string;
  /**
   * Key for the numeric value in each attribute list entry.
   * Required when {@link data_source} is ``"attribute"``.  Example:
   * ``"w"`` for watts, ``"price"`` for energy price.
   */
  attribute_value_key?: string;
}

/**
 * Dedicated full-card graph widget with optional multi-entity
 * overlay support.
 *
 * Renders a compact header row (name, optional icon, current value)
 * at the top and a graph filling the remaining height.  The graph
 * can be rendered as a line chart (default) or a bar chart.
 * Multiple entities can be overlaid with distinct dash patterns
 * (line mode) or fill shades (bar mode) and an optional secondary
 * Y-axis.
 *
 * `fonts` roles: `name`, `value`, `unit`, `axis`.
 */
export interface GraphWidget extends WidgetBase {
  type: "graph";
  /**
   * HA entity ID for the primary (first) series.  Required when
   * {@link entities} is not specified.  When both are present,
   * {@link entities} takes precedence.
   * @deprecated Prefer {@link entities} for multi-entity configs.
   */
  entity?: string;
  /** Override display name; falls back to the entity's friendly_name. */
  name?: string;
  /**
   * Header title override.  When set, the header shows this text
   * instead of the first series' name; an empty or missing title
   * keeps the first series' name as the header.  Lets the graph
   * title differ from the first series' legend label.
   */
  title?: string;
  /** MDI icon name override (e.g. ``"mdi:thermometer"``). */
  icon?: string;
  /** Unit string override shown next to the current state value. */
  unit?: string;
  /**
   * Data source for the primary entity.  ``"history"`` (default)
   * reads from the recorder; ``"attribute"`` reads from a named
   * entity attribute containing a time-series list (e.g. a solar
   * or price forecast).
   */
  data_source?: "history" | "attribute";
  /**
   * Entity attribute name holding the time-series list.  Required
   * when {@link data_source} is ``"attribute"``.
   */
  attribute?: string;
  /**
   * Key for the timestamp in each attribute list entry.
   * Default: ``"timestamp"``.
   */
  attribute_timestamp_key?: string;
  /**
   * Key for the numeric value in each attribute list entry.
   * Required when {@link data_source} is ``"attribute"``.
   */
  attribute_value_key?: string;
  /**
   * History window in hours.  Default: 24.  Ignored when
   * ``start_time`` is set.
   */
  hours_to_show?: number;
  /**
   * Time-of-day string in ``"HH:MM"`` format (e.g. ``"00:00"``) that
   * anchors the graph window to a fixed time today instead of a
   * rolling ``hours_to_show`` window.  Empty/unparsable values are
   * ignored.  If the time has not occurred yet today, the graph
   * shows no data until it does.
   */
  start_time?: string;
  /**
   * Number of data points per hour retained after bucketing.
   * Each hour is split into ``1 / points_per_hour`` fixed-width
   * buckets; multiple raw readings in the same bucket are merged
   * by ``aggregate_func``.  Default: 0.5 (one point per 2 h).
   */
  points_per_hour?: number;
  /**
   * Aggregation function applied to readings within each time
   * bucket.  Default: ``"avg"``.
   */
  aggregate_func?: "avg" | "min" | "max" | "first" | "last" | "sum";
  /** Graph line stroke width in pixels. Default: 2. */
  line_width?: number;
  /**
   * Fixed Y-axis upper bound.  Auto-computed from data when
   * omitted.
   */
  upper_bound?: number;
  /**
   * Fixed Y-axis lower bound.  Auto-computed from data when
   * omitted.
   */
  lower_bound?: number;
  /**
   * Fixed secondary Y-axis upper bound.  Auto-computed from
   * secondary-axis entity data when omitted.
   */
  secondary_upper_bound?: number;
  /**
   * Fixed secondary Y-axis lower bound.  Auto-computed from
   * secondary-axis entity data when omitted.
   */
  secondary_lower_bound?: number;
  /**
   * Draw a light-gray filled polygon below the line.
   * Default: ``true``.
   */
  show_fill?: boolean;
  /**
   * Show the current entity value in the header row.
   * Default: ``true``.
   */
  show_state?: boolean;
  /**
   * Override the header value/unit font size in pixels.
   * Auto-derived from the header row height when omitted.
   */
  state_font_size?: number;
  /**
   * Show the entity name in the header row.
   * Default: ``true``.
   */
  show_name?: boolean;
  /**
   * Show the icon circle in the header row.
   * Default: ``true``.
   */
  show_icon?: boolean;
  /**
   * Show the legend below the graph for multi-entity widgets.
   * Has no effect on single-entity widgets, which never show a
   * legend.  Default: ``true``.
   */
  show_legend?: boolean;
  /**
   * Enable midpoint Q-curve path smoothing for the graph line.
   * When true, each data point becomes a quadratic Bezier control
   * point and the curve passes through midpoints between consecutive
   * data points, producing a smooth continuous curve.
   * Default: ``true``.
   */
  smoothing?: boolean;
  /**
   * Show Y-axis value labels on the left edge and X-axis time
   * labels at the bottom of the graph area (see ``x_axis_ticks``
   * and ``y_axis_ticks``).  Default: ``true``.
   */
  show_labels?: boolean;
  /**
   * Show minimum and maximum values with their timestamps below
   * the graph.  Each is displayed as "Min/Max: value at HH:MM".
   * Default: ``false``.
   */
  show_extrema?: boolean;
  /**
   * Maximum number of X-axis (time) labels.  ``2`` shows only the
   * oldest and newest time at the graph edges; larger values add
   * labels at round times (bar charts label evenly spaced bars),
   * reduced automatically so labels never overlap.  Default: ``2``.
   */
  x_axis_ticks?: number;
  /**
   * Maximum number of Y-axis (value) labels.  ``2`` shows only the
   * min and max; larger values use round steps (1, 2, 2.5, 5 × 10ⁿ).
   * Also applies to the secondary axis.  Default: ``2``.
   */
  y_axis_ticks?: number;
  /** Draw short tick marks below the graph at each X label. */
  x_axis_tick_marks?: boolean;
  /** Draw short tick marks beside the graph at each Y label. */
  y_axis_tick_marks?: boolean;
  /**
   * Draw vertical grid lines at each X label (light gray; dotted
   * black on 2-level displays).  Default: ``false``.
   */
  x_axis_grid?: boolean;
  /**
   * Draw horizontal grid lines at each Y label (light gray; dotted
   * black on 2-level displays).  Default: ``false``.
   */
  y_axis_grid?: boolean;
  /**
   * Append the unit to every Y label: the ``unit`` override or the
   * first primary entity's unit on the left axis, the first
   * secondary entity's unit on the right axis.  Default: ``false``.
   */
  y_axis_unit?: boolean;
  /**
   * Data grouping strategy applied before bucketing.
   * ``"interval"`` uses the configured ``points_per_hour``;
   * ``"hour"`` forces one data point per hour;
   * ``"date"`` forces one data point per day.
   * Default: ``"interval"``.
   */
  group_by?: "interval" | "hour" | "date";
  /**
   * Minimum Y-axis range.  When the auto-computed range
   * (``y_max - y_min``) is smaller than this value, both bounds
   * are expanded symmetrically around the midpoint to prevent the
   * graph from over-amplifying tiny fluctuations.
   */
  min_bound_range?: number;
  /**
   * Multi-entity overlay list.  When present, takes precedence over
   * the flat {@link entity} / {@link entity_2} / {@link entity_3}
   * keys.  Maximum 3 entries; each entry controls one graph series.
   */
  entities?: GraphEntityConfig[];
  /**
   * HA entity ID for the second graph series (flat editor format).
   * Ignored when {@link entities} is set.
   */
  entity_2?: string;
  /**
   * Display name override for the second series used in the legend.
   * Falls back to the entity's ``friendly_name``.
   */
  name_2?: string;
  /**
   * Y-axis assignment for the second series.  ``"secondary"`` places
   * its scale on the right side of the graph.
   */
  y_axis_2?: "primary" | "secondary";
  /**
   * HA entity ID for the third graph series (flat editor format).
   * Ignored when {@link entities} is set.
   */
  entity_3?: string;
  /**
   * Display name override for the third series used in the legend.
   * Falls back to the entity's ``friendly_name``.
   */
  name_3?: string;
  /**
   * Y-axis assignment for the third series.  ``"secondary"`` places
   * its scale on the right side of the graph.
   */
  y_axis_3?: "primary" | "secondary";
  /**
   * Chart rendering mode.  ``"line"`` (default) renders a polyline
   * or smooth Bezier path; ``"bar"`` renders grouped ``<rect>``
   * elements suitable for discrete-bucket data such as daily
   * precipitation or hourly energy usage.  In bar mode,
   * {@link smoothing} and {@link show_fill} are ignored; entities
   * are distinguished by fill shade (black / gray / light gray)
   * instead of dash patterns.
   */
  graph?: "line" | "bar";
  /** Decorative frame style. */
  card_style?: CardStyle;
  /**
   * Threshold-based line/bar styling.  Each entry defines a numeric
   * boundary; data at or above that value (up to the next threshold)
   * uses this entry's color or shade.  Requires at least two entries
   * to take effect.  Suppressed automatically on 2-level (B&W)
   * displays where only black and white are available.
   */
  color_thresholds?: GraphColorThreshold[];
  /**
   * How threshold colors transition between bands.
   *
   * - ``"smooth"`` — one gradient stop per threshold value, producing
   *   a continuous color blend.
   * - ``"hard"`` — duplicate stops at each boundary, producing an
   *   instantaneous step transition.
   *
   * Default: ``"smooth"``.
   */
  color_thresholds_transition?: "smooth" | "hard";
  /** Numeric boundary for threshold 1. */
  threshold_1_value?: number;
  /** CSS hex color for threshold 1 (e.g. ``"#0000ff"``). */
  threshold_1_color?: string;
  /** Explicit grayscale shade override for threshold 1. */
  threshold_1_shade?: "black" | "dark" | "medium" | "light";
  /** Numeric boundary for threshold 2. */
  threshold_2_value?: number;
  /** CSS hex color for threshold 2. */
  threshold_2_color?: string;
  /** Explicit grayscale shade override for threshold 2. */
  threshold_2_shade?: "black" | "dark" | "medium" | "light";
  /** Numeric boundary for threshold 3. */
  threshold_3_value?: number;
  /** CSS hex color for threshold 3. */
  threshold_3_color?: string;
  /** Explicit grayscale shade override for threshold 3. */
  threshold_3_shade?: "black" | "dark" | "medium" | "light";
  /** Numeric boundary for threshold 4. */
  threshold_4_value?: number;
  /** CSS hex color for threshold 4. */
  threshold_4_color?: string;
  /** Explicit grayscale shade override for threshold 4. */
  threshold_4_shade?: "black" | "dark" | "medium" | "light";
  /**
   * Exact number of decimal places to show for the header
   * value(s). Overrides HA's `display_precision` and device-class
   * defaults when set.
   */
  decimals?: number;
}

/**
 * Hourly temperature curve with forecast icons and day markers.
 *
 * `fonts` roles: `day`, `hour`, `grid`, `precip`.
 */
export interface MeteogramWidget extends WidgetBase {
  type: "meteogram";
  /** HA weather entity ID; must support hourly forecasts. */
  entity?: string;
  /** Hourly forecast window in hours, clamped to 8-120. Default: 24. */
  hours?: number;
  /** Show the cloud-coverage band above the curve. Default: true. */
  show_cloud_cover?: boolean;
  /** Show precipitation bars below the curve. Default: true. */
  show_precipitation?: boolean;
  /**
   * Format of the day-boundary labels: `"weekday_month_day"`
   * (default, e.g. "Sun Oct 18"), `"weekday_abbrev"` ("Sun"),
   * `"weekday_wide"` ("Sunday"), or `"month_day"` ("Oct 18").
   */
  day_label_format?:
    | "weekday_month_day"
    | "weekday_abbrev"
    | "weekday_wide"
    | "month_day";
  /**
   * Curve stroke width in pixels.  Omitted keeps the height-derived
   * width, so existing configs are unaffected.
   */
  line_width?: number;
  /**
   * Smooth the temperature curve with midpoint Q-curve
   * interpolation.  When false, the curve is drawn as straight
   * segments between hourly points.  Default: true.
   */
  smoothing?: boolean;
  /** Draw a light-gray filled area below the curve. Default: false. */
  show_fill?: boolean;
  /** Decorative frame style. */
  card_style?: CardStyle;
}

export type Widget =
  | FrameWidget
  | SeparatorWidget
  | WeatherWidget
  | WeatherWallWidget
  | DeviceBatteryWidget
  | WasteScheduleWidget
  | CalendarWidget
  | WeekCalendarWidget
  | TileWidget
  | HeadingWidget
  | EntitiesWidget
  | EntityWidget
  | SensorWidget
  | GaugeWidget
  | GraphWidget
  | MeteogramWidget;

/** Registry entry for one widget type shown in the widget picker grid. */
export interface WidgetTypeMeta {
  /** Human-readable type name (e.g. "Tile"). */
  label: string;
  /** One-line description shown in the widget picker grid. */
  description: string;
  /** MDI icon name (e.g. "mdi:thermometer") shown in the widget picker. */
  icon: string;
  /** Default config written to the widget list when the type is picked. */
  defaults: Widget;
}

/** Custom element interface for the widget-type picker dialog. */
export interface EinkWidgetPicker extends HTMLElement {
  /** Show the picker modal populated with the given widget types. */
  open(types: Record<string, WidgetTypeMeta>): void;
}

// ── Editor element interface ──────────────────────────────────────────────────

/** Custom element interface for the widget list editor panel. */
export interface EinkEditorElement extends HTMLElement {
  /** Live hass object injected by the Lovelace runtime. */
  hass: HomeAssistant | null;
  /** Replace the editor's widget list (called after a store reload). */
  setWidgets(widgets: Widget[]): void;
  /** Update the display dimensions used by schema builders. */
  setDisplay(display: DisplayConfig): void;
  /** Drive the save-state indicator in the editor toolbar. */
  setSaveState(state: "idle" | "saving" | "saved"): void;
}

// ── Global augmentations ──────────────────────────────────────────────────────

declare global {
  interface Window {
    customCards?: CustomCardInfo[];
  }
}
