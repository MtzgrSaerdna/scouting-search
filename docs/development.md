# Development

How to run the app on your machine, build its data, and check changes.

## Structure

| Path | Contents |
|---|---|
| `backend/` | Python and FastAPI, in the layers `domain`, `application`, `infrastructure` and `presentation` |
| `frontend/` | React and TypeScript, and the Caddy proxy that serves it |
| `compose.yaml` | Proxy, backend and Postgres with pgvector, as they run on the server |
| `compose.override.yaml` | Additions for local use, applied automatically |
| `deploy/` | Deployment and rollback |

A backend layer may only import the layers after it in this order: `presentation`,
`infrastructure`, `application`, `domain`. `lint-imports` checks this.

## Local setup

You need Docker with Compose, [uv](https://docs.astral.sh/uv/) and Node.js 24.

```sh
cp .env.example .env
docker compose up --build --wait
```

Open <https://localhost:18443> and log in as `scout` with the password `scout`. The browser warns
about the certificate, because the proxy signs it itself for `localhost`.

To work with automatic reloading, run only Postgres in Docker:

```sh
docker compose up --wait db

cd backend
export DATABASE_URL=postgresql://scouting:local-only@127.0.0.1:15432/scouting
uv run scouting-search migrate
uv run uvicorn --factory scouting_search.presentation.app:create_app --reload

cd frontend   # in another terminal
npm ci
npm run dev
```

## Player profiles

The profiles are built on your machine from the [Wyscout open dataset](../README.md#data-and-license). The import
takes about half a minute and 1.5 GB of memory. Both can be repeated.

```sh
scripts/download-wyscout.sh data/wyscout # about 80 MB

cd backend
export DATABASE_URL=postgresql://scouting:local-only@127.0.0.1:15432/scouting
uv run scouting-search import-wyscout ../data/wyscout
```

## Synthetic reports

About 200 players get a [synthetic report](../GLOSSARY.md), written by Claude from their statistics and
spread over positions and competitions. This costs money, so nothing is sent to Claude unless you
state how much it may cost.

1. Create an API key in the [Claude Console](https://platform.claude.com/), with a spending limit for
   its workspace. Put it into the file `.env` in the root of the repository, which Git ignores:

   ```sh
   CLAUDE_API_KEY=<key>
   ```

2. See what it would cost. This needs no key and sends nothing.

   ```sh
   cd backend
   export DATABASE_URL=postgresql://scouting:local-only@127.0.0.1:15432/scouting
   uv run scouting-search migrate
   uv run scouting-search generate-reports
   ```

   The estimate compares three models. `CLAUDE_MODEL` in `.env` selects one of them.

3. Try it with one report per position, and read the reports that are printed.

   ```sh
   uv run scouting-search generate-reports --limit 6 --max-cost 0.50
   ```

4. Generate the others, and embed them all. Embedding happens on your machine, and downloads the
   model (135 MB) the first time.

   ```sh
   uv run scouting-search generate-reports --max-cost 10
   uv run scouting-search embed-reports
   ```

`--max-cost` is in US dollars and applies to one run. Failed requests are not repeated
automatically, and one that Claude may have billed without an answer counts with the most that it can
cost. Every report is saved as soon as it is finished, so after an interruption, run the same command
again: it only asks for what is missing. A report becomes outdated, and is generated again, when an
import changes the profile it describes. To discard reports, for example after changing the
instructions for Claude, delete them from the table `synthetic_report`.

## Searching

Searching needs embedded reports and `CLAUDE_API_KEY`, which you have set up above. Restart the
backend after changing the key. Without either of them, the app runs, but says that search is
unavailable.

A search sends two requests to Claude: one to interpret the query, and one to write the rationales.
These limits apply:

| Limit | Value | Defined in |
|---|---|---|
| Cost per day (UTC) of all searches together | €1 | `presentation/settings.py` |
| Searches per IP address | 10 in 10 minutes | `presentation/rate_limit.py` |
| Length of a query | 500 characters | `application/search_players.py` |

Before each request, the most that it can cost is reserved from the budget, and replaced by the actual
cost afterwards. Claude charges in US dollars, and a dollar counts as a full euro, without taxes. What
`generate-reports`, `extract-traits` and `evaluate` spend is not part of this budget. The ranking is
defined in `domain/shortlist.py`, and [ADR 0004](adr/0004-statistics-rank-and-the-weakest-wish-counts.md)
gives the reasons for it.

## Traits

Claude reads the synthetic reports and extracts [traits](../GLOSSARY.md), each linked to the passage that
supports it. The app then shows a player's strengths and weaknesses, and who shares them, under
*Explore strengths and weaknesses* and for each player on a shortlist. As with the reports, `extract-traits` only estimates the cost
unless `--max-cost` is given, saves each finished report, and continues when it is run again.

```sh
uv run scouting-search extract-traits                              # what it would cost
uv run scouting-search extract-traits --limit 6 --max-cost 0.50    # a trial: read what is printed
uv run scouting-search extract-traits --max-cost 5
```

The traits of a report that has been replaced or is outdated are no longer shown. They are extracted
again once there is a new report. To discard traits, for example after changing the vocabulary or the
instructions for Claude, delete them from the table `trait_extraction`.

To check the quality, a person has to review a sample:

1. Write the traits of 20 reports, spread over the positions, to a new file. This also prints the
   vocabulary.

   ```sh
   uv run scouting-search export-trait-sample ../data/trait-review.csv
   ```

2. Open the file in a spreadsheet. It has a row for each passage. Read the passage, put an `x` into
   `reviewed`, and enter names from the vocabulary, separated by spaces:
   - `wrong`: extracted traits that this passage does not express
   - `missing`: traits that this passage expresses, but that are not listed for any passage of the
     report. If a trait is listed for the wrong passage, it is `wrong` there and `missing` at the
     right one.

3. Save it as CSV and compute precision and recall:

   ```sh
   uv run scouting-search rate-traits ../data/trait-review.csv
   ```

The [results](evaluation.md#quality-of-the-traits) are published with those of the search.

## Database schema

[Alembic](https://alembic.sqlalchemy.org/) migrations in
`backend/src/scouting_search/infrastructure/migrations/versions` define the schema. The backend
container applies them when it starts, both locally and on the server. Outside the container, run
`uv run scouting-search migrate`.

## Checks

`scripts/check.sh` runs what a pull request runs. To run a part of it, name it:
`scripts/check.sh backend`, `frontend` or `deploy`.

- The backend tests start a disposable Postgres with pgvector, using the image from `compose.yaml`.
  They need a running Docker, but no setup. With Docker Desktop on Linux, set `DOCKER_HOST` to the
  endpoint shown by `docker context ls`. The first run downloads the embedding model (135 MB).
- The deploy checks run `deploy/deploy.sh` with working and broken releases in real containers.
