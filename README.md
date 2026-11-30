# Cinema Zed → Radarr + Plex

A small Dockerised service that follows the [Cinema Zed](https://www.cinemazed.be)
programme in Leuven, picks the films worth keeping **the way Cinema Zed's
own programmers do**, adds them to **Radarr**, and puts them in **Plex
playlists named after Cinema Zed's series**.

Everything runs locally; no Trakt or other account is needed.

## Which films are picked

Cinema Zed files every film under a series ("reeks"). The service follows
those series instead of judging films itself:

| Series | What it is | Picked? | Plex playlist |
| --- | --- | --- | --- |
| **Play It Again Sam / PIAS XL** | Each month ZED re-screens its *hoogvliegers*; PIAS XL is the last chance for *de mooiste filmparels van het afgelopen half jaar*. | ✅ | `ZED · Hoogvliegers <year>` |
| **Themed series** (e.g. *Neon Noir Nights*, Rohmer's *Contes des quatre saisons*, *Christmas Chaos*) | Curated classics and retrospectives. | ✅ | `ZED · <series name>` |
| *Nieuwe releases*, *Documentaires* (monthly) | The regular programme. | ❌ — until ZED brings the film back in PIAS | |
| *Filmanjaro*, children's films | Kids' programme. | ❌ never | |
| Events (avant-premières, Sneak Preview, Midnight Madness, De Warmste Week, …) | One-off screenings. | ❌ | |

Children's films are never picked, also not inside a themed series (e.g. a
Paddington marathon): Cinema Zed's *Kinderfilm* category, the Filmanjaro
series and anything TMDb classifies as a *Family* film are skipped.

A new release is therefore not downloaded straight away: if it turns out to
be one of the good ones, ZED brings it back in PIAS a few months later — by
which time it is usually also available digitally, so Radarr can find it.

Any series name that isn't PIAS and isn't on the ignore list counts as a
themed series. New series names are logged (`listed under series ... (theme)`);
if one turns out to be an event, add it to `ZED_IGNORED_SERIES`.

## How it works

1. Scrapes the programme page (`/nl/alle-films-leuven`) and each film's
   detail page: year, director, category and series.
2. Matches each film **strictly** to a TMDb movie, using the same public
   metadata service Radarr itself uses (no API key needed). Uncertain or
   ambiguous films are skipped, never guessed — see *Matching* below.
3. Keeps an append-only archive in `/data/films.json`: every film that ever
   played, every series it was listed under (and since when), and its match.
4. **Radarr:** adds every picked film that isn't in Radarr yet (tagged
   `cinema-zed`, monitored, and searched for straight away).
5. **Plex:** adds every picked film that is in your Plex library to its
   playlist(s). Films Radarr is still downloading follow on a later run.
6. Repeats once a day at `RUN_AT`.

## Running on Unraid (Compose Manager plugin)

A prebuilt image is published to GHCR by GitHub Actions, so Unraid only
pulls the image.

1. **Make the GHCR package public** (one time): GitHub → your profile →
   Packages → `cinema-zed-trakt` → Package settings → Change visibility →
   Public. The image holds no secrets.
2. **Collect the keys:**
   - Radarr API key: Radarr → Settings → General → Security → API Key.
   - Plex token: see Plex's support article *"Finding an authentication
     token / X-Plex-Token"*.
3. **Add the stack.** Docker tab → Add New Stack → name it
   `cinema-zed-trakt` → Edit Stack → paste `docker-compose.unraid.yml`,
   fill in the URLs and keys, then **Compose Up**.
4. Check the container **Logs**: you'll see which films were matched, added
   to Radarr and added to Plex playlists.

Use the Unraid server's LAN IP in `RADARR_URL` / `PLEX_URL` (e.g.
`http://192.168.1.10:7878`), not `localhost`: inside the container,
`localhost` is the container itself.

> **First run:** the picked films currently on the programme (about 15) are
> added to Radarr at once and searched for. Set `RADARR_SEARCH=0` if you'd
> rather start the searches yourself.

## Running with Docker Compose elsewhere

```sh
cp .env.example .env      # fill in Radarr and/or Plex settings
docker compose up -d --build
docker compose logs -f
```

## Configuration

All settings are environment variables (see `.env.example`). Radarr and Plex
are each optional, but at least one must be configured.

| Variable | Default | Description |
| --- | --- | --- |
| `RADARR_URL` | – | e.g. `http://192.168.1.10:7878` |
| `RADARR_API_KEY` | – | Radarr API key. |
| `RADARR_QUALITY_PROFILE` | first profile | Quality profile name (or id). |
| `RADARR_ROOT_FOLDER` | first root folder | e.g. `/movies`. |
| `RADARR_TAG` | `cinema-zed` | Tag put on added movies (empty = none). |
| `RADARR_SEARCH` | `1` | Search for a movie immediately when it's added. |
| `PLEX_URL` | – | e.g. `http://192.168.1.10:32400` |
| `PLEX_TOKEN` | – | Plex authentication token (X-Plex-Token). |
| `PLEX_PLAYLIST_PREFIX` | `ZED` | Playlists are named `<this> · <series>`. |
| `ZED_IGNORED_SERIES` | built-in list | Comma-separated series name prefixes that are regular programme or events, not themes. Replaces the built-in list (see `app/selection.py`). |
| `CINEMA_ZED_URL` | `https://www.cinemazed.be/nl/alle-films-leuven` | Programme page. |
| `RUN_AT` | `08:00` | Daily run time (24h, in `TZ`). |
| `TZ` | `Europe/Brussels` | Container timezone. |
| `RUN_ONCE` | `0` | `1` = run once and exit (e.g. for host `cron`). |
| `FETCH_FILM_DETAILS` | `1` | Read year, director, category and series from detail pages. **Required** for selection. |

## Matching

A film is only matched when the title equals the movie's title, original
title, an alternative title or a translation (ignoring case, accents and
punctuation), **and** the year agrees (±1) or the director matches. When
several movies share title and year, the director decides. Event prefixes
such as *"European Cinema Night: …"* are also tried without the prefix.

Films without a certain match are logged (`No certain match for …`) and
retried daily while they are on the programme. Typical cases are children's
short-film programmes and sneak previews.

**Fixing a film by hand:** open `films.json` in the data folder, find the
film and replace `"match": null` with the TMDb id from its themoviedb.org
URL, e.g. `"match": {"tmdb_id": 807}` for Se7en. It is picked up on the next
run.

**Picking a film yourself:** add `"force": true` to a film in `films.json`
(it needs a match). It then goes to Radarr and to the playlist
`ZED · Zelf gekozen`.

## Useful commands

| Command | What it does |
| --- | --- |
| `docker compose run --rm cinema-zed-trakt python -m app.cinema_zed` | Print the scraped programme (debug). |

## Notes

- Detail pages are fetched slowly, with a back-off on HTTP 429, because
  cinemazed.be rate-limits. A run takes a few minutes; later runs only look
  up films that aren't matched yet.
- The playlists are append-only. A film you remove from a playlist by hand
  is added again on the next run.
- If Cinema Zed changes their site layout, run the `app.cinema_zed` debug
  command to check what is picked up, and adjust `app/cinema_zed.py`.
