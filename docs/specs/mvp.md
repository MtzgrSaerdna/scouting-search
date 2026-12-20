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

1. **Interpret.** The LLM turns the scouting query into search criteria, returned as schema-validated structured output. The UI displays them so the scout can see how the query was understood, including every wish that could not be applied. The playing style is split into wishes, and each wish gets at most two statistics, only those that show it directly. A wish without any is listed as not applied, unless the style ranks alone. Words without a clear limit, such as "young", are listed there instead of becoming a filter.
2. **Filter.** SQL applies the hard filters: position, age, competition, minutes played, preferred foot and height.
3. **Rank.** The statistics decide, expressed as percentiles within the position and reversed if a low value is wanted. The points of a wish are the mean of its statistics, and a statistic with too few attempts counts as 0. The total, called [fit](../../GLOSSARY.md), is half the weakest wish and half the mean of all wishes. The vector similarity between the style description and the reports only breaks ties. If no statistic covers any wish, it ranks alone, and the app says that the result is less reliable. The similarities are close together, so each counts as the share of the other matching players whose report is less similar. The shortlist has at most ten players. [ADR 0004](../adr/0004-statistics-rank-and-the-weakest-wish-counts.md) gives the reasons.
4. **Justify.** The LLM writes a rationale for the top players using only the evidence supplied to it. The evidence consists of the statistics in the search criteria and the passages of the player's report, and the LLM is not told who the player is. The application rejects a rationale that refers to evidence that was not supplied, that states a number which its evidence does not contain in the same unit, or that writes a number as a word. For a percentage of players, such as "more than 81% of the other left-backs", the percentile counts. The check covers English and German, and is shared with the validation of reports. It cannot tell which statistic a number is about. The player then stays on the shortlist without a rationale.

While the search runs, the UI shows what each finished step did: the number of players left after each filter, the points of each player on the shortlist for each wish and the style, how many rationales passed the check, and the time, tokens and cost. `POST /api/search/steps` sends this as one line of JSON per step; `POST /api/search` only returns the result.

If the LLM is unavailable or the budget is spent, the app says so clearly. If that happens only after the ranking, the shortlist is shown without rationales. If no player matches the filters, it returns an empty shortlist and names the active filters; it never relaxes them silently.

The API says such things as stable codes, with their values as separate fields, and the frontend puts them into words. This covers failures, warnings, missing rationales and the label of synthetic reports, but not the texts by the LLM.

## Presentation

The interface is always dark, with one red accent. Red never means an error: warnings and errors are yellow, with an icon and text. The colours and the typeface are tokens in `frontend/src/index.css`. The app serves the typeface itself, and the browser sends no request to a third party. There are no photos of players and no club logos, because the data has none and the rights are unclear.

- The steps run where the shortlist will appear. Once the players are ranked, the shortlist takes that place with names and points, and the steps become one line that can be opened. Clubs, ages and rationales follow with the result.
- On a wide screen, the selected player is shown next to the list. On a narrow one, each player opens within the list.
- The list shows the points of at most three wishes per player, the weakest ones. The details show all. The weakest wish is named in words, unless all have equal points.
- The total is called fit, "Passung zur Anfrage" in German. If no statistic covers a wish there is no fit, only the order and the reason for it.
- The state of the backend is only shown if something is wrong.

## Languages of the interface

The interface is in German or English. On the first visit the language of the browser decides, with English as the fallback, and the choice made in the header is remembered in the browser.

- Everything that the app writes follows the interface: messages, the names of statistics, positions and traits, and the format of numbers. Both languages share one type, so a text that is missing in one fails the type check.
- Rationales, wishes and what was not applied keep the language of the query. Report passages and the style description stay in English, because passages are evidence and a translation would change them. The German interface marks both as English originals.
- `lang` marks these texts. The API does not say in which language a query is written, because asking the LLM would change its instructions and make the recorded evaluation answers unusable. The frontend therefore recognizes it from common words, and marks the language as unknown if they are not clear, as for a query of a single rare word.
- In German, a shortlist is a "Shortlist", a wish a "Wunsch", a rationale a "Begründung" and evidence a "Beleg". Traits are called "Stärken und Schwächen", and a single one an "Eigenschaft".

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
- Players need at least 900 minutes in one competition to be searchable. Minutes and statistics for several clubs in the same competition are added up, those from different competitions are not. This gives 1,628 profiles.
- Minutes do not include stoppage time, so a full match counts as 90.

**Available filters**, confirmed during import:

| Filter | Source |
|---|---|
| Competition, minutes | Matches |
| Age, preferred foot, height | Player fields, complete for every profile |
| Goalkeeper, midfielder, forward | Player field |
| Left-back, right-back, centre-back | Derived, because the dataset only knows defenders |

Midfielders and forwards cannot be filtered more finely, for example by wing or by defensive midfield.

**Defender positions** are derived from where a defender touches the ball. In each match of at least 30 minutes and 15 touches, the median distance from the left touchline decides: up to 20% of the pitch width is a left-back, from 80% a right-back, and anything between a centre-back. The position with the most minutes wins, and the profile keeps its share of the minutes. The rule gave the expected position for 98% of 99 well-known defenders, but they were labelled by hand and also used to choose the threshold. It is least reliable for defenders who play several positions (41 have a share below 60%) and for the outer centre-backs of a back three. Wing-backs whom the dataset lists as midfielders stay midfielders.

**Statistics** are counts per 90 minutes and rates in percent. A rate is left out below 10 attempts, and duels without a winner do not count towards it. A percentile is the share of the other profiles in the same position, across all five competitions, with a lower value. It says how high a value is, not how good: for fouls or goals conceded, low is better. Some totals differ by a goal or an assist from official records, because they count what the dataset recorded.

Import, report generation and report embedding run offline on a development machine. Only aggregated profiles, reports and embeddings are loaded onto the server; raw events are not.

**Reports:** 200 synthetic reports in English, spread evenly across positions and competitions, under the rules of [ADR 0002](../adr/0002-synthetic-reports-derived-from-statistics.md). Within a position and competition the choice is arbitrary but reproducible, except that all 13 left-backs under 23 are selected for the example query. A selected player whose drafts are all rejected has no report: this left 198, and 12 of those left-backs. In the MVP, only players with a report are searchable. A report whose profile has changed since is outdated and not searched.

A report consists of passages, each linked to the statistics it is based on. The application rejects a report if a number does not match a linked statistic, or if it touches on subjects that the statistics do not cover. It cannot check whether the words around a number interpret it correctly; that needs a reader, and the evaluation.

## Trait graph

The LLM labels each report with traits from a controlled vocabulary of 25 strengths and weaknesses, and links each trait to the passage that expresses it. Players who share a trait are connected through it, and the UI leads from one to the next.

- A percentile says how high a value is, not how good, so the vocabulary only contains statistics for which that is clear. Success rates can be a strength or a weakness, and so can fouls and dangerous losses, for which low is good. Contributions such as goals, assists or progressive passes can only be a strength, because contributing little can be due to a player's task.
- Mere activity, such as many crosses, interceptions or saves, is not a trait. Nor are goals conceded, which depend on the team.
- The application rejects a trait if its passage does not cite the right statistic, or if the percentile is not at least the 70th for high or below the 30th for low. Whether the passage really expresses the trait needs a reader, so precision and recall are measured on a sample reviewed by hand.
- Traits compare players within their position: the same trait in another position does not mean the same level.

## Evaluation

About 20 scouting queries, a mix of English and German, with expected results defined before the ranking is tuned.

| Measure | Question |
|---|---|
| Criteria accuracy | Were the filters extracted correctly? |
| Recall@10 | Do the expected players appear? |
| Evidence validity | Does every claim refer to supplied evidence that supports it? |
| Language gap | Do German queries perform as well as their English equivalents? |

Results are published in [Evaluation](../evaluation.md), including weaknesses, and summed up in the README. They come from synthetic reports and do not predict quality on real ones. Evaluations that call the LLM run on demand, not on every commit.

## Deployment

- **Pull requests:** lint, type checks, tests and image build.
- **Merge to `main`:** publish images tagged by commit to GitHub Container Registry, deploy over SSH, run a health check, and return to the previous images if it fails.
- A reverse proxy provides HTTPS and one shared login using Basic Auth.
- Only SSH, HTTP and HTTPS are reachable from the internet; Postgres is not.
- Deployment uses a dedicated SSH key, stored with all other secrets outside the repository.

**Cost limits:**

- All searches together may cost €1 per day, enforced by the application. In addition, €10 per month is set as a spending limit with the provider.
- The commands `generate-reports`, `extract-traits` and `evaluate` are outside the daily budget. Each run has its own cap in US dollars, `--max-cost`. Without it, they only estimate the cost.
- Before each request, the most it can cost has to fit into what is left. A request that may have been billed although no answer arrived counts with this highest cost. Failed requests are therefore never repeated automatically.

**Rate limit:** an IP address can search 10 times in 10 minutes. Nothing else is rate limited: not reading traits, which costs nothing, and not failed logins, so the shared password has to be long and random.

The limit uses the address that the proxy sees. Over IPv6, Docker may replace it with an address of its own, and all these visitors then share one limit. Leaving out the `AAAA` record, or giving the Compose network IPv6, avoids this.

**Memory:** the server has 4 GB. The embedding model is [multilingual-e5-small](https://huggingface.co/intfloat/multilingual-e5-small) with 8-bit weights, run by ONNX Runtime. With it loaded, the backend container uses 0.5 GB, and 0.75 GB at most while embedding four long texts at once. Postgres peaked at 0.14 GB and the proxy at 0.02 GB, so about 0.9 GB of the 4 GB are used. This was measured on a development machine with 200 reports, and each additional web worker would load the model again.

It finds English reports less reliably for German descriptions than for English ones, so the style description should reach it in English whatever the language of the query.

## Done when

- The example query returns a justified shortlist on the deployed site, in English and German.
- A merge to `main` reaches the server without manual steps.
- Evaluation results are in the README, together with screenshots, an architecture overview, the data attribution and links to the setup instructions.
- The repository and its history have been checked for secrets before it is made public.
