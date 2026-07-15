# AGENTS.md — PotFlow

## Project structure

- **src-layout**: `src/potflow/` is the package root
- **Entrypoint**: `potflow.cli.main:main` (registered in `pyproject.toml` `[project.scripts]`)
- **Config**: TOML format, parsed by `CaseConfig.from_toml()` — TOML keys are camelCase, auto-converted to snake_case for dataclass fields
- **Legacy**: `.py` files with a top-level `build() -> CaseConfig` function still load but are deprecated

## Commands

```bash
pip install -e ".[dev]"         # install with dev deps
potflow solve case.toml          # run
potflow validate case.toml       # validate config

pytest -v                        # all tests
pytest tests/unit                # unit only (fast)
pytest tests/system              # CLI end-to-end
pytest -m unit                   # marker-filtered

ruff check .                     # lint (line-length=100, target=py310)
mypy src                         # type-check
black --check src                # format check
isort --check-only src           # import sort check
```

## Key directories

| Dir | Purpose |
|-----|---------|
| `src/potflow/case/` | Config dataclasses, TOML parsing, pipeline orchestration, validation |
| `src/potflow/core/` | BEM kernel: Green function, influence matrix, solver |
| `src/potflow/physics/` | Radiation, diffraction, hydrostatics, RAO |
| `src/potflow/geom/` | STL/OBJ reading, wet-surface extraction |
| `src/potflow/mesh/` | Panel generation, quality checks |
| `src/potflow/io/` | HDB (HDF5), CSV, VTK I/O |
| `src/potflow/errors/` | Exception hierarchy (`PotflowError` base class) |
| `docs/` | Design docs 01–07 |

## Type system

All public dataclasses are `frozen=True` (immutable). Case config is typed via `CaseConfig` which nests `CaseMeta`, `GeometrySpec`, `MaterialSet`, `ExecutionSpec`, `NumericalMethod`.

## Dependencies

- **Required**: numpy, scipy, h5py, matplotlib, tomli (py<3.11 only)
- **Optional**: numba (accelerated), pandas (dataframe), vtk (VTK output)
- **Dev**: pytest, mypy, ruff, black, isort

## Test markers

`unit`, `integration`, `system`, `benchmark`, `slow` — declared in `pyproject.toml`.

## No CI / no pre-commit

No CI workflows exist yet. Run checks manually: `ruff check . && mypy src && pytest`.
