FROM python:3.14-slim
RUN apt-get update && apt-get install -y --no-install-recommends libegl1 libegl-mesa0 libgl1 libgl1-mesa-dri libglu1-mesa libosmesa6 ffmpeg fonts-dejavu-core && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir uv==0.12.12
WORKDIR /opt/bricklib
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-install-workspace --all-packages --no-dev
COPY libs libs
COPY apps apps
ARG SCATTERING=0
RUN if [ "$SCATTERING" = 1 ]; then uv sync --locked --all-packages --no-dev --extra scattering; \
    else uv sync --locked --all-packages --no-dev; fi
ENV PATH="/opt/bricklib/.venv/bin:$PATH" PYOPENGL_PLATFORM=osmesa LIBGL_ALWAYS_SOFTWARE=1 PYTHONUNBUFFERED=1
