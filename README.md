# Scouting Search

Helps a scout find football players by describing, in English or German, who they are looking for.
The result is a ranked shortlist in which every claim is backed by a statistic or a report passage.

The project is being built in steps. So far, player profiles can be imported, synthetic reports can be
generated and embedded, players can be searched, and their strengths and weaknesses can be explored as
a graph. The quality of [the search](#evaluation) and of the [strengths and weaknesses](#quality-of-the-traits)
has been measured. See also the [MVP specification](docs/specs/mvp.md), the
[glossary](GLOSSARY.md) and the [architecture decisions](docs/adr/).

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

## Architecture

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

**Offline**, commands of the backend turn raw match events into profiles, reports, embeddings and
traits, and keep them in a local Postgres. Only this finished data is [loaded onto the
server](#loading-data). The [evaluation](#evaluation) also runs there.

**A search** goes through these steps:

1. The frontend sends the scouting query to the backend, which checks the rate limit.
2. Claude turns the query into search criteria: filters, a style description and
   [wishes](GLOSSARY.md), each with at most two statistics that show it directly.
3. The embedding model, which runs in the backend, turns the style description into a vector.
4. Postgres applies the filters and computes how similar each remaining report is to that vector. The
   backend ranks at most ten players by the statistics: half of the [fit](GLOSSARY.md) is the weakest wish, and half
   the mean of all wishes. The similarity only breaks ties, or ranks alone if no statistic covers any
   wish. The app then says that the result is less reliable.
5. Claude writes the rationales from the statistics and report passages of these players. The backend
   rejects those that refer to other evidence or state other numbers.
6. The frontend shows how the query was understood, and the shortlist with its evidence.

The backend reports each step as soon as it is finished, and the frontend shows it: the players left
after each filter, the points behind the ranking, and the tokens, cost and time. The graph of strengths
and weaknesses plays no part in a search.

Before both requests to Claude, the backend reserves their highest cost from the daily budget, which is
kept in Postgres. Exploring traits only reads from Postgres. The
[specification](docs/specs/mvp.md#how-search-works) explains the steps in detail.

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

### Player profiles

The profiles are built on your machine from the [Wyscout open dataset](#data). The import
takes about half a minute and 1.5 GB of memory. Both can be repeated.

```sh
scripts/download-wyscout.sh data/wyscout # about 80 MB

cd backend
export DATABASE_URL=postgresql://scouting:local-only@127.0.0.1:15432/scouting
uv run scouting-search import-wyscout ../data/wyscout
```

### Synthetic reports

About 200 players get a [synthetic report](GLOSSARY.md), written by Claude from their statistics and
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

### Searching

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
defined in `domain/shortlist.py`, and [ADR 0004](docs/adr/0004-statistics-rank-and-the-weakest-wish-counts.md)
gives the reasons for it.

### Traits

Claude reads the synthetic reports and extracts [traits](GLOSSARY.md), each linked to the passage that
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

#### Quality of the traits

Measured on 2026-12-20, for the traits that Claude Sonnet 5.5 extracted. The sample has 20 of the 198
reports, with 84 passages and 105 traits.

| | |
|---|---|
| Precision: extracted traits that their passage expresses | 105 of 105 |
| Recall: expressed traits that were extracted | 105 of 105 |

- **The two were checked differently.** The maintainer judged the extracted traits and found all of them
  right. Missing traits were looked for by a script: it found no statistic that a passage of the sample
  cites, whose percentile would allow a trait, and whose trait is not listed.
- **Not every report is this clean.** The same script found 5 gaps in all 198 reports, next to 1,043
  extracted traits. In two of them Claude missed a weakness that the passage states. In the other three
  the report itself is wrong: it calls a player secure on the ball although his dangerous losses are
  high, and Claude did not list the weakness. Their reports have not been corrected.
- **The task is easy.** The reports state the percentile of each statistic, and the application rejects
  a trait that does not match it. The result does not predict the quality on real reports.
- **The sample is small and has a single judge**, who is also the maintainer.

### Database schema

[Alembic](https://alembic.sqlalchemy.org/) migrations in
`backend/src/scouting_search/infrastructure/migrations/versions` define the schema. The backend
container applies them when it starts, both locally and on the server. Outside the container, run
`uv run scouting-search migrate`.

### Checks

`scripts/check.sh` runs what a pull request runs. To run a part of it, name it:
`scripts/check.sh backend`, `frontend` or `deploy`.

- The backend tests start a disposable Postgres with pgvector, using the image from `compose.yaml`.
  They need a running Docker, but no setup. With Docker Desktop on Linux, set `DOCKER_HOST` to the
  endpoint shown by `docker context ls`. The first run downloads the embedding model (135 MB).
- The deploy checks run `deploy/deploy.sh` with working and broken releases in real containers.

## Evaluation

The search is measured with 11 scouting queries, each in English and in German. Their expected results
were defined before the ranking was run for any of them, by [written rules](evaluation/queries.toml)
that use statistics and master data, but neither the ranking nor the reports.
[The expected results](evaluation/expected-results.md) list them in a readable form.

### Results

These queries only show regressions. The high recall does not show that the ranking is good, because it
uses the same percentiles as the rules behind the expected results. Whether it is better than the
previous one is decided by the [Test Set](#comparing-versions-of-the-ranking), where it is only slightly
ahead.

**Whole search**, measured on 2026-12-19 with Claude Opus 5.5, after the maintainer had reviewed the
expected results. The weights of the ranking are not tuned. The run cost $1.07.

| | English | German | Language gap |
|---|---|---|---|
| Criteria accuracy: queries with all filters right and none added | 11 of 11 | 11 of 11 | 0 |
| Unsupported wishes reported as not applied | 7 of 7 | 7 of 7 | 0 |
| Statistics of the rule chosen | 19 of 19 | 19 of 19 | 0 |
| Mean recall@10 of the 10 queries with expected players | 97% | 97% | 0 |
| Shortlist stays empty if no player matches | 1 of 1 | 1 of 1 | 0 |
| Evidence validity: rationales accepted | 100 of 100 | 100 of 100 | 0 |

The language gap is German minus English. Of the players that either language finds, both find 98%. With
the previous ranking, mean recall was 71% in English and 74% in German, and both languages found 75%. No
query has a lower recall than before in either language.

Evidence validity covers references and numbers only. Whether the evidence supports the words was judged
by the maintainer for 40 claims, 20 per language. All 40 count as supported: 35 in the first pass, and 5
after the verdicts were checked against the rules of the sample. The sample is small, has a single judge,
and was drawn before the ranking changed. The instructions for writing rationales have not changed since.

**Ranking alone.** This uses the criteria of the evaluation set instead of those that Claude extracts, to
compare the ranking with simpler ones.

| Mean recall@10 of the 10 queries with expected players | |
|---|---|
| Ranking as it is | 95% |
| Previous ranking, half report similarity and half the mean of all statistics | 77% |
| Report similarity only, without statistics | 60% |
| Random order of the players who pass the filters | 45% |

The criteria were adapted to the new ranking: each wish has only the statistics that show it directly.
One query got worse, the centre-back who dominates in the air, from 100% to 86%. The rule only asks for a
high share of duels won, while the ranking also looks at how many there are. S. de Vrij wins more of his
aerial duels than 80% of the other centre-backs, but has fewer of them than any other, and drops out.

The example query, "Left-back under 23 who crosses a lot and is comfortable in build-up play", says
little about the ranking: only 12 players pass its filters, and only one is expected.

### How to run it

The command needs the profiles, the reports and their embeddings in the database.

```sh
cd backend
export DATABASE_URL=postgresql://scouting:local-only@127.0.0.1:15432/scouting
uv run scouting-search evaluate                # free: estimates the cost, and ranks without Claude
uv run scouting-search evaluate --max-cost 4   # measures the whole search
```

A full run sends 42 requests. The rough estimate is $1.66 with Claude Opus 5.5, $0.83 with Sonnet 5.5
and $0.04 with Haiku 5.5. If every answer had the greatest length, it would be $4.00 with Opus.
`--max-cost` is in US dollars, applies to one run, and is not part of the
daily budget of the app.

Every answer is saved in `evaluation/answers` as soon as it arrives, so after an interruption, or to see
the results again, run the same command: only what is missing is paid for. After a change to the
ranking, the interpretations are reused, and only the rationales of changed shortlists are asked for
again. To ask for an answer again, delete its file. Commit the answers together with the results that
are published here.

| Measure | What is checked |
|---|---|
| Criteria accuracy | Every filter must be exactly right, and none may be added. Also reported: unsupported wishes that appear among those not applied, recognised by key words, and whether the statistics of the rule were chosen. |
| Recall@10 | The share of the expected players on the shortlist, as a mean over the queries. The query without any matching player counts separately: its shortlist must stay empty. |
| Evidence validity | Automatic: the share of rationales in which every claim refers to supplied evidence and states no number that this evidence does not contain in the same unit. Numbers written as words are not accepted. |
| Language gap | Every measure for German minus the same for English. |

Whether the evidence supports the *words* of a claim cannot be checked automatically: "crosses a lot"
with a low number of crosses as evidence would pass. A person has to judge that.
`--claims-sample <file>` writes 20 claims per language with their evidence for this purpose.

### Weaknesses and limits

- **Recall says little about the ranking.** In every query, the rule and the ranking share statistics, so
  the expected players have an advantage by construction. The ranking follows the statistics more closely
  than before, so recall had to rise. The result by report similarity avoids this only in part, because
  the reports restate the same statistics.
- **The choice of statistics decides.** The style only breaks ties, so a wish counts as the one or two
  statistics that Claude picks for it. It should leave out those that do not show the wish directly, but
  does not always: in English it took accelerations for "joins the attack", while in German it correctly
  listed the wish as not applied.
- **The reports hardly influence the ranking.** A search for something that only they could tell is not
  better than their [similarity](docs/adr/0004-statistics-rank-and-the-weakest-wish-counts.md), and the app
  says that such a result is less reliable.
- **Synthetic reports are easier than real ones.** They describe every player with the same
  vocabulary, and leave out what real scouts write about. The results do not predict the quality on
  real reports.
- **The set is small.** With 10 queries per language, one query more or less changes the mean recall by
  up to 10 points. Half of the queries have at most 22 matching
  players, of whom ten are shown anyway.
- **Expected players come from rules, not from scouts.** A player just below a limit counts as wrong,
  however well he fits.

### Comparing versions of the ranking

The 11 queries above are the [Development Set](GLOSSARY.md). Their results are known, and their rules
use the same percentiles as the ranking, so they only show regressions. Whether a new version of the
ranking is better is decided by a person, who judges the players that both versions find for the
[Test Set](evaluation/test-set/queries.toml) without knowing who they are, where they were ranked, or
which version found them. The Test Set is fixed, and what the
previous ranking and the current one find for it was recorded on 2026-12-19 as `before` and `after`.

**The current ranking is slightly ahead, which is too little to show that it is better.** The maintainer
judged the players on 2026-12-20:

| 10 of the 13 judged queries | Previous ranking | Current ranking |
|---|---|---|
| Points, of 100% | 34.0% | 36.5% |
| Queries won | 3 | 4 |

Three queries are tied. This meets the rule below, so the current ranking was adopted. It also has
[reasons](docs/adr/0004-statistics-rank-and-the-weakest-wish-counts.md) that do not depend on this result.

- **Three queries are left out**, because the maintainer could not judge them from the data: the
  low-budget striker who guarantees goals, the striker who creates his own chances, and the
  press-resistant build-up player. This was decided for all of their players and both versions before the
  result was computed. Counting them as 0 leads to the same decision, but real verdicts could have
  changed it.
- **The lead is small:** 5 of 200 possible points.
- **Both rankings get few points.** The test does not tell whether the ranking is to blame, or whether
  too few of the 198 players with a report fit these queries.
- **The current ranking admits less.** The query for speed and intelligent runs, which the data does not
  contain, is not judged. The previous version reported both wishes as not applied in German and
  English. The current one reports only speed, and not the runs.
- **The languages agree as little as before:** 61% of the players found in German or English are found in
  both, with either version.
- **The sheet had additional columns**, added before the first verdict because the statistics alone were
  hard to judge: expected goals, goals compared with them, goals prevented by goalkeepers, headed goals,
  and successful crosses, dribbles and duels per 90 minutes. The expected goals come from a simple model
  of the shots in the dataset. Neither ranking uses these values.

`rate-judgements` needs a verdict for every player, so this result was computed with the same comparison,
but without the three queries. The verdicts and the additional columns are not in the repository.

```sh
cd backend
export DATABASE_URL=postgresql://scouting:local-only@127.0.0.1:15432/scouting

# Before the ranking changes, and again afterwards with another name
uv run scouting-search save-shortlists before                 # estimates the cost
uv run scouting-search save-shortlists before --max-cost 1    # records, without showing who was found

uv run scouting-search export-judgements ../data/judgements.csv before after
uv run scouting-search rate-judgements ../data/judgements.csv before after
```

Open the exported file in a spreadsheet, and enter a verdict in each row: 2 if the player fits the
query, 1 if he partly fits, 0 if he does not. The question is whether you would keep watching him for
this query. Then save it as CSV.

- A version gets the mean of these points over the ten places and the queries, as a share of the
  maximum. Empty places count 0.
- The new version is adopted only if its mean is higher **and** it wins more queries than it loses.
- 13 queries are meant to be judged. Even all of them show a tendency, not proof.
- Only the German shortlists are judged. How far they overlap with the English ones is measured without
  judgements.
- A query with `judged = false` asks for something that the data does not contain. It does not count, and
  only shows whether the search admits that.
- Each version is recorded once. As soon as single results of the Test Set are used to change the
  ranking, its queries move to the Development Set, and the next version needs new ones.

## Deployment

A merge to `main` runs the checks, publishes both images to GitHub Container Registry, tagged with
the commit, and deploys them over SSH. The release counts as healthy when proxy, backend and
database work together, and when the site answers over HTTPS with a valid certificate and asks for a
login. Otherwise the server returns to the previous release and the workflow fails.

A rollback restores the images and `compose.yaml`, but not the database. Schema changes must
therefore also work with the previous release, which leaves a newer schema as it is.

### Server setup

Do this once. Steps 1 to 4 are on the server, step 5 is on GitHub.

1. **Domain and firewall.** Point the domain's `A` record (and `AAAA`, if the server has IPv6) to the
   server. Allow incoming TCP ports 22, 80 and 443 only, preferably in the hosting provider's
   firewall: ports published by Docker bypass `ufw`. Port 80 is needed to obtain the certificate.

2. **Docker.** Install [Docker Engine](https://docs.docker.com/engine/install/) with the Compose
   plugin from Docker's package repository. Check that `curl` is installed.

3. **Deploy user and SSH key.** Use a key that serves no other purpose. Membership in the `docker`
   group is equivalent to root access, so protect the key accordingly.

   ```sh
   # On your own machine
   ssh-keygen -t ed25519 -N '' -C scouting-search-deploy -f scouting-search-deploy

   # On the server, as root
   adduser --disabled-password --gecos '' deploy
   usermod -aG docker deploy
   install -d -m 700 -o deploy -g deploy /home/deploy/.ssh
   install -m 600 -o deploy -g deploy /dev/stdin /home/deploy/.ssh/authorized_keys <<< '<content of scouting-search-deploy.pub>'
   ```

4. **Configuration.** As the deploy user, create `~/scouting-search/.env` from
   [`deploy/server.env.example`](deploy/server.env.example), fill in every value, and protect it with
   `chmod 600 ~/scouting-search/.env`. The database password takes effect only when the database is
   first created. `CLAUDE_API_KEY` can stay empty until you want to offer searching.

5. **GitHub.** Under *Settings → Secrets and variables → Actions*, add:

   | Kind | Name | Value |
   |---|---|---|
   | Variable | `DEPLOY_HOST` | Host name or IP address of the server |
   | Variable | `DEPLOY_USER` | `deploy` |
   | Variable | `DEPLOY_PORT` | Only if SSH does not use port 22 |
   | Secret | `DEPLOY_SSH_KEY` | Content of the private key file `scouting-search-deploy` |
   | Secret | `DEPLOY_KNOWN_HOSTS` | Output of `ssh-keyscan -t ed25519 <host>` (with `-p <port>` if needed) |

   Compare the fingerprint of the scanned key, shown by `ssh-keyscan -t ed25519 <host> | ssh-keygen -lf -`,
   with `ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub` on the server. Use the same spelling of the
   host in `DEPLOY_HOST` and in the scan. Then delete your local copy of the private key.

   Until `DEPLOY_HOST` is set, the workflow publishes images but skips the deployment.

The next merge to `main` deploys the app. To deploy the current commit, run all jobs of the latest
*Deploy* workflow again.

### Loading data

Raw events never go to the server. Load the finished data from your local database instead, after the
release with the same schema has been deployed. The export contains the profiles, the synthetic
reports with their embeddings, and the traits, so this does not call Claude:

```sh
scripts/export-data.sh data/export.sql &&
  ssh deploy@<host> docker compose -p scouting-search exec -T db \
    psql --username scouting --single-transaction --set ON_ERROR_STOP=1 < data/export.sql
```

This replaces the data on the server completely, or fails and leaves it untouched. A failed export
leaves no file behind, and an incomplete file is refused.

### Rate limit and IPv6

The rate limit uses the address that the proxy sees. If the domain has an `AAAA` record, Docker may
pass on IPv6 connections under an address of its own, so that all these visitors share one limit. Leave
the record out, or give the Compose network IPv6, if that becomes a problem.

### Operation

As the deploy user on the server:

```sh
~/scouting-search/current/deploy.sh            # apply a changed .env
ls ~/scouting-search/releases                  # the running and the previous release
~/scouting-search/releases/<commit>/deploy.sh  # return to the previous release by hand
docker compose -p scouting-search logs --tail 100
```

## Data

The player profiles are aggregated from the
[Soccer match event dataset](https://doi.org/10.6084/m9.figshare.c.4415000) by Luca Pappalardo and
Emanuele Massucco, with data provided by Wyscout, licensed under
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The dataset is described in:

> Pappalardo, L., Cintia, P., Rossi, A. et al. A public data set of spatio-temporal match events in
> soccer competitions. *Scientific Data* 6, 236 (2019). <https://doi.org/10.1038/s41597-019-0247-7>

The data is historical. It covers the 2017/18 season of the Bundesliga, Premier League, La Liga,
Serie A and Ligue 1, and ages refer to 30 June 2018.
