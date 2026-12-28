# Edit dashboard layouts with Home Assistant MCP

Use an AI assistant connected to [HA-MCP](https://github.com/homeassistant-ai/ha-mcp)
to arrange widgets on the same dashboard you edit in Lovelace. For example,
you can ask your assistant to make a focused change.

> Add tomorrow’s weather below my calendar. Keep the other widgets in place
> and show me a preview before saving.

E-Ink Dashboard exposes layout editing through Home Assistant’s WebSocket
API. HA-MCP calls these commands through its `ha_call_service` tool. Reading
and saving layouts requires a Home Assistant administrator account and an
MCP connection that allows WebSocket calls.

## Select a dashboard

Call `ha_get_integration(domain="eink_dashboard")` and find the entry whose
title matches your dashboard. Use its configuration entry ID for `ENTRY_ID`
in the examples below. Each display has its own entry.

To discover available commands, call
`ha_list_services(catalog="ws_commands", query="eink_dashboard")`.

## Read the layout

Pass each JSON example to `ha_call_service`. If your HA-MCP server requires
a best-practices acknowledgment, include it in the tool arguments.

```json
{
  "ws_command": "eink_dashboard/get_layout",
  "data": {
    "entry_id": "ENTRY_ID"
  }
}
```

The response includes the ordered `widgets` array, its `revision`, the
`display` dimensions in pixels, `device` details, supported `widget_types`
and `max_widgets`. Keep the original array and revision while you edit.
Preserve the order and nested settings of widgets you want to keep.

## Preview widgets

This example previews a heading on an empty dashboard. The renderer returns
one SVG per widget in array order. Previewing leaves the saved layout and
display image unchanged.

```json
{
  "ws_command": "eink_dashboard/render_widgets",
  "data": {
    "entry_id": "ENTRY_ID",
    "widgets": [
      {"type": "heading", "heading": "Today", "x": 32, "y": 32, "w": 360, "h": 72}
    ]
  }
}
```

Omit `widgets` or pass an empty array to preview the saved widgets.
See [Available widgets](../README.md#available-widgets) for layout ideas.

## Save and verify

**Saving replaces the entire widget list.** On an existing dashboard, include
all the widgets you want to retain. The example below saves just the heading.
An empty array clears the layout.

Replace `REVISION` with the value returned by `get_layout`.

```json
{
  "ws_command": "eink_dashboard/set_layout",
  "data": {
    "entry_id": "ENTRY_ID",
    "expected_revision": "REVISION",
    "widgets": [
      {"type": "heading", "heading": "Today", "x": 32, "y": 32, "w": 360, "h": 72}
    ]
  }
}
```

E-Ink Dashboard checks the widget list, saves it and refreshes the dashboard
image. The response includes the new `revision` and widget `count`. Call
`get_layout` again to verify the result. Physical displays receive the image
through their usual [delivery method](../README.md#device-setup).

## Editing from multiple clients

- **Revision conflict** — Read the layout again, merge your changes with the
  latest widgets and preview the result before saving. The revision covers
  widgets only. Check the dimensions again if the display settings changed.
- **Timeout or refresh error** — Read the layout before retrying. The save
  may have completed before the image refresh failed.
- **Open Lovelace editor** — Reload the editor after an MCP edit. Saving
  from an older browser tab can overwrite the newer layout.
- **Undo** — Check for intervening edits, then submit the original widget
  array with the current revision.

The dashboard PNG endpoint is accessible without authentication. Avoid
sensitive content if others can reach the image URL.
