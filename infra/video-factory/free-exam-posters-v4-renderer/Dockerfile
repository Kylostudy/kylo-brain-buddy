ARG REVIEWED_FONT_BASE
FROM ${REVIEWED_FONT_BASE}
USER root
WORKDIR /app
# Additive 189-video v4 campaign source on the reviewed core+CJK font image; no legacy renderer is changed.
COPY src ./fep-src
COPY public ./public
COPY validation ./fep-validation
RUN rm -rf /app/validation && mkdir -p /app/validation && cp /app/fep-validation/* /app/validation/ && chmod -R a+rX /app/fep-src /app/public /app/validation
RUN mkdir -p /usr/local/share/fonts/fep-v4 && cp /app/public/fonts/*.ttf /usr/local/share/fonts/fep-v4/ && fc-cache -f
USER 65532:65532
ENV HOME=/tmp
CMD ["bun", "fep-src/index.ts"]
