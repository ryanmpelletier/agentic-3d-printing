"""Start mcp-for-blender with its embedded MCP Apps (the "Viewport" widget) removed.

The `look` tool advertises a ui:// app. Open WebUI embeds it in the chat, and the
widget then polls `viewport_latest` every few seconds; Open WebUI asks the user to
confirm every tool call an embedded app makes (no setting to disable), producing
endless "Approve blender: viewport_latest" popups. The full Blender desktop is
already open in another tab, so we drop the app metadata. `look` still returns
its screenshot to the model.
"""
import blender_mcp.server as server

for tool in server.mcp._tool_manager._tools.values():
    if tool.meta:
        tool.meta = {k: v for k, v in tool.meta.items() if k not in ("ui", "openai/ui")} or None

server.main()
