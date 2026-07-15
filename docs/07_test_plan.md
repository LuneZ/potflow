# 验证与确认计划 (V&V Plan)：PotFlow 水动力分析软件

| 项目编号 | POTFLOW-2026-001 |
|---------|------------------|
| 文档名称 | Verification & Validation Plan (V&V Plan) |
| 文档版本 | v0.1.0 (草案) |
| 编制日期 | 2026-07-15 |
| 文档状态 | 评审中 |
| 阶段 | Phase 2 — V&V 计划 |
| 上游文档 | 01..06 系列文档 |

---

## 目录

1. [引言](#1-引言)
2. [验证与确认策略](#2-验证与确认策略)
3. [测试级别](#3-测试级别)
4. [测试用例矩阵](#4-测试用例矩阵)
5. [基准案例与对标](#5-基准案例与对标)
6. [性能基线测试](#6-性能基线测试)
7. [回归测试策略](#7-回归测试策略)
8. [验收准则](#8-验收准则)
9. [CI/CD 流水线](#9-cicd-流水线)
10. [V&V 执行与报告](#10-vv-执行与报告)

---

## 1. 引言

### 1.1 目的

本文档规定 PotFlow 的验证与确认流程，回答：

- 软件各阶段如何确认"做对了东西"？（Validation）
- 软件各模块如何验证"东西做对了"？（Verification）
- 单元/集成/系统/验收测试如何组织？
- 精度对标基准是什么？谁说了算？
- 发布前的 KPI 是什么？

### 1.2 V&V 与软件生命周期的关系

```
需求 (Phase1) ─→ 验证:
                     └── Requirement Review
设计 (Phase2) ─→ 验证:
                     └── Design Review, IV&V review (本文档)
编码 (Phase3) ─→ 验证: 单元测试 + 集成测试 + 静态检查
                 确认: 系统测试 + 基准对标 + 用户场景
发布 (Phase4) ─→ 验收测试 (UAT)
维护 (Post)    ─→ 回归测试
```

### 1.3 术语

- **Verification**：Did we build the system right? — 文档/代码符合规格
- **Validation**：Did we build the right system? — 输出符合用户期望
- **Benchmark**：用解析解/实验/参考软件确认精度
- **Regression**：代码改动后保证未破坏既有功能

---

## 2. 验证与确认策略

### 2.1 验证策略 (Verification)

| 验证手段 | 目的 | 阶段 |
|----------|------|------|
| **文档评审** | 文档间一致性、完整性 | Phase 0-2 |
| **静态分析** | 类型错误、未定义变量、圈复杂度 | Phase 3+ |
| **单元测试** | 每个函数独立正确 | Phase 3+ |
| **集成测试** | 模块间数据流与契约正确 | Phase 3+ |
| **数值一致性检查** | 对称性、能量守恒、互易性 | Phase 3+ |

### 2.2 确认策略 (Validation)

| 确认手段 | 目的 | 阶段 |
|----------|------|------|
| **系统测试** | 端到端案例行为正确 | Phase 3+ |
| **基准对标** | 与解析解/实验/NEMOH/WAMIT 结果一致 | Phase 3+ |
| **性能基线** | 求解时间在预算内 | Phase 3+ |
| **用户场景测试** | URD §3 的 8 个 US 场景可执行 | Phase 3+ |
| **验收测试 (UAT)** | 用户/客户签字确认 | Phase 5 |

### 2.3 V&V 成语 (原则)

1. **Test early, test often**：每个 commit 触发 CI
2. **Boundary before center**：边界用例优先于常规用例
3. **Symmetry is free**：对称/守恒/互易性检查零成本
4. **Compare to references**：每条新功能必须有对标数据
5. **Never trust isolated runs**：数值结果确认需二独立实现

---

## 3. 测试级别

### 3.1 单元测试 (Unit Test)

**粒度**：单个函数 / 单个类
**速度**：< 1 ms/例，全量 < 30 s
**覆盖率**：核心模块 ≥ 95%，其他 ≥ 80%
**工具**：pytest + pytest-cov + pytest-xdist（并行）
**位置**：`tests/unit/`

### 3.2 集成测试 (Integration Test)

**粒度**：模块间接口 + 数据流
**速度**：< 10 s/例
**位置**：`tests/integration/`
**特点**：使用真实数据但限制规模

### 3.3 系统测试 (System Test)

**粒度**：完整案例的端到端 CLI 运行
**速度**：分钟级
**位置**：`tests/system/`
**覆盖**：URD 全部 8 个用户场景

### 3.4 基准测试 (Benchmark Test)

**位置**：`tests/benchmarks/`
**特点**：与外部参考数据对标；执行时间较长（分钟-小时）
**策略**：CI nightly 跑一个代表性子集；release 前全量跑

### 3.5 性能基线测试 (Performance Test)

**位置**：`tests/performance/`
**方法**：固定规模 + 测量 wall-clock 时间、峰值内存
**比较**：每次 PR 与 main baseline 比较，回归 > 10% 失败

### 3.6 回归测试

完全靠 CI 复用全部已有测试，保证新提交不带回归。

---

## 4. 测试用例矩阵

### 4.1 单元测试矩阵

| ID | 测试目标 | 测试断言 | 模块 |
|----|----------|----------|------|
| UT-CFG-01 | `Case.from_file` 正常加载 | 字段值正确 | case |
| UT-CFG-02 | `Case.from_file` 缺失必填字段 | 抛 `CaseConfigError`，字段路径正确 | case |
| UT-CFG-03 | `Case.from_file` 数值越界 | 抛 `CaseConfigError`，给出错误范围 | case |
| UT-CFG-04 | `validate_stage` 阶段门 | 阶段未通过时返回 issues | case |
| UT-GEO-01 | `read_stl` 读取 ASCII STL | 顶点/面索引正确 | geom |
| UT-GEO-02 | `read_stl` 读取 Binary STL | 同上 | geom |
| UT-GEO-03 | `read_stl` 非法文件 | 抛 `GeometryError` | geom |
| UT-GEO-04 | `read_obj` 简单立方体 | 顶点/面索引正确 | geom |
| UT-WET-01 | `extract_wet_surface` 完整几何 | 上面被裁去 | geom |
| UT-WET-02 | `extract_wet_surface` 半球形 | 仅下方保留 | geom |
| UT-PAN-01 | `panelize` 法向一致 | 所有法向 · 外向向量 > 0 | mesh |
| UT-PAN-02 | `panelize` 法向反向输入 | 自动翻转 | mesh |
| UT-PAN-03 | `panelize` 零面积三角 | 检测并报错 | mesh |
| UT-QUA-01 | `check_mesh` 良好网格 | 报告无 warning | mesh |
| UT-QUA-02 | `check_mesh` 长宽比过大 | 报警 | mesh |
| UT-GRN-01 | `greens.infinite` 自影响 | `G(x,x)` 有限值 | core.greens |
| UT-GRN-02 | `greens.infinite` 互易性 | `G(x,y) = G(y,x)` | core.greens |
| UT-GRN-03 | `greens.infinite` 分区一致性 | 在域边界 $R\nu=0.1, 10$ 处 $G$ 连续 | core.greens |
| UT-GRN-04 | `greens.infinite` 对标 NEMOH | `rtol < 1e-6` | core.greens |
| UT-GRN-05 | `greens.infinite` 远场渐进 | $R\nu = 100$ 时 Kelvin 波系 | core.greens |
| UT-INF-01 | `hess_smith_S_self` 正方形面板 | 与解析公式误差 < 1e-8 | core.influence |
| UT-INF-02 | `hess_smith_S_self` 三角形面板 | 同上 | core.influence |
| UT-INF-03 | `influence_matrix` 对角项 | 与解析公式相比 | core.influence |
| UT-INF-04 | `influence_matrix` 对称体 | $S_{ij} = S_{ji}$ 误差 < 1e-10 | core.influence |
| UT-INF-05 | `influence_matrix` 远场近似 | 与精确积分误差 < 1% | core.influence |
| UT-SLV-01 | `factorize` 良好矩阵 | 不抛异常 | core.solver |
| UT-SLV-02 | `factorize` 奇异矩阵 | 抛 `SolverDivergenceError` | core.solver |
| UT-SLV-03 | `solve_many` 多 RHS | 与一次解一致 | core.solver |
| UT-RAD-01 | `rigid_body_velocity` surge 模态 | $\mathbf{n} \cdot (1,0,0)$ | physics.radiation |
| UT-RAD-02 | `rigid_body_velocity` pitch 模态 | $\mathbf{n} \cdot (-(z-z_G), 0, (x-x_G))$ | physics.radiation |
| UT-RAD-03 | `solve_radiation` 对称体 | $A_{ij} = A_{ji}$ | physics.radiation |
| UT-RAD-04 | `added_mass_damping` 复数虚实分割 | $A$ 为实部正定 | physics.radiation |
| UT-DIF-01 | `airy_wave_potential` 深水 | 与解析式数值一致 | physics.diffraction |
| UT-DIF-02 | `airy_wave_potential` 有限水深 | 与解析式一致 | physics.diffraction |
| UT-DIF-03 | `solve_diffraction` 对称浪向 | 满足镜像对称性 | physics.diffraction |
| UT-HYD-01 | `hydrostatic_stiffness` 箱形浮体 | $C_{33} = \rho g A_{wp}$ 解析值 | physics.hydrostatics |
| UT-HYD-02 | `hydrostatic_stiffness` 球形 | $C_{33}$ 与已知公式一致 | physics.hydrostatics |
| UT-RAO-01 | `solve_motion` 单自由度 RAO | 与单自由度解析解一致 | physics.rao |
| UT-RAO-02 | `solve_motion` 共振峰 | 在固有频率处幅值显著 | physics.rao |
| UT-WAV-01 | `airy_wave_potential` 波长 | 与 $L = 2\pi/k$ 一致 | waves |
| UT-HDB-01 | `write_hdb` 然后 `read_hdb` | 字段值完整一致 | io.hdb |
| UT-HDB-02 | `write_hdb` 旧 schema 读取 | 向后兼容不报错 | io.hdb |
| UT-CSV-01 | `write_rao_csv` 字段顺序 | 表头匹配 § 7 | io.csv |
| UT-ERR-01 | 错误登记格式 | `ErrorEntry` 全字段 | errors |

### 4.2 集成测试矩阵

| ID | 测试目标 |
|----|----------|
| IT-PPL-01 | 频域 pipeline 完整执行（小尺寸案例） |
| IT-PPL-02 | Half-body symmetry: 自动镜像 mesh + 求解 |
| IT-PPL-03 | 多体 12 DOF 求解完整链路 (扩展) |
| IT-PPL-04 | 有限水深完整链路 (扩展) |
| IT-IO-01 | 求解 → HDB 输出 → inspect 命令读取 |
| IT-IO-02 | 求解 → CSV → pandas 读取并绘图 |
| IT-ERR-01 | caseDict 阶段门失败的错误链路 |
| IT-DRF-01 | 二阶力求解（扩展） |

### 4.3 系统测试矩阵

| ID | 对应 US | 描述 |
|----|---------|------|
| ST-US01 | US-01 | 船舶 RAO 计算（Wigley） |
| ST-US02 | US-02 | 多体旁靠（双浮体）(扩展) |
| ST-US03 | US-03 | 二阶慢漂力（半球）(扩展) |
| ST-US04 | US-04 | 时域耦合（工业版） |
| ST-US05 | US-05 | 有限水深（扩展） |
| ST-US06 | US-06 | 短期预报（JONSWAP）（扩展） |
| ST-US07 | US-07 | VibeFlow 集成：CLI 端到端 |
| ST-US08 | US-08 | 插件式 Green 函数注入 |

### 4.4 性能测试矩阵

| ID | 规模 | 期望时间 | 内存 |
|----|------|----------|------|
| PERF-01 | 1000 面板, 20 频, 5 向 | < 10 min, 8 核 | < 1 GB |
| PERF-02 | 5000 面板, 20 频, 5 向 | < 60 min, 8 核 | < 4 GB |
| PERF-03 | 10000 面板, 10 频, 5 向 | < 30 min, 8 核 | < 8 GB |

---

## 5. 基准案例与对标

### 5.1 基准案例目录

```
tests/benchmarks/
├── 01_submerged_sphere/      # MVP 必须通过对标
├── 02_wigley_hull/             # MVP 必须通过对标
├── 03_s175_container/         # 核心
├── 04_issc_tlp/               # 扩展 (二阶力)
├── 05_multi_body_side_by_side/# 扩展 (多体)
├── 06_finite_depth_wigley/    # 扩展 (有限水深)
├── 07_drift_hemisphere/        # 扩展 (漂移力)
└── 08_jonswap_forecast/       # 扩展 (波谱)
```

每个基准案例目录包含：

```
tests/benchmarks/02_wigley_hull/
├── reference_data/
│   ├── nemoh_rao.csv          # NEMOH 求出的 RAO
│   ├── itt_pool_experiments.csv # ITTC 公开实验数据
│   └── README.md              # 数据来源与采购说明
├── potflow_case/
│   ├── 0-caseDict/caseDict
│   ├── A-geo/wet_surface.stl
│   └── ...
├── compare.py
└── README.md
```

### 5.2 基准精度阈值

| 案例 | 对标对象 | 关键量 | 通过阈值 |
|------|---------|--------|---------|
| 01 淹没半球 | Hulme 1955 解析 | $A_{33}$ | **相对误差 < 1%** |
| 02 Wigley | NEMOH, ITTC 实验 | 全 6DOF RAO 幅值 | **NEMOH 偏差 < 2%**；实验 < 10% |
| 03 S175 | ITTC 实验 | Heave/Pitch RAO | < 10% 在共振峰附近；< 5% 其他 |
| 04 ISSC TLP | WAMIT 文献 | QTF 对角项 | < 5% |
| 05 双浮体旁靠 | WAMIT multi-body | $A_{ij}^{12×12}$ | < 5% |
| 06 有限水深 Wigley | NEMOH finite | 6DOF RAO | < 2% |
| 07 半球漂移力 | WAMIT 二阶 | 平均漂移力 | < 5% 关键浪向 |
| 08 JONSWAP | 解析 / AQWA | 显著幅值 | < 5% |

### 5.3 对标流程

`benchmarks/<case>/compare.py`：

```python
def test_wigley_vs_nemoh():
    potflow_result = run_potflow("potflow_case/0-caseDict/caseDict")
    nemoh_ref = load_nemoh_csv("reference_data/nemoh_rao.csv")
    
    for dof in range(6):
        for beta in headings:
            # 在相同 (ω, β, dof) 比较幅值
            a = potflow_result["rao"][omega, beta, dof]
            b = nemoh_ref.interp(omega, beta, dof)
            rel_err = abs(a - b) / max(abs(b), 1e-12)
            assert rel_err < 0.02, f"DOF {dof+1}, ω={omega}, β={beta}: " \
                                   f"PotFlow={a}, NEMOH={b}, err={rel_err:.3f}"
```

### 5.4 对标数据准备原则

- 来源公开（论文、ITTC、GitHub）
- 在 repositiory 中只提交数据小文件（< 10MB）
- 大数据保留 URL，CI 在 sandbox 中下载
- 完整数据集的 license 在 `reference_data/README.md` 注明

---

## 6. 性能基线测试

### 6.1 基线机器

- **官方基线**：CI Linux runner (8 vCPU, 32 GB RAM)
- **本地基准**：开发者机器记录滚动历史，但不作硬性约束

### 6.2 基线案例

来自 PERF-01/02/03，全量执行。

### 6.3 性能告警

CI 中：
- 主线每 PR 跑 PERF-01
- NIGHTLY 跑 PERF-02/03
- 与 `tests/performance/baseline.json` 比对
  - 回归 > 10% 失败
  - 回归 > 5% 警告
  - 提升 > 5% 自动刷新基线（需 PR review）

### 6.4 内存与时间记录

每次性能测试输出 `tests/performance/<run-id>.json`：

```json
{
  "case_id": "PERF-01",
  "commit": "abc1234",
  "platform": "linux-8cpu",
  "wall_time_sec": 432.5,
  "peak_memory_mb": 580,
  "phase_breakdown": {
    "mesh_time": 2.1,
    "greens_total": 120.3,
    "influence_total": 200.5,
    "solve_total": 100,
    "io_total": 9.6
  },
  "n_panels": 1000,
  "n_frequencies": 20,
  "n_headings": 5,
  "schema_version": "1.0"
}
```

---

## 7. 回归测试策略

### 7.1 全量回归

每次 push 或 PR 自动执行：
- 全部单元测试
- 全部集成测试
- 系统测试核心子集（ST-US01, US07）
- 基准 01 (submerged sphere)
- 性能 PERF-01

### 7.2 Nightly 全量

每天半夜自动执行：
- 全部系统测试
- 全部基准测试
- 性能 PERF-02 / 03
- 内存 leak 检查（tracemalloc）

### 7.3 Release 前全量

每个 minor/major 发布前：
- 全部测试 + 全部基准
- 手工 UAT (用户验收测试)
- 2 位 reviewer 复核

### 7.4 缓存策略

- pytest cache 失败用例先重跑
- CI 缓存 `__pycache__`、pip wheels
- 基准参考数据在 CI 缓存中保留

---

## 8. 验收准则

### 8.1 MVP 发布验收（gate 1）

通过以下所有条件才发布 MVP：

| 验收项 | 准则 |
|--------|------|
| **单测覆盖率** | 核心模块 ≥ 95%，整体 ≥ 80% |
| **静态分析** | mypy 0 error，ruff 0 warning |
| **CT-01 through 50 单测** | 全部通过 |
| **IT-PPL-01 integration 测试** | 通过 |
| **基准 01 淹没半球** | $A_{33}$ vs Hulme 偏差 < 1% |
| **基准 02 wigley** | RAO vs NEMOH 偏差 < 2% |
| **PERF-01** | 1000 面板 < 10 min |
| **URD US-01** | 端到端可执行 |
| **文档** | 立项/需求/架构/详细/接口/V&V 六份齐全 |
| **README** | 可按说明完整复现一次案例 |

### 8.2 核心版发布验收 (gate 2)

通过以下所有条件：

| 验收项 | 准则 |
|--------|------|
| MVP 验收项 | 仍通过 |
| 对标 NEMOH 多个案例 | 全部偏差 < 2% |
| ST-US01-US07 | 全部通过 |
| 基准 01-03 | 全部通过 |
| PERF-01/02 | 全部通过 |
| CLI 所有子命令文档完整 | 见 §2 |
| 不规则频率消除 | 启用后消除振荡（图形检查） |
| WAMIT `.out` 导出 | OrcaFlex 可读入 |

### 8.3 扩展版发布验收 (gate 3)

| 验收项 | 准则 |
|--------|------|
| 核心版验收项 | 仍通过 |
| 基准 04-08 | 全部通过 |
| 多体 12DOF | 基准 05 通过 |
| 有限水深基准 06 | 通过 |
| 二阶力基准 07 | 通过 |
| 短期预报基准 08 | 通过 |
| PERF-03 | 通过 |

### 8.4 工业版发布验收 (gate 4)

| 验收项 | 准则 |
|--------|------|
| 扩展版验收项 | 仍通过 |
| 时域、系泊耦合 | US-04 通过 |
| 全部 8 个用户场景 | 全部通过 |
| 文档：用户手册 + 安装指南 + API 文档 | 齐全 |

---

## 9. CI/CD 流水线

### 9.1 工具选择

- **CI**：GitHub Actions（开源友好）
- **Codacy/SonarCloud**：静态分析
- **Codecov**：覆盖率
- **readthedocs/MkDocs**：文档站点

### 9.2 流水线设计

```yaml
# .github/workflows/ci.yml (概要)

on: [push, pull_request]

jobs:
  lint:
    runs-on: ubuntu-latest
    steps: [ruff, black --check, isort --check, mypy]

  unit-tests:
    strategy:
      matrix:
        os: [ubuntu-latest, windows-latest]
        python: ["3.10", "3.11", "3.12"]
    runs-on: ${{ matrix.os }}
    steps:
      - pip install -e ".[dev,accelerated]"
      - pytest tests/unit --cov=potflow --cov-report=xml
      - codecov upload

  integration:
    runs-on: ubuntu-latest
    steps:
      - pytest tests/integration -n auto

  system-core:
    runs-on: ubuntu-latest
    steps:
      - pytest tests/system/test_us01.py tests/system/test_us07.py

  benchmark-mvp:
    runs-on: ubuntu-latest
    steps:
      - pytest tests/benchmarks/01_submerged_sphere tests/benchmarks/02_wigley_hull -v

  performance:
    runs-on: ubuntu-latest
    steps:
      - pytest tests/performance/test_perf01.py
      - compare to baseline.json

  docs:
    runs-on: ubuntu-latest
    steps:
      - mkdocs build --strict

  nightly:
    if: github.event.schedule == '0 0 * * *'
    runs-on: ubuntu-latest
    steps:
      - pytest tests/ --benchmark
```

### 9.3 必过门 (Required Checks)

PR 合并需通过：
- lint
- unit-tests (全平台)
- integration
- system-core
- benchmark-mvp
- performance
- docs

---

## 10. V&V 执行与报告

### 10.1 执行频率

| 阶段 | 频率 |
|------|------|
| 开发中 | 开发者本地TDD，每次保存改单测 |
| 提交前 | `pytest tests/ -x --ff` |
| PR | CI 全量单元+集成+小型基准 |
| Main 推送 | CI + nightly 排队 |
| 发布前 | 全量 + 性能基线 + UAT |

### 10.2 缺陷跟踪

- 缺陷记录到 issue tracker（GitHub Issues）
- 严重度分级：
  - **P0 Blocker**：核心功能崩溃，阻止发布
  - **P1 Critical**：核心功能结果错误，1 周内修复
  - **P2 Major**：非核心功能错误或精度不达标
  - **P3 Minor**：次要 / 拼写 / 文档
- Release 模板要求明确 P0/P1 处理状态

### 10.3 V&V 报告模板

每次 release 附 `docs/release_notes/v1.0.0_vv_report.md`：

```
# v1.0.0 V&V Report

## 测试执行摘要
- 单元测试：245 / 245 PASSED  (覆盖率 95%)
- 集成测试：12 / 12 PASSED
- 系统测试：US-01, US-07 PASSED
- 基准对标：
  - submerged_sphere: PASS (A33 偏差 0.3%)
  - wigley: PASS (RAO 偏差 1.8%)
- 性能基线：
  - PERF-01: 8 min (limit 10) PASS

## 已知缺陷
- P2: ST-US06 短期预报在 ω→0 附近非平滑（已知，下版修）

## 签字
- V&V 负责人：______
- 开发负责人：______
- 发布批准人：______
```

### 10.4 发布前 checklist

- [ ] 所有 required CI 绿
- [ ] Nightly 至少 3 次绿
- [ ] V&V 报告完成
- [ ] Hidden Bugs 检查未发现 P0/P1
- [ ] 用户手册与 API 文档更新
- [ ] Release Notes 撰写
- [ ] Tag v1.0.0 并推 release

---

## 附录 A：基准案例数据清单

### A.1 公开数据集

| 名称 | 来源 | License | 提交重大小 |
|------|------|---------|-----------|
| Submerged sphere 解析解 | Hulme 1955 / 自己生成 | Public | 小（CSV） |
| Wigley hull RAO (NEMOH) | NEMOH GitHub examples | CeCILL-B | 小 |
| Wigley hull 实验 | ITTC 推荐程序 | Public | 小 |
| S175 container experiment | ITTC benchmark | Public | 中 |
| ISSC TLP QTF | 文献 | Public | 小 |
| JONSWAP wave spectrum | 解析公式自己生成 | Public | 小 |

### A.2 自生成基准

由独立 Python 脚本计算并保存为 CSV 的小型 reference data：

```
scripts/generate_reference/
├── hulme_sphere.py
├── airy_wave_analytic.py
└── box_hydrostatics.py
```

## 附录 B：变更历史

| 版本 | 日期 | 变更说明 |
|------|------|----------|
| v0.1.0 | 2026-07-15 | 初稿编制 |