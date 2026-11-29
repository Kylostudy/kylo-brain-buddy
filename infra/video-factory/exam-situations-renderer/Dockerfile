ARG REVIEWED_FONT_BASE
FROM ${REVIEWED_FONT_BASE}
USER root
WORKDIR /app
# Reuse the existing digest-reviewed font/dependency image without reinstalling fonts.
COPY src ./exsit-src
COPY public ./public
COPY validation ./exsit-validation
RUN mkdir -p /app/validation && cp /app/exsit-validation/* /app/validation/ && chmod -R a+rX /app/exsit-src /app/public /app/validation
USER 65532:65532
ENV HOME=/tmp
CMD ["bun", "exsit-src/index.ts"]
