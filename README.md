# bookmark

A private reading library for one person, on a 16 GB CPU-only home server. Save pages from the Karakeep browser extension. Summaries, embeddings, and answers stay on the machine.

Karakeep is the library (its image is AGPL-3.0). This repository adds the pieces it does not ship:

- an ask page that answers from saved text
- transcripts for YouTube videos you save
- a daily sync of your own X bookmarks

## Run it

```bash
cp .env.example .env
openssl rand -base64 36   # use the output for NEXTAUTH_SECRET
openssl rand -base64 36   # use the output for MEILI_MASTER_KEY
# set ASK_TOKEN to a password you will type into the ask page
docker compose up -d
```

The first start pulls two local models, about 5 GB together: `qwen2.5:7b-instruct` and `embeddinggemma`. That download is the long part.

- Library: [http://localhost:3000](http://localhost:3000)
- Ask: [http://localhost:8088](http://localhost:8088)

Create the Karakeep account, then Settings → API keys. Put that key in `KARAKEEP_API_KEY` and run `docker compose up -d` again so the workers can see it.

Set `NEXTAUTH_URL` to the address you actually open. On a home network, Tailscale is the way to reach the server without publishing it.

## What the 16 GB budget is for

| Piece | Choice |
| --- | --- |
| Answers and summaries | `qwen2.5:7b-instruct` (Q4, about 4.7 GB of weights) |
| Embeddings | `embeddinggemma`, 768 dimensions |
| Context | 4096 tokens, so the model and Chromium fit together |
| Loaded models | embedding model stays up; the 7B model unloads after 5 minutes |
| YouTube | captions first; `faster-whisper` small, int8, only when captions are missing |
| Jobs | one heavy job at a time |

Chromium is capped at 2 GB. The transcript worker is capped at 3 GB and unloads the 7B model before Whisper starts. If tags come back malformed, set `INFERENCE_OUTPUT_SCHEMA=plain` in `.env` and recreate the web container.

## YouTube

Save the video with the Karakeep extension. The transcript worker writes a text bookmark, tags it `transcript`, and asks Karakeep to summarise it. The video file is not kept when captions exist. Audio is downloaded only for the Whisper fallback, then deleted.

## X bookmarks

Create a developer app that you own, and put the OAuth 1.0a consumer and access tokens in `.env`. The sync reads `GET /2/users/:id/bookmarks` as an owned read ($0.001 per bookmark, and a repeat of the same post is free for the rest of that UTC day). Older bookmarks are read from folders, because the flat list has been reported to stop near 199 posts. Linked articles become link bookmarks. Posts without a link become text bookmarks. Both are tagged `x`.

Leave the X variables empty and the sync waits, doing nothing.

Progress, the laptop's real ports, and what is still unfinished are in [AGENTS.md](AGENTS.md).

## Tests

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt pytest
.venv/bin/pytest
```
