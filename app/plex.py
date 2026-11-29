"""Minimal Plex Media Server client: find movies by TMDb id, fill playlists."""

import logging
import re

import requests

log = logging.getLogger("plex")

_TMDB_GUID = re.compile(r"(?:tmdb|themoviedb)://(\d+)")
_IMDB_GUID = re.compile(r"imdb://(tt\d+)")


class PlexError(RuntimeError):
    pass


class PlexClient:
    def __init__(self, url, token):
        self.url = url.rstrip("/")
        self.session = requests.Session()
        self.session.headers.update(
            {"X-Plex-Token": token, "Accept": "application/json"}
        )
        self._machine_id = None

    def _call(self, method, path, **kwargs):
        response = self.session.request(
            method, f"{self.url}{path}", timeout=60, **kwargs
        )
        if not response.ok:
            raise PlexError(f"{method} {path} failed: HTTP {response.status_code}")
        if not response.content:
            return {}
        return response.json().get("MediaContainer", {})

    @property
    def machine_id(self):
        if not self._machine_id:
            self._machine_id = self._call("GET", "/identity")["machineIdentifier"]
        return self._machine_id

    def _uri(self, rating_keys):
        keys = ",".join(str(k) for k in rating_keys)
        return (
            f"server://{self.machine_id}/com.plexapp.plugins.library"
            f"/library/metadata/{keys}"
        )

    # ------------------------------------------------------------------ library
    def movie_index(self):
        """Map "tmdb:<id>" and "imdb:<id>" to the ratingKey of every movie."""
        index = {}
        sections = self._call("GET", "/library/sections").get("Directory", [])
        for section in sections:
            if section.get("type") != "movie":
                continue
            items = self._call(
                "GET",
                f"/library/sections/{section['key']}/all",
                params={"type": 1, "includeGuids": 1},
            ).get("Metadata", [])
            for item in items:
                guids = [g.get("id", "") for g in item.get("Guid", [])]
                guids.append(item.get("guid", ""))  # legacy agents
                for guid in guids:
                    for pattern, prefix in ((_TMDB_GUID, "tmdb"), (_IMDB_GUID, "imdb")):
                        match = pattern.search(guid)
                        if match:
                            index.setdefault(f"{prefix}:{match.group(1)}", item["ratingKey"])
        return index

    # ---------------------------------------------------------------- playlists
    def _playlists(self):
        return {
            p["title"]: p["ratingKey"]
            for p in self._call(
                "GET", "/playlists", params={"playlistType": "video"}
            ).get("Metadata", [])
            if not p.get("smart")
        }

    def _playlist_keys(self, playlist_key):
        items = self._call("GET", f"/playlists/{playlist_key}/items").get("Metadata", [])
        return {str(i["ratingKey"]) for i in items}

    def add_to_playlist(self, title, rating_keys):
        """Append movies to a (new or existing) playlist; returns # added."""
        rating_keys = [str(k) for k in dict.fromkeys(rating_keys)]
        playlist_key = self._playlists().get(title)
        if playlist_key is None:
            log.info("Creating Plex playlist %r", title)
            self._call(
                "POST",
                "/playlists",
                params={"type": "video", "title": title, "smart": 0,
                        "uri": self._uri(rating_keys)},
            )
            return len(rating_keys)
        present = self._playlist_keys(playlist_key)
        missing = [k for k in rating_keys if k not in present]
        if missing:
            self._call(
                "PUT", f"/playlists/{playlist_key}/items",
                params={"uri": self._uri(missing)},
            )
        return len(missing)
