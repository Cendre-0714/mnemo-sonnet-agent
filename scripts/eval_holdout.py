"""留出集评估：24 道没参与调参的新题，不调参直跑，报真实分数。

口径说明（诚实）：默认 planner 是 MockBackend（规则模拟），测的是
「级联协议层 + mock planner」的工具选择与参数提取，不是真实 LLM
planner 的成绩。接真实 planner 用 --planner api（需 API key）。
"""
from __future__ import annotations
import argparse, json, os, sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from sea.model.base import extract_json
from sea.model.cascade import build_cascade


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--planner", default="mock")
    ap.add_argument("--file", default="examples/holdout.json")
    args = ap.parse_args()
    with open(args.file, encoding="utf-8") as f:
        cases = json.load(f)
    backend = build_cascade(planner_kind=args.planner, formatter_path="")
    passed = 0
    for i, case in enumerate(cases, 1):
        out = backend.generate(
            [{"role": "user", "content": case["task"]}])
        try:
            act = (extract_json(out) or {}).get("action") or {}
        except Exception:
            act = {}
        tool = act.get("tool", "")
        arg_text = json.dumps(act.get("args") or {}, ensure_ascii=False)
        ok = tool == case["tool"] and case["arg_contains"] in arg_text
        passed += ok
        print(f"{i:2d}. {'PASS' if ok else 'FAIL'} 期望 {case['tool']} "
              f"实际 {tool or '(无)'} | {case['task']}")
    print(f"\n留出集 {passed}/{len(cases)} = {passed/len(cases):.1%}"
          f"（planner={args.planner}，不调参直跑）")
    return 0 if passed == len(cases) else 1


if __name__ == "__main__":
    raise SystemExit(main())
