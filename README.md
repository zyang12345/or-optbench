# or-optbench

组合优化基准评测台：用同一套可复现的实验流程，对比**构造启发式 / 自研元启发式（ILS）/ 工业级求解器（OR-Tools）** 在两类经典问题上的「时间 — 解质量」权衡。

- **CVRP** 带容量约束的车辆路径问题（CVRPLIB A / E / X 算例）
- **JSSP** 作业车间调度问题（Taillard 算例）

同一套 CLI、同一个 `results/` 目录、同一套图表脚本，新加一个问题族只需要补一个 `bench.py`。

![gap comparison](results/fig_gap.png)

## 结果一览

### 1) CVRP — 5 个 CVRPLIB 实例，gap = (cost − BKS) / BKS

| 实例 | n | K | BKS | NN | CW+2opt | **ILS（自研，3s）** | OR-Tools（3s） |
|---|---:|---:|---:|---:|---:|---:|---:|
| A-n32-k5  | 31  | 5  | 784   | 46.05% | 5.74%  | **0.69%** | 1.53% |
| A-n45-k6  | 44  | 6  | 944   | 57.31% | 2.86%  | **2.31%** | 5.61% |
| A-n80-k10 | 79  | 10 | 1763  | 33.18% | 5.56%  | **2.01%** | 4.20% |
| E-n51-k5  | 50  | 5  | 521   | 39.73% | 11.32% | **0.61%** | 6.53% |
| X-n101-k25| 100 | 25 | 27591 | 52.02% | 5.33%  | **1.58%** | 5.68% |
| **平均 gap** | | | | 45.66% | 6.16% | **1.44%** | 4.71% |

ILS 为 5 个随机种子（seed 0–4）的均值，其余方法为确定性单次运行。完整数值（含标准差、
实际用车数）见 [`results/cvrp_results.csv`](results/cvrp_results.csv)。

| 方法 | 单实例平均耗时 | 说明 |
|---|---|---|
| NN（最近邻） | 0.1–0.6 ms | 最朴素的基线 |
| CW+2opt（Clarke-Wright 节约 + 路径内 2-opt） | 0.2–2.5 ms | 经典构造式启发式，几乎零成本就能到 6% |
| ILS（迭代局部搜索，自研） | 3.0 s | 与 OR-Tools 同预算；5 个实例里 4 个优于 OR-Tools 默认参数 |
| OR-Tools Routing + Guided Local Search | 3.0 s | 通用建模 + 工业级局部搜索，默认参数未调优 |

![routes](results/fig_routes_A-n32-k5.png)

> 耗时占比：NN ≈ 0.0001s、CW+2opt ≈ 0.002s，ILS 和 OR-Tools 都用满 3 秒预算。
> 三种"快"方法只在毫秒级，却已经拿到 0–11% 的 gap；预算花到 3 秒换来的边际收益在 1–5 个点之间。

<p align="center">
  <img src="results/fig_ils_convergence.png" width="62%" />
  <img src="results/fig_tradeoff.png" width="36%" />
</p>

### 2) JSSP — 3 个 Taillard 实例

| 实例 | 规模 | BKS | SPT | FIFO | MWKR | **CP-SAT（10s）** |
|---|---|---:|---:|---:|---:|---:|
| ta01 | 15×15 | 1231 | 59.71% | 48.66% | 29.08% | **0.00%**（最优，4.3s 证完） |
| ta21 | 20×20 | 1642 | 58.22% | 34.47% | 30.63% | **3.41%** |
| ta31 | 30×15 | 1764 | 75.17% | 38.10% | 32.60% | **6.92%** |

调度规则（Giffler-Thompson 主动调度生成 + 优先级规则）单实例只要 **~2 ms**；
CP-SAT 用光 10 秒预算把 gap 打到 0–7%。完整数值见 [`results/jssp_results.csv`](results/jssp_results.csv)。

![gantt](results/fig_gantt_ta01.png)

## 快速开始

```bash
pip install -r requirements.txt

python -m orbench cvrp  --seeds 5 --time-limit 3      # 5 个 CVRP 实例，约 90 s
python -m orbench jssp  --time-limit 10                # 3 个 JSSP 实例，约 30 s
python -m orbench plots                                # 从 results/ 重新生成全部图
```

输出：

```
results/cvrp_results.csv        每个 (实例, 方法) 的 cost 均值/标准差、gap、用车数、耗时
results/cvrp_convergence.csv    ILS 的 anytime 轨迹（seed × 时间 × 当前最优）
results/jssp_results.csv        JSSP 的 makespan、gap、耗时
results/fig_*.png               README 里的全部图
```

## 实验设置

- 环境：Windows 11，Python 3.13.14，OR-Tools 9.15.6755，NumPy 2.5.5，Matplotlib 3.11.2，单机单线程
  （CP-SAT 用 8 worker）。
- CVRP：距离为 TSPLIB `EUC_2D` 取整；BKS 取自 CVRPLIB 的 `.sol` 文件；
  **不设车队硬上限**——所有方法都只受容量约束，按总距离比较（距离满足三角不等式，多派车不会更优），
  实际用车数记录在 `vehicles_mean` 列。
  OR-Tools 建模时需要给定车辆数，因此给了 `K + 5`（X-n101-k25 总容量只余 3 个单位，只给 K 辆车时
  它 3 秒内连可行解都找不到）。
- ILS：时间预算 3 s / 实例 / 种子，seed 0–4 五条轨迹；初始解来自 CW（不带 2-opt），再进入
  perturb → local search 循环。
- JSSP：CP-SAT 预算 10 s；`ta21` 的最优值未知，BKS 用公开 best-known 1642。

## 方法要点

### CVRP
| 方法 | 文件 | 要点 |
|---|---|---|
| NN | `orbench/cvrp/heuristics.py` | 容量感知的最近邻，不够装就回仓库开新车 |
| CW+2opt | `orbench/cvrp/heuristics.py` | 并行节约算法（端点可反转后拼接）+ 路径内 2-opt 打磨 |
| **ILS** | `orbench/cvrp/ils.py` | 三个邻域 **2-opt（路径内）/ relocate（移动一个客户到另一条路的最优位置）/ swap（交换两条路各一个客户）**，best-improvement；扰动用 ruin-and-recreate（随机拿掉 k 个客户再按最便宜插入位放回） |
| OR-Tools | `orbench/cvrp/ortools_solver.py` | RoutingModel + Capacity 维度 + PATH_CHEAPEST_ARC + GUIDED_LOCAL_SEARCH |

### JSSP
| 方法 | 文件 | 要点 |
|---|---|---|
| SPT / FIFO / MWKR | `orbench/jssp/dispatching.py` | Giffler-Thompson 冲突集 + 对应优先级规则，生成主动调度 |
| CP-SAT | `orbench/jssp/cpsat.py` | 每个工序一个 `IntervalVar`，同 job 链式先后约束，同机器 `AddNoOverlap`，目标 `AddMaxEquality(makespan, job_end)` |

## 目录结构

```
or-optbench/
├── orbench/
│   ├── __main__.py          CLI: cvrp / jssp / plots
│   ├── cvrp/                实例解析(CVRPLIB)、启发式、ILS、OR-Tools、benchmark
│   ├── jssp/                Taillard 解析、调度规则、CP-SAT、benchmark
│   └── viz.py               路线图 / gap 柱状图 / 收敛 / 权衡散点 / Gantt
├── ablations/de_random_key.py   随机键 DE 的负结果（见 docs/ablation_de.md）
├── data/cvrp/*.vrp | *.sol      A / E / X 五个 CVRPLIB 实例
├── data/jssp/ta*.txt            Taillard ta01 / ta21 / ta31
├── results/                     全部结果 CSV 与图
└── docs/                        design.md（设计说明 + 面试速答）、ablation_de.md
```

## 一些发现

1. **构造式启发式是性价比之王**：CW+2opt 用 0.5 ms 就到 6% 以内，给它配上 2-opt、relocate 之类的
   局部搜索（即 ILS），3 秒就能进 1–2%，在这个规模上不输默认参数的 OR-Tools。
2. **CVRP 的难点不在"会不会搜"，而在"解码"**：X-n101-k25 总需求 5147、总容量 5150，
   留给切分的余量只有 3 个单位。任何基于"贪心顺序切分"的解码器在这种实例上都会退化成多派车，
   这也是第一版随机键 DE 彻底失败的直接原因（见 [`docs/ablation_de.md`](docs/ablation_de.md)）。
3. **JSSP 两边倒**：优先级规则 2 ms 给出可行排产（差 30–75%），CP-SAT 4–10 s 给出 0–7% 的差距，
   且 ta01 被证到最优。工程上常见做法就是"规则先出热备、离线用 CP-SAT 优化"。
4. **OR-Tools 的价值是通用与稳健**：同一段 RoutingModel 代码换 VRPTW / PDPTW / 多车型只改几行；
   自研 ILS 每换一类问题都要重写邻域。这就是它 3 秒 gap 4.71% 但工业界仍首选的道理。

## 局限

- 只覆盖 CVRP 与 JSSP 两个问题，没有做 VRPTW / 多约束变体；
- ILS 用单线程、没有设时间以外的终止条件，结果受机器性能影响（同预算对比的前提）；
- OR-Tools 只用默认参数，没做 GLS 系数、first-solution 策略的消融；
- 实例规模 ≤ 100 客户 / 30×15，未测试 X 集大实例和 50×20 以上 JSSP。

## 参考

- Uchoa et al. (2017) CVRPLIB; Augerat et al. (1995) A 集; Christofides & Eilon (1969) E 集;
  Taillard (1993) JSSP benchmark; JSPLIB
- Clarke & Wright (1964) savings; Prins (2004) giant tour + split
- Google OR-Tools routing / CP-SAT
