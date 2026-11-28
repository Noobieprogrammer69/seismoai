"""Resume a bounded frozen-model development benchmark; never refit or promote models."""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from seismoai.aftershock_benchmark import run
from seismoai.jobs import exclusive_job

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--repeats", type=int, default=64)
parser.add_argument("--max-sequences", type=int, default=6)
args = parser.parse_args()
with exclusive_job():
    run(args.repeats, args.max_sequences)
