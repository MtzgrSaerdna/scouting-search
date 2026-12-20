# Scouting Search

Helps a scout find football players by describing, in natural language, who they are looking for.

## Language

**Scout**:
The person searching for players.
_Avoid_: User, analyst

**Player**:
A real footballer contained in a Data Source.
_Avoid_: Athlete, candidate

**Data Source**:
A provider of players, matches and events, such as the Wyscout open dataset.
_Avoid_: Database, feed

**Player Profile**:
A Player's master data and aggregated statistics for one competition season.
_Avoid_: Stats, player card

**Position**:
Where a Player mostly played in a season: goalkeeper, left-back, right-back, centre-back, midfielder or forward.
_Avoid_: Role (the coarser value in a Data Source)

**Percentile**:
The share of the other Player Profiles in the same Position, across all competitions, with a lower value of a statistic. It says how high a value is, not how good.
_Avoid_: Rank, rating

**Reference Date**:
The date on which a Player's age is calculated, tied to the season of the data rather than to today.
_Avoid_: Current date

**Synthetic Report**:
A generated scouting report about a Player, derived only from that Player's Profile and always labelled as synthetic.
_Avoid_: Scouting report (without qualifier), dummy report

**Scouting Query**:
The Scout's natural-language description of the player they need, in English or German.
_Avoid_: Prompt, question

**Search Criteria**:
The structured interpretation of a Scouting Query: hard filters, Wishes with the statistics that show them, and a description of the playing style.
_Avoid_: Parsed query, parameters

**Wish**:
One thing a Scouting Query asks for beyond the hard filters, such as "is reliable in build-up play". One or more statistics can show it, or none.
_Avoid_: Requirement, preference, criterion

**Shortlist**:
The ranked Players returned for a Scouting Query, each with a Rationale.
_Avoid_: Results, hits

**Fit**:
How well a Player meets the Wishes of one Scouting Query, from 0 to 100. It says nothing about how good the Player is.
_Avoid_: Score, rating, grade

**Rationale**:
The explanation of why a Player is on the Shortlist, with every claim backed by Evidence.
_Avoid_: Summary, explanation

**Evidence**:
A specific statistic or Synthetic Report passage that supports a claim.
_Avoid_: Source, citation

**Trait**:
A named strength or weakness of a Player, extracted from a Synthetic Report and linked to its Evidence.
_Avoid_: Skill, tag, attribute

**Relevance Judgement**:
A person's verdict on how well a Player fits a Scouting Query: fits, partly fits or does not fit. It is made without knowing where the Player was ranked.
_Avoid_: Rating, label, expected result

**Development Set**:
Scouting Queries whose results may be inspected at any time while the ranking is being changed. They show regressions, not how good the search is.
_Avoid_: Training set, evaluation set (without qualifier)

**Test Set**:
Scouting Queries fixed before a change to the ranking and evaluated once per version of it. Only they show whether the ranking has become better.
_Avoid_: Evaluation set (without qualifier), benchmark
