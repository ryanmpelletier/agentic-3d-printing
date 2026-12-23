# Two build targets from one file so the Blender addon and the MCP server
# always come from the same pinned mcp-for-blender release.
ARG MCP_FOR_BLENDER_VERSION=2.3.1
ARG MCP_PROXY_VERSION=0.15.0

# ---------------------------------------------------------------------------
# mcp: blender-mcp (stdio) bridged to Streamable HTTP by mcp-proxy
# ---------------------------------------------------------------------------
FROM ghcr.io/astral-sh/uv:python3.12-bookworm-slim AS mcp
ARG MCP_FOR_BLENDER_VERSION
ARG MCP_PROXY_VERSION
RUN uv pip install --system --no-cache \
        "mcp-for-blender==${MCP_FOR_BLENDER_VERSION}" \
        "mcp-proxy==${MCP_PROXY_VERSION}" \
 && useradd --uid 10001 --create-home --shell /usr/sbin/nologin mcp
COPY mcp/run_without_apps.py /opt/run_without_apps.py
USER mcp
WORKDIR /home/mcp
ENV DISABLE_TELEMETRY=true \
    BLENDER_MCP_DISABLE_TELEMETRY=true \
    MCP_DISABLE_TELEMETRY=true \
    BLENDER_HOST=localhost \
    BLENDER_PORT=9876
ENTRYPOINT ["mcp-proxy", "--host=0.0.0.0", "--port=8800", \
            "--allowed-host=blender:8800", "--pass-environment", \
            "--", "python", "/opt/run_without_apps.py"]

# ---------------------------------------------------------------------------
# blender: linuxserver Blender (Selkies web desktop) + MCP addon auto-enabled
# ---------------------------------------------------------------------------
FROM lscr.io/linuxserver/blender:5.3.0-ls248 AS blender
COPY --from=mcp /usr/local/lib/python3.12/site-packages/blender_mcp/bundled/addon.py \
     /blender/5.3/scripts/addons_core/blender_mcp.py
COPY blender/zz_enable_blender_mcp.py /blender/5.3/scripts/startup/zz_enable_blender_mcp.py
# Software Vulkan (lavapipe) crashed Blender on this GPU-less VM; use OpenGL (llvmpipe).
COPY blender/autostart_wayland /defaults/autostart_wayland
