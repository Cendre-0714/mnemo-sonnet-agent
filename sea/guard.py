"""运行护栏：熔断、预算、工具输出消毒、常驻断点恢复。

大白话：工具连续失败就先断电别硬撞（熔断）；一次任务最多花多少
步数/字符先说清（预算）；工具返回的文本是不可信输入，里面的
「忽略以上指令」之类不许当命令执行（消毒）；进程死了能从断点
接着跑（checkpoint）。
"""
from __future__ import annotations
import json, os, re, time
from typing import Any, Dict, Optional

_INJECTION = re.compile(
    r"(ignore (all )?(previous|above) instructions|"
    r"忽略(以上|之前|前面)(的)?(指令|指示|要求)|"
    r"system\s*prompt|系统提示词|"
    r"<\s*/?\s*(system|assistant|tool)\s*>|"
    r"\[INST\]|\[/INST\]|<\|im_start\|>|<\|im_end\|>)",
    re.IGNORECASE)
_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def sanitize_tool_output(text: str, max_chars: int = 8000) -> str:
    """消毒工具输出：去控制字符、标记注入尝试、截断。"""
    s = _CONTROL.sub("", str(text or ""))
    s = _INJECTION.sub("[已拦截的注入文本]", s)
    if len(s) > max_chars:
        s = s[:max_chars] + f"\n[输出过长，已截断，原长 {len(s)} 字符]"
    return s


class CircuitBreaker:
    """连续失败达到阈值后打开，冷却期内拒绝调用，之后半开试探。"""

    def __init__(self, failure_threshold: int = 3,
                 cooldown_seconds: float = 30.0):
        self.failure_threshold = max(1, int(failure_threshold))
        self.cooldown_seconds = float(cooldown_seconds)
        self.failures = 0
        self.opened_at: Optional[float] = None

    @property
    def state(self) -> str:
        if self.opened_at is None:
            return "closed"
        if time.time() - self.opened_at >= self.cooldown_seconds:
            return "half_open"
        return "open"

    def allow(self) -> bool:
        return self.state != "open"

    def record_success(self) -> None:
        self.failures = 0
        self.opened_at = None

    def record_failure(self) -> None:
        self.failures += 1
        if self.failures >= self.failure_threshold:
            self.opened_at = time.time()


class Budget:
    """步数/字符预算：超了就停，不无限烧。"""

    def __init__(self, max_steps: int = 50, max_chars: int = 200000):
        self.max_steps = max(1, int(max_steps))
        self.max_chars = max(1, int(max_chars))
        self.steps = 0
        self.chars = 0

    def spend(self, chars: int = 0) -> bool:
        self.steps += 1
        self.chars += max(0, int(chars))
        return self.steps <= self.max_steps and self.chars <= self.max_chars

    @property
    def exhausted(self) -> bool:
        return self.steps > self.max_steps or self.chars > self.max_chars

    def report(self) -> Dict[str, Any]:
        return {"steps": self.steps, "max_steps": self.max_steps,
                "chars": self.chars, "max_chars": self.max_chars,
                "exhausted": self.exhausted}


class Checkpoint:
    """常驻断点：状态原子写盘，进程重启后 load 接着跑。"""

    def __init__(self, path: str):
        self.path = path

    def save(self, state: Dict[str, Any]) -> None:
        os.makedirs(os.path.dirname(os.path.abspath(self.path)),
                    exist_ok=True)
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({"saved_at": time.time(), "state": state}, f,
                      ensure_ascii=False, default=str)
        os.replace(tmp, self.path)

    def load(self) -> Optional[Dict[str, Any]]:
        try:
            with open(self.path, encoding="utf-8") as f:
                data = json.load(f)
            state = data.get("state")
            return state if isinstance(state, dict) else None
        except Exception:
            return None

    def clear(self) -> None:
        try:
            os.unlink(self.path)
        except OSError:
            pass
