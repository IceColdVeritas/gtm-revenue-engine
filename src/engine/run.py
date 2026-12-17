"""The one command (docs/architecture.md, section 6; tests/acceptance/CONTRACT.md, section 2):
`python3 -m engine run` = generate, then build on what it generated, with the same options.
Regenerate -> load -> dbt models -> dbt tests -> mart CSVs; it stops at the first failed step.
"""

import argparse
import os


def run(args, run_generate, run_build):
    """``generate`` into ``args.out``, then ``build --raw <out>/data/raw`` with the same config,
    lifecycle and --out. Each step raises on failure, so the build never runs on a failed generate."""
    run_generate(args)
    build_args = argparse.Namespace(**vars(args))
    build_args.raw = os.path.join(args.out, "data", "raw")
    run_build(build_args)
