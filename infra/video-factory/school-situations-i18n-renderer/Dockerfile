ARG REVIEWED_FONT_BASE
FROM ${REVIEWED_FONT_BASE}
USER root
WORKDIR /app
# Reuses the digest-reviewed exam-situations HU image (fonts-noto-core + fonts-noto-cjk) without reinstalling fonts.
COPY src ./sci-src
COPY public ./public
COPY validation ./sci-validation
RUN rm -rf /app/validation && mkdir -p /app/validation && cp /app/sci-validation/* /app/validation/ && chmod -R a+rX /app/sci-src /app/public /app/validation
USER 65532:65532
ENV HOME=/tmp
CMD ["bun", "sci-src/index.ts"]
