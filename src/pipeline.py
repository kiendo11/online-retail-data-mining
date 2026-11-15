"""Run existing project modules in dependency order; no mining logic here."""

import argparse
from pathlib import Path
import subprocess
import sys

STEPS = (
    "src.data.preprocessing",
    "src.clustering.rfm",
    "src.clustering.features",
    "src.clustering.experiments",
    "src.clustering.selection",
    "src.association.experiments",
    "src.association.robustness",
    "src.association.cluster_arm",
    "src.association.cluster_report",
    "src.association.cluster_contrast",
    "src.association.cluster_contrast_report",
    "src.association.cluster_robustness",
    "src.association.cluster_diagnostics",
    "src.evaluation.run_all",
)
ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--from-step", choices=STEPS, default=STEPS[0])
    parser.add_argument("--to-step", choices=STEPS, default=STEPS[-1])
    args = parser.parse_args()
    start, end = STEPS.index(args.from_step), STEPS.index(args.to_step)
    if start > end:
        parser.error("--from-step must precede --to-step")
    if not (ROOT / "data/raw/Online_Retail.csv").is_file():
        parser.error("Download Online_Retail.csv and place it in data/raw/ first; see README.md.")
    for step in STEPS[start : end + 1]:
        print(f"\n[{STEPS.index(step) + 1}/{len(STEPS)}] {step}", flush=True)
        subprocess.run([sys.executable, "-m", step], cwd=ROOT, check=True)


if __name__ == "__main__":
    main()
