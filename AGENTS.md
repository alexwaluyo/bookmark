# Handoff

Read this before changing the project. It is the state on 16 December 2026. `README.md` is the runbook. This file is what has actually happened.

After every commit, and again after every merge to `main`, update this file in that same change so it matches what just landed. Record what changed, what was verified, and what is still open. Do not leave this file one commit behind. A docs-only change still gets a line in Recent changes.

## What this is

A private reading library for one person. Karakeep (image only, AGPL-3.0) stores bookmarks, crawls pages, summarises, and tags. This MIT repo does not vendor Karakeep. It adds three workers beside the official image:

- `ask` answers a question from saved text, on port 8088
- `transcripts` writes a transcript for each saved YouTube video
- `xsync` copies the owner's own X bookmarks once a day

Inference stays on the machine. Ollama serves `qwen2.5:7b-instruct` and `embeddinggemma`. Do not add a cloud model API.

The machine in use is the owner's MacBook Pro with 16 GB of RAM. It sleeps. It is not an always-on server. The library works only while the laptop is awake, plugged in, and Docker Desktop is running.

## Decisions that stay

- Do not rebuild Shiori, and do not replace Karakeep, Meilisearch, or Chromium.
- Context length stays 4096. One heavy job at a time. The 7B model unloads after 5 minutes. Whisper (`small`, int8) runs only after that unload, and only when YouTube captions are missing.
- On the Karakeep container set `OPENAI_API_KEY=ollama` and `OPENAI_BASE_URL=http://ollama:11434/v1`. Do not also set `OLLAMA_BASE_URL` there. Workers call Ollama's native API at `http://ollama:11434`, not the `/v1` prefix.
- Secrets live in `.env` on the laptop. Never ask for them in chat, and never commit `.env`.
- X sync stays idle until the owner puts their own OAuth 1.0a tokens in `.env`. Do not invent tokens. The flat bookmark list has been reported to stop near 199 posts; folders are the fallback. Linked posts become link bookmarks. Posts without a link become text bookmarks. Tag both `x`.

## What is in git

`main` contains the stack from pull request #1 and the transcript image fix from pull request #2 (merged 16 December 2026).

Pull request #2 does two things:

- pins `av>=18,<19`, because `faster-whisper` 1.2.1 still passes `metadata_errors` to `av.open` and PyAV 19 removed that argument
- installs the Deno build that matches the image CPU, because yt-dlp needs Deno to read YouTube captions and the image previously always installed the Intel binary

Tests live in `tests/` and were green (19 passed) when the stack first landed. Docker is not part of that test run.

## What the owner has verified

On the laptop, in December 2026:

- Docker Desktop is installed. Its memory limit is 12 GB. At 10 GB the 7B model did not finish inside five minutes.
- The library UI is `http://127.0.0.1:3080`. The ask page is `http://127.0.0.1:8088`.
- A Karakeep account exists. `KARAKEEP_API_KEY` is set. The transcript worker can list bookmarks (`HTTP 200`).
- Saved items include Devouring Details (`devouringdetails.com`, 13 December), the Noah Levin YouTube talk (`qXQ1WzNxicE`, `youtu.be`, 14 December), DialKit (`dialkit.dev`, 16 December), and a text bookmark titled `Transcript qXQ1WzNxicE` (16 December).
- Ask answered "Tell me what Devouring Details is." and cited `https://devouringdetails.com/`.
- Ask answered takeaways from the Noah Levin video at 7:48am Melbourne time on 17 December and cited `Transcript qXQ1WzNxicE` (`https://youtu.be/qXQ1WzNxicE`). Earlier that night the same question timed out. The ten-minute wait is what finished it.
- At 9:23am Melbourne time on 18 December, Ask answered three takeaways from the PDF "Gaining context & trust as a Designer." The bookmark itself came through as Untitled, with no URL. The answer also listed the transcript and Devouring Details.

Items are added by pasting a URL into Karakeep's **New bookmark** box. The Chrome extension is not usable yet. See below.

## Laptop settings that are not in git

The running compose file on the laptop was edited by hand. Those edits are not on `main`. Do not "fix" them back to the repo defaults without reading this.

- Host port **3080** maps to Karakeep's container port 3000. `main` still publishes `3000:3000`.
- `NEXTAUTH_URL` in `.env` is `http://127.0.0.1:3080`.
- `HOSTNAME=0.0.0.0` was added on the web service while chasing an empty browser response. The change that actually opened the UI was moving off port 3000. Leave the laptop's compose file alone unless you are sure.
- Docker Desktop memory is 12 GB. Ollama inside Docker does not use the Mac GPU, so the 7B model is pure CPU and the first answer after a cold start is slow.
- Cursor's port forwarding had bound `127.0.0.1:3000` and `127.0.0.1:8088` and returned empty replies, while Docker was healthy behind them. **Auto-Forward Ports** was turned off. If `curl http://127.0.0.1:3080` or `:8088/health` returns `Empty reply from server`, run `lsof -nP -iTCP:3080 -sTCP:LISTEN` and `lsof -nP -iTCP:8088 -sTCP:LISTEN`. A `Cursor` process on `127.0.0.1` is the thief. The word `localhost` is also the wrong address on this Mac. Use `127.0.0.1`.

`.env` exists only on the laptop. `KARAKEEP_API_KEY`, `NEXTAUTH_SECRET`, `MEILI_MASTER_KEY`, and `ASK_TOKEN` are set. The X variables are empty on purpose.

## Known gaps

- The owner wants to save a page while browsing. Karakeep's Chrome extension is the plugin for that. Version 1.2.14 previously failed with "Couldn't connect to this Karakeep server" and Chrome only listed site access for `https://karakeep.invalid/*`. Do not write a second extension unless that one still cannot reach `http://127.0.0.1:3080` after the owner allows that address. The address must be `http://127.0.0.1:3080`, not `localhost` and not `https`. Saving from the Karakeep page works.
- X sync has never run.
- The transcript worker marks a failed video `error` and then tries it again on the next loop. Each Whisper attempt unloads the 7B model, so the next question starts cold.
- The laptop sleeps. After sleep, Docker's published ports can accept a connection and return an empty reply until Docker Desktop is quit and opened again, then `docker compose up -d`.

## Next work

1. Connect the Karakeep Chrome extension to `http://127.0.0.1:3080` and save the page the owner is reading. If Chrome still refuses, add a small extension in this repo that posts the current page URL to Karakeep. Do not invent a new library.
2. The transcript worker still retries a failed video and unloads the 7B model each time. Leave that until it gets in the way of a question.
3. Leave X until the owner asks for it.
4. Do not commit `.env`. Do not overwrite the laptop's port 3080 mapping just to match `main`.

## Recent changes

- 16 December 2026. Added this handoff and the rule to update it in the same change as every commit and every merge to `main`. Pull request #3. No runtime change.
- 16 December 2026, 11:40pm Melbourne time. The Noah Levin question failed again on the laptop's current ask image. The ask code now embeds long saves in small batches and still answers when embedding times out. Not verified on the laptop until that image is rebuilt.
- 17 December 2026, 12:41am Melbourne time. The rebuilt page showed "The local model took too long." The answer model was then given ten minutes, and the embedding model is unloaded before it loads.
- 17 December 2026, 7:48am Melbourne time. The Noah Levin question returned takeaways and cited `Transcript qXQ1WzNxicE`. Article questions and saved-video questions both work on the laptop.
- 18 December 2026, 9:23am Melbourne time. A PDF question returned three takeaways. The owner next wants to save pages from the browser. Use the Karakeep extension before writing a new one.
