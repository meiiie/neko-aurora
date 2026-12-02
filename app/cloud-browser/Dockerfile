ARG AURORA_BROWSER_IMAGE=browser
FROM node:24-bookworm-slim AS browser

ENV NODE_ENV=production \
    PLAYWRIGHT_BROWSERS_PATH=/ms-playwright \
    DATA_DIR=/data \
    PORT=8080 \
    HOME=/home/aurora

WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --omit=dev \
    && apt-get update \
    && apt-get install -y --no-install-recommends gosu tini ca-certificates \
    && npx playwright install --with-deps chromium \
    && useradd --create-home --uid 10001 --shell /usr/sbin/nologin aurora \
    && install -d -m 0700 -o aurora -g aurora /data \
    && npm cache clean --force \
    && rm -rf /var/lib/apt/lists/*

COPY --chown=root:root *.mjs entrypoint.sh seccomp.playwright.json LICENSE.playwright.txt THIRD-PARTY.md README.md ./
COPY --chown=root:root tests/*.mjs ./tests/
RUN chmod 0755 /app/entrypoint.sh

EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \
    CMD node -e "fetch('http://127.0.0.1:'+process.env.PORT+'/healthz').then(r=>{if(!r.ok)process.exit(1)}).catch(()=>process.exit(1))"
ENTRYPOINT ["/usr/bin/tini", "--", "/app/entrypoint.sh"]

# The Railway service owns the disk. Chromium gets a separate Linux kernel,
# including when the host container disallows Chromium's own namespaces.
FROM debian:bookworm-slim AS vm-pack
RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
    linux-image-cloud-amd64 kmod busybox-static cpio squashfs-tools && rm -rf /var/lib/apt/lists/*
COPY --from=browser / /guest/
COPY vm/pack.sh vm/early-init.sh vm/guest-init.sh /build/
RUN sh /build/pack.sh

FROM debian:bookworm-slim AS volume-vm
RUN apt-get update && apt-get install -y --no-install-recommends \
    qemu-system-x86 socat e2fsprogs util-linux cpio tini curl && rm -rf /var/lib/apt/lists/*
COPY --from=vm-pack /out/ /opt/aurora-vm/
COPY vm/start.sh /usr/local/bin/aurora-volume-vm
RUN chmod 0755 /usr/local/bin/aurora-volume-vm
ENV PORT=8080
EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=5s --start-period=90s CMD curl -fsS "http://127.0.0.1:${PORT}/healthz" || exit 1
ENTRYPOINT ["/usr/bin/tini", "--", "/usr/local/bin/aurora-volume-vm"]
CMD ["run"]

FROM ${AURORA_BROWSER_IMAGE} AS runtime
