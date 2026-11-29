"""Local, append-only archive of every film seen on the Cinema Zed programme.

Stored as JSON in the data volume. For each film it records when it first
appeared on the programme (which decides its seasonal Plex playlist) and the
TMDb movie it was matched to, so films are only looked up once.
"""

import json
import os
from datetime import date

SEASONS = {12: "Winter", 1: "Winter", 2: "Winter",
           3: "Lente", 4: "Lente", 5: "Lente",
           6: "Zomer", 7: "Zomer", 8: "Zomer",
           9: "Herfst", 10: "Herfst", 11: "Herfst"}


def season_label(day):
    """Meteorological season in Dutch, e.g. "Herfst 2026" or "Winter 2026-2027"."""
    season = SEASONS[day.month]
    if season != "Winter":
        return f"{season} {day.year}"
    start = day.year if day.month == 12 else day.year - 1
    return f"Winter {start}-{start + 1}"


class State:
    def __init__(self, path):
        self.path = path
        self.films = {}
        if os.path.exists(path):
            with open(path, encoding="utf-8") as handle:
                self.films = json.load(handle).get("films", {})

    @staticmethod
    def key(film):
        return film.url or film.title.casefold()

    def record(self, film, today=None):
        """Remember a scraped film; returns its archive entry."""
        entry = self.films.setdefault(
            self.key(film),
            {"title": film.title, "url": film.url,
             "first_seen": (today or date.today()).isoformat(), "match": None},
        )
        entry["last_seen"] = (today or date.today()).isoformat()
        return entry

    def matched(self):
        """Archive entries that are matched to a movie."""
        return [e for e in self.films.values() if e.get("match")]

    def save(self):
        directory = os.path.dirname(self.path)
        if directory:
            os.makedirs(directory, exist_ok=True)
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as handle:
            json.dump({"films": self.films}, handle, indent=2, ensure_ascii=False)
        os.replace(tmp, self.path)
