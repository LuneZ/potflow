# 软件需求规格说明书 (SRS)：PotFlow 水动力分析软件

| 项目编号 | POTFLOW-2026-001 |
|---------|------------------|
| 文档名称 | Software Requirements Specification (SRS) |
| 文档版本 | v0.1.0 (草案) |
| 编制日期 | 2026-07-15 |
| 文档状态 | 评审中 |
| 阶段 | Phase 1 — 需求分析 |
| 上游文档 | 01_project_proposal.md, 02_user_requirements.md |

---

## 目录

1. [引言](#1-引言)
2. [系统总体描述](#2-系统总体描述)
3. [功能规格](#3-功能规格)
4. [数据规格](#4-数据规格)
5. [接口规格](#5-接口规格)
6. [算法规格](#6-算法规格)
7. [数值规格](#7-数值规格)
8. [错误处理规格](#8-错误处理规格)
9. [测试规格](#9-测试规格)
10. [开放问题](#10-开放问题)

---

## 1. 引言

### 1.1 目的

本文档把 URD 定义的用户需求**转化为可实现的软件规格**，回答：

- 软件由哪些功能组件构成？
- 数据结构如何定义？
- 模块间接口如何？
- 核心算法的数学公式与数值策略是什么？
- 错误处理策略是什么？

本文档是设计阶段（SAD/DDD）的直接输入，也是验收测试的依据。

### 1.2 与 URD 的关系

URD 描述"用户需要什么"，SRS 描述"软件如何提供"。每个 SRS 需求可追溯到 URD 中的需求编号。

### 1.3 术语除继承 URD 之外新增项

| 术语 | 定义 |
|------|------|
| HDB | Hydrodynamic Database, HDF5 格式的水动力系数库 |
| Influence Matrix | 影响系数矩阵 [D, S]，复值 |
| Lid | 消除不规则频率常用的内点压力释放面 |
| Panel | 离散化的物面三角/四边形单元 |
| 巧点 | 面板上自影响积分的奇异核点 |

---

## 2. 系统总体描述

### 2.1 系统上下文

```
            ┌────────────────────────────┐
            │  上游工具: CadQuery/Gmsh  │
            │  (提供 STL/OBJ/STEP)     │
            └────────────┬───────────────┘
                         │
                         ▼
            ┌────────────────────────────┐
            │      用户 (CLI)            │
            │      交互通过 caseDict    │
            └────────────┬───────────────┘
                         │
   ┌─────────────────────┴───────────────────────┐
   │                PotFlow 软件                  │
   │                                              │
   │  ┌─────────┐  ┌─────────┐  ┌──────────┐  │
   │  │ 前处理  │->│ 求解器  │->│ 后处理  │  │
   │  └─────────┘  └─────────┘  └──────────┘  │
   └────────────┬─────────────────────────────┘
                │
                ▼
   ┌────────────────────────────┐    ┌────────────────────┐
   │ HDF5 / VTK / CSV / PNG     │    │ VibeFlow caseDict  │
   │ 输出                       │    │ 状态文件           │
   └────────────────────────────┘    └────────────────────┘
                │
                ▼
   ┌────────────────────────────┐
   │  下游工具                  │
   │  (OrcaFlex / AQWA / ParaView) │
   └────────────────────────────┘
```

### 2.2 软件分层

```
┌────────────────────────────────────────────┐
│  L4: CLI / Python API                     │  ← 用户入口
├────────────────────────────────────────────┤
│  L3: Case Manager (caseDict 解析/校验)    │  ← 案例驱动
├────────────────────────────────────────────┤
│  L2: Physics Modules                       │  ← 业务逻辑
│  (radiation/diffraction/RAO/...)           │
├────────────────────────────────────────────┤
│  L1: BEM Solver Core                       │  ← 数值核心
│  (greens/influence/solver)                │
├────────────────────────────────────────────┤
│  L0: Utilities (geometry/mesh/io/math)    │  ← 基础设施
└────────────────────────────────────────────┘
```

### 2.3 软件行为总览

```
1. parse(caseDict) → CaseConfig
2. geometry = load_geometry(CaseConfig)
3. panels  = panelize(geometry)
4. mesh_quality_check(panels)
5. greens  = GreensFunction(caseConfig)
6. for ω in caseConfig.omega_range:
     for β in caseConfig.beta_range:
        D, S = influence_matrix(panels, greens, ω)
        φ_R[:,j] = solve_radiation(D, S, panels, j)  # j = 1..6
        A[ω],B[ω] = added_mass_damping(φ_R, panels)
        φ_7 = solve_diffraction(D, S, panels, ω, β)
        F[ω,β] = excitation_force(φ_7, φ_0, panels)
7. C = hydrostatic_stiffness(panels, ...)
8. RAO[ω,β,n] = solve_motion_eq(M+A, ω*B, C, F)
9. write_hdb(...)
10. postprocess(..., RAO)
```

---

## 3. 功能规格

### 3.1 模块清单

| 模块 ID | 名称 | 层 | 职责 |
|---------|------|----|------|
| M0 | potflow.cli | L4 | 命令行入口与参数解析 |
| M1 | potflow.case | L3 | caseDict 读取、校验、阶段门控制 |
| M2 | potflow.geometry | L0 | 几何文件读取、湿表面提取 |
| M3 | potflow.panel   | L0 | 面板生成与质量检查 |
| M4 | potflow.greens  | L1 | 自由面 Green 函数评估 |
| M5 | potflow.influence | L1 | 影响系数矩阵组装 |
| M6 | potflow.solver  | L1 | 线性系统求解 (complex LU) |
| M7 | potflow.physics.radiation | L2 | 辐射问题 |
| M8 | potflow.physics.diffraction | L2 | 绕射问题 |
| M9 | potflow.physics.hydrostatics | L2 | 静水力 |
| M10 | potflow.physics.rao | L2 | 6DOF 运动方程 |
| M11 | potflow.physics.drift | L2 | 二阶力（扩展） |
| M12 | potflow.waves | L2 | 入射波 / 波谱 / 预报 |
| M13 | potflow.postprocess | L2 | 后处理与可视化 |
| M14 | potflow.io.hdb | L0 | HDF5 HDB 读写 |
| M15 | potflow.io.vtk | L0 | VTK 输出 |
| M16 | potflow.io.csv | L0 | CSV 输出 |
| M17 | potflow.io.plot | L0 | matplotlib 图输出 |
| M18 | potflow.timedomain | L2 | 时域分析（工业版） |
| M19 | potflow.errors  | L0 | 统一错误管理 |

### 3.2 M1 — 案例管理

#### SR-CSE-01 (对应 FR-CSE-01)

**输入**：`caseDict` 路径（OpenFOAM dictionary 语法）
**输出**：`CaseConfig` (Python dataclass)

**校验规则**：
- 必填字段：
  - `caseMeta.caseName`, `caseMeta.dimensions` (3), `caseMeta.units` (SI)
  - `physicalProblem.problemClass` = "potential_flow_frequency_domain"
  - `geometry.artifacts[].path`
  - `materials.fluid.density`, `materials.fluid.gravity`
  - `numericalMethod.greensFunction` ∈ {"infinite_depth", "finite_depth"}
  - `execution.frequencyRange`, `execution.waveHeadings`, `execution.waterDepth`
- 校验失败时抛出 `CaseValidationError`，附带 caseDict 字段路径
- 物面法向自动检查（如不一致尝试自动翻转，仍失败则报错）

#### SR-CSE-02 (阶段门)

```
1. intent  → geometry: 检查 physicalProblem + geometry.entities
2. geometry→ mesh:    检查 geometry.artifacts + regions
3. mesh    → run:     检查 mesh.artifacts + materials + numericalMethod
4. run     → post:    检查 execution.artifacts 存在
```

失败时写错误到 `errors.entries.error_NNNN` 并阻止下一阶段。

### 3.3 M4 — Green 函数模块

#### SR-GRN-01: 无限水深自由面 Green 函数

**数学定义**

$$G(\mathbf{x}, \boldsymbol{\xi}) = \frac{1}{r} + \frac{1}{r'} + 2\nu \int_0^\infty \frac{e^{k(z+\zeta)}}{k-\nu}J_0(kR)dk$$

其中：
- $\mathbf{x} = (x, y, z)$，场点
- $\boldsymbol{\xi} = (\xi, \eta, \zeta)$，源点
- $r = \|\mathbf{x}-\boldsymbol{\xi}\|$，$r' = \|\mathbf{x}-\boldsymbol{\xi}'\|$，$\boldsymbol{\xi}'=(\xi, \eta, -\zeta)$
- $\nu = \omega^2/g$，波数
- $R = \sqrt{(x-\xi)^2 + (y-\eta)^2}$
- $J_0$：0 阶 Bessel 函数

**接口**:
```python
class InfiniteDepthGreensFunction(GreensFunctionBase):
    def evaluate(self, field_points, source_points, omega, gravity) -> GreensResult:
        """返回 (G, ∂G/∂n_field, ∂G/∂n_source) for all pairs"""
        ...

@dataclass
class GreensResult:
    G: np.ndarray  # shape (M, N), complex128
    dG_dn_field: np.ndarray  # ∂G/∂n at field point, shape (M, N), complex128
    dG_dn_source: np.ndarray # ∂G/∂n at source point, shape (M, N), complex128
```

#### SR-GRN-02: 分区域数值策略

按 Newman (1985) 划分：

| 区域 | 条件 | 策略 | 精度要求 |
|------|------|------|----------|
| 奇异 | $\mathbf{x} = \boldsymbol{\xi}$ | 解析自影响公式 | — |
| 近场 | $R < 0.1 / \nu$ | 级数展开（Taylor 展开） | 与数值积分偏差 < 1e-8 |
| 中场 | $0.1/\nu \le R \le 10/\nu$ | 自适应 Gauss-Legendre 积分（绕 $k=\nu$ 奇异的副极点路径） | 绝对误差 < 1e-6 |
| 远场 | $R > 10/\nu$ | Kelvin 渐近展开 | 相对误差 < 1e-4 |

#### SR-GRN-03: 消除奇点

区间 $[k_l, k_u] = [0.8\nu, 1.2\nu]$ 采用**主值积分 + 残数修正**：

$$\int_0^\infty = \text{P.V.}\int_0^\infty + i\pi \cdot e^{\nu(z+\zeta)}J_0(\nu R)$$

### 3.4 M5 — 影响系数矩阵

#### SR-INF-01: 影响系数定义

对每个 $(i, j)$ 面板对（$i$ = 场面板，$j$ = 源面板）：

$$S_{ij} = \int_{\triangle_j} G(\mathbf{x}_i, \boldsymbol{\xi}) dS_{\xi}$$

$$D_{ij} = \int_{\triangle_j} \frac{\partial G}{\partial n_i}(\mathbf{x}_i, \boldsymbol{\xi}) dS_{\xi} + \frac{1}{2}\delta_{ij}$$

**自影响 (i=j)**：

- $S_{ii} = (A_i / 2\pi) \cdot \ln(...)$ （Hess-Smith 解析公式）
- $D_{ii} = 1/2$（Hadamard 主值）

**远场简化** (面板间距 > 5 倍面板特征长度)：

- 单点近似（源点 = 面板中心，乘以面积）：$S_{ij} \approx A_j G(\mathbf{x}_i, \boldsymbol{\xi}_j)$

#### SR-INF-02: 矩阵数据结构

```python
@dataclass
class InfluenceMatrices:
    S: np.ndarray  # shape (N, N), complex128, 源势积分矩阵
    D: np.ndarray  # shape (N, N), complex128, 源势法向导数积分矩阵
    omega: float
    N: int  # = S.shape[0]
```

### 3.5 M6 — 线性系统求解

#### SR-SOL-01: 求解流程

```python
def solve_potential(D, S, rhs_normal_velocity):
    """
    求解积分方程: D @ φ = S @ ∂φ/∂n
    rhs_normal_velocity: ∂φ/∂n 已知（辐射模态或绕射条件）
    返回: φ 在面板中心
    """
    rhs = S @ rhs_normal_velocity
    phi = scipy.linalg.solve(D, rhs)  # complex128
    return phi
```

#### SR-SOL-02: 多右端性能

对 6 个辐射模态，一次 LU 分解 + 6 次 substitution：

```python
lu, piv = scipy.linalg.lu_factor(D)
phi_radiation = scipy.linalg.lu_solve((lu, piv), RHS_rankine)  # (N, 6)
```

### 3.6 M7 — 辐射问题

#### SR-RAD-01: 6 模态速度边界条件

对刚体模态 $j = 1..6$，面板上法向速度：

$$\frac{\partial \phi_j}{\partial n} = \mathbf{n} \cdot \mathbf{u}_j$$

其中 $\mathbf{u}_j$ 在重心 $(x_G, y_G, z_G)$ 处单位运动诱导的物面点速度：

| $j$ | 模态 | $\mathbf{u}_j$ |
|-----|------|----------------|
| 1 | Surge | $(1, 0, 0)$ |
| 2 | Sway | $(0, 1, 0)$ |
| 3 | Heave | $(0, 0, 1)$ |
| 4 | Roll | $(y-y_G, -(x-x_G), 0)$ |
| 5 | Pitch | $(-(z-z_G), 0, (x-x_G))$ |
| 6 | Yaw | $(0, -(z-z_G), (y-y_G))$ |

#### SR-RAD-02: 附加质量与阻尼

$$A_{ij}(\omega) + \frac{i}{\omega}B_{ij}(\omega) = -\rho \int_S \phi_j \frac{\partial \phi_i}{\partial n} dS$$

（实部为附加质量，虚部对应辐射阻尼）

#### SR-RAD-03: 验收

- 对称性：$A_{ij} = A_{ji}$（对称体）误差 < 1e-6
- 半球解析解：Hulme (1955) $A_{33}/\rho V = 0.5$ 在 $\omega \to 0$ 极限

### 3.7 M8 — 绕射问题

#### SR-DIF-01: 入射波势

Airy 线性波（深水）：

$$\phi_0(x, y, z) = \frac{igA}{\omega} \frac{\cosh k(z+h)}{\cosh kh} e^{ik(x\cos\beta + y\sin\beta)}$$

无穷水深：$\phi_0 = \frac{igA}{\omega} e^{kz} e^{ik(x\cos\beta + y\sin\beta)}$，其中 $k = \nu = \omega^2/g$

#### SR-DIF-02: 绕射边界条件

固定物面绕射条件：

$$\frac{\partial \phi_7}{\partial n} = -\frac{\partial \phi_0}{\partial n}$$

求解：$D \phi_7 = S \frac{\partial \phi_0}{\partial n} (-1)$

#### SR-DIF-03: 波浪激振力

$$F_i = -i\rho\omega \int_S (\phi_0 + \phi_7) \frac{\partial \phi_i}{\partial n} dS$$

### 3.8 M9 — 邯水力

#### SR-HYD-01: 恢复刚度矩阵

仅以下项非零：

$$C_{33} = \rho g A_{wp}$$
$$C_{44} = \rho g (I_{xx,wp} + z_B V)$$
$$C_{55} = \rho g (I_{yy,wp} + z_B V)$$
$$C_{34} = -\rho g \int x_{wp} dA$$
$$C_{35} = \rho g \int y_{wp} dA$$

其中 $A_{wp}$：水线面积，$I_{xx,wp}, I_{yy,wp}$：水线面惯性矩，$V$：排水体积。

### 3.9 M10 — 运动方程 (RAO)

#### SR-RAO-01: 频域方程

$$\left[ -\omega^2 (M + A(\omega)) - i\omega B(\omega) + C \right] \zeta = F(\omega, \beta)$$

求解：$\zeta(\omega, \beta) = H^{-1}(\omega) F$，其中 $H$ 是 6×6 复数矩阵。

#### SR-RAO-02: 输出

RAO 幅值 = $|RAO|$，相位 = $\arg(RAO)$，单位为 [m/m] 或 [rad/m]。

### 3.10 M11 — 二阶力 (扩展)

#### SR-DRF-01: Newman 平均漂移力

$$F_d^{(2)} = \sum_{i}\sum_{j} \alpha_i \alpha_j^* T_{ij}$$

简化只取对角项：

$$F_d^{(2)}(\omega) = \alpha^2 T_{ii}(\omega, \omega)$$

$$T_{ii} = -\frac{\rho}{4g} \int_{S} |\nabla \phi^{(1)}|^2 n \, dS - \frac{1}{4}\rho \int_S \phi^{(1)*} \frac{\partial^2 \phi^{(1)}}{\partial z^2} n \, dS$$

#### SR-DRF-02: 近场完整 QTF

实现 Pinkster (1980) 近场积分，输出 $T_{ij}(\omega_k, \omega_l)$ 全矩阵。

### 3.11 M12 — 波浪模型 (略，详见后续 DDD)

### 3.12 M13 — 后处理

输出项详见 §4 数据规格。

---

## 4. 数据规格

### 4.1 输入数据

#### 4.1.1 caseDict 结构（关键字段）

```
caseMeta
{
    caseName      "wigley_s175";
    dimensions    3;
    units         SI;
    analysisType  "frequency_domain";
}

physicalProblem
{
    problemClass    "potential_flow";
    timeBehavior    "frequency_domain";
}

geometry
{
    sourceType      "stl";
    artifacts
    (
        {
            name    "hull";
            path    "A-geo/wet_surface.stl";
            scale   1.0;
        }
    );
    parameters
    {
        draft       4.0;
        lcg         0.0;
        vcg         2.0;
    }
}

materials
{
    fluid
    {
        density     1025.0;
        gravity      9.81;
    }
    body
    {
        mass        1.2e7;
        inertia     (1e8 0 0  0 1e9 0  0 0 1e9);
    }
}

numericalMethod
{
    formulation             "BEM_frequency_domain";
    greensFunction          "infinite_depth";
    panelMethod             "constant";
    irregularFreqRemoval    true;
}

execution
{
    frequencyRange          (0.2 2.0 20);  // start stop count
    waveHeadings            (0 45 90 135 180);
    waterDepth              "infinite";
}
```

#### 4.1.2 面板网格文件

输入格式支持：
- **STL** (ASCII / Binary)
- **OBJ** (Wavefront)
- **NEMOH `.mdl`** 格式（`IND`）
- **WAMIT `.gdf`** 格式（`IND`，扩展阶段）

**面板数据结构**:

```python
@dataclass
class Panel:
    vertices: np.ndarray  # shape (3, 3), 三角形顶点坐标
    center:   np.ndarray  # shape (3,)
    normal:   np.ndarray   # shape (3,), 已归一化
    area:     float

@dataclass
class PanelMesh:
    panels: List[Panel]
    N: int
    bbox: Tuple[np.ndarray, np.ndarray]
    is_symmetric: bool  # 对称性快速路径
```

#### 4.1.3 输入参数边界

| 参数 | 范围 | 单位 |
|------|------|------|
| `omega` | (0, ∞) 实用 (0.05, 5.0) | rad/s |
| `beta` | [0, 360)（内部转 [-180, 180) | deg |
| `draft` | > 0 | m |
| `waterDepth` | > 0 或 `infinite` | m |
| 面板数 | 1 — 50000（MVP ≤ 10000） | — |

### 4.2 输出数据 — HDB HDF5 格式

#### SR-IO-01: HDB Schema 扩展版

```
root
├── /metadata
│   ├── caseName            str
│   ├── createdAt           timestamp
│   ├── solverVersion       str
│   ├── inputHash           str  # caseDict + mesh sha256
│
├── /mesh
│   ├── panel_centers       (N, 3) float64
│   ├── panel_normals       (N, 3) float64
│   ├── panel_areas         (N,)   float64
│
├── /frequencies            (Nw,)  float64
├── /wave_headings          (Nb,)  float64
│
├── /added_mass             (Nw, 6, 6)  float64
├── /radiation_damping      (Nw, 6, 6)  float64
├── /hydrostatic_stiffness  (6, 6)      float64
│
├── /excitation_force
│   ├── magnitude           (Nw, Nb, 6) float64
│   └── phase               (Nw, Nb, 6) float64
│
├── /rao
│   ├── magnitude           (Nw, Nb, 6) float64
│   └── phase               (Nw, Nb, 6) float64
│
└── /drift_force (optional)
    └── mean                (Nw, Nb, 6) float64
```

#### SR-IO-02: CSV 输出

`rao.csv`：每行一个 $(\omega, \beta, \text{DOF}, |RAO|, \angle RAO)$。

`added_mass.csv`：每行一个 $(\omega, i, j, A_{ij})$。

#### SR-IO-03: VTK 输出

`wave_elevation.vtk`：自由面波形结构网格 TessCAP121227。

`panel_pressure.vtk`：面板中心点压力标量场。

#### SR-IO-04: PNG 图

`rao_surge.png` ... `rao_yaw.png`：6 DOF RAO 幅值曲线，横轴频率，每个浪向一条曲线。

### 4.3 中间数据

- `influence_matrices.npz`：影响系数矩阵（可选，便于重算）
- `phi_radiation.npy`：各频点辐射势
- `solver.log`：求解日志

---

## 5. 接口规格

### 5.1 CLI 接口

```bash
# 频域求解主流程
potflow solve <caseDict_path> [--output-dir OUTPUT_DIR] [--verbose]

# 单步级命令（高级用户）
potflow panelize <caseDict_path>
potflow greens-check [NEMOH_REF_PATH]
potflow radiation <caseDict_path>
potflow diffraction <caseDict_path>
potflow rao <caseDict_path>
potflow postprocess <caseDict_path>

# 工具命令
potflow validate <caseDict_path>
potflow convert <input.stl> <output.obj>
potflow inspect <hdb.h5>

# 版本与帮助
potflow --version
potflow --help
```

返回值约定：
- 0：成功
- 1：caseDict 校验失败
- 2：几何/网格错误
- 3：求解失败
- 4：后处理失败
- 16：异常（未捕获）

### 5.2 Python API

```python
import potflow as pf

# 加载案例
case = pf.Case.from_dict("0-caseDict/caseDict")

# 验证 caseDict
case.validate()

# 生成面板
mesh = pf.panelize(case)

# 频域求解
hdb = pf.solve_frequency_domain(case, mesh)

# 后处理
pf.plot_rao(hdb, outfile="rao.png")
```

### 5.3 模块间 Python 接口（ddd 详细设计定）

核心公共类/函数概览：

```python
# M4 Green 函数
class GreenFunctionBase(ABC):
    @abstractmethod
    def evaluate(self, field_pts, source_pts, omega) -> GreensResult: ...

# M5 影响系数
def influence_matrix(mesh, greens, omega) -> InfluenceMatrices: ...

# M6 求解器
def solve_influence(D, S, rhs_velocity) -> np.ndarray: ...

# M7 辐射
def solve_radiation(D, S, mesh, body_kinematics) -> RadiationResult: ...

# M8 绕射
def solve_diffraction(D, S, mesh, incident_wave) -> DiffractionResult: ...

# M9 邯水力
def hydrostatic_stiffness(mesh, body) -> np.ndarray: ...

# M10 RAO
def solve_motion(M, A, B, C, F, omega) -> np.ndarray: ...

# M14 HDB 输出
def write_hdb(path, hdb_data): ...
def read_hdb(path) -> HydrodynamicDatabase: ...
```

### 5.4 与 VibeFlow caseDict 集成

- 所有用户参数从 caseDict 读取，禁用 hard-coded 默认值（除暴露为可选字段）
- 阶段门：执行前自动调用 `case.validate_stage(stage='run')`
- 错误写入 `0-caseDict/errors.entries`
- 结果归档到 `C-run/<case>/` 与 `D-post/<case>/`

---

## 6. 算法规格

### 6.1 核心算法列表

| 算法 | 模块 | 数学公式 | 实现策略 |
|------|------|----------|----------|
| Rankine + 自由面 Green 函数 (深水) | M4 | 见 §3.3 | 分区域近/中/远场，主值积分 + 渐近展开 |
| Hess-Smith 自影响系数 | M5 | 三角/四边形解析 | 闭式公式 |
| 远场点源近似 | M5 | 单点 + 面积 | 距离阈值审核 |
| 复数矩阵 LU 分解 | M6 | LAPACK | `scipy.linalg.lu_factor/lu_solve` |
| 辐射 6 模态速度场 | M7 | $\mathbf{u}_j = (\mathbf{r} - \mathbf{r}_G) \times \omega_j$ | 向量化 |
| Newman 平均漂移力（扩展） | M11 | $F_d = (ρ/4g)∫｜∇φ｜² n dS$ | 面板上二阶量积分 |
| Cummins 时域卷积（工业版） | M18 | $\int_0^t K(t-τ) \dot ξ(τ) dτ$ | FFT 优化延迟函数 |

### 6.2 关键算法伪代码

#### 6.2.1 Green 函数（中场积分法）

```
def G_mid(field_pt, source_pt, omega):
    nu = omega**2 / g
    R  = sqrt((x-xi)^2 + (y-eta)^2)
    
    # 主值积分
    def integrand(k):
        return exp(k*(z+zeta)) * j0(k*R) / (k - nu)
    
    # 绕过极点 k=nu，使用积分路径 k ± i*eps
    eps = 1e-6
    I_real = adaptive_quadrature(integrand, 0, nu-eps, ...) \
           + adaptive_quadrature(integrand, nu+eps, INF, ...)
    
    # 加残数修正
    I_imag = pi * exp(nu*(z+zeta)) * j0(nu*R)   # 2D 维度残数
    
    rankine = 1/r + 1/r1
    G = rankine + 2*nu * (I_real + i*I_imag)
    return G
```

#### 6.2.2 频域主求解循环

```
def solve_frequency_domain(case, mesh):
    greens = select_greens(case.numerical_method)
    HDB = HydrodynamicDatabase(case.frequency, case.headings)
    
    for omega in case.frequencies:
        D, S = influence_matrix(mesh, greens, omega)
        lu, piv = lu_factor(D)
        
        for j in range(6):
            rhs_j = compute_radiation_velocity(mesh, j)
            phi_rad[:,j] = lu_solve((lu, piv), S @ rhs_j)
        A[omega], B[omega] = added_mass_damping(phi_rad)
        
        for beta in case.headings:
            phi_0 = Airy_wave_field(mesh, omega, beta, depth)
            rhs_d = -∂phi_0/∂n
            phi_7 = lu_solve((lu, piv), S @ rhs_d)
            F[omega, beta] = excitation_force(phi_0 + phi_7, phi_rad)
    
    C = hydrostatic_stiffness(mesh, body)
    for omega, beta:
        H = -omega^2 * (M + A) + i*omega*B + C
        RAO[omega, beta] = solve(H, F)
    
    return HDB
```

---

## 7. 数值规格

### 7.1 精度等级

| 量 | 类型 | 精度 |
|----|------|------|
| `Green G` | complex128 | 双精度 |
| 面板几何坐标 | float64 | 1 mm (工程级精度) |
| 影响系数 | complex128 | 1e-8 相对 |
| RAO | complex128 | 输出 5 位有效数字 |

### 7.2 数值控制参数

| 参数 | 默认 | 合法范围 |
|------|------|----------|
| 浮点类型 | float64 / complex128 | — |
| Gauss 积分阶数 | 6 (常规)，12 (奇异) | 1–20 |
| 自适应积分容差 | 1e-8 | — |
| 远场阈值（面板特征长度倍数） | 5 | [3, 20] |
| 渐近展开系数 $R\nu$ 阈值 | 10 | [5, 50] |
| 线性求解条件数报警 | 1e12 | — |

### 7.3 不规则频率消除 (lid method)

- 在水线面内部铺设压力释放面板（lid panels），数量约 $0.1 N \sim 0.2 N$
- 这些 lid 面板上施加 $\phi = 0$ 条件
- 总求解矩阵从 $N \times N$ 扩展为 $(N + N_{lid}) \times (N + N_{lid})$

---

## 8. 错误处理规格

### 8.1 错误分类

| 类别 | 典型原因 | 处理策略 |
|------|---------|----------|
| `CaseConfigError` | caseDict 缺字段/取值非法 | 立即终止，定位字段路径 |
| `GeometryError` | STL 损坏、法向反向、自相交 | 终止，建议运行 validate |
| `MeshError` | 面板数太少、长宽比过大 | 警告，允许强制运行 |
| `SolverDivergenceError` | 矩阵奇异 | 输出条件数，建议使用 lid |
| `NumericalWarning` | 不规则频率附近振荡警告 | 警告，不终止 |
| `I/O Error` | 输入文件无法读取、磁盘满 | 终止，友好消息 |
| `InternalError` | 未预期异常 | 捕获并 traceback + 错误 ID |

### 8.2 错误登记

每个错误写入 `0-caseDict/errors.entries.error_NNNN`：

```
error_0001
{
    title               "矩阵奇异";
    stage               "run";
    category            "numerical";
    severity            "fatal";
    status              "open";
    blocking            true;
    detectedBy          "potflow.solver";
    command             "potflow solve caseDict";
    logFile             "C-run/<case>/solver.log";
    message             "Linear system matrix is singular at omega=1.234 rad/s";
    suspectedCause      "Irregular frequency or panel degeneracy";
    relatedCaseDictPaths ("execution.frequencyRange");
    relatedArtifacts    ("B-mesh/panels.stl");
    fixOptions          ("启用 irregularFreqRemoval", "加密附近频率");
    selectedFix         "";
    userConfirmationRequired true;
}
```

### 8.3 错误消息规范

- 必须包含：错误 ID、严重性、模块名、触发上下文、建议操作
- 不允许 orient 抛出只有堆栈的异常

---

## 9. 测试规格

### 9.1 测试金字塔

```
   ┌─────────────┐
   │  E2E / 系统 │  ← 少量完整案例，长执行
   ├─────────────┤
   │  集成测试   │  ← 模块间数据流通
   ├─────────────┤
   │  单元测试   │  ← 大量，毫秒级
   └─────────────┘
```

### 9.2 测试用例清单（关键字）

| 编号 | 类型 | 描述 | 验收 |
|------|------|------|------|
| UT-GRN-01 | 单元 | $G$ 在自影响点收敛到解析 Rankine | 绝对误差 < 1e-8 |
| UT-GRN-02 | 单元 | 中场积分与远场展开在 $R\nu = 10$ 处一致 | 相对误差 < 1e-4 |
| UT-GRN-03 | 单元 | $G$ 与 NEMOH 单点对标 | 偏差 < 1e-6 |
| UT-INF-01 | 单元 | 自影响系数 $S_{ii}$ 与 Hulme 解析公式一致 | 误差 < 1e-6 |
| UT-INF-02 | 单元 | 矩阵对角对称性（对称体） | $S_{ij}=S_{ji}$ 误差 < 1e-8 |
| UT-RAD-01 | 集成 | 球（淹没）附加质量 $A_{33}$ vs Hulme | < 1% |
| UT-DIF-01 | 集成 | 固定球激振力 | 与 WAMIT 偏差 < 2% |
| IT-WIGLEY-01 | 系统 | Wigley 船型 RAO vs ITTC/NEMOH | < 2% |
| IT-S175-01 | 系统 | S175 垂荡/纵摇 RAO vs 实验 | < 5% |
| IT-MULTIBODY-01 | 系统 | 旁靠双体 12×12 阻尼 vs WAMIT | < 5% |
| IT-WATERDEPTH-01 | 系统 | 有限水深 Wigley vs NEMOH | < 2% |
| IT-DRIFT-01 | 系统 | 半球平均漂移力 vs WAMIT | < 5% |
| PERF-01 | 性能 | 1000 面板全流程 < 10 min | 工作站 |

### 9.3 验证基准（基准案例目录）

```
tests/benchmarks/
├── submerged_sphere/          # 解析解
├── wigley/                    # ITTC 公开数据
├── s175_container/            # ITTC 基准
├── issc_tlp/                 # 二阶力
├── multi_body_side_by_side/   # 多体
└── finite_depth_wigley/       # 有限水深
```

每个基准案例包含：
- `reference_data/` — 实验或 NEMOH 结果
- `potflow_case/` — 我们的 caseDict
- `compare.py` — 自动对比脚本

---

## 10. 开放问题

### Q-01: 是否在 MVP 阶段就支持并行多频点求解？

- **背景**：每个频点的求解相互独立，理论上可并行
- **选项**：
  - A：MVP 单进程，核心版后加 `joblib` 或 `multiprocessing`
  - B：MVP 就用 `joblib.Parallel`
- **影响**：性能（核心版）vs MVP 复杂度
- **建议**：A，保持 MVP 简单

### Q-02: GPU 加速的引入时机？

- **背景**：影响系数矩阵 + GPU 求解可显著加速
- **选项**：
  - A：核心版就引入（cupy）
  - B：工业版再考虑
- **影响**：依赖复杂度、安装体验
- **建议**：B

### Q-03: HDB 数据库格式是否完全兼容 WAMIT `.out`？

- **背景**：用户希望直接把 PotFlow 输出喂给 OrcaFlex/AQWA
- **选项**：
  - A：HDF5 主 + WAMIT `.out` 转换器
  - B：HDF5 + WAMIT 同时输出
- **建议**：A，转换器由扩展功能实现

### Q-04: STL 法向不一致问题的自动修正策略？

- **背景**：用户 STL 来自不同 CAD 软件，法向不统一
- **选项**：
  - A：检测到不一致报错让用户修
  - B：自动按湿表面取向翻转
  - C：提供工具 + 强制要求用户修
- **建议**：B，自动修正 + 报告

### Q-05: 内点法（lid method）参数如何确定？

- **背景**：lid 面板数量与位置对结果影响大
- **选项**：
  - A：固定比例 $N_{lid} = 0.2 N$
  - B：按水线面积自适应
- **建议**：B，需要参数预研

### Q-06: 是否在 Python API 中暴露面板数据结构？

- **背景**：暴露面板结构便于二次开发；隐藏则利于内部实现替换
- **建议**：暴露，但通过显式 API；内部表示可变

---

## 附录 A：变更历史

| 版本 | 日期 | 变更说明 |
|------|------|----------|
| v0.1.0 | 2026-07-15 | 初稿编制 |