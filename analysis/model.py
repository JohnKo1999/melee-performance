"""
Which controllable habits are linked to winning, after accounting for matchup and stage?

    python model.py [--data data/] [--matchup Jigglypuff]

Fits a logistic regression of win/loss on standardised habit features, with the opponent's
character and the stage as controls. Prints odds ratios: an odds ratio of 1.30 for
l_cancel_rate means one standard deviation more L-cancelling goes with 30% higher odds
of winning, holding the other features fixed. This is an association, not proof of cause.

Outcome-style stats (neutral win ratio, damage per opening, openings per kill) are left
out on purpose: they are part of how a game is won, so they would "explain" winning
trivially and hide the habits you can actually change.
"""
import argparse
import sys

import numpy as np
import pandas as pd
import statsmodels.formula.api as smf

HABITS = ["l_cancel_rate", "button_presses_per_min", "rolls_per_min", "spotdodges_per_min",
          "missed_tech_share", "grab_success", "wavedashes_per_min"]
MIN_GAMES = 60          # below this, coefficients are mostly noise
MIN_PER_CATEGORY = 50  # rarer opponents and stages are grouped as "Other"
MIN_PER_OUTCOME = 15    # need enough wins AND losses


def load(data_dir: str) -> pd.DataFrame:
    g = pd.read_csv(f"{data_dir}/games.csv")
    p = pd.read_csv(f"{data_dir}/player_games.csv")
    df = p[p.is_me].merge(g[g.is_valid][["game_id", "stage", "duration_s", "match_mode"]], on="game_id")
    df = df[df.won.notna() & (df.match_mode == "unranked")].copy()      # same scope as the dashboard
    mins = df.duration_s / 60
    df["won"] = df.won.astype(bool).astype(int)
    df["rolls_per_min"] = df.rolls / mins
    df["spotdodges_per_min"] = df.spotdodges / mins
    df["wavedashes_per_min"] = df.wavedashes / mins
    knockdowns = df.missed_techs + df.techs_in_place + df.tech_rolls + df.wall_techs
    df["missed_tech_share"] = df.missed_techs / knockdowns.replace(0, np.nan)
    df["grab_success"] = df.grabs_landed / df.grab_attempts.replace(0, np.nan)
    return df


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="data")
    ap.add_argument("--matchup", help="limit to one opponent character, e.g. Jigglypuff")
    args = ap.parse_args()

    df = load(args.data)
    if args.matchup:
        df = df[df.opp_character == args.matchup]
    df = df.dropna(subset=HABITS)

    wins, losses = int(df.won.sum()), int((1 - df.won).sum())
    print(f"{len(df)} games ({wins} wins, {losses} losses)")
    if len(df) < MIN_GAMES or min(wins, losses) < MIN_PER_OUTCOME:
        sys.exit(f"Not enough data to model yet: need at least {MIN_GAMES} games with "
                 f"{MIN_PER_OUTCOME}+ wins and {MIN_PER_OUTCOME}+ losses.")

    # standardise so odds ratios are "per 1 standard deviation"
    for c in HABITS:
        df[c] = (df[c] - df[c].mean()) / df[c].std()

    # pool rare categories: a character faced twice and always beaten breaks the fit
    for c in ("opp_character", "stage"):
        n = df.groupby(c)[c].transform("size")
        df[c] = df[c].where(n >= MIN_PER_CATEGORY, "Other")
        if (df[c] == "Other").sum() < MIN_PER_CATEGORY:     # still too few to estimate: leave out
            df = df[df[c] != "Other"].copy()

    controls = []
    if not args.matchup and df.opp_character.nunique() > 1:
        controls.append("C(opp_character)")
    if df.stage.nunique() > 1:
        controls.append("C(stage)")
    formula = "won ~ " + " + ".join(HABITS + controls)

    import warnings
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        model = smf.logit(formula, data=df).fit(
            disp=False, maxiter=200, cov_type="cluster",       # games against one person are related
            cov_kwds={"groups": df.opponent_id.astype("category").cat.codes})
    if not model.mle_retvals.get("converged", True) or any("converge" in str(w.message) for w in caught):
        print("WARNING: the model did not converge. Usually two features carry the same "
              "information, or one perfectly predicts wins. Try --matchup, or drop a feature.")
    ci = np.exp(model.conf_int())
    out = pd.DataFrame({
        "odds_ratio": np.exp(model.params),
        "ci_low": ci[0],
        "ci_high": ci[1],
        "p_value": model.pvalues,
    }).loc[HABITS].round(3).sort_values("odds_ratio", ascending=False)
    print(f"\nLogistic regression: {formula}\n")
    print(out.to_string())
    print(f"\nPseudo R-squared: {model.prsquared:.3f}")
    print("Odds ratio > 1: more of this habit goes with winning. A CI that crosses 1 is not "
          "distinguishable from no effect.")


if __name__ == "__main__":
    main()
