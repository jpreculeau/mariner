# Stage 1: Build frontend
# The page is the same for every architecture: it is built on the machine
# that builds the image, where its tools run natively.
FROM --platform=$BUILDPLATFORM node:22-slim AS frontend-builder
WORKDIR /build/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# The guide the page shows, the same for all as well.
FROM --platform=$BUILDPLATFORM python:3.13-slim AS guide-builder
WORKDIR /build
COPY docs/ ./docs/
RUN pip install --no-cache-dir -r docs/requirements.txt && \
    docs/_guide/build.sh /build/guide

# Stage 2: Build Python package
FROM python:3.11-slim AS python-builder
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential libffi-dev \
  && rm -rf /var/lib/apt/lists/*
# The versions dist/build-deb.sh names.
RUN pip install --no-cache-dir poetry==2.4.3 poetry-plugin-export==1.10.2
WORKDIR /build
COPY pyproject.toml poetry.lock ./
# Made where it stays: what is in it is written with its place.
RUN python -m venv /opt/venvs/meepearl && \
    poetry export --only main --output requirements.txt && \
    /opt/venvs/meepearl/bin/pip install --no-cache-dir -r requirements.txt
COPY . .
# That of the tag, when a version is published.
ARG VERSION=
RUN if [ -n "$VERSION" ]; then poetry version "$VERSION"; fi && \
    poetry build --format wheel && \
    /opt/venvs/meepearl/bin/pip install --no-cache-dir --no-deps dist/*.whl

# Stage 3: Runtime
FROM python:3.11-slim

RUN apt-get update && apt-get install -y --no-install-recommends \
    libxml2 libxslt1.1 zlib1g openssl \
  && rm -rf /var/lib/apt/lists/* \
  && useradd -r -s /sbin/nologin -d /nonexistent meepearl \
  && usermod -aG dialout meepearl \
  && install -d -o meepearl -g meepearl -m 0700 /var/lib/meepearl /var/cache/meepearl

COPY --from=python-builder /opt/venvs/meepearl /opt/venvs/meepearl
COPY --from=frontend-builder /build/frontend/dist /opt/venvs/meepearl/dist
COPY --from=guide-builder /build/guide /opt/venvs/meepearl/dist/guide
COPY config.toml /etc/meepearl/config.toml
COPY LICENSE.txt /usr/share/doc/meepearl/LICENSE.txt

ENV PATH="/opt/venvs/meepearl/bin:${PATH}"

EXPOSE 5000 5443
# What must outlast the container: the key of sessions, the password's hash,
# the settings changed from the page.
VOLUME /var/lib/meepearl
USER meepearl
# An image that could not start is not made.
RUN python -c "import mariner.server, mariner.cli"
ENTRYPOINT ["meepearl"]
