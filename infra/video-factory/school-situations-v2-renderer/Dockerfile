ARG REVIEWED_FONT_BASE
FROM ${REVIEWED_FONT_BASE}
USER root
WORKDIR /app
# Reuse the existing digest-reviewed font/dependency image without reinstalling fonts.
COPY src ./school-src
COPY public ./public
COPY validation ./school-validation
RUN mkdir -p /app/validation && cp /app/school-validation/* /app/validation/ && chmod -R a+rX /app/school-src /app/public /app/validation
USER 65532:65532
ENV HOME=/tmp
CMD ["bun", "school-src/index.ts"]
