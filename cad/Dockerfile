# build123d-mcp: sandboxed build123d CAD session over Streamable HTTP.
FROM python:3.12-slim-bookworm
# Pinned to a reviewed main-branch commit: 0.3.91 on PyPI lacks --allowed-hosts.
ARG BUILD123D_MCP_REF=a86c963
# VTK offscreen rendering needs GL/X libs even when headless.
RUN apt-get update && apt-get install -y --no-install-recommends \
        libgl1 libglu1-mesa libxrender1 libxext6 libx11-6 libegl1 libosmesa6 libgomp1 \
 && rm -rf /var/lib/apt/lists/*
RUN apt-get update && apt-get install -y --no-install-recommends git && rm -rf /var/lib/apt/lists/* \
 && pip install --no-cache-dir "build123d-mcp[http] @ git+https://github.com/pzfreo/build123d-mcp@${BUILD123D_MCP_REF}"
COPY patch_render.py /tmp/patch_render.py
RUN python /tmp/patch_render.py && rm /tmp/patch_render.py \
 && useradd --uid 1000 --create-home --shell /usr/sbin/nologin cad
USER cad
# Exports are confined to the cwd (+ /tmp) by build123d-mcp's path policy.
WORKDIR /exports
ENV BUILD123D_TRANSPORT=http \
    BUILD123D_HOST=0.0.0.0 \
    BUILD123D_PORT=8000 \
    BUILD123D_ALLOWED_HOSTS=cad:8000 \
    MPLCONFIGDIR=/tmp/mpl
ENTRYPOINT ["build123d-mcp"]
