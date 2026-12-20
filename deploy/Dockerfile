FROM ghcr.io/astral-sh/uv:0.13.8@sha256:5cc1805e2426484abca4ad46ea783bab281fdb225fd82d8ce6d66a81254bac85 AS uv
FROM postgres:16-bookworm@sha256:cd0e9518bda5f2ea667ff84d22795d089720c883f288e215d97ce57437e8ef37 AS database
RUN --network=none set -eu; mkdir -p /tools/bin /tools/lib; \
    cp /usr/lib/postgresql/16/bin/pg_dump /usr/lib/postgresql/16/bin/pg_restore /tools/bin/; \
    for exe in /tools/bin/*; do ldd "$exe"; done | awk '/=> / {print $3}' | sort -u | \
    while read -r lib; do \
      case "$(basename "$lib")" in \
        libc.so.*|libm.so.*|libpthread.so.*|librt.so.*|libdl.so.*|libresolv.so.*) continue ;; \
      esac; \
      cp -L "$lib" /tools/lib/; \
    done

FROM python:3.12-slim-bookworm@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64 AS python
FROM python AS build
WORKDIR /opt/busconfig
COPY --from=uv /uv /usr/local/bin/uv
COPY pyproject.toml uv.lock ./
ENV UV_OFFLINE=1 UV_PYTHON_DOWNLOADS=never UV_NO_CACHE=1 UV_LINK_MODE=copy
RUN --network=none --mount=type=bind,from=wheels,target=/packages \
    uv export --frozen --no-dev --no-emit-project --no-annotate --no-header \
      --format requirements-txt > deps.txt && uv venv --python /usr/local/bin/python && \
    /usr/local/bin/python -m pip --isolated --disable-pip-version-check \
      --python .venv/bin/python install --no-cache-dir --no-index --no-compile \
      --only-binary=:all: --find-links /packages --require-hashes -r deps.txt
COPY README.md ./
COPY src/busconfig/ src/busconfig/
ARG SOURCE_DATE_EPOCH
# Synchronize the locked environment and install the actual built wheel.
# Install dependencies and the application with the same wheel installer.
RUN --network=none uv sync --offline --frozen --no-dev --no-editable --no-index \
      --no-install-project && \
    uv build --offline --no-index --wheel --out-dir /wheels && \
    /usr/local/bin/python -m pip --isolated --disable-pip-version-check \
      --python .venv/bin/python install --no-cache-dir --no-index --no-deps \
      --no-compile /wheels/*.whl && uv pip check && sha256sum /wheels/*.whl
COPY --from=database /tools/ /out/opt/pg/
RUN --network=none set -eu; \
    LD_LIBRARY_PATH=/out/opt/pg/lib /out/opt/pg/bin/pg_dump --version; \
    LD_LIBRARY_PATH=/out/opt/pg/lib /out/opt/pg/bin/pg_restore --version; \
    install -d -m 0700 -o 10001 -g 10001 /out/var/lib/busconfig; \
    mkdir /out/opt/busconfig; mv .venv /out/opt/busconfig/; \
    find /out -exec touch -h -d "@$SOURCE_DATE_EPOCH" {} +

FROM python AS runtime
COPY --from=build /out/ /
WORKDIR /opt/busconfig
ENV PATH="/opt/busconfig/.venv/bin:$PATH" HOME=/tmp \
    PYTHONDONTWRITEBYTECODE=1 PYTHONNOUSERSITE=1 PYTHONUNBUFFERED=1 TZ=UTC \
    BUSCONFIG_ENV=production BUSCONFIG_ACCESS=loopback BUSCONFIG_DATA_DIR=/var/lib/busconfig
USER 10001:10001
CMD ["busconfig", "doctor"]
