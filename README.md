# Scouting Search

Describe the football player you need, in English or German, and get a ranked shortlist in which every
claim is backed by a statistic or a report passage.

> *"Left-back under 23 who crosses a lot and is comfortable in build-up play"*

![The shortlist for this query: how it was understood, ten ranked players, and the rationale for the first one with the statistics behind each claim](docs/images/search.png)

**Live at [scouting.andreas-metzger.de](https://scouting.andreas-metzger.de)**, behind a login, because
every search costs money.

## What it does

- **Understands the query.** Claude turns it into filters and wishes. The app shows how it was
  understood, including what the data cannot answer.
- **Ranks by statistics, not by the language model.** The weakest wish counts most, so a player who is
  excellent at one thing does not hide that he lacks the other.
- **Justifies every player.** Each claim refers to its evidence. The backend rejects a rationale that
  refers to anything else, or that states a number which its evidence does not contain.
- **Shows its work.** While a search runs, you see how many players each filter leaves, the points
  behind the ranking, and the time, tokens and cost.
- **Connects players by strengths and weaknesses.** Claude extracts them from the reports, each linked
  to the passage that supports it, and you can move from a player to others who share them.

![The strengths and weaknesses of a player, each with the report passage that supports it](docs/images/traits.png)

## How it works

```mermaid
flowchart LR
    subgraph offline["Offline, on a development machine"]
        wyscout[("Wyscout open dataset")] -->|import-wyscout| profiles["Player profiles"]
        profiles -->|generate-reports| reports["Synthetic reports"]
        reports -->|embed-reports| embeddings["Embeddings"]
        reports -->|extract-traits| traits["Traits"]
    end

    subgraph server["Server, Docker Compose"]
        proxy["Proxy: Caddy<br/>HTTPS, login, React app"] -->|"/api"| backend["Backend: FastAPI<br/>with the embedding model"]
        backend <--> db[("Postgres<br/>with pgvector")]
    end

    offline -->|"export-data.sh"| db
    scout(["Scout's browser"]) --> proxy
    backend <-->|"interpret, justify"| claude["Claude API"]
    offline <-->|"reports, traits"| claude
```

**Offline**, match events become 1,628 player profiles. For 198 of them, Claude has written a synthetic
report from the statistics, without being told who the player is. Only these players can be found so far.

**A search** has four steps:

1. **Interpret:** Claude turns the query into filters, a style description and wishes, each with at most
   two statistics that show it directly.
2. **Filter:** Postgres applies position, age, competition, minutes, preferred foot and height.
3. **Rank:** half of a player's fit is the weakest wish, and half the mean of all wishes. The similarity
   between the style and the reports only breaks ties, or ranks alone if no statistic covers any wish.
4. **Justify:** Claude writes the rationales from the evidence supplied to it, and the backend checks them.

Searches share a budget of €1 per day. The highest cost of each request is reserved before it is sent.

| Part | Technology |
|---|---|
| Backend | Python, FastAPI, Pydantic, in layers whose dependencies are checked automatically |
| Language model | Claude, with schema-validated answers |
| Embeddings | multilingual-e5-small, on the CPU with ONNX Runtime |
| Database | Postgres with pgvector, for filters, vectors and the trait graph |
| Frontend | React, TypeScript, Tailwind CSS, Vite |
| Operation | Docker Compose, Caddy, GitHub Actions with health check and rollback |

## How well it works

| Measured | Result |
|---|---|
| Queries with every filter right, of 11 in each language | 11 English, 11 German |
| Expected players found among the first ten (recall@10) | 97% English, 97% German |
| Rationales that pass the check of evidence and numbers | 200 of 200 |
| Claims whose words the evidence supports, judged by a person | 40 of 40, 35 of them in the first pass |
| Extracted traits that are right, judged by a person | 105 of 105 |
| Blind comparison with the previous ranking, share of possible points | 36.5% against 34.0% |

**Read these numbers with care.** The recall is high partly because the ranking uses the same statistics
as the rules behind the expected players. In the blind comparison, where a person judged players without
knowing which version had found them, the current ranking is only slightly ahead, and both get few
points. The samples are small and have a single judge. Synthetic reports are also easier than real ones,
and in three of them the text presents many dangerous losses of the ball as a strength.

[Evaluation](docs/evaluation.md) has the method, all results and the known weaknesses.

## Decisions

- [One Postgres](docs/adr/0001-postgres-for-filters-vectors-and-graph.md) instead of a separate vector
  or graph database
- [Synthetic reports](docs/adr/0002-synthetic-reports-derived-from-statistics.md) that say only what the
  statistics support, because real ones are confidential and the players are real people
- [Compose first](docs/adr/0003-compose-first-then-k3s.md), then k3s
- [Statistics rank, and the weakest wish counts most](docs/adr/0004-statistics-rank-and-the-weakest-wish-counts.md),
  because embeddings hardly tell "crosses a lot" from its opposite

## How it was built

The project was built with [Claude Code](https://claude.com/claude-code), from a written
[specification](docs/specs/mvp.md) and a shared [glossary](GLOSSARY.md). Work is split into issues and
pull requests, under [rules for agents](AGENTS.md). Agents write code, tests and documentation. The
maintainer reviews and merges every change, and gave the verdicts that the evaluation needs a person for.

## Run it yourself

You need Docker with Compose.

```sh
cp .env.example .env
docker compose up --build --wait
```

Open <https://localhost:18443> and log in as `scout` with the password `scout`. The browser warns about
the certificate, because the proxy signs it itself for `localhost`.

The app starts without players. [Development](docs/development.md) explains how to import them, and how
to generate the reports that a search needs. That takes a Claude API key and costs money, within
limits for each run and each day.

| Document | Contents |
|---|---|
| [Development](docs/development.md) | Structure, local setup, building the data, checks |
| [Evaluation](docs/evaluation.md) | Method, results, weaknesses, how to repeat it |
| [Deployment](docs/deployment.md) | Server setup, loading data, operation |
| [Specification](docs/specs/mvp.md) | What the app does, and its limits |

## Data and license

The code is available under the [MIT License](LICENSE). It does not cover the data, or the typeface
Archivo, which has the SIL Open Font License 1.1.

The player profiles are aggregated from the
[Soccer match event dataset](https://doi.org/10.6084/m9.figshare.c.4415000) by Luca Pappalardo and
Emanuele Massucco, with data provided by Wyscout, licensed under
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). This also applies to the values from it in
`evaluation/`. The dataset is described in:

> Pappalardo, L., Cintia, P., Rossi, A. et al. A public data set of spatio-temporal match events in
> soccer competitions. *Scientific Data* 6, 236 (2019). <https://doi.org/10.1038/s41597-019-0247-7>

The data is historical. It covers the 2017/18 season of the Bundesliga, Premier League, La Liga,
Serie A and Ligue 1, and ages refer to 30 June 2018. This project is not affiliated with Wyscout, or with
any of the clubs and players.
