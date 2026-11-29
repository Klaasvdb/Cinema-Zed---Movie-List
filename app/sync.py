"""One sync run: scrape Cinema Zed, match films, update Radarr and Plex."""

import logging
from collections import defaultdict
from datetime import date

from .cinema_zed import scrape_films
from .matching import find_match
from .metadata import MetadataClient
from .plex import PlexClient
from .radarr import RadarrClient
from .state import State, season_label

log = logging.getLogger("sync")


def _match_new_films(config, state, films):
    """Record scraped films and look up the ones not matched yet."""
    metadata = MetadataClient(config.metadata_url, config.user_agent)
    newly_matched, unmatched = [], []
    for film in films:
        entry = state.record(film)
        if entry.get("match"):
            continue
        try:
            movie = find_match(metadata, film)
        except Exception as exc:  # noqa: BLE001 - try again on the next run
            log.warning("Lookup failed for %r: %s", film.title, exc)
            continue
        if not movie:
            unmatched.append(film.title)
            continue
        entry["match"] = {
            "tmdb_id": movie.tmdb_id,
            "imdb_id": movie.imdb_id,
            "title": movie.title,
            "year": movie.year,
        }
        newly_matched.append(entry)
        log.info("Matched %r -> %s (%s) [tmdb %s]",
                 film.title, movie.title, movie.year, movie.tmdb_id)
    if unmatched:
        log.warning("No certain match for %d title(s): %s",
                    len(unmatched), ", ".join(unmatched))
    return newly_matched


def _sync_radarr(config, state):
    radarr = RadarrClient(
        config.radarr_url, config.radarr_api_key,
        quality_profile=config.radarr_quality_profile,
        root_folder=config.radarr_root_folder,
        tag=config.radarr_tag, search=config.radarr_search,
    )
    existing = radarr.existing_tmdb_ids()
    wanted = list(dict.fromkeys(e["match"]["tmdb_id"] for e in state.matched()))
    to_add = [tmdb_id for tmdb_id in wanted if tmdb_id not in existing]
    added = radarr.add_movies(to_add)
    for title in added:
        log.info("  + Radarr: %s", title)
    log.info("Radarr: %d added, %d already present", len(added), len(wanted) - len(to_add))


def _sync_plex(config, state):
    plex = PlexClient(config.plex_url, config.plex_token)
    index = plex.movie_index()

    by_playlist = defaultdict(list)
    not_in_plex = 0
    for entry in state.matched():
        match = entry["match"]
        key = index.get(f"tmdb:{match['tmdb_id']}") or index.get(f"imdb:{match.get('imdb_id')}")
        if not key:
            not_in_plex += 1
            continue
        season = season_label(date.fromisoformat(entry["first_seen"]))
        by_playlist[f"{config.plex_playlist_name} – {season}"].append(key)

    for title, keys in sorted(by_playlist.items()):
        added = plex.add_to_playlist(title, keys)
        if added:
            log.info("Plex: added %d movie(s) to playlist %r", added, title)
    log.info("Plex: %d matched film(s) not (yet) in the Plex library", not_in_plex)


def run_sync(config):
    state = State(config.state_path)
    films = scrape_films(config)
    if not films:
        log.warning("No films scraped from Cinema Zed.")
    _match_new_films(config, state, films)
    state.save()
    log.info("Archive holds %d film(s), %d matched",
             len(state.films), len(state.matched()))

    for name, enabled, step in (
        ("Radarr", config.radarr_enabled, _sync_radarr),
        ("Plex", config.plex_enabled, _sync_plex),
    ):
        if not enabled:
            continue
        try:
            step(config, state)
        except Exception:  # noqa: BLE001 - one failing service must not block the other
            log.exception("%s sync failed", name)
