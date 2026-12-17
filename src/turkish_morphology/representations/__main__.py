"""Run representation extraction explicitly, outside the foundation CLI."""

import argparse
from pathlib import Path
import sys

from .extraction import extract_cache, extract_prepared_cache


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path)
    inputs = parser.add_mutually_exclusive_group(required=True)
    inputs.add_argument("--dataset", type=Path)
    inputs.add_argument("--prepared-run", type=Path, help="Authenticated pilot run; also export probing index")
    parser.add_argument("--sources", type=Path)
    parser.add_argument("--output", type=Path, required=True, help="New directory; never overwritten")
    parser.add_argument("--model", default="berturk")
    parser.add_argument("--device", choices=("cpu", "mps", "cuda"), required=True)
    parser.add_argument("--staging", action="store_true", help="Allow unreviewed fixtures; output is not research-ready")
    parser.add_argument("--allow-download", action="store_true")
    args = parser.parse_args(argv)
    try:
        if args.prepared_run:
            if args.config or args.sources or args.staging or args.model != "berturk":
                raise ValueError("Prepared runs supply config/sources and require released BERTurk inputs.")
            output = extract_prepared_cache(args.prepared_run, args.output, device=args.device,
                                             allow_download=args.allow_download)
        else:
            output = extract_cache(args.config or Path("configs/pilot.toml"), args.dataset,
                                   args.sources or Path("data/source_registry.json"), args.output,
                                   model_name=args.model, device=args.device,
                                   staging=args.staging, allow_download=args.allow_download)
        print(f"Extracted cache: {output}")
        return 0
    except (OSError, ValueError, RuntimeError, ImportError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
