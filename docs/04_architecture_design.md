# 软件架构文档 (SAD)：PotFlow 水动力分析软件

| 项目编号 | POTFLOW-2026-001 |
|---------|------------------|
| 文档名称 | Software Architecture Document (SAD) |
| 文档版本 | v0.1.0 (草案) |
| 编制日期 | 2026-07-15 |
| 文档状态 | 评审中 |
| 阶段 | Phase 2 — 架构设计 |
| 上游文档 | 01_project_proposal.md, 02_user_requirements.md, 03_software_req_spec.md |

---

## 目录

1. [引言](#1-引言)
2. [架构原则与设计哲学](#2-架构原则与设计哲学)
3. [4+1 架构视图](#3-41-架构视图)
4. [模块分解与职责矩阵](#4-模块分解与职责矩阵)
5. [数据流与控制流](#5-数据流与控制流)
6. [关键架构决策 (ADR)](#6-关键架构决策-adr)
7. [技术选型说明](#7-技术选型说明)
8. [性能与扩展性策略](#8-性能与扩展性策略)
9. [安全与错误处理架构](#9-安全与错误处理架构)
10. [开放问题](#10-开放问题)

---

## 1. 引言

### 1.1 目的

本文档定义 PotFlow 的**整体软件架构**，回答：

- 软件由哪些高阶组件构成？它们的边界在哪里？
- 模块如何依赖、如何通信？
- 为什么这样设计（架构决策依据）？
- 是否满足性能、可维护性、可扩展性等非功能需求？

### 1.2 范围

涵盖 MVP、核心版、扩展版、工业版四个版本的总体架构演进路设，但以 MVP / 核心版实施为目标。

### 1.3 输入

- URD（用户需求） → 确定功能边界
- SRS（软件需求） → 确定模块与接口

---

## 2. 架构原则与设计哲学

### 2.1 核心原则

| 原则 | 说明 | 意图 |
|------|------|------|
| **分层隔离** | L0-L4 自底向上依赖，禁止反向 | 保护核心算法不受外界变化影响 |
| **单一数据源** | caseDict 是唯一输入来源 | 避免参数被多源修改 |
| **接口隔离** | 模块间通过显式数据类通信，不共享状态 | 便于替换与测试 |
| **可插拔替换** | Green 函数、求解器、波谱等支持运行时注入 | 支持研究与扩展 |
| **工程优于炫技** | 选稳定成熟的方案，而非最新的 | 可维护、易上手 |
| **对标国际一致** | 与 NEMOH/WAMIT 输入输出兼容 | 降低用户迁移成本 |
| **算不是配置** | 算法默认值由 caseDict 决定，避免硬编码 | 工程可复现 |

### 2.2 设计哲学

**"以案例为中心，而非以软件为中心"**

```
传统思路:
    用户学软件 → 配置软件 → 软件吐结果
PotFlow 思路:
    用户写 caseDict (描述物理/工程问题)
        → PotFlow 解释 caseDict
        → 生成求解器配置并执行
        → 结果回归 caseDict
```

这意味着：
- 同一个 caseDict 可被其他求解器（NEMOH/WAMIT）消费
- caseDict 中的物理描述与具体求解器解耦
- 用户不需要学"PotFlow 语法"，只需描述工程问题

### 2.3 编码与构建原则

| 主题 | 规则 |
|------|------|
| 语言规范 | Python 3.10+, PEP 8 + 类型注解（mypy） |
| 包管理 | PEP 517/518, `pyproject.toml` |
| 测试覆盖 | 行覆盖率 ≥ 80%, 核心模块（L1/L2）≥ 95% |
| 文档 | 模块级 docstring + 类型注解；复杂算法附数学公式注释 |
| 依赖最小化 | 核心模块不依赖 matplotlib/VTK（仅 io/plot 层依赖） |
| 兼容性 | Windows/Linux 一致行为，macOS 做到可运行 |

---

## 3. 4+1 架构视图

### 3.1 逻辑视图 (Logical View)

显示系统的功能组成与模块层次。

```
potflow/
├── L4 CLI 入口
│   └── potflow.cli (argparse 命令分发)
│
├── L3 Case 层 (案例流程编排)
│   ├── potflow.case.config       # CaseConfig dataclass
│   ├── potflow.case.validator     # caseDict 校验
│   ├── potflow.case.stage_gate    # 阶段门
│   └── potflow.case.pipeline      # 端到端流程编排
│
├── L2 Physics 层 (业务逻辑)
│   ├── potflow.physics.radiation
│   ├── potflow.physics.diffraction
│   ├── potflow.physics.hydrostatics
│   ├── potflow.physics.rao
│   ├── potflow.physics.drift (扩展)
│   ├── potflow.physics.timedomain (工业版)
│   └── potflow.waves
│       ├── potflow.waves.airy
│       ├── potflow.waves.spectrum   (扩展)
│       └── potflow.waves.forecast     (扩展)
│
├── L1 BEM Core 层 (数值核心)
│   ├── potflow.core.greens
│   │   ├── potflow.core.greens.base        # 抽象基类
│   │   ├── potflow.core.greens.infinite    # 无限水深
│   │   ├── potflow.core.greens.finite      # 有限水深 (扩展)
│   │   └── potflow.core.greens.decorators  # Numba 加速装饰器
│   ├── potflow.core.influence               # 影响系数矩阵
│   ├── potflow.core.solver                  # 复数线性求解
│   └── potflow.core.hdb                     # 水动力系数数据库类型
│
├── L0 Utilities 层 (基础设施)
│   ├── potflow.geom.reader    # STL/OBJ/STEP 读取
│   ├── potflow.geom.wetsurface # 湿表面提取
│   ├── potflow.mesh.generator  # 面板化
│   ├── potflow.mesh.quality
│   ├── potflow.mesh.symmetry  # 半模型对称
│   ├── potflow.io.hdb          # HDB HDF5
│   ├── potflow.io.vtk          # VTK 输出
│   ├── potflow.io.csv
│   ├── potflow.io.plot
│   └── potflow.errors
│
└── potflow.utils           # 数学/常数/后处理辅助
```

### 3.2 进程视图 (Process View)

```
[PotFlow Process]
    │
    ▼
┌─────────────────────────────────────────────┐
│  1. CLI 解析 (argparse)                     │
│  2. Case 加载 (validate, stage gate)         │
│  3. 前处理 (Geometry/Mesh)                  │
│       └→ 顺序执行                            │
│  4. 求解循环                                 │
│       for ω in frequencies:  (可并行 joblib) │
│           for β in headings:                 │
│               组装 → 求解 → 提取系数          │
│  5. RAO 求解                                 │
│  6. HDB 输出                                 │
│  7. 后处理 (plot/vtk)                        │
└─────────────────────────────────────────────┘
       │ @ 失败
       ▼
┌─────────────────────────────────────────────┐
│  Error Handler                               │
│  - 写入 0-caseDict/errors.entries           │
│  - 打印用户友好消息                          │
│  - 退出码非零                                │
└─────────────────────────────────────────────┘
```

**并发模型**（核心版）：

- MVP：单进程同步
- 核心版：`joblib.Parallel()` 并行频点
- 扩展版：`multiprocessing` 或 `mpi4py`
- 工业版：可选 cupy + GPU

### 3.3 开发视图 (Development View)

```
solver_demo/
├── docs/                  # 本系列文档
│   ├── 01..09 *.md
│
├── src/potflow/           # 主源代码包
│   ├── __init__.py
│   ├── cli/
│   ├── case/
│   ├── geom/
│   ├── mesh/
│   ├── core/
│   │   ├── greens/
│   │   ├── influence/
│   │   ├── solver/
│   │   └── hdb/
│   ├── physics/
│   │   ├── radiation.py
│   │   ├── diffraction.py
│   │   ├── hydrostatics.py
│   │   ├── rao.py
│   │   ├── drift.py
│   │   └── timedomain.py
│   ├── waves/
│   ├── io/
│   ├── errors/
│   └── utils/
│
├── tests/
│   ├── unit/
│   ├── integration/
│   ├── system/
│   └── benchmarks/
│
├── examples/              # 示例案例 (可执行)
│   ├── hemisphere/
│   ├── wigley/
│   └── s175/
│
├── scripts/
│   ├── nemoh_compare.py
│   └── install_hook.py
│
├── pyproject.toml
├── README.md
└── AGENTS.md             # AI/agent 项目规范
```

### 3.4 部署视图 (Physical View)

```
开发者本地机
├── 环仓 conda/venv -> Python 3.10
├── 安装: pip install -e .
└── 运行: potflow solve 0-caseDict/caseDict

CI 服务器
├── GitHub Actions matrix: Python 3.10/3.11/3.12 × Ubuntu/Windows
└── 安全扫描 / 文档构建

生产/工程使用
├── Linux 工作站 (多核 >=8, RAM >=32GB)
├── 大规模案例可选: 高性能节点 (RAM 256GB)
└── slurm 提交脚本 (未来)
```

### 3.5 场景视图 (Scenarios)

来自 URD 的 8 个用户场景映射到架构组件：

| 场景 | 主要流经模块 |
|------|---------------|
| US-01 船舶 RAO 计算 | M1 → M2 → M3 → M4 → M5 → M6 → M7/M8 → M10 → M14 → M17 |
| US-02 多体旁靠 | M3 (多 body) → M5 (12×12) → M10 |
| US-03 二阶漂移力 | M11 (扩展) |
| US-04 时域耦合 | M18 (工业版) |
| US-05 有限水深 | M4 (finite depth) |
| US-06 短期预报 | M12 (waves/spectrum) + M13 |
| US-07 VibeFlow 集成 | M1 (case) + CLI |
| US-08 算法替换实验 | M4 (插件接口) |

---

## 4. 模块分解与职责矩阵

### 4.1 模块依赖图

```
                 CLI (L4)
                   │
            ┌──────┴──────┐
            ▼             ▼
         Case (L3)    Errors (L0)
            │             ▲
            ▼             │
      Physics (L2) ──────┤
            │             │
       ┌────┴────┐        │
       ▼         ▼        │
   Waves (L2) Core (L1) ──┘
                 │
            ┌────┴────┐
            ▼         ▼
      Influence  Solver
            │
            ▼
        Greens
            │
   ┌────────┼────────┐
   ▼        ▼        ▼
 Utilities (L0)
   geom    mesh    io
```

**关键依赖规则**：
- L4 只依赖 L3
- L3 依赖 L2、L0
- L2 依赖 L1、L0
- L1 不依赖 L2（避免循环）
- L0 不依赖任何上层

### 4.2 职责矩阵 (RACI)

| 职责 | CLI | Case | Physics | Core | Utils |
|------|-----|------|---------|------|-------|
| 解析命令 | R | I | — | — | — |
| 校验 caseDict | I | R | I | — | — |
| 阶段门检查 | I | R | I | — | — |
| 几何读取 | — | I | — | — | R |
| 面板质量 | — | I | — | — | R |
| Green 函数 | — | — | I | R | — |
| 影响系数 | — | — | I | R | — |
| 线性求解 | — | — | I | R | — |
| 辐射/绕射 | — | I | R | I | — |
| RAO | — | I | R | — | — |
| HDB 读写 | — | I | I | R | — |
| 可视化 | — | I | I | — | R |

R=Responsible, A=Accountable, C=Consulted, I=Informed

### 4.3 公共数据契约

模块之间的数据通过 **immutable dataclasses** 传递（frozen=True），避免隐藏状态。

```python
@dataclass(frozen=True)
class Mesh:
    vertices: np.ndarray  # (N, 3)
    panels: np.ndarray   # (M, 3) 三角形索引 或 (M, 4) 四边形
    normals: np.ndarray  # (M, 3)
    centers: np.ndarray  # (M, 3)
    areas:   np.ndarray  # (M,)
    body_ids: np.ndarray # (M,) 多体时标识所属体

@dataclass(frozen=True)
class BodyKinematics:
    mass: np.ndarray             # (6, 6) 刚体质量矩阵
    cog: np.ndarray              # (3,)
    inertia: np.ndarray          # (6, 6) 绕重心惯量
    hydrostatic_stiffness: np.ndarray  # (6, 6)

@dataclass(frozen=True)
class FrequencyDomainResult:
    mesh: Mesh
    frequencies: np.ndarray
    headings: np.ndarray
    added_mass: np.ndarray       # (Nw, 6, 6) [扩展: (Nw, 6Nb, 6Nb)]
    damping: np.ndarray
    excitation: np.ndarray       # (Nw, Nb, 6) complex
    rao: np.ndarray              # (Nw, Nb, 6) complex
    drift_force: Optional[np.ndarray]  # 扩展
```

---

## 5. 数据流与控制流

### 5.1 数据流图

```
[STL/STEP]      [caseDict]
    │              │
    ▼              ▼
 [geom.reader]  [case.parser]
    │              │
    └──────┬───────┘
           ▼
      [mesh.generator]  → PanelMesh
           │
           ▼
    ┌──────────────────────────────────┐
    │   频域主循环（pipeline）          │
    │                                   │
    │  for ω:                           │
    │     greens → influence → solver   │
    │     → radiation → added mass      │
    │     → diffraction → excitation    │
    └──────────────────────────────────┘
           │
           ▼
     [physics.rao]  → RAO 矩阵
           │
           ├──> [io.hdb]    -> hdb.h5
           ├──> [io.csv]    -> rao.csv
           ├──> [io.vtk]    -> wave.vtk
           └──> [io.plot]   -> rao.png
           │
           ▼
       [caseDict.errors] (optional, only on failure)
```

### 5.2 控制流（时序）

```
CLI          Pipeline         Greens      Influence    Solver      Post
 │  solve      │                 │            │          │           │
 ├────parse───>                 │            │          │           │
 │             │                 │            │          │           │
 │             load case         │            │          │           │
 │             stage_gate        │            │          │           │
 │             load mesh         │            │          │           │
 │             ─────────────────  │           │          │           │
 │             for ω in ω_list:   │            │          │           │
 │                 ───────────────>            │          │           │
 │                 evaluate()                  │          │           │
 │                                  ──────────assemble─>  │           │
 │                                                        solve       │
 │                                             <─────phi_rad────────>│
 │                 extract A, B                              │        │
 │                 for β in β_list:                          │        │
 │                     phi_0 -> diffraction solve            │        │
 │                     extract F                              │        │
 │                 ───────────────────────────────────────────        │
 │             solve RAO                                                │
 │             write HDB / plots ─────────────────────────────────────>│
 │  <────done──                                                       │
```

---

## 6. 关键架构决策 (ADR)

### ADR-01: 主语言采用 Python，核心模块用 Numba/Cython 加速

**状态**：已接受
**背景**：
- 团队规模小，需要快速迭代
- Python 科学栈 NumPy/SciPy 成熟，线性代数已通过 LAPACK 加速
- Green 函数与影响系数是性能热点

**决策**：主语言 Python 3.10+，热点函数用 Numba JIT（避免编译复杂度）。如 Numba 不达性能要求，再用 Cython 或 C 扩展。

**后果**：
- ✅ 开发效率高
- ✅ NumPy 向量化可获得接近 C 的性能
- ⚠️ 需小心 Numba 的 nopython mode 约束

### ADR-02: 采用分层架构 + 显式数据契约，不用大框架（OECDIOC')

**状态**：已接受
**决策**：不引入 Spring/Django 式重型框架，纯分层 + dataclass + ABC 抽象。每个模块独立可测。

### ADR-03: caseDict 是唯一参数输入源

**状态**：已接受
**决策**：禁止任何模块从环境变量、硬编码默认、配置文件之外读取业务参数。仅运行时调试参数可 CLI 覆盖。

### ADR-04: 所有模块间通信使用不可变 dataclass

**状态**：已接受
**决策**：所有 cross-module 数据用 `@dataclass(frozen=True)`，避免状态被意外修改。

### ADR-05: Green 函数采用策略模式（可替换）

**状态**：已接受
```python
class GreenFunctionBase(ABC):
    @abstractmethod
    def evaluate(self, ...): ...

class InfiniteDepthGF(GreenFunctionBase): ...
class FiniteDepthGF(GreenFunctionBase): ...
class HexahedralGF(GreenFunctionBase): ...   # 用户自定义

greens = GreenFunctionRegistry.from_case(case_config)
```

### ADR-06: 频域 MVP 不引入并行；核心版用 joblib 并行频点

**状态**：已接受
**依据**：MVP 阶段优先验证正确性；核心版在单机 8 核上可获得 ~6× 加速。

### ADR-07: HDB 输出 HDF5，外加转换器适配 WAMIT `.out`

**状态**：已接受
**依据**：HDF5 适合大矩阵、支持切片读取、Python 生态成熟。WAMIT `.out` 作为附加导出。

### ADR-08: MVP 不引入 GPU；工业版评估 cupy

**状态**：已接受
**依据**：GPU 引入增加依赖与部署成本，MVP 1000 面板规模不需要。

### ADR-09: 测试驱动开发，核心模块先写测试

**状态**：已接受
**依据**：势流 BEM 的对错很隐蔽（错误也许能跑出结果但数值不对），只有数值对标测试能发现。

### ADR-10: 错误登记统一写入 caseDict.errors.entries

**状态**：已接受
**依据**：便于与 VibeFlow 集成；生产案例中错误可追溯。

---

## 7. 技术选型说明

### 7.1 核心依赖

| 组件 | 技术 | 版本 | 用途 | 风险 |
|------|------|------|------|------|
| 运行时 | Python | >= 3.10 | 主语言 | 低 |
| 数值 | NumPy | >= 1.24 | 数组运算 | 低 |
| 线性代数 | SciPy | >= 1.10 | LAPACK/特殊函数 | 低 |
| 加速 | Numba | >= 0.57 | JIT 加速热点 | 中（nopython 约束） |
| 文件 I/O | h5py | >= 3.8 | HDF5 | 低 |
| 可视化 | matplotlib | >= 3.7 | PNG 曲线 | 低 |
| 数据处理 | pandas | >= 2.0 | CSV 输出 | 低 |
| 三维可视化 | vtk (可选) | >= 9.2 | 自由面/面板 VTK | 低 |
| 测试 | pytest | >= 7.4 | 单测 + 集成 | 低 |
| 类型检查 | mypy | >= 1.4 | 静态检查 | 低 |
| 格式化 | black, isort | latest | 代码风格 | 低 |
| Linting | ruff | latest | 风格 + 错误 | 低 |
| 文档 | mkdocs (后期) | latest | 文档站点 | 低 |

### 7.2 可选加速

| 技术 | 何时引入 | 用途 |
|------|----------|------|
| Cython | 核心版（如 Numba 不足） | Green 函数 |
| Oct faulty / mpi4py | 扩展版 | 多节点频点并行 |
| cupy / PyTorch | 工业版 | GPU 矩阵求解 |
| Numba parallel=True | 核心版 | 影响系数循环并行 |

### 7.3 依赖隔离原则

- `pyproject.toml` 的 `dependencies`：仅含必备项（NumPy/SciPy/h5py/matplotlib）
- `options.extras_require`：
  - `accelerated`: Numba
  - `vtk`: vtk
  - `dev`: pytest/mypy/black/ruff

---

## 8. 性能与扩展性策略

### 8.1 性能预算

来自 SRS §5.1：

| 规模 | 串行 | 并行 8 核 | 内存 |
|------|------|-----------|------|
| 1000 面板 / 20 频 / 5 向 | 60 min | 10 min (MVP 基线) | 0.4 GB |
| 5000 面板 / 20 频 / 5 向 | — | 60 min (核心版) | 2 GB |
| 10000 面板 / 50 频 / 5 向 | — | 6 h (扩展版) | 8 GB |
| 50000 面板 | — | *FMM/H-matrix* | ~50 GB |

### 8.2 优化路径

| 优化 | 模块 | 收益 | 阶段 |
|------|------|------|------|
| NumPy 向量化 | 所有 | 5-10× | MVP |
| Numba JIT (`@njit`) | M4 绿G函数、M5 影响系数 | 10-50× | MVP |
| 远场近似 | M5 | 3-5× | MVP |
| 并行频点 | Pipeline | ~6× (8核) | 核心版 |
| Numba parallel | 影响 / Green | 另 2-4× | 核心版 |
| 矩阵对称性 (对称体) | M5 | 8× 内存/4× 时间 | 核心版 |
| FMM / H-matrix | M5 扩展 | 对 N>10k 可解 | 工业版 |
| GPU | M6 | 数十× | 工业版 |

### 8.3 扩展性策略

**水平扩展（频点并行）**：天然可并行，核心版实现。

**垂直扩展（多体）**：12×12 矩阵，约 2× 计算量。

**插件扩展**：
- Green 函数（策略模式）：`GreenFunctionRegistry`
- 波谱（注册装饰器）：`@waves.spectrum_register("jonswap")`
- 输出格式（基础类）：`OutputWriterBase`

---

## 9. 安全与错误处理架构

### 9.1 错误分类与处理层

```
┌────────────────────────────────────────────┐
│ CLI 入口（顶层 try/except）                │
│  - 捕获所有，输出友好消息                  │
│  - 退出码体现错误类别                      │
└─────────────┬──────────────────────────────┘
              │
              ▼
┌────────────────────────────────────────────┐
│ Pipeline 编排层（每步骤 try/except）      │
│  - 分类错误位置（前处理/求解/后处理）       │
│  - 写入 errors.entries                     │
│  - 决定是否终止                            │
└─────────────┬──────────────────────────────┘
              │
              ▼
┌────────────────────────────────────────────┐
│ 模块层（业务级异常）                       │
│  - CaseConfigError, GeometryError,         │
│    MeshError, SolverDivergenceError,                                                                       │
└────────────────────────────────────────────┘
```

### 9.2 安全架构

| 威胁 | 缓解措施 |
|------|----------|
| STL 文件损坏导致崩溃 | reader 异常捕获，转换为 GeometryError |
| HDF5 文件被注入恶意数据 | 仅读自有 schema；拒绝未知字段 |
| 内存耗尽 | 在影响系数矩阵组装前根据 N 估算内存上限并预警 |
| 数值错误（NaN/Inf） | 求解后扫描，traceback 至 ω/β 标记 |
| 日志泄露敏感路径 | 日志中不打印全路径；不向外部上传 |

### 9.3 可观测性

- 所有求解步骤打印可读日志（INFO 级别）
- DEBUG 级别可输出矩阵条件数、内存占用、Green 函数评估次数
- `--verbose` 标志开启实时进度
- 失败时自动保留日志到 `C-run/<case>/solver.log`

---

## 10. 开放问题

### Q-01: 是否引入 plugin 发现机制？

- 背景：Green 函数/波谱作为插件，是否支持 `entry_points` 自动发现？
- 建议：MVP 用硬编码注册表；核心版后用 `importlib.metadata` entry_points

### Q-02: 日志框架选 logging 还是 loguru？

- 建议：标准库 `logging` + JSON formatter，避免外部依赖

### Q-03: 是否提供 Python 脚本化 task runner？

- 背景：用户场景 US-07 的批算需要脚本化
- 建议：Python API 即可，不引入额外任务框架

### Q-04: 是否实现按存在体面板子集只算必要的矩阵？

- 背景：对称体可用半模型；多体中只需算某些 cross 项
- 建议：核心版实现对称体；多体全算

### Q-05: HDB 文件的版本兼容策略

- 背景：HDB 结构会演进（二阶力、有限水深等字段）
- 建议：在 HDB 中存 schema 版本，读取时校验并自动升级

---

## 附录 A：变更历史

| 版本 | 日期 | 变更说明 |
|------|------|----------|
| v0.1.0 | 2026-07-15 | 初稿编制 |