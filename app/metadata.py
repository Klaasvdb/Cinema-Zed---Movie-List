"""Film lookups against Radarr's public metadata service (TMDb data).

This is the same service Radarr itself uses to find movies, so it needs no
account or API key, and its TMDb ids are exactly what Radarr and Plex use.
"""

import logging
import time
from dataclasses import dataclass, field
from typing import Optional, Tuple

import requests

log = logging.getLogger("metadata")


@dataclass(frozen=True)
class Movie:
    tmdb_id: int
    title: str
    year: Optional[int]
    imdb_id: Optional[str] = None
    titles: Tuple[str, ...] = field(default=(), compare=False)
    directors: Tuple[str, ...] = field(default=(), compare=False)
    genres: Tuple[str, ...] = field(default=(), compare=False)


def _movie_from_json(data):
    titles = [data.get("Title"), data.get("OriginalTitle")]
    titles += [t.get("Title") for t in data.get("AlternativeTitles") or []]
    titles += [t.get("Title") for t in data.get("Translations") or []]
    crew = (data.get("Credits") or {}).get("Crew") or []
    directors = [c.get("Name") for c in crew if c.get("Job") == "Director"]
    return Movie(
        tmdb_id=data["TmdbId"],
        title=data.get("Title") or "",
        year=data.get("Year") or None,
        imdb_id=data.get("ImdbId") or None,
        titles=tuple(t for t in titles if t),
        directors=tuple(d for d in directors if d),
        genres=tuple(data.get("Genres") or ()),
    )


class MetadataClient:
    def __init__(self, base_url, user_agent="cinema-zed-sync"):
        self.base_url = base_url.rstrip("/")
        self.session = requests.Session()
        self.session.headers["User-Agent"] = user_agent

    def _get(self, path, **params):
        for attempt in range(3):
            response = self.session.get(
                f"{self.base_url}{path}", params=params, timeout=30
            )
            if response.status_code in (429, 502, 503, 504) and attempt < 2:
                time.sleep(5 * (attempt + 1))
                continue
            response.raise_for_status()
            return response.json()

    def search(self, query):
        """Movies whose title, original title or translation matches `query`."""
        return [
            _movie_from_json(m) for m in self._get("/search", q=query) if m.get("TmdbId")
        ]

    def movie(self, tmdb_id):
        return _movie_from_json(self._get(f"/movie/{tmdb_id}"))
