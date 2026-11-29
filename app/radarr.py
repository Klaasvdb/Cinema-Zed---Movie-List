"""Minimal Radarr (v3 API) client: add movies by TMDb id."""

import logging

import requests

log = logging.getLogger("radarr")


class RadarrError(RuntimeError):
    pass


class RadarrClient:
    def __init__(self, url, api_key, quality_profile="", root_folder="",
                 tag="cinema-zed", search=True):
        self.url = url.rstrip("/")
        self.session = requests.Session()
        self.session.headers["X-Api-Key"] = api_key
        self.quality_profile = quality_profile
        self.root_folder = root_folder
        self.tag = tag
        self.search = search

    def _call(self, method, path, **kwargs):
        response = self.session.request(
            method, f"{self.url}/api/v3{path}", timeout=60, **kwargs
        )
        if not response.ok:
            raise RadarrError(
                f"{method} {path} failed: HTTP {response.status_code} {response.text[:300]}"
            )
        return response.json() if response.content else None

    # ---------------------------------------------------------------- settings
    def _quality_profile_id(self):
        profiles = self._call("GET", "/qualityprofile")
        if not profiles:
            raise RadarrError("Radarr has no quality profiles")
        if not self.quality_profile:
            return profiles[0]["id"]
        for profile in profiles:
            if self.quality_profile in (str(profile["id"]), profile["name"]):
                return profile["id"]
        raise RadarrError(
            f"Quality profile {self.quality_profile!r} not found; available: "
            + ", ".join(p["name"] for p in profiles)
        )

    def _root_folder_path(self):
        folders = self._call("GET", "/rootfolder")
        if not folders:
            raise RadarrError("Radarr has no root folders")
        if not self.root_folder:
            return folders[0]["path"]
        for folder in folders:
            if folder["path"].rstrip("/") == self.root_folder.rstrip("/"):
                return folder["path"]
        raise RadarrError(
            f"Root folder {self.root_folder!r} not found; available: "
            + ", ".join(f["path"] for f in folders)
        )

    def _tag_id(self):
        if not self.tag:
            return None
        for tag in self._call("GET", "/tag"):
            if tag["label"].lower() == self.tag:
                return tag["id"]
        return self._call("POST", "/tag", json={"label": self.tag})["id"]

    # ------------------------------------------------------------------ movies
    def existing_tmdb_ids(self):
        return {m["tmdbId"] for m in self._call("GET", "/movie") if m.get("tmdbId")}

    def add_movies(self, tmdb_ids):
        """Add the given movies; returns the list of titles that were added."""
        if not tmdb_ids:
            return []
        profile_id = self._quality_profile_id()
        root_folder = self._root_folder_path()
        tag_id = self._tag_id()

        added = []
        for tmdb_id in tmdb_ids:
            try:
                movie = self._call(
                    "GET", "/movie/lookup/tmdb", params={"tmdbId": tmdb_id}
                )
                movie.update(
                    {
                        "qualityProfileId": profile_id,
                        "rootFolderPath": root_folder,
                        "monitored": True,
                        "minimumAvailability": "released",
                        "tags": [tag_id] if tag_id is not None else [],
                        "addOptions": {
                            "searchForMovie": self.search,
                            "monitor": "movieOnly",
                        },
                    }
                )
                movie.pop("id", None)
                self._call("POST", "/movie", json=movie)
                added.append(f"{movie.get('title')} ({movie.get('year')})")
            except RadarrError as exc:
                log.warning("Could not add TMDb %s to Radarr: %s", tmdb_id, exc)
        return added
