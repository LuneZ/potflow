"""PotFlow GUI application."""

from __future__ import annotations

import threading
import tkinter as tk
from tkinter import filedialog, messagebox, scrolledtext
from pathlib import Path


class PotFlowApp:
    """Simple GUI for launching PotFlow solver."""

    def __init__(self, root: tk.Tk | None = None) -> None:
        self._root = root or tk.Tk()
        self._root.title("PotFlow Solver")
        self._root.geometry("600x520")
        self._root.resizable(True, True)

        self._stl_path: Path | None = None
        self._output_dir: Path | None = None
        self._running = False

        self._build_ui()

    # ------------------------------------------------------------------ UI
    # ------------------------------------------------------------------

    def _build_ui(self) -> None:
        pad = {"padx": 10, "pady": 5}

        # -- Geometry section --
        frm_geom = tk.LabelFrame(self._root, text="Geometry", padx=8, pady=8)
        frm_geom.pack(fill="x", **pad)

        tk.Label(frm_geom, text="STL File:").grid(row=0, column=0, sticky="w")
        self._stl_var = tk.StringVar()
        tk.Entry(frm_geom, textvariable=self._stl_var, width=45).grid(row=0, column=1, sticky="ew", padx=(6, 0))
        tk.Button(frm_geom, text="Browse...", command=self._browse_stl).grid(row=0, column=2)

        tk.Label(frm_geom, text="Draft (m):").grid(row=1, column=0, sticky="w", pady=(4, 0))
        self._draft_var = tk.StringVar(value="1.0")
        tk.Entry(frm_geom, textvariable=self._draft_var, width=45).grid(row=1, column=1, sticky="ew", pady=(4, 0), padx=(6, 0))

        frm_geom.columnconfigure(1, weight=1)

        # -- Execution section --
        frm_exec = tk.LabelFrame(self._root, text="Execution", padx=8, pady=8)
        frm_exec.pack(fill="x", **pad)

        tk.Label(frm_exec, text="Freq min (rad/s):").grid(row=0, column=0, sticky="w")
        self._freq_min_var = tk.StringVar(value="0.5")
        tk.Entry(frm_exec, textvariable=self._freq_min_var, width=15).grid(row=0, column=1, sticky="w", padx=(6, 0))

        tk.Label(frm_exec, text="Freq max (rad/s):").grid(row=0, column=2, sticky="w", padx=(12, 0))
        self._freq_max_var = tk.StringVar(value="2.0")
        tk.Entry(frm_exec, textvariable=self._freq_max_var, width=15).grid(row=0, column=3, sticky="w", padx=(6, 0))

        tk.Label(frm_exec, text="Freq count:").grid(row=0, column=4, sticky="w", padx=(12, 0))
        self._freq_count_var = tk.StringVar(value="10")
        tk.Entry(frm_exec, textvariable=self._freq_count_var, width=8).grid(row=0, column=5, sticky="w", padx=(6, 0))

        tk.Label(frm_exec, text="Wave headings (deg):").grid(row=1, column=0, sticky="w", pady=(6, 0))
        self._headings_var = tk.StringVar(value="0 45 90 180")
        tk.Entry(frm_exec, textvariable=self._headings_var, width=45).grid(row=1, column=1, columnspan=5, sticky="ew", pady=(6, 0), padx=(6, 0))

        tk.Label(frm_exec, text="Output dir:").grid(row=2, column=0, sticky="w", pady=(6, 0))
        self._outdir_var = tk.StringVar(value="C-run")
        tk.Entry(frm_exec, textvariable=self._outdir_var, width=45).grid(row=2, column=1, sticky="ew", pady=(6, 0), padx=(6, 0))
        tk.Button(frm_exec, text="Browse...", command=self._browse_output).grid(row=2, column=2, pady=(6, 0))

        frm_exec.columnconfigure(1, weight=1)

        # -- Output dir --
        # -- Buttons --
        btn_frm = tk.Frame(self._root)
        btn_frm.pack(fill="x", **pad)

        self._run_btn = tk.Button(btn_frm, text="Run", command=self._on_run, width=12)
        self._run_btn.pack(side="left")
        self._stop_btn = tk.Button(btn_frm, text="Stop", command=self._on_stop, width=12, state="disabled")
        self._stop_btn.pack(side="left", padx=(6, 0))

        # -- Log --
        log_frm = tk.LabelFrame(self._root, text="Log", padx=6, pady=6)
        log_frm.pack(fill="both", expand=True, **pad)

        self._log: scrolledtext.ScrolledText = scrolledtext.ScrolledText(log_frm, height=10, state="disabled", wrap="word")
        self._log.pack(fill="both", expand=True)

    # -- File dialogs --

    def _browse_stl(self) -> None:
        path = filedialog.askopenfilename(
            title="Select STL file",
            filetypes=[("STL files", "*.stl"), ("All files", "*.*")],
        )
        if path:
            self._stl_var.set(path)

    def _browse_output(self) -> None:
        path = filedialog.askdirectory(title="Select output directory")
        if path:
            self._outdir_var.set(path)

    # -- Logging --

    def _log_msg(self, msg: str, *, end: str = "\n") -> None:
        self._log.config(state="normal")
        self._log.insert("end", msg + end)
        self._log.see("end")
        self._log.config(state="disabled")

    # -- Run / Stop --

    def _on_run(self) -> None:
        stl_str = self._stl_var.get().strip()
        if not stl_str:
            messagebox.showerror("Error", "Please select an STL file.")
            return

        self._stl_path = Path(stl_str)
        self._output_dir = Path(self._outdir_var.get().strip() or "C-run")

        try:
            freq_min = float(self._freq_min_var.get())
            freq_max = float(self._freq_max_var.get())
            freq_count = int(self._freq_count_var.get())
            headings_raw = self._headings_var.get().split()
            headings = [float(h) for h in headings_raw]
            draft = float(self._draft_var.get())
        except ValueError:
            messagebox.showerror("Error", "Invalid numeric input.")
            return

        self._running = True
        self._run_btn.config(state="disabled")
        self._stop_btn.config(state="normal")

        self._log_msg("--- Starting PotFlow solve ---")
        self._log_msg(f"  STL:        {self._stl_path}")
        self._log_msg(f"  Draft:      {draft} m")
        self._log_msg(f"  Frequency:  [{freq_min}, {freq_max}] x {freq_count}")
        self._log_msg(f"  Headings:   {headings}")
        self._log_msg(f"  Output dir: {self._output_dir}")

        thr = threading.Thread(target=self._run_solver, args=(freq_min, freq_max, freq_count, headings, draft), daemon=True)
        thr.start()

    def _on_stop(self) -> None:
        self._running = False
        self._log_msg("\n[User cancelled]")
        self._reset_buttons()

    def _reset_buttons(self) -> None:
        self._run_btn.config(state="normal")
        self._stop_btn.config(state="disabled")

    # -- Solver execution --

    def _run_solver(
        self,
        freq_min: float,
        freq_max: float,
        freq_count: int,
        headings: list[float],
        draft: float,
    ) -> None:
        try:
            from ..case.config import (
                BodyProperties,
                CaseConfig,
                CaseMeta,
                ExecutionSpec,
                FluidProperties,
                GeometryArtifact,
                GeometryParameters,
                GeometrySpec,
                MaterialSet,
                PhysicalProblem,
            )

            stl = self._stl_path  # type: ignore

            artifact = GeometryArtifact(
                name=stl.stem,
                path=stl,
                format="stl",
            )
            params = GeometryParameters(draft=draft)
            geometry = GeometrySpec(
                source_type="stl",
                artifacts=(artifact,),
                parameters=params,
            )

            materials = MaterialSet(
                fluid=FluidProperties(),
                bodies=(BodyProperties(draft=draft),),
            )

            execution = ExecutionSpec(
                frequency_range=(freq_min, freq_max, freq_count),
                wave_headings=tuple(headings),
                output_dir=self._output_dir,  # type: ignore
            )

            cfg = CaseConfig(
                case_meta=CaseMeta(case_name=stl.stem),
                physical_problem=PhysicalProblem(),
                geometry=geometry,
                materials=materials,
                execution=execution,
            )

            self._log_msg("Building panels ...", end="")
            from ..case.pipeline import solve_frequency_domain
            hdb = solve_frequency_domain(cfg)

            from ..io.hdb import write_hdb
            from ..io.csv_io import write_added_mass_csv, write_rao_csv

            out_dir = self._output_dir or Path("C-run") / stl.stem  # type: ignore
            out_dir.mkdir(parents=True, exist_ok=True)

            write_hdb(out_dir / "hdb.h5", hdb)
            write_rao_csv(out_dir / "rao.csv", hdb)
            write_added_mass_csv(out_dir / "added_mass.csv", hdb)

            self._log_msg(f"\n[OK] Done. Output -> {out_dir}")

        except KeyboardInterrupt:
            self._log_msg("\n[Stopped]")
        except Exception as exc:
            self._log_msg(f"\n[ERROR] {type(exc).__name__}: {exc}")

        finally:
            self._root.after(0, self._reset_buttons)

    # -- Main loop --

    def run(self) -> None:
        self._root.mainloop()


def main() -> None:
    app = PotFlowApp()
    app.run()


if __name__ == "__main__":
    main()
