"""End-to-end CLI smoke test."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from potflow.cli.main import main


def _write_box_stl(path: Path) -> None:
    v = np.array([
        [-1.0, -1.0, -1.0], [ 1.0, -1.0, -1.0],
        [ 1.0,  1.0, -1.0], [-1.0,  1.0, -1.0],
    ])
    f = np.array([[0, 1, 2], [0, 2, 3]])

    with path.open("w") as sfh:
        sfh.write("solid potflow_cli\n")
        for tri in f:
            a, b, c = v[tri[0]], v[tri[1]], v[tri[2]]
            n = np.cross(b - a, c - a)
            n = n / np.linalg.norm(n)
            sfh.write(f"  facet normal {n[0]:.6f} {n[1]:.6f} {n[2]:.6f}\n")
            sfh.write("    outer loop\n")
            for p in (a, b, c):
                sfh.write(f"      vertex {p[0]:.6f} {p[1]:.6f} {p[2]:.6f}\n")
            sfh.write("    endloop\n")
            sfh.write("  endfacet\n")
        sfh.write("endsolid potflow_cli\n")


def _write_case_file(path: Path, stl_path: Path) -> None:
    path.write_text(
        f"""from potflow.case import (
    BodyProperties, CaseConfig, CaseMeta, ExecutionSpec,
    GeometryArtifact, GeometryParameters, GeometrySpec,
    MaterialSet, NumericalMethod, PhysicalProblem,
)

def build():
    return CaseConfig(
        case_meta=CaseMeta(case_name="box_cli"),
        physical_problem=PhysicalProblem(),
        geometry=GeometrySpec(
            source_type="stl",
            artifacts=(GeometryArtifact(name="box", path=r"{stl_path}", format="stl"),),
            parameters=GeometryParameters(draft=5.0),
        ),
        materials=MaterialSet(
            bodies=(BodyProperties(mass=1000.0, cog=(0.0, 0.0, 0.0), draft=5.0),),
        ),
        execution=ExecutionSpec(
            frequency_range=(0.5, 1.0, 2),
            wave_headings=(0.0, 90.0),
        ),
        numerical_method=NumericalMethod(),
    )
""",
        encoding="utf-8",
    )


def test_cli_solve_writes_outputs(tmp_path: Path, capsys):
    stl_path = tmp_path / "box.stl"
    _write_box_stl(stl_path)
    case_path = tmp_path / "case.py"
    _write_case_file(case_path, stl_path)
    out_dir = tmp_path / "out"

    rc = main(["solve", str(case_path), "--output-dir", str(out_dir)])
    captured = capsys.readouterr()
    assert rc == 0, captured.err
    assert (out_dir / "hdb.h5").is_file()
    assert (out_dir / "rao.csv").is_file()
    assert (out_dir / "added_mass.csv").is_file()


def test_cli_validate(tmp_path: Path, capsys):
    stl_path = tmp_path / "box.stl"
    _write_box_stl(stl_path)
    case_path = tmp_path / "case.py"
    _write_case_file(case_path, stl_path)
    rc = main(["validate", str(case_path)])
    assert rc == 0


def test_cli_version(capsys):
    with pytest.raises(SystemExit) as exc_info:
        main(["--version"])
    assert exc_info.value.code == 0
    captured = capsys.readouterr()
    assert "potflow 0.1.0" in captured.out