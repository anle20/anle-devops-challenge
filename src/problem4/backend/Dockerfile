FROM node:22-alpine

ARG VERSION=dev
ENV NODE_ENV=production
WORKDIR /app

# pick up OS fixes, and drop npm: unused at runtime and a common source of CVEs
RUN apk upgrade --no-cache && \
    rm -rf /usr/local/lib/node_modules/npm /usr/local/bin/npm /usr/local/bin/npx

COPY package.json ./
COPY src ./src
RUN echo "$VERSION" > VERSION

# no runtime dependencies yet; add a "npm ci --omit=dev" build stage when there are
USER node
EXPOSE 3000
CMD ["node", "src/server.js"]
