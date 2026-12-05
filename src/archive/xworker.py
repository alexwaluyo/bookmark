"""Daily sync of the account's own X bookmarks."""

from __future__ import annotations

import logging
import time

from archive.config import load_settings
from archive.karakeep import Karakeep
from archive.state import State
from archive.xsync import XClient, resolve_user_id, sync_once

log = logging.getLogger(__name__)


def build_session(settings):
    from requests_oauthlib import OAuth1Session

    return OAuth1Session(
        settings.x_api_key,
        client_secret=settings.x_api_secret,
        resource_owner_key=settings.x_access_token,
        resource_owner_secret=settings.x_access_token_secret,
    )


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    settings = load_settings()
    while True:
        if not settings.x_configured or not settings.karakeep_api_key:
            log.info("X sync is waiting for API keys.")
            time.sleep(60)
            settings = load_settings()
            continue
        karakeep = Karakeep(settings.karakeep_base_url, settings.karakeep_api_key)
        state = State(settings.state_path)
        try:
            client = XClient(build_session(settings))
            user_id = resolve_user_id(client, settings.x_user_id)
            saved = sync_once(
                client,
                karakeep,
                user_id,
                limit=settings.x_max_bookmarks,
                seen=state.known_tweets(),
                on_saved=state.mark_tweet,
            )
            log.info("Saved %s X bookmarks", saved)
        except Exception:
            log.exception("X sync failed.")
        finally:
            karakeep.close()
            state.close()
        time.sleep(settings.x_sync_interval_sec)
        settings = load_settings()


if __name__ == "__main__":
    main()
