# 接口设计文档 (IDD)：PotFlow 水动力分析软件

| 项目编号 | POTFLOW-2026-001 |
|---------|------------------|
| 文档名称 | Interface Design Document (IDD) |
| 文档版本 | v0.1.0 (草案) |
| 编制日期 | 2026-07-15 |
| 文档状态 | 评审中 |
| 阶段 | Phase 2 — 接口设计 |
| 上游文档 | 01..05 系列文档 |

---

## 目录

1. [引言](#1-引言)
2. [CLI 接口规范](#2-cli-接口规范)
3. [Python 公共 API](#3-python-公共-api)
4. [模块间内部接口](#4-模块间内部接口)
5. [caseDict 文件格式规范](#5-casedict-文件格式规范)
6. [HDB HDF5 文件格式规范](#6-hdb-hdf5-文件格式规范)
7. [CSV 文件格式规范](#7-csv-文件格式规范)
8. [VTK 文件格式规范](#8-vtk-文件格式规范)
9. [WAMIT/NEMOH 兼容格式](#9-wamitnemoh-兼容格式)
10. [错误码与退出码](#10-错误码与退出码)
11. [版本兼容策略](#11-版本兼容策略)

---

## 1. 引言

本文档定义 PotFlow 与外部交互的**所有稳定接口**：

- 人机接口：CLI 命令、参数、退出码
- 编程接口：Python API 函数签名
- 模块间接口：内部函数签名（受 SAD 分层约束）
- 文件格式：caseDict、HDB、CSV、VTK 等

**稳定性原则**：所有 §2 §3 §5-§9 列出的接口在主版本（v1.x）内保持向后兼容；§4 内部接口可演进。

---

## 2. CLI 接口规范

### 2.1 主命令

```
potflow --version
potflow --help
potflow <subcommand> [options]
```

### 2.2 子命令一览

| 子命令 | 用途 | 优先级 |
|--------|------|--------|
| `solve` | 端到端频域求解 | MVP |
| `panelize` | 几何 → 面板网格 | MVP |
| `radiation` | 仅辐射求解 | MVP |
| `diffraction` | 仅绕射求解 | MVP |
| `rao` | 从已有 HDB 计算 RAO | MVP |
| `postprocess` | 从 HDB 生成图表/VTK | MVP |
| `validate` | 校验 caseDict | MVP |
| `inspect` | 查看 HDB 内容 | MVP |
| `greens-check` | Green 函数优工具（对标 NEMOH） | MVP |
| `convert` | 格式转换 | 核心 |
| `short-term` | 短期预报 | 扩展 |
| `time-domain` | 时域分析 | 工业版 |
| `drift` | 二阶漂移力 | 扩展 |

### 2.3 `potflow solve` 详细语法

```
potflow solve <caseDict_path>
    [--output-dir <DIR>]
    [--verbose | -v]
    [--quiet | -q]
    [--log-file <LOG_FILE>]
    [--num-threads <N>]
    [--no-irregular-freq-removal]
    [--dry-run]
    [--continue-on-error]
    [--plugin-greens <MODULE_PATH>]
    [--override <KEY=VALUE> ...]
    [--help]
```

**参数说明**：

| 参数 | 类型 | 默认 | 说明 |
|------|------|------|------|
| `caseDict_path` | path | 必填 | VibeFlow 案例定义文件路径 |
| `--output-dir` | path | `C-run/<case_name>/` | 输出根目录 |
| `--verbose` | flag | off | 详细日志 |
| `--quiet` | flag | off | 仅错误 |
| `--log-file` | path | `<output>/solver.log` | 日志文件 |
| `--num-threads` | int | CPU 核数 | 频点并行 |
| `--no-irregular-freq-removal` | flag | off | 关闭 lid method |
| `--dry-run` | flag | off | 仅校验不执行 |
| `--continue-on-error` | flag | off | 某频点失败继续 |
| `--plugin-greens` | path | — | 自定义 Green 函数模块 |
| `--override` | kv... | — | 临时覆盖 caseDict 字段（高级用） |

**退出码**：见 §10

**输出文件**：
- `<output>/hdb.h5`
- `<output>/rao.csv`
- `<output>/rao_<dof>.png` (6 个)
- `<output>/solver.log`
- `<output>/mesh_quality.json`
- `<output>/wave_elevation.vts`（可选）

### 2.4 `potflow validate` 详细语法

```
potflow validate <caseDict_path>
    [--stage <intent|geometry|mesh|run|post>]
    [--strict]
```

输出：每行一个 `ValidationIssue`：
```
[ERROR] execution.frequency_range[0]: must be > 0, got -0.1
[WARN]  numerical_method.lid_ratio: lid_ratio=0.5 may increase matrix size
```

### 2.5 `potflow greens-check` 详细语法

```
potflow greens-check
    [--reference <NEMOH_OUTPUT_PATH>]
    [--omega <OMEGA>]
    [--field <x,y,z>]
    [--source <x,y,z>]
```

输出：

```
[OK] G at (0,0,-1)/(1,0,-1), ω=1.0
  NEMOH:  (0.123456, 0.054321)
  PotFlow:(0.123457, 0.054320)
  rel err: 1.2e-6 [PASS < 1e-6]
```

### 2.6 `potflow inspect` 详细语法

```
potflow inspect <hdb.h5>
    [--list-groups]
    [--show-rao --omega <OMEGA> --heading <DEG>]
    [--show-added-mass]
    [--export-csv <OUT.csv>]
```

### 2.7 通用约定

- 角度单位：**度** (°)，CLI 输入；内部转弧度
- 频率单位：**rad/s**
- 长度单位：**米**
- 退出码：0 = 成功，非零 = 失败
- 标准输出：进度信息
- 标准错误：错误与警告
- 颜色：TTY 自动启用 colorama；非 TTY 禁用
- 错误消息格式：`[<SEVERITY>] <message>`，例如 `[ERROR] ...`

---

## 3. Python 公共 API

### 3.1 模块导入

```python
import potflow as pf
from potflow import (
    Case, Mesh, HydrodynamicDatabase,
    solve_frequency_domain,
    panelize, validate_case,
    airy_wave_potential,
    read_hdb, write_hdb,
)
```

### 3.2 顶层 API

```python
# 1. 案例加载
pf.Case.from_file(path: Path | str) -> CaseConfig
pf.validate_case(case: CaseConfig, stage: str | None = None) -> list[ValidationIssue]

# 2. 前处理
pf.read_stl(path: Path) -> RawGeometry
pf.read_obj(path: Path) -> RawGeometry
pf.extract_wet_surface(geo: RawGeometry, draft: float) -> RawGeometry
pf.panelize(geo: RawGeometry, body_props: BodyProperties) -> Mesh
pf.check_mesh(mesh: Mesh) -> MeshQualityReport

# 3. 求解
pf.solve_frequency_domain(
    case: CaseConfig,
    mesh: Mesh,
    output_dir: Path | None = None,
    num_threads: int = 1,
    on_progress: Callable[[float, str], None] | None = None,
) -> HydrodynamicDatabase

# 4. 物理（高级用户）
pf.airy_wave_potential(mesh, omega, beta, gravity, depth="infinite") -> np.ndarray
pf.hydrostatic_stiffness(mesh, body, rho, g) -> np.ndarray

# 5. 后处理
pf.write_hdb(path, hdb)
pf.read_hdb(path) -> HydrodynamicDatabase
pf.write_rao_csv(path, hdb)
pf.plot_rao(hdb, output_dir)
pf.write_wave_elevation_vtk(path, ...)
pf.export_wamit_out(path, hdb)  # 核心

# 6. Green 函数注册（研究扩展）
pf.register_greens(name: str, cls: type[GreenFunctionBase])
```

### 3.3 数据类

详见 DDD §2-4，关键数据类（不变量 frozen=True）：

- `CaseConfig` / `CaseMeta` / `PhysicalProblem` / `GeometrySpec` / `GeometryArtifact`
- `MaterialSet` / `FluidProperties` / `BodyProperties`
- `ExecutionSpec` / `NumericalMethod`
- `RawGeometry` / `Mesh` / `MeshQualityReport`
- `GreenParams` / `GreensResult`
- `InfluenceMatrices` / `SolverFactorization`
- `HydrodynamicDatabase`
- `ValidationIssue`
- `ErrorEntry`

### 3.4 Python API 例外

所有公共 API 在错误情况下抛出 `PotflowError` 的子类（见 §10），不返回 None 或静默失败。

---

## 4. 模块间内部接口

> 本节接口在主版本内可演进，外部用户不应直接依赖。

### 4.1 L3 → L2 接口

```python
# potflow.case → potflow.physics
class FrequencyDomainPipeline:
    def run(self) -> FrequencyDomainResult
```

`FrequencyDomainResult`:

```python
@dataclass(frozen=True)
class FrequencyDomainResult:
    hdb: HydrodynamicDatabase
    mesh: Mesh
    quality_report: MeshQualityReport
    runtime_profile: dict[str, float]  # {"mesh_time": ..., "solve_time": ...}
    log_file: Path
```

### 4.2 L2 → L1 接口

```python
# potflow.physics.radiation → potflow.core
def solve_radiation(D: np.ndarray, S: np.ndarray, mesh: Mesh,
                    body: BodyProperties, fac: SolverFactorization,
                    *, params: GreenParams) -> np.ndarray  # (N, 6) complex

# potflow.physics.diffraction → potflow.core
def solve_diffraction(D, S, mesh, omega, beta, gravity, fac, depth) -> np.ndarray  # (N,) complex

# potflow.physics.rao → numpy 直接（无 core 依赖）
def solve_motion(M, A, B, C, F, omega) -> np.ndarray  # (6,) complex

# potflow.physics.hydrostatics → 不依赖 L1
def hydrostatic_stiffness(mesh, body, rho, g) -> np.ndarray  # (6, 6)

# potflow.physics.drift → 不依赖 L1（仅需势 φ）
def newman_drift_force(phi_rad, phi0+phi7, mesh, omega, rho, g) -> np.ndarray
```

### 4.3 L1 内部接口

```python
# greens
interface GreenFunctionBase:
    def evaluate(field, source, normals_f, normals_s, params) -> GreensResult

# influence
def influence_matrix(mesh, greens, params, use_far_approx=True, parallel=False) -> InfluenceMatrices
def hess_smith_S_self(mesh) -> np.ndarray  # (N,)
def hess_smith_D_self(mesh) -> np.ndarray  # (N,)

# solver
def factorize(D) -> SolverFactorization
def solve(fac, rhs) -> np.ndarray
def solve_many(fac, rhs) -> np.ndarray  # rhs (N, K)
```

### 4.4 L2/L1 → L0 接口

```python
# mesh
def read_stl, read_obj, read_step, panelize, check_mesh

# io
def write_hdb, read_hdb, write_rao_csv, plot_rao, write_wave_elevation_vtk

# errors
def register_error_entry(error: ErrorEntry)
```

### 4.5 接口契约（不变量）

| 不变量 | 说明 |
|--------|------|
| **所有公共数据类为 frozen** | `@dataclass(frozen=True)` |
| **Numpy 数组 dtype 固定** | 几何：float64；矩阵：complex128；频率：float64；角度：float64（弧度内部） |
| **Shape 在文档中明示** | 每函数 docstring 注明 shape 与单位 |
| **错误用异常而非返回值** | validate 返回 issues list；execute 抛异常 |
| **无 hidden state** | 模块不维护全局可变状态；注册表只在顶层初始化时修改 |
| **纯函数优先** | 同输入必同输出（受 LAPACK 浮点非确定性影响 < 1e-12） |

---

## 5. caseDict 文件格式规范

### 5.1 语法

采用 **OpenFOAM dictionary 风格**语法（C++ 流格式 + 注释），保留与 VibeFlow 规范兼容。

```
// 行注释
/* 块注释 */

section
{
    key     value;
    key2    "string_with_spaces";
    key3    ( 1.0 2.0 3.0 );  // 列表
    nestedSection
    {
        nestedKey value;
    }
}
```

### 5.2 caseDict 顶层 Schema

```
caseMeta
{
    caseName          "<name>";            // 必填
    dimensions        3;                  // 必填，固定 3
    units             SI;                 // 必填，目前仅 SI
    analysisType      "frequency_domain"; // 必填，枚举: frequency_domain | time_domain
}

physicalProblem
{
    problemClass      "potential_flow";   // 必填
    timeBehavior      "frequency_domain"; // 必填
}

geometry
{
    sourceType        "stl";              // 枚举: stl | obj | step
    coordinateSystem
    {
        origin    (0 0 0);
        axes      "right_handed";          // 仅支持右手系
    }
    artifacts
    (
        {
            name    "hull";
            path    "A-geo/wet_surface.stl";   // 必填，相对路径
            format  "stl";
            bodyId  0;                          // 默认 0
        }
    );
    parameters
    {
        draft    4.0;          // m, 必填
        lcg      0.0;          // m
        vcg      2.0;          // m
    }
    entities (...);    // 可选，按 VibeFlow 规范
}

materials
{
    fluid
    {
        density   1025.0;     // kg/m^3, 必填, > 0
        gravity    9.81;     // m/s^2,  必填, > 0
    }
    bodies
    (
        {
            bodyId        0;
            mass          1.2e7;
            cog          (0 0 2.0);
            inertia      (1e8 0 0  0 1e9 0  0 0 1e9);  // 6×6 上三角
            draft         4.0;
        }
    );
}

boundariesLoadsInitials
{
    boundarySets(...);
}

numericalMethod
{
    formulation             "BEM_frequency_domain";  // 枚举
    greensFunction          "infinite_depth";        // 枚举: infinite_depth | finite_depth
    panelMethod             "constant";               // 枚举: constant | higher_order
    irregularFreqRemoval    true;
    lidRatio                0.2;
    farFieldThreshold       5.0;
    quadratureOrder         12;                       // 自适应积分参考阶
    tolerance               1e-8;
}

execution
{
    frequencyRange          (0.2 2.0 20);   // (min, max, count)，全为正
    waveHeadings            (0 45 90 135 180);  // 度
    waterDepth              "infinite";     // 或正实数 (m)
    outputDir               "C-run/<case_name>";
    continueOnError         false;
}

postProcessing
{
    objectives        ("rao" "added_mass" "excitation");
    exportFormats     ("hdb" "csv" "png" "vtk");  // 子集
    freeSurfaceGrid
    {
        xRange    (-50 50 50);
        yRange    (-50 50 50);
    }
}

errors
{
    entries (...);
}
```

### 5.3 校验规则（关键字段）

| 字段路径 | 规则 |
|---------|------|
| `caseMeta.dimensions` | `== 3` |
| `caseMeta.analysisType` | `∈ {frequency_domain, time_domain}` |
| `materials.fluid.density` | `> 0` |
| `materials.fluid.gravity` | `> 0` |
| `materials.bodies[k].mass` | `> 0` |
| `numericalMethod.farFieldThreshold` | `>= 1.0` |
| `numericalMethod.lidRatio` | `[0, 0.5]` |
| `execution.frequencyRange` | `len == 3, min > 0, max > min, count >= 1` |
| `execution.waveHeadings` | 每元素 ∈ [0, 360) |
| `execution.waterDepth` | `infinite` 或 `> 0` |

### 5.4 阶段门状态文件

PotFlow 在每个阶段完成后写入状态标记到 `0-caseDict/.pipeline_state.json`：

```json
{
  "case_name": "wigley_s175",
  "stages": {
    "intent":    {"status": "completed", "at": "..."},
    "geometry":  {"status": "completed", "at": "..."},
    "mesh":      {"status": "completed", "at": "..."},
    "run":       {"status": "in_progress", "at": "..."},
    "post":      {"status": "pending"}
  },
  "artifacts": {
    "mesh": "B-mesh/wigley_panels.stl",
    "hdb":  "C-run/wigley/hdb.h5"
  },
  "schema_version": "1.0"
}
```

---

## 6. HDB HDF5 文件格式规范

### 6.1 Schema 版本 1.0

```
/ (root)
├── attrs:
│   ├── schema_version       str = "1.0"
│   ├── case_name            str
│   ├── created_at           str  (ISO 8601 时间)
│   ├── solver_version       str  (potflow.__version__)
│   ├── input_hash           str  (caseDict + mesh 的 SHA256)
│   └── analysis_type        str  ("frequency_domain")
│
├── mesh/
│   ├── vertices             (V, 3)  float64
│   ├── faces                (M, 3)  int32
│   ├── normals              (M, 3)  float64
│   ├── centers              (M, 3)  float64
│   ├── areas                (M,)    float64
│   ├── body_ids             (M,)    int32
│   └── attrs:
│       ├── n_panels         int
│       ├── n_bodies          int
│       └── symmetric         bool
│
├── frequencies              (Nw,)  float64    rad/s
├── wave_headings            (Nb,)  float64    degrees
├── water_depth              scalar float64 or "inf"
├── gravity                  scalar float64
│
├── added_mass              (Nw, 6Nb, 6Nb)  float64
├── radiation_damping       (Nw, 6Nb, 6Nb)  float64
├── hydrostatic_stiffness   (6Nb, 6Nb)      float64
│
├── mass_matrix             (6Nb, 6Nb)      float64  (供后续使用)
│
├── excitation_force/
│   ├── complex             (Nw, Nb, 6Nb)   complex128  (可选)
│   ├── magnitude           (Nw, Nb, 6Nb)   float64
│   └── phase_deg           (Nw, Nb, 6Nb)   float64
│
├── rao/
│   ├── complex             (Nw, Nb, 6Nb)   complex128  (可选)
│   ├── magnitude           (Nw, Nb, 6Nb)   float64
│   └── phase_deg           (Nw, Nb, 6Nb)   float64
│
├── drift_force (optional, 扩展版)
│   ├── mean                (Nw, Nb, 6Nb)   float64
│   └── qtf                 (Nw, Nw, Nb, 6Nb, 6Nb)  complex128  (完整 QTF)
│
└── metadata (optional)
    ├── runtime_profile     dict (JSON string)
    └── quality_report      JSON string
```

### 6.2 读写规则

- **写入**：覆盖模式，原子化（先写临时文件，成功后 rename）
- **读取**：流式模式访问大数组
- **缺失字段**：使用 `h5py` 的 `if key in file` 检查，避免 KeyError
- **数据类型**：严格按上表 dtype；不写 None

### 6.3 示例（h5py）

```python
with h5py.File("hdb.h5", "r") as f:
    freqs = f["frequencies"][:]
    A     = f["added_mass"][:]
    rao_mag = f["rao/magnitude"][:]
    depth = f["water_depth"][()]  # 返回标量
```

---

## 7. CSV 文件格式规范

### 7.1 `rao.csv`

```
omega,heading_deg,dof,magnitude,phase_deg,unit
0.2,0,1,0.0325,12.3,m/m
0.2,0,2,0.0012,75.8,m/m
...
```

每行：一个 $(\omega, \beta, \text{dof})$ 元组。dof ∈ 1..6 对应 surge/sway/heave/roll/pitch/yaw。

### 7.2 `added_mass.csv`

```
omega,i,j,A_ij,unit
0.2,1,1,1.234e5,kg
0.2,1,2,1.234e3,kg
...
```

### 7.3 `excitation_force.csv`

```
omega,heading_deg,dof,re,im,unit
0.2,0,1,1.234e5,2.345e3,N
...
```

### 7.4 通用约定

- UTF-8 编码
- 以 `\n` 为行分隔
- 数字用科学计数法：`e`（如 `1.234e5`）
- 表头必须存在
- 空字段不允许

---

## 8. VTK 文件格式规范

### 8.1 自由面波形 `.vts` (structured grid)

```xml
<?xml version="1.0"?>
<VTKFile type="StructuredGrid" version="0.1" byte_order="LittleEndian">
  <StructuredGrid WholeExtent="0 49 0 49 0 0">
    <Piece Extent="0 49 0 49 0 0">
      <PointData Scalars="elevation_real elevation_imag phi_real phi_imag">
        <DataArray type="Float64" Name="elevation_real" .../>
        <DataArray type="Float64" Name="elevation_imag" .../>
      </PointData>
      <Points>
        <DataArray type="Float64" NumberOfComponents="3" .../>
      </Points>
    </Piece>
  </StructuredGrid>
</VTKFile>
```

### 8.2 面板压力 `.vtu` (unstructured grid)

```xml
<?xml version="1.0"?>
<VTKFile type="UnstructuredGrid" version="0.1" byte_order="LittleEndian">
  <UnstructuredGrid>
    <Piece NumberOfPoints="<V>" NumberOfCells="<M>">
      <PointData Scalars="pressure_real pressure_imag">
        <DataArray .../>
      </PointData>
      <Points>
        <DataArray type="Float64" NumberOfComponents="3" .../>
      </Points>
      <Cells>
        <DataArray type="Int32" Name="connectivity" .../>
        <DataArray type="Int32" Name="offsets" .../>
        <DataArray type="UInt8" Name="types">5 5 5 ...</DataArray>  <!-- VTK_TRIANGLE = 5 -->
      </Cells>
    </Piece>
  </UnstructuredGrid>
</VTKFile>
```

### 8.3 二进制格式

支持两种：
- **ASCII**：人可读（默认）
- **Binary**：附加 `.binary.vtu.b64`，用 `base64` 编码 + `gzip` 压缩（核心版）

---

## 9. WAMIT / NEMOH 兼容格式

### 9.1 WAMIT `.out` 导出（核心版）

#### 9.1.1 file header

```
1  POTFLOW VERSION 1.0
** Default header
   1
```

#### 9.1.2 数据节

```
  1  0.200 0.00 0.00 0.00 0.00
  1  3  1  0.234E5  0.000
  1  3  2  0.000   0.000
  ...
```

按 WAMIT User Manual §4 的格式严格实现，保证被 OrcaFlex/AQWA 直接读取。

### 9.2 NEMOH 输入格式兼容（核心版）

NEMOH 的输入文件为：
- `input.dat`: 主控制
- `mesh/Mesh.dat`: 面板网格
- `mesh/MeshFront.dat`: 自由面前沿点

#### 9.2.1 `potflow convert nemoh-to-casedict <nemoh_dir>`

解析 NEMOH 输入，转换为 PotFlow caseDict。

#### 9.2.2 `potflow convert casedict-to-nemoh <caseDict>`

反向转换，生成 NEMOH 输入，便于在同一案例上用 NEMOH 复算结果。

---

## 10. 错误码与退出码

### 10.1 异常类 + 错误 ID

| 类 | ID 前缀 | 含义 | 用户行动 |
|----|---------|------|---------|
| `CaseConfigError` | E-CFG-xxx | caseDict 错误 | 修复 caseDict |
| `GeometryError` | E-GEO-xxx | 几何/网格错误 | 检查 STL/OBJ |
| `MeshError` | E-MES-xxx | 面板质量错误 | 修改 mesh |
| `GreensFunctionError` | E-GRN-xxx | Green 函数数值错误 | 报任务，联系开发 |
| `SolverError` | E-SLV-xxx | 线性系统失败 | 启用 lid / 改频 |
| `SolverDivergenceError` | E-SLV-DVG | 矩阵奇异 | 同上 |
| `IOError` | E-IO-xxx | 文件读写错误 | 检查路径/权限 |
| `PostprocessingError` | E-PST-xxx | 后处理失败 | — |
| `InternalError` | E-INT-xxx | Bug | 附 log 反馈 |

### 10.2 错误消息模板

```
[POTFLOW-<ID>] <human message>
  Context: <key=value, ...>
  Cause:   <suspected technical reason>
  Fix:     <suggested user action>
  Stage:   <intent|geometry|mesh|run|post|report>
  logFile: <relative path>
```

### 10.3 CLI 退出码

| 退出码 | 含义 |
|--------|------|
| 0 | 成功 |
| 1 | caseDict 校验失败 |
| 2 | 几何/网格错误 |
| 3 | Green 函数数值错误 |
| 4 | 求解失败（含矩阵奇异） |
| 5 | 后处理失败 |
| 6 | I/O 错误 |
| 16 | 未捕获内部错误（应记为 Bug） |

### 10.4 错误登记 (写入 caseDict.errors.entries)

```python
@dataclass
class ErrorEntry:
    title: str
    stage: str
    category: str
    severity: Literal["fatal", "error", "warning"]
    status: Literal["open", "resolved"]
    blocking: bool
    detected_by: str           # "potflow.solver"
    command: str               # "potflow solve caseDict"
    log_file: Path
    message: str
    suspected_cause: str
    related_case_dict_paths: tuple[str, ...]
    related_artifacts: tuple[Path, ...]
    fix_options: tuple[str, ...]
    selected_fix: str = ""
    user_confirmation_required: bool = False
    resolution: str = ""
    verified_by: str = ""
    verification_log: Path | None = None
    regression_check: str = ""
```

---

## 11. 版本兼容策略

### 11.1 版本号

遵循 Semantic Versioning:

```
MAJOR.MINOR.PATCH
v1.0.0 → v1.0.1(Patch) → v1.1.0(Minor) → v2.0.0(Major)
```

- MAJOR：CLI/Python 公共 API 破坏性变更
- MINOR：新功能、向后兼容
- PATCH：Bug 修复

### 11.2 文件版本

#### caseDict

- 预留 `caseMeta.schemaVersion = "1.0"`（可选）
- 未知字段**忽略**而非报错
- 必填字段缺失则报错

#### HDB

- 必填 attr：`schema_version`
- 旧版本 HDB 自动升级（核心版后提供工具）
- 新版本字段子集可被旧版读取（不严格要求）

### 11.3 长期支持策略

- 主版本（v1.x）期间：CLI 接口完全兼容
- Minor 版本：自动适配 HDB 文件
- 破坏性变更：在 v2.0 同步提供迁移工具

---

## 附录 A：JSON 格式辅助文件

### A.1 `mesh_quality.json`

```json
{
  "n_panels": 1200,
  "min_area": 0.0002,
  "max_area": 0.05,
  "max_aspect_ratio": 4.5,
  "max_warp": 0.02,
  "n_degenerate": 0,
  "warnings": [],
  "schema_version": "1.0"
}
```

### A.2 `runtime_profile.json`

```json
{
  "mesh_time": 1.23,
  "greens_total_time": 12.4,
  "influence_matrix_time": 8.5,
  "lu_factor_time": 0.4,
  "solve_time_per_omega": 0.05,
  "total_time": 22.5,
  "peak_memory_mb": 580,
  "n_panels": 1200,
  "n_frequencies": 20,
  "n_headings": 5,
  "schema_version": "1.0"
}
```

## 附录 B：变更历史

| 版本 | 日期 | 变更说明 |
|------|------|----------|
| v0.1.0 | 2026-07-15 | 初稿编制 |