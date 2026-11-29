ARG REVIEWED_FONT_BASE
FROM ${REVIEWED_FONT_BASE}
USER root
WORKDIR /app
COPY src ./exsit-i18n-src
COPY public ./public
COPY validation ./exsit-i18n-validation
RUN mkdir -p /app/validation && cp /app/exsit-i18n-validation/* /app/validation/ && chmod -R a+rX /app/exsit-i18n-src /app/public /app/validation
USER 65532:65532
ENV HOME=/tmp
CMD ["bun", "exsit-i18n-src/index.ts"]
