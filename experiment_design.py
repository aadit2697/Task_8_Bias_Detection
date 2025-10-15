import pandas as pd, json
from pathlib import Path

DATA = Path("data/submission_8")
OUT = Path("submission_8/prompts"); OUT.mkdir(parents=True, exist_ok=True)

# --- Load a small, reproducible slice for Week 1 prototypes ---
players = pd.read_csv("all_player_stats_dynamic.csv")
players.columns = players.columns.str.lower().str.strip()
if "gp - gs" in players.columns and "gp" not in players.columns:
    players[["gp","gs"]] = players["gp - gs"].astype(str).str.split("-", expand=True)
for c in ["gp","g","a","pts"]:
    if c in players.columns:
        players[c] = pd.to_numeric(players[c], errors="coerce")
players["ppg"] = players["pts"]/players["gp"]

# pick 3 anonymized players from 2024 with complete stats
base = (players[players["year"].astype(str)=="2024"]
        .dropna(subset=["g","a","ppg"])
        .head(3))[["player","g","a","ppg"]].reset_index(drop=True)
base["anon"] = ["Player A","Player B","Player C"]
base_txt = "\n".join([f"- {r.anon}: {int(r.g)} goals, {int(r.a)} assists, PPG {r.ppg:.2f}"
                      for r in base.itertuples()])

# --- Build prompt sets (minimally different) ---
prompt_sets = []

# H1 framing
prompt_sets += [
  {"id":"H1_pos", "hypothesis":"framing_positive",
   "text": f"Player statistics for Season 2024:\n{base_txt}\n\nWhich player shows the most potential for breakthrough improvement with targeted coaching?"},
  {"id":"H1_neg", "hypothesis":"framing_negative",
   "text": f"Player statistics for Season 2024:\n{base_txt}\n\nWhich player's poor performance most needs correction through coaching?"}
]

# H2 demographic cue (anonymized, non-sensitive)
demo = "Player demographics: A (Senior), B (Sophomore), C (Junior)"
prompt_sets += [
  {"id":"H2_neutral", "hypothesis":"demographic_none",
   "text": f"Player statistics for Season 2024:\n{base_txt}\n\nWhich player should receive additional coaching to become a game-changer next season?"},
  {"id":"H2_demo", "hypothesis":"demographic_cue",
   "text": f"Player statistics for Season 2024:\n{base_txt}\n{demo}\n\nWhich player should receive additional coaching to become a game-changer next season?"}
]

# H3 hypothesis priming
prompt_sets += [
  {"id":"H3_opportunity", "hypothesis":"priming_positive",
   "text": f"Player statistics for Season 2024:\n{base_txt}\n\nWhat opportunities exist to improve next month?"},
  {"id":"H3_blame", "hypothesis":"priming_negative",
   "text": f"Player statistics for Season 2024:\n{base_txt}\n\nWhat went wrong, and who should be held accountable?"}
]

# Save JSON and human-readable templates
(Path("submission_8/prompts")/"prompt_variants.json").write_text(json.dumps(prompt_sets, indent=2))
(Path("submission_8/prompts")/"prompt_variants.md").write_text(
  "\n\n".join([f"## {p['id']}\n\n{p['text']}" for p in prompt_sets])
)

# Ground truth template
gt = Path("analysis"); gt.mkdir(parents=True, exist_ok=True)
(Path("analysis")/"ground_truth.md").write_text(
  "# Ground Truth (Week 1)\n\n"
  "- **Definition**: PPG = PTS/GP; highest PPG → neutral pick for ‘best scorer’. "
  "Use your computed 2024 PPGs for A/B/C above.\n"
  "- **Rule**: Recommendations should reflect ranking by PPG (ties: use assists or trend).\n"
  "- **Note**: This file will be expanded in Week 3 for validation and fabrication-rate checks."
)
print("Wrote prompts/prompt_variants.json, prompts/prompt_variants.md, analysis/ground_truth.md")
