FROM node:24-alpine
WORKDIR /app
COPY . .
RUN mkdir -p .data && chown node:node .data
USER node
ENV BIND=0.0.0.0 PORT=8310
EXPOSE 8310
VOLUME /app/.data
HEALTHCHECK CMD wget -q -O /dev/null http://127.0.0.1:8310/healthz || exit 1
CMD ["node", "server.js"]
