"""Command line of the engine: python3 -m engine generate | build | run | outside (tests/acceptance/CONTRACT.md, section 2).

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
    build = commands.add_parser("build", help="load RAW into DuckDB, run dbt, export the mart CSVs")
    build.add_argument("--raw", required=True)
    build.add_argument("--config", default="config/engine.toml")
    build.add_argument("--lifecycle", default="config/lifecycle.toml")
    build.add_argument("--out", default=".")
    run = commands.add_parser("run", help="generate, then build on the generated data (the one command)")
    run.add_argument("--config", default="config/engine.toml")
    run.add_argument("--lifecycle", default="config/lifecycle.toml")
    run.add_argument("--seed", type=int, default=None, help="default: the config's seed")
    run.add_argument("--out", default=".")
    outside = commands.add_parser("outside", help="run the marts on the outside dataset (v1.1)")
    outside.add_argument("--data", default="outside_data/leadforge")
    outside.add_argument("--config", default="config/leadforge.toml")
    outside.add_argument("--out", default=".")
    return main


def run_generate(args):
    config = read_toml(args.config)
    seed = config["seed"] if args.seed is None else args.seed
    counts = generator.generate(config, lifecycle.load(args.lifecycle), seed, args.out)
    print("generate: " + ", ".join("%s %d" % item for item in counts.items()))


def run_build(args):
    from . import warehouse  # needs duckdb and dbt; generate does not

    problems = lifecycle.validate(lifecycle.load(args.lifecycle))
    if problems:
        raise generator.ConfigError("lifecycle: " + "; ".join(problems))
    try:
        warehouse.build(args.raw, read_toml(args.config), args.out)
    except warehouse.BuildError as error:
        raise generator.ConfigError(str(error))
    print("build: done, output in %s" % args.out)


def run_outside(args):
    from . import outside, warehouse

    try:
        outside.check(args.data, read_toml(args.config), args.out)
    except warehouse.BuildError as error:
        raise generator.ConfigError(str(error))
    print("outside: done, output in %s" % args.out)


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        if args.command == "generate":
            run_generate(args)
        elif args.command == "build":
            run_build(args)
        elif args.command == "outside":
            run_outside(args)
        elif args.command == "run":
            from .run import run

            run(args, run_generate, run_build)
    except (OSError, KeyError, ValueError, tomllib.TOMLDecodeError, generator.ConfigError) as error:
        print("engine %s: %s" % (args.command, error), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
