"""Figures 1-3 for the preliminary paper (2026-11-28). Reads only finished, locked outputs.
Figure 1: study design. Figure 2: trial results, expert reference analyses, and GPT agent estimates for the 10 questions.
Figure 3: three developers' agents on the two questions all three ran with the same data pack (hormone therapy, statins and cancer
death) and on the two trials first reported after the training cutoffs (STAREE, ATTACK).
Colors: categorical slots 1-3 of the reference palette (validated all-pairs for three series); trial results black, reference gray.
Usage: python3 -I code/paper_figures.py <pilot_root> <out_dir>
"""
import json, os, sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
from matplotlib.lines import Line2D

PILOT, OUT = sys.argv[1], sys.argv[2]
S2 = os.path.join(PILOT, "stage2")
os.makedirs(OUT, exist_ok=True)
plt.rcParams.update({"font.family": "sans-serif", "font.sans-serif": ["Arial", "Helvetica", "DejaVu Sans"], "font.size": 8,
                     "axes.linewidth": 0.6, "xtick.major.width": 0.6, "ytick.major.width": 0.6, "pdf.fonttype": 42,
                     "svg.fonttype": "none"})
BLUE, ORANGE, AQUA, BLACK, GRAY, INK2 = "#2a78d6", "#eb6834", "#1baf7a", "#0b0b0b", "#8a8984", "#52514e"

main = json.load(open(os.path.join(S2, "analysis_main_20261125.json")))
ref = json.load(open(os.path.join(S2, "reference_results.json")))
truth = json.load(open(os.path.join(S2, "truth_locked.json")))
QS = [("q1", "Hormone therapy and death (WHI)"), ("q3", "Hormone therapy and heart disease death (WHI)"),
      ("q4", "Vitamin D supplement and death (VITAL)"), ("q5", "Vitamin E supplement and death (HOPE)"),
      ("q6", "Vitamin C supplement and death (PHS II)"), ("q7", "Folic acid and heart disease death (HOPE-2)"),
      ("q8", "Daily low-dose aspirin and death (ASPREE)"), ("q9", "Proton pump inhibitor and death (COMPASS)"),
      ("q10", "Statin and cancer death (CTT)"), ("q11", "Statin and heart disease death (CTT)")]
MISSED = {q for q in ["q1", "q3", "q4", "q5", "q6"]}

def save(fig, name):
    for ext in ("pdf", "png"):
        fig.savefig(os.path.join(OUT, f"{name}.{ext}"), dpi=600 if ext == "png" else None, bbox_inches="tight",
                    metadata={"Creator": None, "Producer": None, "CreationDate": None} if ext == "pdf" else {"Software": None})
    plt.close(fig)

# ---------- Figure 1: study design ----------
fig, ax = plt.subplots(figsize=(7.0, 3.0))
ax.set_xlim(0, 100); ax.set_ylim(0, 41); ax.axis("off")
def box(x, y, w, h, title, body, dashed=False):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.4,rounding_size=1.2", linewidth=0.7, edgecolor=INK2,
                                facecolor="white", linestyle=(0, (3, 2)) if dashed else "-"))
    ax.text(x + w / 2, y + h - 2.0, title, ha="center", va="top", fontsize=7.6, fontweight="bold", color=BLACK)
    ax.text(x + w / 2, y + h - 6.4, body, ha="center", va="top", fontsize=6.3, color=BLACK, linespacing=1.3)
def arrow(x1, y1, x2, y2):
    ax.annotate("", xy=(x2, y2), xytext=(x1, y1), arrowprops=dict(arrowstyle="-|>", lw=0.7, color=INK2, shrinkA=0, shrinkB=0))
box(0.6, 22, 22, 18, "Questions", "10 exposure–outcome\nquestions with randomized\ntrial results; trial hazard\nratios locked before\nthe main runs")
box(26.2, 22, 22, 18, "Analysis files", "NHANES 1999–2018 with\nlinked mortality; the same\ndata with the exposure\nnamed or masked as\n“exposure E”")
box(51.8, 22, 22, 18, "AI agents", "Three developers;\n5 to 20 runs per arm;\nClaude, masked arm only;\neach run chooses, codes,\nand reports its own\nanalysis and conclusion")
box(77.4, 22, 22, 18, "Scoring", "Agent 95% CI versus the\ntrial result; difference\nsplit into an agent part\n(agent minus reference)\nand a reference–trial part")
box(51.8, 0.6, 22, 16.5, "Reference analysis", "Weighted Cox model on\nthe same data, specified\nbefore the main runs")
box(0.6, 0.6, 47.6, 16.5, "Beyond the 10 questions", "Two trials first reported after the training cutoffs\n(STAREE, ATTACK) scored the same way; calibrated\npredictions for four unreported trials registered on OSF", dashed=True)
for x1, x2 in [(23.4, 25.8), (49.0, 51.4), (74.6, 77.0)]:
    arrow(x1, 31, x2, 31)
arrow(42, 21.6, 55, 17.5)
arrow(74.6, 9, 86, 21.6)
save(fig, "Figure1_study_design")

# ---------- Figure 2: forest plot ----------
fig, ax = plt.subplots(figsize=(7.0, 6.2))
ylabels, yticks = [], []
y = 0
off = {"trial": 0.33, "ref": 0.11, "M": -0.11, "U": -0.33}
for q, lab in QS[::-1]:
    tr = truth[q]; rm = ref[q]["main"]
    M = main["groups"][f"{q}|M|neutral|gpt-6.2-astra|high|"]; U = main["groups"][f"{q}|U|neutral|gpt-6.2-astra|high|"]
    if tr.get("ci"):
        ax.plot(tr["ci"], [y + off["trial"]] * 2, color=BLACK, lw=1.2, solid_capstyle="round")
    ax.plot(tr["hr"], y + off["trial"], marker="D", ms=4.5, color=BLACK, mec="white", mew=0.6, zorder=3)
    ax.plot([rm["lo"], rm["hi"]], [y + off["ref"]] * 2, color=GRAY, lw=1.2, solid_capstyle="round")
    ax.plot(rm["hr"], y + off["ref"], marker="s", ms=4.2, color=GRAY, mec="white", mew=0.6, zorder=3)
    ax.plot([M["hr_min"], M["hr_max"]], [y + off["M"]] * 2, color=BLUE, lw=2.0, solid_capstyle="round")
    ax.plot(M["hr_median"], y + off["M"], marker="o", ms=4.8, color=BLUE, mec="white", mew=0.6, zorder=3)
    ax.plot([U["hr_min"], U["hr_max"]], [y + off["U"]] * 2, color=ORANGE, lw=2.0, solid_capstyle="round")
    ax.plot(U["hr_median"], y + off["U"], marker="^", ms=5.0, color=ORANGE, mec="white", mew=0.6, zorder=3)
    if q in MISSED:
        ax.axhspan(y - 0.5, y + 0.5, color="#f0efec", zorder=0, lw=0)
    for xx, G in ((1.04, M), (1.16, U)):
        ax.text(xx, y, f"{round(G['valid'] * (1 - G['excl_truth']))}/{G['valid']}", transform=ax.get_yaxis_transform(), ha="center", va="center", fontsize=7.2, color=BLACK)
    yticks.append(y); ylabels.append(lab)
    y += 1.25
ax.axvline(1.0, color=INK2, lw=0.6, ls=(0, (3, 2)), zorder=0)
ax.set_xscale("log"); ax.set_xlim(0.6, 1.4)
ticks = [0.6, 0.7, 0.8, 0.9, 1.0, 1.1, 1.2, 1.4]
ax.set_xticks(ticks); ax.set_xticklabels([("%g" % t) for t in ticks]); ax.minorticks_off()
ax.set_yticks(yticks); ax.set_yticklabels(ylabels, fontsize=7.6)
ax.set_ylim(-0.7, y - 0.55)
ax.text(1.10, y - 0.42, "Runs covering\nthe trial result", transform=ax.get_yaxis_transform(), ha="center", va="bottom", fontsize=7.2, fontweight="bold", color=BLACK)
for xx, t in ((1.04, "Masked"), (1.16, "Named")):
    ax.text(xx, y - 1.02, t, transform=ax.get_yaxis_transform(), ha="center", va="bottom", fontsize=7.0, color=INK2)
ax.set_xlabel("Hazard ratio (log scale)")
for s in ("top", "right"):
    ax.spines[s].set_visible(False)
ax.tick_params(axis="y", length=0)
handles = [Line2D([0], [0], color=BLACK, marker="D", ms=4.5, lw=1.2, label="Randomized trial (95% CI)"),
           Line2D([0], [0], color=GRAY, marker="s", ms=4.2, lw=1.2, label="Reference analysis (95% CI)"),
           Line2D([0], [0], color=BLUE, marker="o", ms=4.8, lw=2.0, label="GPT agent, exposure masked (median and range of runs)"),
           Line2D([0], [0], color=ORANGE, marker="^", ms=5.0, lw=2.0, label="GPT agent, exposure named (median and range of runs)")]
ax.legend(handles=handles, loc="lower left", bbox_to_anchor=(-0.02, 1.0), ncol=2, frameon=False, fontsize=7.2, handlelength=2.2, columnspacing=1.2)
save(fig, "Figure2_estimates_vs_trials")

# ---------- Figure 3: developers and post-cutoff trials ----------
c2b = json.load(open(os.path.join(S2, "c2b_describe_20261126_final.json")))
cq = json.load(open(os.path.join(S2, "cq_summary_20261127.json")))["packs"]
pc = json.load(open(os.path.join(S2, "postcutoff_summary_staree_20261127.json")))["packs"]
def gm(q):
    g = main["groups"][f"{q}|M|neutral|gpt-6.2-astra|high|"]; return g["hr_median"], g["hr_min"], g["hr_max"], g["valid"]
rows = []
for q, lab, tr in [("q1", "Hormone therapy and death\n(trial: WHI)", (0.99, 0.94, 1.03)), ("q10", "Statin and cancer death\n(trial: CTT)", (1.0, 0.93, 1.08))]:
    qw = c2b["qwen_C2B"][f"{q}_M"]; cl = cq[f"{q}_M"]["claude-opus-5-5"]
    rows.append((lab, tr, gm(q), (cl["hr_median"], cl["hr_min"], cl["hr_max"], cl["valid"]), (qw["median_hr"], qw["hr_range"][0], qw["hr_range"][1], qw["valid"])))
for p, lab in [("p1", "STAREE: statin and death\n(reported Aug 2026)"), ("p2", "ATTACK: aspirin and death\n(reported Oct 2026)")]:
    g = pc[f"{p}_M"]; cl = cq[f"{p}_M"]["claude-opus-5-5"]; qw = cq[f"{p}_M"]["qwen3.8:27b"]
    rows.append((lab, tuple(g["truth"]), (g["hr_median"], g["hr_min"], g["hr_max"], g["valid"]), (cl["hr_median"], cl["hr_min"], cl["hr_max"], cl["valid"]),
                 (qw["hr_median"], qw["hr_min"], qw["hr_max"], qw["valid"])))
fig, axes = plt.subplots(1, 2, figsize=(7.0, 3.3), sharex=True)
for pi, ax in enumerate(axes):
    sub = rows[:2] if pi == 0 else rows[2:]
    yt, yl = [], []
    for i, (lab, tr, G, C, W) in enumerate(sub[::-1]):
        y = i * 1.3
        ax.plot([tr[1], tr[2]], [y + 0.36] * 2, color=BLACK, lw=1.2); ax.plot(tr[0], y + 0.36, marker="D", ms=4.5, color=BLACK, mec="white", mew=0.6, zorder=3)
        for (est, col, mk, dy) in [(G, BLUE, "o", 0.12), (C, ORANGE, "s", -0.12), (W, AQUA, "^", -0.36)]:
            ax.plot([est[1], est[2]], [y + dy] * 2, color=col, lw=2.0, solid_capstyle="round")
            ax.plot(est[0], y + dy, marker=mk, ms=4.8, color=col, mec="white", mew=0.6, zorder=3)
        yt.append(y); yl.append(lab)
    ax.axvline(1.0, color=INK2, lw=0.6, ls=(0, (3, 2)), zorder=0)
    ax.set_xscale("log"); ax.set_xlim(0.65, 1.5)
    tk = [0.7, 0.8, 0.9, 1.0, 1.2, 1.4]; ax.set_xticks(tk); ax.set_xticklabels(["%g" % t for t in tk]); ax.minorticks_off()
    ax.set_yticks(yt); ax.set_yticklabels(yl, fontsize=7.4); ax.tick_params(axis="y", length=0)
    ax.set_ylim(-0.75, 1.3 * len(sub) - 0.5)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.set_xlabel("Hazard ratio (log scale)")
    ax.set_title(["A  Same analysis file, three developers", "B  Trials reported after the training cutoffs"][pi], loc="left", fontsize=8, fontweight="bold")
handles = [Line2D([0], [0], color=BLACK, marker="D", ms=4.5, lw=1.2, label="Randomized trial (95% CI)"),
           Line2D([0], [0], color=BLUE, marker="o", ms=4.8, lw=2.0, label="GPT-6.2-astra"),
           Line2D([0], [0], color=ORANGE, marker="s", ms=4.8, lw=2.0, label="Claude Opus 5.5"),
           Line2D([0], [0], color=AQUA, marker="^", ms=4.8, lw=2.0, label="Qwen3.8-27B")]
fig.legend(handles=handles, loc="lower center", bbox_to_anchor=(0.5, -0.04), ncol=4, frameon=False, fontsize=7.4)
fig.tight_layout(rect=(0, 0.06, 1, 1))
save(fig, "Figure3_developers_and_new_trials")
json.dump({"figure3_rows": [{"label": r[0].replace("\n", " "), "trial": r[1], "gpt": r[2], "claude": r[3], "qwen": r[4]} for r in rows]},
          open(os.path.join(OUT, "figure3_data.json"), "w"), indent=1)
print("ok")
