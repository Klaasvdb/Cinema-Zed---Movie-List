"""Local, append-only archive of every film seen on the Cinema Zed programme.

Stored as JSON in the data volume. For each film it records when it first
appeared, every programme series it was ever listed under (with the date it
was first seen there), and the TMDb movie it was matched to, so films are
only looked up once.
"""

import json
import os
from datetime import date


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
        """Remember a scraped film; returns (entry, newly seen series labels)."""
        today = (today or date.today()).isoformat()
        entry = self.films.setdefault(
            self.key(film),
            {"title": film.title, "url": film.url, "first_seen": today, "match": None},
        )
        entry["last_seen"] = today
        if film.category:
            entry["category"] = film.category
        series = entry.setdefault("series", {})
        new_labels = [label for label in film.series if label not in series]
        for label in new_labels:
            series[label] = today
        return entry, new_labels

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
