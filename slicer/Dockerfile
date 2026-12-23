# Headless OrcaSlicer (from the linuxserver image, which ships the binary + libs)
# wrapped in a small MCP server. The image's desktop/s6 stack is NOT started.
FROM lscr.io/linuxserver/orcaslicer:v2.5.1-ls52
RUN /lsiopy/bin/python3 -m venv /opt/slicer-venv \
 && /opt/slicer-venv/bin/pip install --no-cache-dir \
        "mcp>=1.26,<2" "trimesh==5.2.1" "numpy==2.5.5" "networkx==3.7" "scipy==1.18.1"
COPY profiles /profiles
COPY server.py /opt/slicer/server.py
USER 1000:1000
WORKDIR /tmp
ENV EXPORTS_DIR=/exports PROFILES_DIR=/profiles PORT=8000 ALLOWED_HOSTS=slicer:8000
ENTRYPOINT ["/opt/slicer-venv/bin/python", "/opt/slicer/server.py"]
