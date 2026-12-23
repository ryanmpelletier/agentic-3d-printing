# Image -> 3D (Hunyuan3D 2.1, shape stage only) + text -> image (SDXL), served to the studio over HTTP.
FROM pytorch/pytorch:2.5.1-cuda12.4-cudnn9-runtime
ENV DEBIAN_FRONTEND=noninteractive PIP_NO_CACHE_DIR=1 PYTHONUNBUFFERED=1
RUN apt-get update && apt-get install -y --no-install-recommends git libgl1 libglib2.0-0 libgomp1 \
    && rm -rf /var/lib/apt/lists/*
ARG HY3D_COMMIT=82920d643c0dc2f7bfd7255f45f62d386edfe60c
RUN git clone https://github.com/Tencent-Hunyuan/Hunyuan3D-2.1 /opt/hy3d && cd /opt/hy3d && git checkout $HY3D_COMMIT \
    && rm -rf .git hy3dpaint assets/*.gif
RUN pip install transformers==4.46.0 diffusers==0.30.0 accelerate==1.1.1 huggingface-hub==0.30.2 safetensors==0.4.4 \
    numpy==1.26.4 scipy==1.14.1 einops==0.8.0 opencv-python-headless==4.10.0.84 scikit-image==0.24.0 \
    rembg==2.0.65 onnxruntime==1.16.3 trimesh==4.4.7 pymeshlab==2022.2.post3 omegaconf==2.3.0 pyyaml==6.0.2 \
    tqdm==4.66.5 pytorch-lightning==1.9.5 timm==1.0.11 torchdiffeq==0.2.5 peft==0.13.2
ENV PYTHONPATH=/opt/hy3d/hy3dshape HF_HOME=/models/hf U2NET_HOME=/models/u2net
WORKDIR /app
