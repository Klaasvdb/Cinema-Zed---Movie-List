"""Strict matching of a Cinema Zed film to a single movie (TMDb).

A film is only matched when we are confident it is the same movie:

* the title must be identical (ignoring case, accents and punctuation) to
  the movie's title, original title, an alternative title or a translation,
  and
* the year must agree (within one year: Cinema Zed sometimes lists the
  Belgian release year), or, when the year differs or is unknown, a
  director listed by Cinema Zed must also be a director of the movie.

Exactly one movie must pass these checks (when several share title and year,
the director decides); anything ambiguous or uncertain is left unmatched
rather than guessed.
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


def is_match(film, movie, query):
    wanted = normalize(query)
    if wanted not in {normalize(t) for t in movie.titles}:
        return False
    return _year_ok(film.year, movie.year) or _directors_ok(
        film.directors, movie.directors
    )


def find_match(metadata, film):
    """Return the one movie that `film` certainly is, else None."""
    for query in title_variants(film.title):
        matches = {m.tmdb_id: m for m in metadata.search(query) if is_match(film, m, query)}
        if len(matches) > 1:
            # Several movies share title and year: let the director decide.
            matches = {
                k: m for k, m in matches.items()
                if _directors_ok(film.directors, m.directors)
            } or matches
        if len(matches) == 1:
            return next(iter(matches.values()))
        if len(matches) > 1:
            log.warning(
                "Ambiguous match for %r: %s; skipping",
                film.title,
                ", ".join(f"{m.title} ({m.year})" for m in matches.values()),
            )
            return None
    return None
