# Statistics rank the players, and the weakest wish counts

Statistics rank the players who pass the filters. The similarity between the playing style and the reports only breaks ties, or ranks alone if no statistic covers any wish. The score is half the weakest wish and half the mean of all wishes, where a wish is the mean of the statistics that show it directly. The weights follow from what a scout means by asking for two things, and are not tuned on evaluation results.

The reports only restate statistics ([ADR 0002](0002-synthetic-reports-derived-from-statistics.md)), and their embeddings hardly tell a high value from a low one. We compared rankings by similarity for ten statistics in the five outfield positions, with about 33 reports each. The mean rank correlation with the percentile was 0.21 for sentences such as "He crosses a lot", and 0.07 for their opposites, where it should be clearly negative. A sentence and its opposite gave similar orders (0.75).

## Considered Options

- **Keep both parts and tune their weights**: rejected; with a style signal this weak, the best weight would mostly fit the evaluation queries.
- **Mean of all statistics**: rejected; a player at the percentiles 99 and 30 would beat one at 60 and 60, although the scout asked for both.
- **Weakest wish only**: rejected; it ignores every other wish.
- **Embeddings per passage, or a reranker**: postponed until there are reports that say more than the statistics do.

## Consequences

- Search is semantic in how it understands a query, and hardly in how it ranks.
- A wish that no statistic covers is reported as not applied, unless the style ranks alone. The app then says that the result is less reliable.
- A rate with too few attempts still counts as 0, and now weighs more: without evidence there are no points.
- Reconsider this decision once there are real scouting reports.
