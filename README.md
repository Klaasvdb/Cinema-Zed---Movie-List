# Cinema Zed → Radarr + Plex

A small Dockerised service that checks the [Cinema Zed](https://www.cinemazed.be)
film programme every day, adds the films to **Radarr**, and puts them in a
**Plex playlist per season** (e.g. *Cinema Zed – Herfst 2026*) as soon as
they are in your Plex library.

Everything runs locally; no Trakt or other account is needed.

## How it works

1. Scrapes the Cinema Zed programme page (`/nl/alle-films-leuven`) and each
   film's detail page (year and director).
2. Matches each film **strictly** to a TMDb movie, using the same public
   metadata service Radarr itself uses (no API key needed). Uncertain or
   ambiguous films are skipped, never guessed — see *Matching* below.
3. Keeps an append-only archive in `/data/films.json`: every film that ever
   played, the date it first appeared on the programme, and its match.
4. **Radarr:** adds every matched film that isn't in Radarr yet (tagged
   `cinema-zed`, monitored, and searched for straight away).
5. **Plex:** adds every matched film that is in your Plex library to the
   playlist of the season in which it first appeared at Cinema Zed. Films
   that Radarr is still downloading are added on a later run.
6. Repeats once a day at `RUN_AT`.

Seasons are meteorological: Lente (Mar–May), Zomer (Jun–Aug), Herfst
(Sep–Nov) and Winter (Dec–Feb, named e.g. *Winter 2026-2027*).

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

> **First run:** every film currently on the programme is added to Radarr at
> once and searched for. Set `RADARR_SEARCH=0` if you'd rather start the
> searches yourself.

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
| `PLEX_PLAYLIST_NAME` | `Cinema Zed` | Playlists are named `<this> – <season>`. |
| `CINEMA_ZED_URL` | `https://www.cinemazed.be/nl/alle-films-leuven` | Programme page. |
| `RUN_AT` | `08:00` | Daily run time (24h, in `TZ`). |
| `TZ` | `Europe/Brussels` | Container timezone. |
| `RUN_ONCE` | `0` | `1` = run once and exit (e.g. for host `cron`). |
| `FETCH_FILM_DETAILS` | `1` | Read year and director from detail pages (needed for good matching). |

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
