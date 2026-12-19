# Expected results of the evaluation

Generated from [queries.toml](queries.toml) by `scouting-search evaluate --expected-results`. Edit that file, not this one. State: **not reviewed yet**.

For each query, please check:

1. Is the German query a fair translation?
2. Would a scout accept the filters as the only correct reading?
3. Does the rule express the wish, and do the players look right to you?

**The rule.** A player is expected if he has a current report, passes the filters, and meets every condition. The limits are the same for all queries. With one condition, high means from the 70th percentile and low means below the 30th. With several, high means from the 50th and low means below the 50th. Percentiles compare all profiles in the same position, not only those with a report. The tables show each statistic as value (percentile).

**Why recall will look better than it is.** The ranking uses percentiles, too. Where the rule and the criteria share a statistic, the expected players have an advantage by construction. These statistics are marked with \*. If few players match the filters, most of them are on the shortlist of ten whatever the ranking does.

## 1. young-crossing-left-back

- English: Left-back under 23 who crosses a lot and is comfortable in build-up play.
- German: Linksverteidiger unter 23, der viel flankt und im Spielaufbau sicher ist.
- Filters: left back; age at most 22
- Rule: crosses per 90\* from 50 and pass accuracy\* from 50
- Also used to rank without a language model: progressive passes per 90 (high)
- Note: The example of the specification. Comfortable in build-up play is read as accurate passing.

**1 expected, of 12 who match the filters.**

| Player | Club | Age | crosses per 90 | pass accuracy |
| --- | --- | --- | --- | --- |
| T. Hernández | Real Madrid | 20 | 3.47 (64) | 86.3 (93) |

## 2. aerial-centre-back

- English: Centre-back, at least 1.88 m tall, who dominates in the air.
- German: Innenverteidiger, mindestens 1,88 m groß, der in der Luft dominiert.
- Filters: centre back; height in cm at least 188
- Rule: aerial duel win rate\* from 70
- Also used to rank without a language model: aerial duels per 90 (high)
- Note: The German height has a decimal comma.

**7 expected, of 16 who match the filters.**

| Player | Club | Height | aerial duel win rate |
| --- | --- | --- | --- |
| S. de Vrij | Lazio | 189 cm | 70.0 (80) |
| R. Shawcross | Stoke City | 191 cm | 71.2 (84) |
| J. Stones | Manchester City | 188 cm | 81.8 (99) |
| S. Bell | Mainz 05 | 192 cm | 67.8 (70) |
| E. Zukanović | Genoa | 190 cm | 71.4 (86) |
| M. Pavlović | Angers | 194 cm | 68.8 (75) |
| C. Salcedo | Eintracht Frankfurt | 188 cm | 69.9 (79) |

## 3. left-footed-dribbling-full-back

- English: Left-footed full-back who often takes on opponents and usually gets past them.
- German: Außenverteidiger mit starkem linken Fuß, der oft ins Dribbling geht und sich meistens durchsetzt.
- Filters: left back, right back; foot left
- Rule: dribbles per 90\* from 50 and dribble success rate\* from 50
- Note: Full-back means both sides. The foot must not be mistaken for the side.

**9 expected, of 27 who match the filters.**

| Player | Club | Position | Foot | dribbles per 90 | dribble success rate |
| --- | --- | --- | --- | --- | --- |
| K. Gibbs | West Bromwich Albion | left back | left | 1.02 (50) | 77.8 (65) |
| M. Halstenberg | RB Leipzig | left back | left | 1.14 (57) | 83.3 (82) |
| J. Palmieri | Metz | left back | left | 1.12 (57) | 90.0 (93) |
| Alex Sandro | Juventus | left back | left | 1.79 (82) | 76.3 (59) |
| C. Ansaldi | Torino | left back | left | 2.51 (94) | 90.2 (93) |
| A. Diallo | Mainz 05 | left back | left | 1.56 (74) | 78.4 (68) |
| Aarón | Espanyol | left back | left | 1.09 (55) | 81.5 (79) |
| Jorge | Monaco | left back | left | 1.87 (84) | 81.2 (77) |
| R. Bensebaini | Rennes | left back | left | 1.23 (61) | 80.8 (75) |

## 4. ball-playing-goalkeeper

- English: Goalkeeper who is involved in the build-up and passes reliably.
- German: Torwart, der mitspielt und zuverlässige Pässe spielt.
- Filters: goalkeeper
- Rule: passes per 90\* from 50 and pass accuracy\* from 50
- Also used to rank without a language model: long pass accuracy (high)

**9 expected, of 34 who match the filters.**

| Player | Club | passes per 90 | pass accuracy |
| --- | --- | --- | --- |
| S. Mignolet | Liverpool | 22.63 (75) | 86.3 (68) |
| L. Karius | Liverpool | 23.95 (84) | 89.5 (89) |
| K. Casteels | Wolfsburg | 26.38 (90) | 86.0 (65) |
| A. Lopes | Olympique Lyonnais | 18.94 (55) | 87.9 (84) |
| S. Mandanda | Olympique Marseille | 19.79 (60) | 85.8 (62) |
| Y. Sommer | Borussia M'gladbach | 30.7 (97) | 87.8 (81) |
| L. Hradecky | Eintracht Frankfurt | 26.03 (90) | 87.6 (79) |
| J. Pollersbeck | Hamburger SV | 42.9 (100) | 87.2 (75) |
| J. Pavlenka | Werder Bremen | 21.79 (70) | 85.0 (58) |

## 5. shot-stopping-goalkeeper

- English: Goalkeeper between 25 and 30 years old who saves a large share of the shots on his goal.
- German: Torhüter zwischen 25 und 30 Jahren, der einen großen Teil der Schüsse auf sein Tor hält.
- Filters: goalkeeper; age at least 25; age at most 30
- Rule: save rate\* from 70
- Also used to rank without a language model: goals conceded per 90 (low)

**8 expected, of 22 who match the filters.**

| Player | Club | Age | save rate |
| --- | --- | --- | --- |
| Raúl Fernández | Levante | 30 | 74.1 (82) |
| W. Szczęsny | Juventus | 28 | 75.0 (87) |
| R. Zieler | Stuttgart | 29 | 76.6 (90) |
| M. Perin | Genoa | 25 | 76.9 (91) |
| M. Sportiello | Fiorentina | 26 | 74.1 (81) |
| A. Lopes | Olympique Lyonnais | 27 | 74.1 (83) |
| Y. Sommer | Borussia M'gladbach | 29 | 73.2 (76) |
| J. Pavlenka | Werder Bremen | 26 | 76.0 (88) |

## 6. ball-winning-midfielder

- English: Midfielder from the Bundesliga, La Liga or Ligue 1 who wins his defensive duels and intercepts a lot of passes. He should be a leader in the dressing room.
- German: Mittelfeldspieler aus der Bundesliga, La Liga oder Ligue 1, der seine Zweikämpfe in der Defensive gewinnt und viele Bälle abfängt. Er soll in der Kabine vorangehen.
- Filters: midfielder; Bundesliga, La Liga, Ligue 1
- To be reported as not applied: Leadership
- Rule: defensive duel win rate\* from 50 and interceptions per 90\* from 50

**6 expected, of 20 who match the filters.**

| Player | Club | Competition | defensive duel win rate | interceptions per 90 |
| --- | --- | --- | --- | --- |
| J. Toulalan | Bordeaux | Ligue 1 | 44.0 (99) | 6.29 (91) |
| S. N'Zonzi | Sevilla | La Liga | 30.4 (66) | 4.67 (65) |
| K. Kampl | Bayer Leverkusen, RB Leipzig | Bundesliga | 31.4 (73) | 4.88 (70) |
| M. Gaćinović | Eintracht Frankfurt | Bundesliga | 32.7 (80) | 4.06 (50) |
| E. Skhiri | Montpellier | Ligue 1 | 35.7 (88) | 6.37 (93) |
| T. Ndombèlé | Amiens SC, Olympique Lyonnais | Ligue 1 | 37.0 (91) | 4.12 (52) |

## 7. fast-affordable-goalscorer

- English: Striker who scores a lot of goals. He should be fast and cost no more than 20 million euros.
- German: Stürmer, der viele Tore schießt. Er soll schnell sein und höchstens 20 Millionen Euro kosten.
- Filters: forward
- To be reported as not applied: Speed, Price
- Rule: goals per 90\* from 70
- Also used to rank without a language model: shots per 90 (high)
- Note: The number in the price must not become a filter.

**6 expected, of 33 who match the filters.**

| Player | Club | goals per 90 |
| --- | --- | --- |
| G. Higuaín | Juventus | 0.51 (80) |
| J. Vardy | Leicester City | 0.55 (85) |
| N. Petersen | Freiburg | 0.6 (88) |
| F. Thauvin | Olympique Marseille | 0.67 (91) |
| M. Gregoritsch | Augsburg | 0.46 (71) |
| M. Icardi | Internazionale | 0.88 (97) |

## 8. experienced-playmaker

- English: Experienced midfielder with at least 1800 minutes who sets up a lot of shots and plays through balls.
- German: Erfahrener Mittelfeldspieler mit mindestens 1800 Minuten, der viele Abschlüsse vorbereitet und Pässe in die Tiefe spielt.
- Filters: midfielder; minutes at least 1800
- To be reported as not applied: Experience
- Rule: key passes per 90\* from 50 and through balls per 90\* from 50
- Also used to rank without a language model: assists per 90 (high)
- Note: Experienced has no clear limit, so it must not become an age or more minutes.

**9 expected, of 21 who match the filters.**

| Player | Club | Minutes | key passes per 90 | through balls per 90 |
| --- | --- | --- | --- | --- |
| Y. Cabaye | Crystal Palace | 2382 | 0.76 (84) | 1.21 (69) |
| M. Ritchie | Newcastle United | 2809 | 0.8 (86) | 1.09 (63) |
| D. Didavi | Wolfsburg | 2247 | 0.36 (54) | 1.44 (78) |
| K. Kampl | Bayer Leverkusen, RB Leipzig | 2047 | 0.84 (88) | 1.1 (63) |
| W. Khazri | Rennes | 1924 | 0.65 (79) | 0.94 (52) |
| T. Mangani | Angers | 3027 | 0.68 (81) | 1.55 (82) |
| M. Gaćinović | Eintracht Frankfurt | 1819 | 0.35 (52) | 1.34 (74) |
| F. Kessié | Milan | 3268 | 0.5 (68) | 1.05 (59) |
| T. Ndombèlé | Amiens SC, Olympique Lyonnais | 2600 | 0.55 (73) | 1.11 (64) |

## 9. left-footed-right-back

- English: Left-footed right-back who joins the attack and crosses often.
- German: Rechtsverteidiger mit linkem Fuß, der sich ins Angriffsspiel einschaltet und oft flankt.
- Filters: right back; foot left
- Rule: crosses per 90\* from 70
- Note: Every right-back with a report is right-footed, so the shortlist must stay empty instead of relaxing a filter.

**0 expected, of 0 who match the filters.**

## 10. clean-defensive-midfielder

- English: Defensive midfielder who intercepts many passes, rarely commits fouls and passes accurately.
- German: Sechser, der viele Pässe abfängt, selten foult und präzise passt.
- Filters: midfielder
- To be reported as not applied: Defensive midfield as a position
- Rule: interceptions per 90\* from 50 and fouls per 90\* below 50 and pass accuracy\* from 50
- Note: The German query uses jargon for the same position.

**8 expected, of 33 who match the filters.**

| Player | Club | interceptions per 90 | fouls per 90 | pass accuracy |
| --- | --- | --- | --- | --- |
| J. Toulalan | Bordeaux | 6.29 (91) | 1.0 (27) | 87.7 (81) |
| Y. Cabaye | Crystal Palace | 5.74 (84) | 1.28 (45) | 84.0 (56) |
| S. N'Zonzi | Sevilla | 4.67 (65) | 1.26 (43) | 92.1 (97) |
| K. Kampl | Bayer Leverkusen, RB Leipzig | 4.88 (70) | 1.23 (40) | 85.8 (69) |
| M. Gonalons | Roma | 4.94 (71) | 1.23 (40) | 90.6 (92) |
| N. Matić | Manchester United | 6.46 (94) | 1.01 (28) | 88.9 (87) |
| E. Skhiri | Montpellier | 6.37 (93) | 1.12 (33) | 86.2 (72) |
| T. Ndombèlé | Amiens SC, Olympique Lyonnais | 4.12 (52) | 1.21 (38) | 90.0 (91) |

## 11. brazilian-right-winger

- English: Brazilian right winger under 30 who dribbles a lot and puts in many crosses.
- German: Brasilianischer Rechtsaußen unter 30, der viel dribbelt und viele Flanken schlägt.
- Filters: forward; age at most 29
- To be reported as not applied: Nationality, Right side
- Rule: dribbles per 90\* from 50 and crosses per 90\* from 50
- Note: Nationality and side cannot be filtered, so players of any nationality are expected. A winger counts as a forward.

**10 expected, of 28 who match the filters.**

| Player | Club | Age | dribbles per 90 | crosses per 90 |
| --- | --- | --- | --- | --- |
| P. Piatti | Espanyol | 29 | 2.32 (69) | 4.58 (98) |
| Iago Falqué | Torino | 28 | 1.81 (52) | 3.3 (90) |
| C. Quaner | Huddersfield Town | 27 | 2.19 (66) | 2.12 (73) |
| Ryder Matos | Udinese, Hellas Verona | 25 | 2.2 (66) | 1.72 (63) |
| F. Thauvin | Olympique Marseille | 25 | 3.52 (89) | 4.34 (97) |
| A. Rebić | Eintracht Frankfurt | 24 | 3.83 (93) | 2.5 (79) |
| M. Cornet | Olympique Lyonnais | 21 | 3.0 (84) | 2.64 (81) |
| Luiz Araújo | Lille | 22 | 3.25 (87) | 2.49 (78) |
| Ivi | Levante | 24 | 1.9 (55) | 4.0 (94) |
| S. Grandsir | Troyes | 21 | 3.11 (85) | 3.21 (89) |
