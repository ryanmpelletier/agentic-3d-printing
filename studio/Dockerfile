# Studio = cad image + mesh tooling for the BAR miniature pipeline + a bold font for plate labels.
FROM ai3d/cad:a86c963
USER root
RUN apt-get update && apt-get install -y --no-install-recommends fonts-dejavu-core && rm -rf /var/lib/apt/lists/* \
 && pip install --no-cache-dir scikit-image==0.25.2 manifold3d==3.2.1
USER cad
