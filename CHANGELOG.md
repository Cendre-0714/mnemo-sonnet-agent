# Changelog

## 0.2.0（2026-12-28 大更新）

大白话版：记忆不再越记越乱，技能不再没审就上线，工具返回的
「命令」不再当真命令，成绩不再自己出题自己考。

- 沙箱逃逸修复确认已在仓（run_isolated 隔离子进程 + 逃逸回归测试），
  本次复核通过，未重复合入。
- 记忆层：时间锚（相对日期按原消息时间算）、冲突标记
  current/superseded（旧的不删、查的时候只给新的）、Memory Sleep
  L1/L2 整理（去重/TTL 过期/相似合并，归档不删除）、embedder
  挂了文本照存+中文词检索兜底且状态可见、全量导出靠条数验收。
- 技能学习闭环：新技能先草稿待审、验证过了才上线、成败计数、
  样本够且成功率 <30% 自动退休（保留记录）。
- 护栏 `sea/guard.py`：熔断、步数/字符预算、工具输出消毒
  （注入文本拦截，已接进 run_tool）、常驻断点 checkpoint。
- 留出集评估 `scripts/eval_holdout.py`：24 道新题不调参直跑，
  mock planner 口径 21/24 = 87.5%（失败 3 题原样保留，
  不针对留出集调参；真实 LLM planner 成绩需接 API 另测）。
- 测试 22 → 30 项全绿。

## 2026-12-21 大更新

安全与正确性修复（审计发现 50 余处，逐项修复并加回归测试）：

- 工具层：参数白名单（拒绝注入 `root`）、路径 realpath 越界校验、文件读写限额；`fresh_workspace` 默认关且删除前校验；`safe_exec` 真超时、`safe_eval` 幂量级上限。
- 记忆层：损坏 JSON 隔离备份不静默覆盖、原子写；向量索引维度校验；技能库补 `add()`、中文搜索、validate/execute 真判失败；recall 合并情景+语义层并设阈值。
- 级联：硬特征不再劫持搜索任务、参数整串提取、calculator 负号/千分位/年份跳过、observation 后收尾、工具白名单校验、file_write 内容提取。
- 模型层：未知 kind 报错不静默降级 Mock；API 超时/状态码/content 空值处理；numpy 模型防 NaN、保存建目录、`allow_pickle=False` 加载。
- 编排层：Workspace 路径逃逸与危险根目录拒绝；Orchestrator 真拓扑执行，环/未知依赖报错，不再假报完成。
- 进化层：SFT 样本过滤与协议 JSON 统一（`final` 键）；评测逐题隔离异常；持平不再晋升；旧 sft.jsonl 失效处理。
- 新增 `tests/test_regressions.py`（12 项回归测试），CI 同步运行。
