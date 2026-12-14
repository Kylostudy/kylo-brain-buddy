// Hangarchívum-átadás: a VPS fogadója itt kéri a jegyzéket és a lejáró
// letöltési linkeket. A hanganyag maga NEM megy át a Brainen; csak a jegyzék
// és az aláírt linkek. A KyLogic-kulcs (AUDIO_ARCHIVE_ACCESS_KEY) a Brainen
// marad, a VPS a meglévő worker-tokennel hitelesít.

import { createFileRoute } from "@tanstack/react-router";
import { timingSafeEqual } from "node:crypto";
import { z } from "zod";

const UPSTREAM = "https://yqhipzwmgpopelfcenie.supabase.co/functions/v1/audio-archive-transfer";
const TRANSFER_ID = "audio-vps-transfer-20261214-v1";
const KEY_RE = /^(?!.*\.\.)(?!\/)[A-Za-z0-9._\-\/]{1,400}$/;

function authorized(request: Request): boolean {
  const token = (process.env.WORKER_API_TOKEN_V2 || process.env.WORKER_API_TOKEN)?.trim();
  if (!token) return false;
  const header = request.headers.get("authorization") ?? "";
  const provided = (header.startsWith("Bearer ") ? header.slice(7) : "").trim();
  const a = Buffer.from(provided);
  const b = Buffer.from(token);
  return a.length === b.length && timingSafeEqual(a, b);
}

const Body = z.discriminatedUnion("op", [
  z.object({ op: z.literal("manifest"), transfer_id: z.literal(TRANSFER_ID), part: z.enum(["summary", "packages", "clips"]) }),
  z.object({ op: z.literal("sign"), transfer_id: z.literal(TRANSFER_ID), keys: z.array(z.string().regex(KEY_RE)).min(1).max(100) }),
]);

function json(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json", "cache-control": "no-store" } });
}

export const Route = createFileRoute("/api/public/worker/audio-archive-transfer")({
  server: {
    handlers: {
      POST: async ({ request }) => {
        if (!authorized(request)) return json({ error: "unauthorized" }, 401);
        const parsed = Body.safeParse(await request.json().catch(() => null));
        if (!parsed.success) return json({ error: "invalid_request" }, 400);
        const key = process.env.AUDIO_ARCHIVE_ACCESS_KEY?.trim();
        if (!key) return json({ error: "access_key_missing" }, 503);
        let upstream: Response;
        try {
          upstream = await fetch(UPSTREAM, {
            method: "POST",
            headers: { "content-type": "application/json", "x-audio-transfer-key": key },
            body: JSON.stringify(parsed.data),
          });
        } catch {
          return json({ error: "upstream_unreachable" }, 502);
        }
        if (!upstream.ok) {
          // Csak az állapotkód megy vissza, a távoli szöveg nem.
          await upstream.body?.cancel().catch(() => {});
          return json({ error: "upstream_error", status: upstream.status }, 502);
        }
        // A jegyzék bájtra pontosan, továbbítva (a VPS SHA-256-tal ellenőrzi).
        return new Response(upstream.body, { status: 200, headers: { "content-type": "application/json", "cache-control": "no-store" } });
      },
    },
  },
});
