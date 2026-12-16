FROM python:3.12-slim-bookworm

RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates curl ffmpeg unzip util-linux \
    && rm -rf /var/lib/apt/lists/*

# yt-dlp needs a JavaScript runtime to read YouTube caption tracks.
ARG DENO_VERSION=2.1.4
ARG TARGETARCH
RUN case "$TARGETARCH" in \
      amd64) DENO_TARGET=x86_64-unknown-linux-gnu ;; \
      arm64) DENO_TARGET=aarch64-unknown-linux-gnu ;; \
      *) echo "unsupported architecture: $TARGETARCH" >&2; exit 1 ;; \
    esac \
    && curl -fsSL -o /tmp/deno.zip \
        "https://github.com/denoland/deno/releases/download/v${DENO_VERSION}/deno-${DENO_TARGET}.zip" \
    && unzip /tmp/deno.zip -d /usr/local/bin \
    && chmod +x /usr/local/bin/deno \
    && rm /tmp/deno.zip

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY src ./src
COPY docker-entrypoint.sh /docker-entrypoint.sh
RUN chmod +x /docker-entrypoint.sh \
    && useradd --create-home --uid 1000 archive
ENV PYTHONPATH=/app/src \
    HF_HOME=/data/huggingface \
    DATA_DIR=/data
ENTRYPOINT ["/docker-entrypoint.sh"]
