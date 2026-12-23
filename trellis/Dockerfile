# TRELLIS.2 (Microsoft, MIT) image -> textured 3D mesh. Built for RTX 3090 (sm_86).
# Follows the repo's setup.sh (--basic --flash-attn --nvdiffrast --nvdiffrec --cumesh --o-voxel --flexgemm) with pins.
FROM pytorch/pytorch:2.6.0-cuda12.4-cudnn9-devel

ENV DEBIAN_FRONTEND=noninteractive TORCH_CUDA_ARCH_LIST="8.6" MAX_JOBS=16 FORCE_CUDA=1 PIP_NO_CACHE_DIR=1
RUN apt-get update && apt-get install -y --no-install-recommends git libjpeg-dev libgl1 libglib2.0-0 \
      libegl1 libgles2 && rm -rf /var/lib/apt/lists/*

RUN pip install imageio imageio-ffmpeg tqdm easydict opencv-python-headless ninja trimesh transformers \
      tensorboard pandas lpips zstandard kornia timm "rembg==2.0.65" "onnxruntime==1.20.1" \
 && pip install git+https://github.com/EasternJournalist/utils3d.git@9a4eb15e4021b67b12c460c7057d642626897ec8

RUN pip install flash-attn==2.7.3 --no-build-isolation

WORKDIR /opt/src
RUN git clone -b v0.4.0 --depth 1 https://github.com/NVlabs/nvdiffrast.git && pip install ./nvdiffrast --no-build-isolation
RUN git clone -b renderutils https://github.com/JeffreyXiang/nvdiffrec.git && cd nvdiffrec \
 && git checkout b296927cc7fd01c2ac1087c8065c4d7248f72da4 && pip install . --no-build-isolation
RUN git clone --recursive https://github.com/JeffreyXiang/CuMesh.git && cd CuMesh \
 && git checkout 12289e1062f0603f2f0d0771b02e1395d247f26f && git submodule update --init --recursive \
 && pip install . --no-build-isolation
RUN git clone --recursive https://github.com/JeffreyXiang/FlexGEMM.git && cd FlexGEMM \
 && git checkout 6dd94a859c26ee8246888502eada3dd8ad85532e && git submodule update --init --recursive \
 && pip install . --no-build-isolation
RUN git clone --recursive https://github.com/microsoft/TRELLIS.2.git /opt/trellis2 && cd /opt/trellis2 \
 && git checkout 75fbf0183001ed9876c8dbb35de6b68552ee08bd && git submodule update --init --recursive \
 && pip install ./o-voxel --no-build-isolation
# huggingface_hub's httpx2 calls brotli's Decompressor.process(..., output_buffer_limit=...): needs Brotli >= 1.2
RUN pip install "brotli>=1.2.0"

ENV PYTHONPATH=/opt/trellis2 HF_HOME=/models/hf U2NET_HOME=/models/u2net OPENCV_IO_ENABLE_OPENEXR=1 \
    PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
WORKDIR /app
