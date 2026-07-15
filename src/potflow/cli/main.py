"""PotFlow command-line interface.

MVP-level CLI exposing ``potflow solve`` and ``potflow --version``.
The full command set listed in IDD §2.2 will be filled in iteratively.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .. import __version__
from ..errors import PotflowError


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="potflow",
        description="PotFlow — potential-flow hydrodynamic analysis",
    )
    p.add_argument("-V", "--version", action="version", version=f"potflow {__version__}")
    sub = p.add_subparsers(dest="cmd", required=True)

    sp_solve = sub.add_parser("solve", help="Run a frequency-domain analysis")
    sp_solve.add_argument("case", type=Path, help="Path to a .toml (or .py) case file")
    sp_solve.add_argument("--output-dir", type=Path, default=None)
    sp_solve.add_argument("--verbose", action="store_true")
    sp_solve.set_defaults(handler=_cmd_solve)

    sp_validate = sub.add_parser("validate", help="Inspect a Python case file")
    sp_validate.add_argument("case", type=Path)
    sp_validate.set_defaults(handler=_cmd_validate)

    return p


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.handler(args) or 0)
    except PotflowError as exc:
        print(f"[POTFLOW-{exc.code}] {exc}", file=sys.stderr)
        return 4
    except Exception as exc:  # pragma: no cover - top-level safety net
        print(f"[POTFLOW-INTERNAL] {type(exc).__name__}: {exc}", file=sys.stderr)
        return 16


# ---------------------------------------------------------------------------
# Subcommands
# ---------------------------------------------------------------------------


def _load_case_file(path: Path):
    """Load a case configuration file.

    Supports two formats:

    - ``*.toml`` — TOML case file (preferred), parsed via
      :meth:`~potflow.case.config.CaseConfig.from_toml`.
    - ``*.py`` — Python script with a top-level ``build() -> CaseConfig``
      function (legacy, kept for backward compatibility).
    """
    from ..case.config import CaseConfig

    suffix = path.suffix.lower()
    if suffix == ".toml":
        return CaseConfig.from_toml(path)

    # Legacy Python-script path
    import importlib.util

    spec = importlib.util.spec_from_file_location("potflow_user_case", path)
    if spec is None or spec.loader is None:
        raise FileNotFoundError(path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    if not hasattr(mod, "build"):
        raise AttributeError(f"{path}: missing top-level build() function")
    return mod.build()


def _cmd_solve(args) -> int:
    case = _load_case_file(args.case)
    from ..case.pipeline import solve_frequency_domain
    from ..io.csv_io import write_added_mass_csv, write_rao_csv
    from ..io.hdb import write_hdb
    hdb = solve_frequency_domain(case)

    out_dir = args.output_dir or (Path("C-run") / case.case_meta.case_name)
    out_dir.mkdir(parents=True, exist_ok=True)
    write_hdb(out_dir / "hdb.h5", hdb)
    write_rao_csv(out_dir / "rao.csv", hdb)
    write_added_mass_csv(out_dir / "added_mass.csv", hdb)
    print(f"[OK] PotFlow finished. Output written to {out_dir}")
    return 0


def _cmd_validate(args) -> int:
    case = _load_case_file(args.case)
    from ..case.validator import validate
    issues = validate(case)
    if not issues:
        print("[OK] Case validation passed.")
        return 0
    for it in issues:
        tag = "ERROR" if it.severity == "error" else "WARN"
        print(f"[{tag}] {it.field_path}: {it.message}")
    return 1 if any(it.severity == "error" for it in issues) else 0