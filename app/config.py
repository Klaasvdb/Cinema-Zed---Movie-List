import os

from .selection import DEFAULT_IGNORED_SERIES


def _bool(value, default=False):
    if value is None or value == "":
        return default
    return value.strip().lower() in ("1", "true", "yes", "on")


def _env(name, default=""):
    return os.environ.get(name, default).strip()


class Config:
    """Runtime configuration, sourced from environment variables."""

    def __init__(self):
        # Cinema Zed
        self.program_url = _env(
            "CINEMA_ZED_URL", "https://www.cinemazed.be/nl/alle-films-leuven"
        )
        self.user_agent = _env(
            "HTTP_USER_AGENT",
            "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36",
        )
        self.fetch_details = _bool(os.environ.get("FETCH_FILM_DETAILS"), default=True)

        # Film metadata (TMDb data via Radarr's public metadata service)
        self.metadata_url = _env("METADATA_URL", "https://api.radarr.video/v1")

        # Radarr
        self.radarr_url = _env("RADARR_URL").rstrip("/")
        self.radarr_api_key = _env("RADARR_API_KEY")
        self.radarr_quality_profile = _env("RADARR_QUALITY_PROFILE")
        self.radarr_root_folder = _env("RADARR_ROOT_FOLDER")
        self.radarr_tag = _env("RADARR_TAG", "cinema-zed").lower()
        self.radarr_search = _bool(os.environ.get("RADARR_SEARCH"), default=True)

        # Plex
        self.plex_url = _env("PLEX_URL").rstrip("/")
        self.plex_token = _env("PLEX_TOKEN")
        self.plex_playlist_prefix = _env("PLEX_PLAYLIST_PREFIX", "ZED")

        # Programme series that are regular programme or events, not themes
        # (comma-separated name prefixes; replaces the built-in list).
        ignored = _env("ZED_IGNORED_SERIES")
        self.ignored_series = (
            tuple(s.strip() for s in ignored.split(",") if s.strip())
            if ignored
            else DEFAULT_IGNORED_SERIES
        )

        # Scheduling / storage
        self.run_at = _env("RUN_AT", "08:00")
        self.run_once = _bool(os.environ.get("RUN_ONCE"))
        self.data_dir = _env("DATA_DIR", "/data")

    @property
    def state_path(self):
        return os.path.join(self.data_dir, "films.json")

    @property
    def radarr_enabled(self):
        return bool(self.radarr_url and self.radarr_api_key)

    @property
    def plex_enabled(self):
        return bool(self.plex_url and self.plex_token)

    def validate(self):
        problems = []
        if bool(self.radarr_url) != bool(self.radarr_api_key):
            problems.append("set both RADARR_URL and RADARR_API_KEY (or neither)")
        if bool(self.plex_url) != bool(self.plex_token):
            problems.append("set both PLEX_URL and PLEX_TOKEN (or neither)")
        if not (self.radarr_enabled or self.plex_enabled):
            problems.append("configure Radarr and/or Plex")
        if problems:
            raise SystemExit("Configuration error: " + "; ".join(problems))
