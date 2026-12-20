import type {
  FilterName,
  Foot,
  LanguageModelProblem,
  Position,
  RationaleProblem,
  Source,
  Statistic,
  Unavailability,
  Warning,
} from "../search/api";
import type { TraitName } from "../traits/api";
import { formatsOf } from "./format";
import type { Language } from "./language";

const format = formatsOf("en");

const positions: Record<Position, string> = {
  goalkeeper: "goalkeeper",
  left_back: "left-back",
  right_back: "right-back",
  centre_back: "centre-back",
  midfielder: "midfielder",
  forward: "forward",
};

const statistics: Record<Statistic, string> = {
  goals_per_90: "goals per 90 minutes",
  shots_per_90: "shots per 90 minutes",
  shot_accuracy: "shot accuracy",
  assists_per_90: "assists per 90 minutes",
  key_passes_per_90: "key passes per 90 minutes",
  passes_per_90: "passes per 90 minutes",
  pass_accuracy: "pass accuracy",
  progressive_passes_per_90: "progressive passes per 90 minutes",
  long_passes_per_90: "long passes per 90 minutes",
  long_pass_accuracy: "long pass accuracy",
  through_balls_per_90: "through balls per 90 minutes",
  crosses_per_90: "crosses per 90 minutes",
  cross_accuracy: "cross accuracy",
  dribbles_per_90: "dribbles per 90 minutes",
  dribble_success_rate: "dribble success rate",
  accelerations_per_90: "accelerations per 90 minutes",
  dangerous_losses_per_90: "dangerous losses per 90 minutes",
  defensive_duels_per_90: "defensive duels per 90 minutes",
  defensive_duel_win_rate: "defensive duel win rate",
  aerial_duels_per_90: "aerial duels per 90 minutes",
  aerial_duel_win_rate: "aerial duel win rate",
  interceptions_per_90: "interceptions per 90 minutes",
  sliding_tackles_per_90: "sliding tackles per 90 minutes",
  clearances_per_90: "clearances per 90 minutes",
  fouls_per_90: "fouls per 90 minutes",
  saves_per_90: "saves per 90 minutes",
  save_rate: "save rate",
  goals_conceded_per_90: "goals conceded per 90 minutes",
  goalkeeper_exits_per_90: "goalkeeper exits per 90 minutes",
};

const traits: Record<TraitName, string> = {
  goalscoring: "Goalscoring",
  assisting: "Assisting",
  chance_creation: "Chance creation",
  progressive_passing: "Progressive passing",
  through_balls: "Through balls",
  accurate_shooting: "Accurate shooting",
  inaccurate_shooting: "Inaccurate shooting",
  accurate_passing: "Accurate passing",
  inaccurate_passing: "Inaccurate passing",
  accurate_long_passing: "Accurate long passing",
  inaccurate_long_passing: "Inaccurate long passing",
  accurate_crossing: "Accurate crossing",
  inaccurate_crossing: "Inaccurate crossing",
  successful_dribbling: "Successful dribbling",
  unsuccessful_dribbling: "Unsuccessful dribbling",
  few_dangerous_losses: "Few dangerous losses",
  many_dangerous_losses: "Many dangerous losses",
  wins_defensive_duels: "Wins defensive duels",
  loses_defensive_duels: "Loses defensive duels",
  wins_aerial_duels: "Wins aerial duels",
  loses_aerial_duels: "Loses aerial duels",
  few_fouls: "Few fouls",
  many_fouls: "Many fouls",
  high_save_rate: "High save rate",
  low_save_rate: "Low save rate",
};

const feet: Record<Foot, string> = { left: "left", right: "right", both: "both" };

const filters: Record<FilterName, string> = {
  position: "Position",
  competition: "Competition",
  age: "Age",
  height: "Height",
  foot: "Preferred foot",
  minutes: "Minutes played",
};

const afterFilter: Record<FilterName, string> = {
  position: "after position",
  competition: "after competition",
  age: "after age",
  height: "after height",
  foot: "after preferred foot",
  minutes: "after minutes played",
};

const unavailable: Record<Unavailability, string> = {
  no_api_key: "Search is unavailable, because no API key for the language model is configured.",
  no_reports: "Search is unavailable, because no synthetic reports have been loaded yet.",
};

const languageModel: Record<LanguageModelProblem, string> = {
  budget_spent: "The daily budget for the language model is spent. It is renewed at midnight UTC.",
  unusable_answer: "The language model gave an unusable answer. Trying again may help.",
  language_model_unavailable: "The language model is unavailable at the moment. Try again later.",
};

const rationaleProblems: Record<RationaleProblem, string> = {
  not_written: "No rationale was written for this player.",
  claim_without_evidence:
    "The rationale was rejected, because it contains a claim without evidence.",
  unknown_evidence:
    "The rationale was rejected, because it refers to evidence that was not supplied.",
  number_as_word:
    "The rationale was rejected, because it states a number as a word, which cannot be checked.",
  unsupported_number:
    "The rationale was rejected, because it states a number that its evidence does not contain in this form.",
};

const warnings: Record<Warning, string> = {
  ranked_by_style_alone:
    "This order is less reliable. No statistic shows directly what the query asks for, so the players are only ranked by how similar their synthetic reports are to the playing style.",
};

const sources: Record<Source, string> = {
  synthetic_report: "Synthetic report, generated from match statistics. Not written by a scout.",
};

/** What is said about codes that this page does not know, because the backend is newer. */
const unknown = {
  position: "unknown position",
  statistic: "unknown statistic",
  trait: "Unknown trait",
  foot: "unknown",
  afterFilter: "after an unknown filter",
  unavailable: "Search is unavailable.",
  rationaleProblem: "There is no rationale for this player.",
  warning: "This order is less reliable.",
  source: "Source unknown. The text may be synthetic.",
};

export const en = {
  language: "en" as Language,
  format,

  positions,
  statistics,
  traits,
  feet,
  filters,
  afterFilter,
  unavailable,
  languageModel,
  rationaleProblems,
  warnings,
  sources,
  unknown,
  /** Marks a text that is always English. Nothing to say if the interface is, too. */
  englishOriginal: "",

  app: {
    language: "Language",
    unreachable: "Backend unreachable",
    databaseUnavailable: "Database unavailable",
    exploreTraits: "Explore strengths and weaknesses",
    /** Followed by the name of the dataset. */
    dataFrom: "Historical data from the 2017/18 season, aggregated from the",
    /** Between the name of the dataset and that of the licence. */
    dataBy:
      "by Luca Pappalardo and Emanuele Massucco, with data provided by Wyscout, licensed under",
  },

  search: {
    label: "Which player are you looking for?",
    examples: "Examples",
    exampleQueries: [
      "Left-back under 23 who crosses a lot and is comfortable in build-up play",
      "Centre-back, at least 1.88 m tall, who dominates in the air",
      "Goalkeeper who is involved in the build-up and passes reliably",
    ],
    about:
      "Covers the 2017/18 season of the Bundesliga, Premier League, La Liga, Serie A and Ligue 1, with statistics from the Wyscout open dataset. The scouting reports are synthetic: generated from these statistics, not written by scouts.",
    hint: "In English or German. The query is sent to Claude, a language model by Anthropic.",
    missing: "Please describe a player first.",
    submit: "Search",
    searching: "Searching. This can take up to a minute or two.",
    failed: "Search failed.",
    tryLater: "Try again later.",
    rationalesMissing: "The rationales are missing.",
    rateLimited: (minutes: number) =>
      `Too many searches from your address. Try again in ${format.number(minutes)} ${minutes === 1 ? "minute" : "minutes"}.`,
    nothingToSearchFor:
      "The query contains nothing to search for. Describe a player by position, age, competition, minutes, preferred foot, height or playing style.",
    /** Followed by what the query asks for instead. */
    notAvailable: "Not available:",
  },

  criteria: {
    title: "How the query was understood",
    filters: "Filters",
    noFilters: "none",
    wishes: "Wishes (for the order only)",
    noStatistic: "no statistic shows this directly",
    style: "Playing style (for the order only)",
    notApplied: "Could not be applied, or only roughly:",
    coarse:
      "The data does not divide midfielders and forwards any further, for example into wingers or defensive midfielders.",
    preference: (statistic: string, preferred: "high" | "low") => `${preferred} ${statistic}`,
    between: (min: string, max: string) => `${min} to ${max}`,
    atLeast: (min: string) => `at least ${min}`,
    atMost: (max: string) => `at most ${max}`,
    years: (range: string) => `${range} years`,
  },

  steps: {
    title: "What happens in the background",
    running: "running…",
    skipped: "skipped",
    interpret: "Understand the query",
    interpreting:
      "Claude turns the query into filters, a style description and wishes with statistics.",
    filter: "Filter the database",
    filtering: "Postgres looks for the players who pass the filters.",
    rank: "Rank the players",
    ranking: "The statistics decide, and the similarity of the reports to the style breaks ties.",
    justify: "Write and check the rationales",
    justifying: "Claude explains the ranking from the evidence. This takes the longest.",
    accepted: (accepted: number, all: number) =>
      `${format.number(accepted)} of ${format.number(all)} rationales passed the check that they only use the evidence supplied.`,
    usage: (model: string, read: number, written: number, dollars: number) =>
      `${model}: ${format.number(read)} tokens read, ${format.number(written)} written, ${format.dollars(dollars)}`,
    funnel: "Players left after each filter",
    searchable: "Players with a report",
    best: (shown: number, matching: number) =>
      `The best ${format.number(shown)} of ${format.number(matching)} matching players.`,
    onlyStatistics: "Only the statistics count.",
    weights: (weakest: number, mean: number) =>
      `The wish that a player meets least counts ${format.percent(weakest)}, the mean of all wishes ${format.percent(mean)}.`,
    styleBreaksTies: "The style only decides between players with equal points.",
    onlyStyle: "Only the style counts, because no statistic shows a wish directly.",
    noStyle: "The query names no style, so those who played most come first.",
    embedder: (name: string) =>
      `Reports are compared by meaning: ${name} turns texts into vectors, and pgvector computes how close they are. The graph of strengths and weaknesses is not used.`,
    points: "Points of each player",
    player: "Player",
    /** The steps in one line. */
    summary: (searchable: number, matching: number, shown: number) =>
      `${format.number(searchable)} players with a report · ${format.number(matching)} matching · ${format.number(shown)} on the shortlist`,
    style: "Style",
    pointsHint:
      "From 0 to 100, and more always fits better. A statistic counts as its percentile, reversed if a low value is wanted, and as 0 if there were too few attempts. A wish with two statistics counts as their mean, and they follow in brackets. Style: the share of the other matching players whose report is less similar.",
  },

  shortlist: {
    title: "Shortlist",
    hint: "Best match first. Ages refer to 30 June 2018. A comparison with other players says how high a value is, not how good.",
    nobody: "No player passes all of these filters, and none of them was relaxed:",
    age: (years: number) => `${years} years`,
    foot: (foot: string) => `preferred foot: ${foot}`,
    minutes: (minutes: number) => `${format.number(minutes)} minutes`,
    players: "Players, best match first",
    fit: "Fit",
    fitOf: (points: number) => `Fit: ${points} of 100`,
    fitHint: "Fit from 0 to 100: how well a player meets the wishes, not how good the player is.",
    wishes: "Wishes",
    weakest: "weakest wish",
    weakestOf: (all: number) =>
      `The list shows each player's three weakest of ${all} wishes, and the details show all.`,
    pointsHint:
      "Points from 0 to 100 compare a player with others in the same position, and more always fits the wish better. 0 can also mean that there were too few attempts.",
    rationale: "Rationale",
    detailsOf: (player: string) => `Details of ${player}`,
    rationalePending: "The rationale is being written and checked.",
    noRationale: "No rationale",
    orderUnaffected: "The order and the points do not depend on it.",
    statisticsOnly: "This rationale rests on statistics alone and cites no report.",
    traitsOf: (player: string) => `Strengths and weaknesses of ${player}`,
    evidence: "Evidence",
    comparison: (percentile: number, position: string) =>
      `higher than ${format.percent(percentile)} of the other ${position}s`,
  },

  explorer: {
    back: "Back to the search",
    title: "Strengths and weaknesses",
    loadingPlayers: "Loading players…",
    playersFailed: "The players cannot be loaded at the moment.",
    nothingExtracted: "No traits have been extracted from the synthetic reports yet.",
    filter: "Name or club",
    noMatch: "No player matches.",
    all: "All players with traits",
    loadingTraits: "Loading traits…",
    traitsFailed: "The traits cannot be loaded at the moment.",
    noneKnown: "No traits are known for this player.",
    strength: "Strength",
    strengths: "Strengths",
    weakness: "Weakness",
    weaknesses: "Weaknesses",
    noneFound: "None found in the synthetic report.",
    notShared: "No other player shares this trait.",
    sharedBy: (others: number) =>
      `Shared by ${format.number(others)} other ${others === 1 ? "player" : "players"}`,
  },
};

export type Texts = typeof en;
