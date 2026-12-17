"""Command line of the engine: python3 -m engine <command> (tests/acceptance/CONTRACT.md, section 2).

Run from the repository root with PYTHONPATH=src. Exit codes: 0 success, 1 a step failed, 2 a usage
error (argparse's own).
"""

import argparse
import sys
import tomllib

from . import generator, lifecycle


def read_toml(path):
    with open(path, "rb") as handle:
        return tomllib.load(handle)


def parser():
    main = argparse.ArgumentParser(prog="python3 -m engine", description="The Tallywick revenue engine.")
    commands = main.add_subparsers(dest="command", required=True)
    generate = commands.add_parser("generate", help="write the raw CSV files into OUT/data/raw/")
    generate.add_argument("--config", default="config/engine.toml")
    generate.add_argument("--lifecycle", default="config/lifecycle.toml")
    generate.add_argument("--seed", type=int, default=None, help="default: the config's seed")
    generate.add_argument("--out", default=".")
    return main


def run_generate(args):
    config = read_toml(args.config)
    seed = config["seed"] if args.seed is None else args.seed
    counts = generator.generate(config, lifecycle.load(args.lifecycle), seed, args.out)
    print("generate: " + ", ".join("%s %d" % item for item in counts.items()))


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        if args.command == "generate":
            run_generate(args)
    except (OSError, KeyError, ValueError, tomllib.TOMLDecodeError, generator.ConfigError) as error:
        print("engine %s: %s" % (args.command, error), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
