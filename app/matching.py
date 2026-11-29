"""Strict matching of a Cinema Zed film to a single Trakt movie.

A film is only matched when we are confident it is the same movie:

* the title must be identical (ignoring case, accents and punctuation) to the
  Trakt title, one of its aliases or its Dutch translation, and
* the year must agree (within one year: Cinema Zed sometimes lists the
  Belgian release year), or, when the year differs or is unknown, a
  director listed by Cinema Zed must also be a director on Trakt.

Exactly one Trakt movie must pass these checks; anything ambiguous or
uncertain is left unmatched rather than guessed.
"""

import logging
import re
import unicodedata

log = logging.getLogger("matching")

YEAR_TOLERANCE = 1


def normalize(text):
    """Lower-case, accent-free, punctuation-free form of a title or name."""
    text = unicodedata.normalize("NFKD", text or "")
    text = "".join(c for c in text if not unicodedata.combining(c))
    text = text.casefold().replace("&", " and ")
    text = re.sub(r"[^\w\s]", " ", text)
    return " ".join(text.split())


def title_variants(title):
    """The full title, plus the part after an event prefix such as
    "European Cinema Night: ..." or "Cinema Poussette: ..."."""
    variants = [title]
    if ":" in title:
        remainder = title.split(":", 1)[1].strip()
        if remainder:
            variants.append(remainder)
    return variants


def _year_ok(film_year, movie_year):
    return bool(film_year and movie_year) and abs(film_year - movie_year) <= YEAR_TOLERANCE


def _directors_ok(film_directors, movie_directors):
    wanted = {normalize(d) for d in film_directors}
    return bool(wanted & {normalize(d) for d in movie_directors})


def find_match(trakt, film):
    """Return the one Trakt movie that `film` certainly is, else None."""
    for query in title_variants(film.title):
        wanted = normalize(query)
        matches = {}
        for movie in trakt.search_movies(query):
            trakt_id = movie["ids"]["trakt"]
            if trakt_id in matches:
                continue
            year_ok = _year_ok(film.year, movie.get("year"))
            if normalize(movie.get("title")) != wanted:
                # Look up aliases/translations only for plausible candidates,
                # to keep the number of API calls down.
                if not (year_ok or film.directors):
                    continue
                if wanted not in {normalize(t) for t in trakt.movie_titles(trakt_id)}:
                    continue
            if year_ok or (
                film.directors
                and _directors_ok(film.directors, trakt.movie_directors(trakt_id))
            ):
                matches[trakt_id] = movie

        if len(matches) == 1:
            return next(iter(matches.values()))
        if len(matches) > 1:
            log.warning(
                "Ambiguous match for %r: %s; skipping",
                film.title,
                ", ".join(f"{m['title']} ({m.get('year')})" for m in matches.values()),
            )
            return None
    return None
