# MVP specification

## Goal

A scout describes the player they need in natural language and receives a ranked shortlist. Every claim in the shortlist is backed by a statistic or a report passage.

Example: *"Left-back under 23 who crosses a lot and is comfortable in build-up play."*

Terms are defined in the [glossary](../../GLOSSARY.md).

## Scope

In priority order. If time runs short, cut from the bottom.

1. Minimal app, deployed to the server by GitHub Actions
2. Wyscout import and player profiles
3. Synthetic reports and embeddings
4. Search with a justified shortlist
5. Evaluation set
6. Trait graph (directly after the MVP)

Out of scope: Football Manager data, Transfermarkt scraping, additional LLM providers, user accounts, chat, similar-player search, model training, k3s and Argo CD.

## How search works

1. **Interpret.** The LLM turns the scouting query into search criteria, returned as schema-validated structured output. The UI displays them so the scout can see how the query was understood.
2. **Filter.** SQL applies the hard filters: position, age, competition, minutes played and, where available, preferred foot and height.
3. **Rank.** Vector similarity between the style description and the reports is combined with the relevant statistics, expressed as percentiles within the position.
4. **Justify.** The LLM writes a rationale for the top players using only the evidence supplied to it. The application rejects references to evidence that was not supplied.

If the LLM is unavailable or the budget is spent, the app says so clearly. If no player matches the filters, it returns an empty shortlist and names the active filters; it never relaxes them silently.

## Architecture

Dependencies point inwards:

| Layer | Contents |
|---|---|
| Domain | Player, player profile, search criteria, shortlist, evidence |
| Application | Use cases and ports |
| Infrastructure | Adapters for Wyscout, Claude, embeddings and Postgres |
| Presentation | FastAPI routes; React UI |

Only these ports exist in the MVP: `PlayerDataSource`, `LanguageModel`, `Embedder` and `PlayerRepository`. Anything else is called directly until a second implementation is realistic. An automated check enforces the dependency direction.

**Stack:** Python, FastAPI, Postgres with pgvector, React with TypeScript and Vite, Docker Compose. Claude is the first LLM. Embeddings come from a small multilingual model running locally on CPU.

## Data

**Source:** [Soccer match event dataset](https://figshare.com/collections/Soccer_match_event_dataset/4415000/2) by Luca Pappalardo and Emanuele Massucco, with data provided by Wyscout, licensed under CC BY 4.0. The README and the UI carry the attribution.

- The MVP covers the 2017/18 season of the Bundesliga, Premier League, La Liga, Serie A and Ligue 1.
- Ages use the reference date 30 June 2018. The UI states that the data is historical.
- Players need at least 900 minutes to be searchable.
- The available player fields must be confirmed during import, before filters are finalised.

Import, report generation and report embedding run offline on a development machine. Only aggregated profiles, reports and embeddings are loaded onto the server; raw events are not.

**Reports:** about 200 synthetic reports in English, spread across positions and competitions, under the rules of [ADR 0002](../adr/0002-synthetic-reports-derived-from-statistics.md). In the MVP, only players with a report are searchable.

## Evaluation

About 20 scouting queries, a mix of English and German, with expected results defined before the ranking is tuned.

| Measure | Question |
|---|---|
| Criteria accuracy | Were the filters extracted correctly? |
| Recall@10 | Do the expected players appear? |
| Evidence validity | Does every claim refer to supplied evidence that supports it? |
| Language gap | Do German queries perform as well as their English equivalents? |

Results are published in the README, including weaknesses. They come from synthetic reports and do not predict quality on real ones. Evaluations that call the LLM run on demand, not on every commit.

## Deployment

- **Pull requests:** lint, type checks, tests and image build.
- **Merge to `main`:** publish images tagged by commit to GitHub Container Registry, deploy over SSH, run a health check, and return to the previous images if it fails.
- A reverse proxy provides HTTPS and one shared login using Basic Auth.
- Only SSH, HTTP and HTTPS are reachable from the internet; Postgres is not.
- Deployment uses a dedicated SSH key, stored with all other secrets outside the repository.

**Limits:** €1 per day, enforced by the application, and €10 per month, set as a spending limit with the provider. Requests are rate limited per IP address.

**Memory:** the server has 4 GB. The embedding model must be small enough to run beside Postgres and the app, confirmed by measurement before it is fixed.

## Done when

- The example query returns a justified shortlist on the deployed site, in English and German.
- A merge to `main` reaches the server without manual steps.
- Evaluation results are in the README, together with screenshots, an architecture overview, setup instructions and the data attribution.
- The repository and its history have been checked for secrets before it is made public.
