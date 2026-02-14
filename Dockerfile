FROM hub.bilibili.co/nyx-compile/python:3.12.10

# Install Node.js for building frontend
RUN apt-get update && apt-get install -y curl && \
    curl -fsSL https://deb.nodesource.com/setup_20.x | bash - && \
    apt-get install -y nodejs && \
    npm install -g pnpm && \
    apt-get clean && rm -rf /var/lib/apt/lists/*

COPY ./ /workdir
WORKDIR /workdir

# Build frontend
RUN cd web && pnpm install --frozen-lockfile && pnpm build
RUN rm -rf web

RUN ls
RUN pip --no-cache-dir install uv -i https://pypi.bilibili.co/repository/pypi-public/simple/
RUN uv sync --frozen --no-dev --no-install-project
