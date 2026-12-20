# Evaluation

How well the search and the extraction of traits work, including where they do not.

## Search

The search is measured with 11 scouting queries, each in English and in German. Their expected results
were defined before the ranking was run for any of them, by [written rules](../evaluation/queries.toml)
that use statistics and master data, but neither the ranking nor the reports.
[The expected results](../evaluation/expected-results.md) list them in a readable form.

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
  better than their [similarity](adr/0004-statistics-rank-and-the-weakest-wish-counts.md), and the app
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

The 11 queries above are the [Development Set](../GLOSSARY.md). Their results are known, and their rules
use the same percentiles as the ranking, so they only show regressions. Whether a new version of the
ranking is better is decided by a person, who judges the players that both versions find for the
[Test Set](../evaluation/test-set/queries.toml) without knowing who they are, where they were ranked, or
which version found them. The Test Set is fixed, and what the
previous ranking and the current one find for it was recorded on 2026-12-19 as `before` and `after`.

**The current ranking is slightly ahead, which is too little to show that it is better.** The maintainer
judged the players on 2026-12-20:

| 10 of the 13 judged queries | Previous ranking | Current ranking |
|---|---|---|
| Points, of 100% | 34.0% | 36.5% |
| Queries won | 3 | 4 |

Three queries are tied. This meets the rule below, so the current ranking was adopted. It also has
[reasons](adr/0004-statistics-rank-and-the-weakest-wish-counts.md) that do not depend on this result.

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

## Quality of the traits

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
