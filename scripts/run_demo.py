"""Run the full RouteWise demo: synthetic workload -> routing simulation
vs always-premium/always-cheap baselines -> outputs/ (measured.json,
charts, report)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from routewise.cli import run_demo

if __name__ == "__main__":
    run_demo()
