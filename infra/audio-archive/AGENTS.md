# Audio archive receiver

- The audio archive transfer (infra/audio-archive/receive.py) gets manifests and signed links only through the worker-token Brain relay /api/public/worker/audio-archive-transfer, pins manifest SHA-256s, downloads directly from storage with Range resume, finalizes via hard-link no-clobber, and stops permanently (exit 3) on any mismatch, because the archive is final and the KyLogic key must stay off the VPS.
