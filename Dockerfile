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
RUN pip install --no-cache-dir poetry
WORKDIR /build
COPY pyproject.toml poetry.lock ./
RUN poetry config virtualenvs.in-project true && \
    poetry install --only main --no-root
COPY . .
RUN poetry install --only main

# Stage 3: Runtime
FROM python:3.11-slim

RUN apt-get update && apt-get install -y --no-install-recommends \
    libxml2 libxslt1.1 zlib1g openssl \
  && rm -rf /var/lib/apt/lists/* \
  && useradd -r -s /sbin/nologin -d /nonexistent mariner \
  && usermod -aG dialout mariner \
  && install -d -o mariner -g mariner -m 0700 /var/lib/mariner /var/cache/mariner

COPY --from=python-builder /build/.venv /opt/venvs/mariner3d
COPY --from=frontend-builder /build/frontend/dist /opt/venvs/mariner3d/dist
COPY --from=guide-builder /build/guide /opt/venvs/mariner3d/dist/guide
COPY config.toml /etc/mariner/config.toml
COPY LICENSE.txt /usr/share/doc/mariner3d/LICENSE.txt

ENV PATH="/opt/venvs/mariner3d/bin:${PATH}"

EXPOSE 5000 5443
# What must outlast the container: the key of sessions, the password's hash,
# the settings changed from the page.
VOLUME /var/lib/mariner
USER mariner
ENTRYPOINT ["mariner"]
