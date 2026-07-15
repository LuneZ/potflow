# 详细设计文档 (DDD)：PotFlow 水动力分析软件

| 项目编号 | POTFLOW-2026-001 |
|---------|------------------|
| 文档名称 | Detailed Design Document (DDD) |
| 文文档版本 | v0.1.0 (草案) |
| 编制日期 | 2026-07-15 |
| 文档状态 | 评审中 |
| 阶段 | Phase 2 — 详细设计 |
| 上游文档 | 01..04 系列文档 |

---

## 目录

1. [引言](#1-引言)
2. [案例管理层 (L3)](#2-案例管理层-l3)
3. [几何与面板管理层 (L0)](#3-几何与面板管理层-l0)
4. [BEM 核心层 (L1)](#4-bem-核心层-l1)
5. [物理层 (L2)](#5-物理层-l2)
6. [波浪模型 (L2)](#6-波浪模型-l2)
7. [后处理与 IO (L0)](#7-后处理与-io-l0)
8. [错误处理详细设计](#8-错误处理详细设计)
9. [关键算法伪代码](#9-关键算法伪代码)
10. [单元测试设计](#10-单元测试设计)
11. [开放问题](#11-开放问题)

---

## 1. 引言

### 1.1 目的

本文档承接 SAD 的高层架构与 SRS 的规格定义，把每个模块**细化到可直接编码的程度**：

- 类与方法的完整签名（含类型）
- 数据结构字段与约束
- 核心算法的实现伪代码
- 单元测试设计

### 1.2 命名规范

- 类：`PascalCase`
- 函数/方法：`snake_case`
- 私有：前缀 `_`
- 常量：`UPPER_SNAKE`
- 单位：除非特别说明，均为 SI（m, kg, s, rad, N）

### 1.3 类型注解

所有公共 API 使用 Python type hints，配合 `from __future__ import annotations`。

---

## 2. 案例管理层 (L3)

### 2.1 模块 `potflow.case.config`

#### 2.1.1 类 `CaseConfig`

```python
@dataclass(frozen=True)
class CaseConfig:
    case_meta: CaseMeta
    physical_problem: PhysicalProblem
    geometry: GeometrySpec
    materials: MaterialSet
    boundaries: BoundarySpec
    execution: ExecutionSpec
    numerical_method: NumericalMethod

@dataclass(frozen=True)
class CaseMeta:
    case_name: str
    dimensions: int                 # 必为 3
    units: Literal["SI"]            # MVP 仅支持 SI
    analysis_type: Literal["frequency_domain", "time_domain"]

@dataclass(frozen=True)
class PhysicalProblem:
    problem_class: Literal["potential_flow"]
    time_behavior: Literal["frequency_domain", "time_domain"]

@dataclass(frozen=True)
class GeometrySpec:
    source_type: Literal["stl", "obj", "step"]
    artifacts: tuple[GeometryArtifact, ...]
    coordinate_system: CoordinateSystem
    parameters: GeometryParameters

@dataclass(frozen=True)
class GeometryArtifact:
    name: str
    path: Path                       # 相对路径
    format: Literal["stl", "obj", "step"]
    body_id: int = 0                 # 多体时区分

@dataclass(frozen=True)
class MaterialSet:
    fluid: FluidProperties
    bodies: tuple[BodyProperties, ...]

@dataclass(frozen=True)
class FluidProperties:
    density: float                   # kg/m^3, > 0
    gravity: float                  # m/s^2, > 0
    kinematic_viscosity: float = 0  # 扩展用，MVP 不使用

@dataclass(frozen=True)
class BodyProperties:
    body_id: int
    mass: float                       # kg
    cog: tuple[float, float, float]   # 重心
    inertia_matrix: tuple[tuple[float, float, float], ...]  # 6x6
    draft: float                      # m, > 0
    waterline_points: Optional[tuple[tuple[float, float, float], ...]] = None

@dataclass(frozen=True)
class ExecutionSpec:
    frequency_range: tuple[float, float, int]   # (min, max, count)
    wave_headings: tuple[float, ...]
    water_depth: Literal["infinite"] | float
    output_dir: Path

@dataclass(frozen=True)
class NumericalMethod:
    formulation: Literal["BEM_frequency_domain"]
    greens_function: Literal["infinite_depth", "finite_depth"]
    panel_method: Literal["constant"] = "constant"
    irregular_freq_removal: bool = True
    lid_ratio: float = 0.2  # N_lid / N
    far_field_threshold: float = 5.0  # 面板特征长度倍数
```

#### 2.1.2 函数 `Case.from_file`

```python
def Case.from_file(path: Path) -> CaseConfig:
    """从 caseDict 文件加载并构造 CaseConfig

    Raises:
        CaseConfigError: 文件格式错误或字段缺失
    """
```

#### 2.1.3 校验规则

每个 dataclass 配套一个 `validate() -> list[ValidationIssue]` 方法，返回错误清单。`ValidationIssue`:

```python
@dataclass
class ValidationIssue:
    field_path: str       # 例如 "execution.frequency_range"
    message: str
    severity: Literal["error", "warning"]
```

### 2.2 模块 `potflow.case.validator`

```python
class CaseValidator:
    def validate(self, case: CaseConfig) -> list[ValidationIssue]:
        """完整校验：字段存在性 + 数值合法性 + 一致性"""
    def validate_stage(self, case: CaseConfig, stage: Stage) -> list[ValidationIssue]:
        """阶段门检查"""
```

`Stage` 枚举：`INTENT, GEOMETRY, MESH, RUN, POST, REPORT`

### 2.3 模块 `potflow.case.pipeline`

```python
class FrequencyDomainPipeline:
    def __init__(self, case: CaseConfig, workdir: Path):
        self.case = case
        self.workdir = workdir
        self.errors = ErrorRegistry()

    def run(self) -> FrequencyDomainResult:
        """端到端执行频域分析流程"""
        # 1. stage_gate(RUN)
        if issues := self.validator.validate_stage(self.case, Stage.RUN):
            self.errors.add(...)
            raise PipelineAbortedError(...)

        # 2. load mesh
        mesh = self.load_or_build_mesh()

        # 3. frequency loop
        solver = self.build_solver(mesh)
        for omega in self.case.execution.frequency_range:
            ...

        # 4. RAO
        rao = solve_motion(...)

        # 5. IO
        self.write_outputs(...)

        return result
```

---

## 3. 几何与面板管理层 (L0)

### 3.1 `potflow.geom.reader`

#### 3.1.1 STL 读取

```python
def read_stl(path: Path) -> RawGeometry:
    """读取 STL (ASCII/Binary)，返回三角网格

    Raises:
        GeometryError: 文件破损、非三角、零面积面板
    """

@dataclass(frozen=True)
class RawGeometry:
    vertices: np.ndarray   # shape (V, 3), float64
    faces: np.ndarray      # shape (F, 3), int (顶点索引)
    metadata: dict
```

ASCII 与 Binary 自动判别（前 5 字节检查 "solid" 关键字 + 文件大小匹配）。

### 3.2 `potflow.geom.wetsurface`

```python
def extract_wet_surface(
    geometry: RawGeometry,
    draft: float,
    z_origin: float = 0.0,
    tolerance: float = 1e-3,
) -> RawGeometry:
    """裁切保留 z <= z_origin + draft 范围的面

    步骤:
    1. 计算每个三角形的中心 z 坐标
    2. 丢弃中心在水线以上的三角形
    3. 边界三角形（中心恰好跨线）按 z = draft 切开

    Raises:
        GeometryError: 切面造成非流形几何
    """
```

### 3.3 `potflow.mesh.generator`

#### 3.3.1 面板化主流程

```python
def panelize(geometry: RawGeometry, body_props: BodyProperties) -> Mesh:
    """从 RawGeometry 生成 PanelMesh

    步骤:
    1. 检查每个三角形的法向是否指向流场（出体面）
       - 若不指向 (法向 · 流场向量 > 0)，自动翻转
    2. 计算每面板的中心、面积
    3. 去除退化三角形 (面积 < EPS)
    4. 多体时登记 body_id
    """
```

#### 3.3.2 法向一致性算法

```
def ensure_outward_normals(mesh, body_cog):
    for face, normal in zip(mesh.faces, mesh.normals):
        center = mesh.face_center(face)
        outward = center - body_cog
        if dot(normal, outward) < 0:
            flip(face)  # 交换顶点顺序
```

#### 3.3.3 面板数据结构 `Mesh`

详见 SAD §4.3，关键字段约束：

| 字段 | 约束 |
|------|------|
| `vertices` | shape (V, 3)，无 NaN |
| `panels` | shape (M, 3)，三角形（MVP）；(M, 4) 四边形扩展 |
| `normals` | shape (M, 3)，每行已经归一化 |
| `centers` | shape (M, 3)，等于三角形顶点平均 |
| `areas` | shape (M,)，正值 |
| `body_ids` | shape (M,)，多体时属于 [0, Nb) |

### 3.4 `potflow.mesh.quality`

```python
@dataclass(frozen=True)
class MeshQualityReport:
    n_panels: int
    min_area: float
    max_area: float
    max_aspect_ratio: float  # 长短边比
    max_warp: float          # 翘曲度
    n_degenerate: int
    warnings: tuple[str, ...]

def check_mesh(mesh: Mesh) -> MeshQualityReport:
    """运行质量检查，不抛出异常，由 Pipeline 根据严重性决策"""

QUALITY_DEFAULTS = QualityTargets(
    max_aspect_ratio=10.0,
    max_warp=0.1,
    n_degenerate=0,
    n_panels_min=50,
)
```

### 3.5 `potflow.mesh.symmetry` (核心版)

```python
def mirror_mesh(mesh: Mesh, plane: Literal["xz", "yz"]) -> Mesh:
    """对称 xz (双侧) 或 yz (艏艉) 平面镜像"""
```

可让用户只画半模型，自动对称以减半工作量。

---

## 4. BEM 核心层 (L1)

### 4.1 `potflow.core.greens.base`

```python
class GreenFunctionBase(ABC):
    """所有 Green 函数实现的抽象基类"""

    @abstractmethod
    def evaluate(
        self,
        field_points: np.ndarray,    # (M, 3)
        source_points: np.ndarray,   # (N, 3)
        field_normals: np.ndarray,    # (M, 3)
        source_normals: np.ndarray,  # (N, 3)
        params: GreenParams,
    ) -> GreensResult:
        """计算 G(p, q)，∂G/∂n_p，∂G/∂n_q for all (p, q) pairs"""

@dataclass(frozen=True)
class GreenParams:
    omega: float           # rad/s
    gravity: float         # m/s^2
    water_depth: float | Literal["infinite"]
    nu: float              # = omega^2 / g

@dataclass(frozen=True)
class GreensResult:
    G: np.ndarray             # (M, N), complex128
    dG_dn_field: np.ndarray  # (M, N), complex128
    dG_dn_source: np.ndarray # (M, N), complex128
```

### 4.2 `potflow.core.greens.infinite`

#### 4.2.1 数学定义（回顾）

$$G(\mathbf{x}, \boldsymbol{\xi}) = \frac{1}{r} + \frac{1}{r'} + 2 \int_0^\infty \frac{\nu}{k - \nu + i0} e^{k(z + \zeta)} J_0(k R) \, dk$$

其中 $r, r', R$ 见 SRS §3.3。

#### 4.2.2 分区域数值策略

```
def evaluate(self, field_pts, source_pts, normals_f, normals_s, params):
    M, N = field_pts.shape[0], source_pts.shape[0]
    G = zeros((M, N), complex128)
    
    R, z_plus_zeta, r, r1 = compute_geometry(field_pts, source_pts)
    
    # 自影响 (i == j)
    mask_self = eye(M, dtype=bool) if M == N else None
    if mask_self is not None:
        G[mask_self] = ...  # Hess-Smith 自影响解析公式 (Sii, Dii)
    
    # 非自影响
    nu_R = R * params.nu                    # 无量纲距离
    mask_near  = (nu_R > 0.0) & (nu_R < 0.1)  # 近场 (无振荡)
    mask_mid   = (nu_R >= 0.1) & (nu_R < 10)  # 中场
    mask_far   = (nu_R >= 10)                 # 远场
    
    # 增加 Rankine 项（始终存在）
    rankine = 1/r + 1/r1
    G += rankine
    
    # 各区域自由面修正
    G[near] += self._eval_near(...)
    G[mid]  += self._eval_mid_adaptive(...)
    G[far]  += self._eval_far_asymptotic(...)
    
    dG_dn_field  = directional_derivative(G, normals_f, ...)
    dG_dn_source = directional_derivative(G, normals_s, ...)
    
    return GreensResult(G, dG_dn_field, dG_dn_source)
```

#### 4.2.3 中场自适应积分

```python
@njit
def _eval_mid_single_pair(x, xi, nu, tol=1e-8, max_level=20):
    """对单 (x, ξ) 对，自适应 Gauss-Legendre 求 [0,∞] 上含极点 k=nu 主值积分"""
    
    # 1. 拆分区间
    # [0, nu*0.9]  [nu*0.9, nu*1.1]  [nu*1.1, 4*nu]  [4*nu, +∞)
    #  极单调上升      含极点副极点         衰减振荡         渐近展开
    
    I1 = adaptive_gauss(f, 0, 0.9*nu, tol, max_level)
    I2 = principal_value_quadrature(f, 0.9*nu, 1.1*nu, nu)
    I3 = adaptive_gauss(f, 1.1*nu, 4*nu, tol, max_level)
    I4 = truncated_series(f, 4*nu, nu, tol)
    
    return I1 + I2 + I3 + I4
```

#### 4.2.4 自影响（Hess & Smith 公式）

对于平面三角形面板，源势积分解析公式：

$$S_{ii} = \frac{A_i}{4\pi} \sum_{e=1}^{3} \left[ \frac{\mathbf{u}_{e,1}}{|\mathbf{u}_{e,1}|} \cdot \mathbf{n} \cdot \ln\left(\frac{1 + |\mathbf{u}_{e,1}|/h_e}{1 - |\mathbf{u}_{e,1}|/h_e}\right) - \text{...}\right]$$

（复杂三角几何展开式，详见 Hess-Smith 1964 原文）

法向导数自影响：$D_{ii} = 1/2$（Hadamard 有限部分）。

#### 4.2.5 远场渐近公式

$$G_{far} \approx 2\pi i \frac{\nu}{\sqrt{R}} e^{i\nu R} \cdot \text{direction}(\theta) \cdot e^{\nu(z+\zeta)}$$

其中 direction 与 Kelvin 波系方向有关。

### 4.3 `potflow.core.greens.finite` (扩展)

略 — 算法类似但需有限水深 Bessel 函数项，详见 Wu & Eatock Taylor (1996)。

### 4.4 `potflow.core.influence`

#### 4.4.1 影响系数定义

```
S_ij = ∫∫_{panel_j} G(x_i, ξ) dS_ξ
D_ij = ∂S_ij/∂n_i + 0.5 δ_ij     # 含主值项
```

#### 4.4.2 主函数

```python
def assemble_matrices(
    mesh: Mesh,
    greens: GreenFunctionBase,
    params: GreenParams,
    use_far_approx: bool = True,
    parallel: bool = False,
) -> InfluenceMatrices:
    """组装 N×N 影响系数矩阵"""

    N = mesh.N_panels
    S = np.zeros((N, N), dtype=complex128)
    D = np.zeros((N, N), dtype=complex128)
    
    centers = mesh.centers
    normals = mesh.normals
    
    # 1. 自影响 (解析)
    diag_indices = np.arange(N)
    S[diag_indices, diag_indices] = hess_smith_S_self(mesh)
    D[diag_indices, diag_indices] = hess_smith_D_self(mesh)
    
    # 2. 近+中场: 通过 greens.evaluate() 向量化
    i_idx, j_idx = np.triu_indices(N, k=1)
    pair_distances = np.linalg.norm(centers[i_idx] - centers[j_idx], axis=1)
    characteristic_length = np.sqrt(mesh.areas.mean())
    
    # 2a. 远场: 单点近似 (G(center_i, center_j) * area_j)
    far_mask = pair_distances > params.far_field_threshold * characteristic_length
    if use_far_approx:
        S_far, D_far = evaluate_far_approx(mesh, greens, params, i_idx[far_mask], j_idx[far_mask])
        S[i_idx[far_mask], j_idx[far_mask]] = S_far
        D[i_idx[far_mask], j_idx[far_mask]] = D_far
        # 利用对称性
        S[j_idx[far_mask], i_idx[far_mask]] = S_far.T
        D[j_idx[far_mask], i_idx[far_mask]] = D_far.T
    
    # 2b. 近+中场: 精确积分
    nearmask = ~far_mask
    result = greens.evaluate(
        field_points=centers[i_idx[near_mask]],
        source_points=centers[j_idx[near_mask]],
        ...
    )
    # 加上 panel_j 面积的影响（零阶近似的修正）
    # 对于高精度可做 3-point Gauss 积分 over panel_j
    
    return InfluenceMatrices(S=S, D=D, params=params, N=N)
```

#### 4.4.3 远场单点近似

```python
def evaluate_far_approx(mesh, greens, params, i_idx, j_idx):
    # G 在源点 vs 场点保持对称: G[i,j] = G[j,i]
    res = greens.evaluate(
        centers[i_idx], centers[j_idx],
        normals[i_idx], normals[j_idx],
        params
    )
    S_far = res.G * mesh.areas[j_idx]  # 单点积分
    D_far = res.dG_dn_field * mesh.areas[j_idx]
    return S_far, D_far
```

### 4.5 `potflow.core.solver`

```python
@dataclass(frozen=True)
class SolverFactorization:
    lu: np.ndarray
    piv: np.ndarray
    N: int

def factorize(D: np.ndarray) -> SolverFactorization:
    """LU 分解，并检查条件数"""
    cond = np.linalg.cond(D)
    if cond > 1e12:
        raise SolverDivergenceError(f"Matrix severely ill-conditioned: cond={cond:.2e}")
    lu, piv = scipy.linalg.lu_factor(D)
    return SolverFactorization(lu, piv, D.shape[0])

def solve(fac: SolverFactorization, rhs: np.ndarray) -> np.ndarray:
    """通过 LU 分解求解多个右端项"""
    return scipy.linalg.lu_solve((fac.lu, fac.piv), rhs)

def solve_many(fac: SolverFactorization, rhs: np.ndarray) -> np.ndarray:
    """rhs 形状 (N, K)，一次 factor + K 次_substitution"""
    return scipy.linalg.lu_solve((fac.lu, fac.piv), rhs)
```

### 4.6 `potflow.core.hdb`

```python
@dataclass
class HydrodynamicDatabase:
    case_name: str
    mesh: Mesh
    frequencies: np.ndarray       # (Nw,)
    headings: np.ndarray          # (Nb,)
    
    added_mass: np.ndarray        # (Nw, 6, 6) or (Nw, 6Nb, 6Nb)
    radiation_damping: np.ndarray
    hydrostatic_stiffness: np.ndarray
    excitation_force: np.ndarray   # (Nw, Nb, 6) complex
    rao: np.ndarray                # (Nw, Nb, 6) complex
    drift_force: Optional[np.ndarray] = None
    metadata: dict = field(default_factory=dict)
```

---

## 5. 物理层 (L2)

### 5.1 `potflow.physics.radiation`

#### 5.1.1 刚体速度场

```python
def rigid_body_velocity(
    mesh: Mesh,
    body: BodyProperties,
    mode: int,  # 1..6
) -> np.ndarray:
    """在面板中心处，给定刚体模态 j 的法向速度
    
    返回: (N,) float64
    """
    cog = np.asarray(body.cog)
    centers = mesh.centers
    r = centers - cog
    
    if mode == 1:  u = np.array([1, 0, 0])         # surge
    elif mode == 2: u = np.array([0, 1, 0])       # sway
    elif mode == 3: u = np.array([0, 0, 1])       # heave
    elif mode == 4: w = np.array([1, 0, 0])   # roll
    elif mode == 5: w = np.array([0, 1, 0])   # pitch
    elif mode == 6: w = np.array([0, 0, 1])   # yaw
    
    if mode <= 3:
        u_field = np.broadcast_to(u, (N, 3))
    else:
        u_field = np.cross(w, r)  # ω × r
    
    return np.einsum('ij,ij->i', mesh.normals, u_field)
```

#### 5.1.2 求解辐射势

```python
def solve_radiation(
    D: np.ndarray,      # InfluenceMatrices.D
    S: np.ndarray,
    mesh: Mesh,
    body: BodyProperties,
    fac: SolverFactorization,
) -> np.ndarray:        # shape (N, 6) complex
    """求解 6 模态辐射势"""
    N = mesh.N_panels
    rhs_velocity = np.zeros((N, 6), dtype=float)
    for mode in range(1, 7):
        rhs_velocity[:, mode-1] = rigid_body_velocity(mesh, body, mode)
    # 积分方程: D @ φ = S @ (∂φ/∂n)
    rhs = S @ rhs_velocity
    phi = solve_many(fac, rhs)
    return phi
```

#### 5.1.3 附加质量与阻尼

```python
def added_mass_damping(
    phi_radiation: np.ndarray,  # (N, 6) complex
    mesh: Mesh,
    body: BodyProperties,
    params: GreenParams,
) -> tuple[np.ndarray, np.ndarray]:
    """返回 (A, B)，shape 均为 (6, 6)"""
    rho = body.fluid_density
    # 按 Newman 公式: A + iB/ω = -ρ ∫ φ_j (∂φ_i/∂n) dS
    # 但 ∂φ_j/∂n 在辐射问题中是严格刚体速度 (实数)
    rhs_velocity = compute_rigid_body_velocities(mesh, body)  # (N, 6)
    # 注意: phi_i 与 ∂φ_i/∂n 的方向，需要确认公式约定
    integral = phi_radiation.T @ (rhs_velocity * mesh.areas[:, None])
    # A_ω + iB/ω = -ρ × integral
    coeff = -rho * integral  # (6, 6) complex
    A = np.real(coeff)
    B = -params.omega * np.imag(coeff)
    return A, B
```

### 5.2 `potflow.physics.diffraction`

#### 5.2.1 Airy 入射波

```python
def airy_wave_potential(
    mesh: Mesh,
    omega: float,
    beta: float,  # degrees, 浪向
    gravity: float,
    depth: float | Literal["infinite"],
    amplitude: float = 1.0,
) -> np.ndarray:
    """返回入射波势 φ_0 在各面板中心处，shape (N,) complex"""
    k = omega**2 / gravity  # 深水
    beta_rad = np.deg2rad(beta)
    center = mesh.centers
    x, y, z = center[:, 0], center[:, 1], center[:, 2]
    phase = k * (x*np.cos(beta_rad) + y*np.sin(beta_rad))
    if depth == "infinite":
        phi0 = 1j * gravity * amplitude / omega * np.exp(k * z) * np.exp(1j * phase)
    else:
        kd = k * depth
        phi0 = 1j * gravity * amplitude / omega * (np.cosh(k*(z+depth)) / np.cosh(kd)) * np.exp(1j * phase)
    return phi0
```

#### 5.2.2 求解绕射势

```python
def solve_diffraction(
    D: np.ndarray,
    S: np.ndarray,
    mesh: Mesh,
    omega: float, beta: float, gravity: float,
    fac: SolverFactorization,
) -> np.ndarray:
    """返回绕射势 φ_7 在各面板中心处"""
    phi0 = airy_wave_potential(mesh, omega, beta, gravity, ...)
    # ∂φ_7/∂n = -∂φ_0/∂n
    grad_phi0_n = compute_normal_gradient(phi0, mesh)
    rhs_velocity = -grad_phi0_n
    rhs = S @ rhs_velocity
    phi7 = solve(fac, rhs)
    return phi7
```

#### 5.2.3 波浪激振力

```python
def excitation_force(
    phi_radiation: np.ndarray,   # (N, 6) 用于投影
    phi0: np.ndarray,            # (N,)
    phi7: np.ndarray,            # (N,)
    mesh: Mesh, omega: float, rho: float,
) -> np.ndarray:
    """F_i = -iρω ∫ (φ_0 + φ_7) ∂φ_i/∂n dS
    返回 shape (6,) complex"""
    rhs_velocity = compute_rigid_body_velocities(mesh, body)  # ∂φ_i/∂n = u_i
    total_phi = phi0 + phi7
    integrand = total_phi[:, None] * rhs_velocity * mesh.areas[:, None]
    force = -1j * rho * omega * integrand.sum(axis=0)
    return force
```

### 5.3 `potflow.physics.hydrostatics`

```python
def hydrostatic_stiffness(
    mesh: Mesh,
    body: BodyProperties,
    rho: float,
    gravity: float,
) -> np.ndarray:
    """计算 6x6 静水恢复刚度 C
    
    仅 C33, C34, C35, C44, C55 非零 (对浮体)
    """
    C = np.zeros((6, 6))
    # 找到水线面网格 (面板中心 z 接近 0)
    wl_mask = np.abs(mesh.centers[:, 2]) < 0.01  # 容差
    
    # 水线面面积
    A_wp = mesh.areas[wl_mask].sum()
    
    # 水线面重心
    x_wp = (mesh.centers[wl_mask, 0] * mesh.areas[wl_mask]).sum() / A_wp
    y_wp = (mesh.centers[wl_mask, 1] * mesh.areas[wl_mask]).sum() / A_wp
    
    # 水线面惯性矩
    Ixx_wp = ((mesh.centers[wl_mask, 1] - y_wp)**2 * mesh.areas[wl_mask]).sum()
    Iyy_wp = ((mesh.centers[wl_mask, 0] - x_wp)**2 * mesh.areas[wl_mask]).sum()
    
    # 排水体积
    V = compute_displaced_volume(mesh)
    
    z_b = compute_buoyancy_center_z(mesh)
    
    C[2, 2] = rho * gravity * A_wp                       # C33: 垂荡
    C[2, 3] = -rho * gravity * np.sum(centers[wl_mask,0] * areas[wl_mask]) # C34
    C[2, 4] = rho * gravity * np.sum(centers[wl_mask,1] * areas[wl_mask]) # C35
    C[3, 3] = rho * gravity * (Ixx_wp + V * z_b - V * body.cog[2])        # C44: roll
    C[4, 4] = rho * gravity * (Iyy_wp + V * z_b - V * body.cog[2])        # C55: pitch
    # C45 = -ρg ∫ x y dA
    C[3, 4] = -rho * gravity * (centers[wl_mask,0]*centers[wl_mask,1]*areas[wl_mask]).sum()
    
    # 对称性
    C[3, 2] = C[2, 3]
    C[4, 2] = C[2, 4]
    C[4, 3] = C[3, 4]
    
    return C
```

### 5.4 `potflow.physics.rao`

```python
def solve_motion(
    mass_matrix: np.ndarray,             # (6, 6)
    added_mass: np.ndarray,             # (6, 6)
    damping: np.ndarray,                # (6, 6)
    hydrostatic_stiffness: np.ndarray,   # (6, 6)
    excitation: np.ndarray,              # (6,) complex
    omega: float,
) -> np.ndarray:
    """求解频域 6DOF 运动方程
    
    (M + A) @ ζ - (i/ω) B @ ζ - C/ω² ζ = (1/ω²) F
    
    或按更标准:
    [-ω²(M+A) - iωB + C] ζ = F
    
    返回 ζ (6,) complex
    """
    H = -omega**2 * (mass_matrix + added_mass) - 1j * omega * damping + hydrostatic_stiffness
    zeta = np.linalg.solve(H, excitation)
    return zeta
```

### 5.5 `potflow.physics.drift` (扩展)

略 — 详见 SRS §3.10，MVP 不实现。

---

## 5.6 `potflow.physics.timedomain` (工业版)

略 — 工业版阶段单独设计文档。

---

## 6. 波浪模型 (L2)

### 6.1 `potflow.waves.airy`

已实现于 §5.2.1 `airy_wave_potential`，对应入射波势。

### 6.2 `potflow.waves.spectrum` (扩展)

```python
@dataclass(frozen=True)
class WaveSpectrumSpec:
    type: Literal["JONSWAP", "PM", "ITTC"]
    Hs: float    # 有义波高
    Tp: float    # 谱峰周期
    gamma: float = 3.3  # JONSWAP 峰值因子

class WaveSpectrumBase(ABC):
    @abstractmethod
    def density(self, omega: float) -> float: ...
    @abstractmethod
    def moment(self, n: int) -> float: ...  # m_n = ∫ ωⁿ S(ω) dω

class JONSWAPSpectrum(WaveSpectrumBase):
    def density(self, omega: float) -> float:
        # Standard JONSWAP formula
        ...

REGISTRY = {}
def register_spectrum(name: str):
    def deco(cls): REGISTRY[name] = cls; return cls
    return deco
```

### 6.3 `potflow.waves.forecast` (扩展)

```python
def short_term_response(
    rao: np.ndarray,         # (Nw, Nb, 6) complex
    spectrum: WaveSpectrumBase,
    wave_direction: float,
    frequencies: np.ndarray,
) -> ShortTermStats:
    """计算短期统计: 显著响应幅值、最大响应"""
    # 响应谱 Sr(ω) = |RAO(ω)|² × S_incidence(ω)
    # m0 = ∫ Sr dω
    # 显著幅值 = 4 sqrt(m0) (Rayleigh)
    ...
```

---

## 7. 后处理与 IO (L0)

### 7.1 `potflow.io.hdb`

```python
def write_hdb(path: Path, hdb: HydrodynamicDatabase, format_version: str = "1.0"):
    with h5py.File(path, 'w') as f:
        f.attrs["schema_version"] = format_version
        f.attrs["case_name"] = hdb.case_name
        f.attrs["created_at"] = str(datetime.now())
        f.attrs["solver_version"] = potflow.__version__
        
        grp_mesh = f.create_group("mesh")
        for name in ["vertices", "faces", "centers", "normals", "areas"]:
            grp_mesh.create_dataset(name, data=getattr(hdb.mesh, name))
        
        f.create_dataset("frequencies", data=hdb.frequencies)
        f.create_dataset("wave_headings", data=hdb.headings)
        f.create_dataset("added_mass", data=hdb.added_mass)
        f.create_dataset("radiation_damping", data=hdb.radiation_damping)
        f.create_dataset("hydrostatic_stiffness", data=hdb.hydrostatic_stiffness)
        
        exc = f.create_group("excitation_force")
        exc.create_dataset("magnitude", data=np.abs(hdb.excitation_force))
        exc.create_dataset("phase",     data=np.angle(hdb.excitation_force))
        
        rao = f.create_group("rao")
        rao.create_dataset("magnitude", data=np.abs(hdb.rao))
        rao.create_dataset("phase",     data=np.angle(hdb.rao))
        
        if hdb.drift_force is not None:
            f.create_dataset("drift_force/mean", data=hdb.drift_force)

def read_hdb(path: Path) -> HydrodynamicDatabase: ...
```

### 7.2 `potflow.io.csv`

```python
def write_rao_csv(path: Path, hdb: HydrodynamicDatabase):
    rows = []
    for i, omega in enumerate(hdb.frequencies):
        for j, beta in enumerate(hdb.headings):
            for k in range(6):
                z = hdb.rao[i, j, k]
                rows.append((omega, beta, k+1, abs(z), degrees(angle(z))))
    df = pd.DataFrame(rows, columns=["omega", "heading_deg", "dof", "magnitude", "phase_deg"])
    df.to_csv(path, index=False)
```

### 7.3 `potflow.io.plot`

```python
def plot_rao(hdb: HydrodynamicDatabase, output_dir: Path, dof_names=None):
    dof_names = dof_names or ["Surge", "Sway", "Heave", "Roll", "Pitch", "Yaw"]
    units = ["m/m", "m/m", "m/m", "rad/rad", "rad/rad", "rad/rad"]
    for dof in range(6):
        fig, ax = plt.subplots(figsize=(10, 6))
        for j, beta in enumerate(hdb.headings):
            mag = np.abs(hdb.rao[:, j, dof])
            ax.plot(hdb.frequencies, mag, label=f"β={beta}°")
        ax.set_xlabel("Frequency ω [rad/s]")
        ax.set_ylabel(f"RAO [{units[dof]}]")
        ax.set_title(f"{dof_names[dof]} RAO")
        ax.legend(); ax.grid(True)
        fig.savefig(output_dir / f"rao_{dof_names[dof].lower()}.png", dpi=150)
        plt.close(fig)
```

### 7.4 `potflow.io.vtk`

```python
def write_wave_elevation_vtk(path, free_surface_grid, phi, omega):
    """导出自由面波形为 VTK structured grid"""
    # 将 φ_evaluated on regular grid 写入 .vts
    ...

def write_panel_pressure_vtk(path, mesh, pressure_field):
    """面板压力写入 VTK unstructured grid"""
    ...
```

### 7.5 `potflow.io.wamit_out` (可选)

```python
def export_wamit_out(path, hdb):
    """转换为 WAMIT `.out` 文本格式"""
    # 与 WAMIT 用户手册 §4 文件格式逐一对应
```

---

## 8. 错误处理详细设计

### 8.1 异常类层次

```python
class PotflowError(Exception):
    """所有 PotFlow 异常的基类"""
    code: str  # 错误 ID，如 "E-GRN-001"

class CaseConfigError(PotflowError): ...
class GeometryError(PotflowError): ...
class MeshError(PotflowError): ...
class GreensFunctionError(PotflowError): ...
class SolverError(PotflowError): ...
class SolverDivergenceError(SolverError): ...
class PostprocessingError(PotflowError): ...
class InternalError(PotflowError): ...
```

### 8.2 错误消息模板

```
[POTFLOW-E-GRN-001] Green function evaluation failed
  Context: omega=1.234 rad/s, field/source distance=0.0
  Cause:   Field and source points coincide; self-influence path not taken
  Fix:     Check mesh for duplicate panels
  Stage:   run
  logFile: C-run/<case>/solver.log
```

### 8.3 退出码

| 退出码 | 含义 |
|--------|------|
| 0 | 成功 |
| 1 | caseDict 校验失败 |
| 2 | 几何/网格错误 |
| 3 | Green 函数错误 |
| 4 | 求解失败 |
| 5 | 后处理失败 |
| 16 | 未捕获内部错误 |

---

## 9. 关键算法伪代码

### 9.1 频域主循环（端到端）

```python
def frequency_domain_solve(case: CaseConfig, workdir: Path) -> HydrodynamicDatabase:
    # ====== 1. 加载/生成 mesh ======
    raw = read_stl(case.geometry.artifacts[0].path)
    raw = extract_wet_surface(raw, draft=case.materials.bodies[0].draft)
    mesh = panelize(raw, case.materials.bodies[0])
    quality = check_mesh(mesh)
    if quality.n_degenerate > 0:
        raise MeshError("Degenerate panels detected")
    
    # ====== 2. 物理常量 ======
    rho = case.materials.fluid.density
    g   = case.materials.fluid.gravity
    body = case.materials.bodies[0]
    
    # ====== 3. 水动力系数存储 ======
    omegas = np.linspace(*case.execution.frequency_range)
    betas = np.array(case.execution.wave_headings)
    Nw, Nb = len(omegas), len(betas)
    A_all = np.zeros((Nw, 6, 6))
    B_all = np.zeros((Nw, 6, 6))
    F_all = np.zeros((Nw, Nb, 6), dtype=complex)
    
    # ====== 4. 协水力刚度 ======
    C = hydrostatic_stiffness(mesh, body, rho, g)
    
    # ====== 5. 选 Green 函数 ======
    greens = GreenFunctionRegistry.create(case.numerical_method.greens_function)
    
    # ====== 6. 频率循环 ======
    for k, omega in enumerate(omegas):
        params = GreenParams(omega=omega, gravity=g, water_depth=case.execution.water_depth, nu=omega**2 / g)
        
        # 6.1 影响系数
        inf_mat = assemble_matrices(mesh, greens, params)
        fac = factorize(inf_mat.D)
        S = inf_mat.S
        
        # 6.2 辐射 (一次 LU，6 个 RHS)
        phi_rad = solve_radiation(inf_mat.D, S, mesh, body, fac)  # (N, 6)
        A, B = added_mass_damping(phi_rad, mesh, body, params)
        A_all[k], B_all[k] = A, B
        
        # 6.3 绕射 + 激振力 (每浪向一次)
        for j, beta in enumerate(betas):
            phi0 = airy_wave_potential(mesh, omega, beta, g, case.execution.water_depth)
            phi7 = solve_diffraction(inf_mat.D, S, mesh, omega, beta, g, fac)
            F = excitation_force(phi_rad, phi0, phi7, mesh, omega, rho)
            F_all[k, j] = F
    
    # ====== 7. RAO ======
    rao = np.zeros((Nw, Nb, 6), dtype=complex)
    M = np.zeros((6, 6)); np.fill_diagonal(M, body.mass)  # 简化
    M[3:6, 3:6] = body.inertia_matrix
    for k, omega in enumerate(omegas):
        for j, beta in enumerate(betas):
            rao[k, j] = solve_motion(M, A_all[k], B_all[k], C, F_all[k, j], omega)
    
    # ====== 8. HDB ======
    hdb = HydrodynamicDatabase(
        case_name=case.case_meta.case_name, mesh=mesh,
        frequencies=omegas, headings=betas,
        added_mass=A_all, radiation_damping=B_all,
        hydrostatic_stiffness=C, excitation_force=F_all, rao=rao
    )
    return hdb
```

### 9.2 Green 函数中场积分

```python
def green_mid_field(field_pts, source_pts, nu, g):
    """中场 (0.1 ≤ Rν ≤ 10) 自适应积分
    返回 G_free (不含 Rankine 项), shape (M, N) complex"""
    M, N = field_pts.shape[0], source_pts.shape[0]
    result = np.zeros((M, N), dtype=complex)
    
    for i in range(M):
        for j in range(N):
            x, y, z = field_pts[i]
            xi, eta, zeta = source_pts[j]
            R = sqrt((x-xi)**2 + (y-eta)**2)
            
            # 自适应 Gauss-Legendre on [0, ∞) 拆分
            I = adaptive_quadrature(lambda k: exp(k*(z+zeta)) * j0(k*R) / (k - nu),
                                     split_points=[0, 0.9*nu, nu, 1.1*nu, 4*nu, inf],
                                     tol=1e-8)
            
            # 加残数 (极点贡献)
            residue = 1j * pi * exp(nu*(z+zeta)) * j0(nu*R)
            
            result[i, j] = 2 * nu * (I + residue)
    
    return result
```

### 9.3 自适应 Gauss-Legendre

```python
@njit
def adaptive_quadrature(f, a, b, tol=1e-8, max_level=20, _level=0):
    """自适应 Gauss-Legendre 求积
    递归拆分子区间直到误差 < tol"""
    # 16-point Gauss-Legendre
    I1 = gauss_legendre_16(f, a, b)
    mid = 0.5 * (a + b)
    I2 = gauss_legendre_16(f, a, mid) + gauss_legendre_16(f, mid, b)
    
    if abs(I1 - I2) < tol or _level >= max_level:
        return I2
    return (adaptive_quadrature(f, a, mid, tol, max_level, _level+1) +
            adaptive_quadrature(f, mid, b, tol, max_level, _level+1))
```

---

## 10. 单元测试设计

### 10.1 测试目录布局

```
tests/
├── unit/
│   ├── test_config.py
│   ├── test_geometry_reader.py
│   ├── test_panelize.py
│   ├── test_greens_infinite.py
│   ├── test_influence.py
│   ├── test_solver.py
│   ├── test_radiation.py
│   ├── test_diffraction.py
│   ├── test_hydrostatics.py
│   ├── test_rao.py
│   ├── test_airy.py
│   └── test_hdb_io.py
├── integration/
│   ├── test_pipeline_sphere.py
│   ├── test_pipeline_wigley.py
│   └── test_pipeline_symmetric.py
├── system/
│   ├── test_cli_solve.py
│   └── test_vibeflow_integration.py
└── benchmarks/
    ├── submerged_sphere/
    ├── wigley/
    └── s175_container/
```

### 10.2 代表性测试用例

```python
# tests/unit/test_greens_infinite.py

def test_green_self_influence_is_finite():
    """自影响点处 G 解析延拓 = Rankine 项"""
    greens = InfiniteDepthGreensFunction()
    p = np.array([[0, 0, -1.0]])
    params = GreenParams(omega=1.0, gravity=9.81, water_depth="infinite", nu=1.0/9.81)
    result = greens.evaluate(p, p, ..., ..., params)
    assert np.isfinite(result.G[0, 0])

def test_green_vs_nemoh_at_canonical_point():
    """对标 NEMOH 输出"""
    ref = np.load("tests/benchmarks/reference/nemoh_green_at_xyz.npz")
    greens = InfiniteDepthGreensFunction()
    result = greens.evaluate(ref["field"], ref["source"], ..., ..., ref["params"])
    np.testing.assert_allclose(result.G, ref["G"], rtol=1e-6)

def test_green_reciprocity():
    """G(x, ξ) = G(ξ, x)（互易性）"""
    greens = InfiniteDepthGreensFunction()
    result = greens.evaluate(field, source, ..., ...)
    result_T = greens.evaluate(source, field, ..., ...)
    np.testing.assert_allclose(result.G, result_T.G.T, rtol=1e-10)
```

```python
# tests/unit/test_radiation.py

def test_added_mass_symmetry_for_symmetric_body():
    """对称体附加质量矩阵对称性"""
    A, B = solve_radiation_and_extract(symm_sphere_mesh, ...)
    assert_close(A, A.T, rtol=1e-8)

def test_added_mass_diagonal_positive():
    """主对角附加质量 > 0"""
    assert (np.diag(A) > 0).all()
```

```python
# tests/integration/test_pipeline_sphere.py

def test_submerged_sphere_added_mass_omega_0():
    """低频极限下淹没半球 A33/(ρV) -> 0.5 (Hulme 1955)"""
    # 设置淹没半球
    case = build_submerged_sphere_case()
    hdb = frequency_domain_solve(case)
    A33_inf_omega = hdb.added_mass[0, 2, 2]   # 最低频
    rho = case.materials.fluid.density
    V = sphere_volume(case)
    assert abs(A33_inf_omega / (rho * V) - 0.5) < 0.01
```

---

## 11. 开放问题

### Q-01: 面板法可选高阶（一阶/二阶）面板

- 背景：常数面板可能需要更密网格；高阶面板精度更好但实现复杂
- 建议：MVP 仅常数面板；核心版视需求选择是否加入高阶

### Q-02: 多体面板矩阵是否必须独立 rookie_green 评估？

- 背景：不同体的相同位置评估可重用
- 建议：可，但MVP 只做单体

### Q-03: Numba 加速引入时机与策略

- 建议：先纯 Python 实现完整；通过 profiler 找出 top-3 热点后再插入 Numba @njit

### Q-04: 是否需要单独提供 GUI 工具查看 HDB？

- 建议：MVP/核心版不做，可由 ParaView/tec360/HDFView 替代

### Q-05:lid 面板（消除不规则频率）是否需要可视化？

- 建议：将 lid 面板输出 VTK，方便用户检查

### Q-06: 内存峰值评估

- 当前预估：N=10000，矩阵 complex128 = 10000² × 16 = 1.6 GB
- 建议：核心版加内存上限检查

---

## 附录 A：变更历史

| 版本 | 日期 | 变更说明 |
|------|------|----------|
| v0.1.0 | 2026-07-15 | 初稿编制 |