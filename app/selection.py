"""Which films to keep, based on Cinema Zed's own programme series.

Cinema Zed files every film under a series ("reeks") next to its title.
Instead of judging films ourselves we follow the programmers:

* **Play It Again Sam (PIAS / PIAS XL)**: each month ZED re-screens its
  "hoogvliegers", and PIAS XL is the last chance for "de mooiste filmparels
  van het afgelopen half jaar". Selected, in the playlist
  "<prefix> · Hoogvliegers <year>".
* **Themed series** (retrospectives such as "Neon Noir Nights" or Rohmer's
  "Contes des quatre saisons"): curated classics. Selected, in a playlist
  named after the series.
* **Regular programme and events** ("Nieuwe releases <maand>",
  "Documentaires <maand>", "Filmanjaro", avant-premières, ...): not selected.
  A new release that ZED later brings back in PIAS is picked up then.

Children's films are never selected: Cinema Zed's "Kinderfilm" category, the
Filmanjaro series, and anything TMDb classifies as a family film.
"""

from .matching import normalize

PIAS_PREFIX = "play it again sam"

# Series names (prefixes) that are regular programme or events, not themes.
DEFAULT_IGNORED_SERIES = (
    "Nieuwe releases",
    "Documentaires",
    "Filmanjaro",
    "Avant-premières",
    "De Warmste Week",
    "European Cinema Night",
    "Docville",
    "Sneak Preview",
    "Midnight Madness",
    "ZED in de Aula",
    "Cinemini",
    "Cinema Poussette",
)


def series_kind(label, ignored=DEFAULT_IGNORED_SERIES):
    """"pias", "ignored" or "theme"."""
    name = normalize(label)
    if name.startswith(PIAS_PREFIX):
        return "pias"
    if any(name.startswith(normalize(prefix)) for prefix in ignored):
        return "ignored"
    return "theme"


def is_kids(entry):
    if (entry.get("category") or "").casefold() == "kinderfilm":
        return True
    if any(normalize(s).startswith("filmanjaro") for s in entry.get("series", {})):
        return True
    return "Family" in ((entry.get("match") or {}).get("genres") or [])


def playlists_for(entry, prefix, ignored=DEFAULT_IGNORED_SERIES):
    """Names of the Plex playlists a film belongs in; empty = not selected."""
    if entry.get("force"):  # picked by hand in films.json
        names = [f"{prefix} · Zelf gekozen"]
    elif is_kids(entry):
        return []
    else:
        names = []
    for label, first_seen in sorted(entry.get("series", {}).items()):
        kind = series_kind(label, ignored)
        if kind == "pias":
            names.append(f"{prefix} · Hoogvliegers {first_seen[:4]}")
        elif kind == "theme":
            names.append(f"{prefix} · {label}")
    return list(dict.fromkeys(names))
