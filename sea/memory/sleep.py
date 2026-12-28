"""Memory Sleep：夜间整理（L1 规则 + L2 相似聚类，零 LLM）。

归档不删除：被整理掉的条目标记 archived 并保留在库中，可查可恢复。
L1：精确重复（同层同文同 origin 日期身份）保留幸存者；TTL 过期归档。
L2：向量余弦 >= 阈值聚类，按 salience/access/新近选幸存者，其余归档。
同文不同 origin 日期视为不同事件，不去重（时间锚身份）。
"""
from __future__ import annotations
import time
from typing import Dict, List

from ..types import MemoryItem


def _identity(it: MemoryItem):
    day = ""
    anchor = it.origin_ts if it.origin_ts is not None else None
    if anchor is not None:
        day = time.strftime("%Y-%m-%d", time.gmtime(anchor))
    return (it.layer.value, it.text.strip(), day)


def _survivor_key(it: MemoryItem):
    return (it.salience, it.access_count, it.ts)


def sleep(items: Dict[str, MemoryItem], embedder=None,
          now: float = None, l2_threshold: float = 0.92) -> Dict:
    """就地整理 items（只改 status），返回报告 dict。"""
    now = time.time() if now is None else now
    report = {"l1_duplicates": 0, "l1_expired": 0, "l2_merged": 0,
              "kept": 0, "archived_ids": []}
    live = [it for it in items.values() if it.status == "current"]

    # L1a TTL 过期
    for it in live:
        if it.ttl_seconds is not None:
            base = it.origin_ts if it.origin_ts is not None else it.ts
            if now - base > it.ttl_seconds:
                it.status = "archived"
                report["l1_expired"] += 1
                report["archived_ids"].append(it.id)
    live = [it for it in live if it.status == "current"]

    # L1b 精确重复
    groups: Dict = {}
    for it in live:
        groups.setdefault(_identity(it), []).append(it)
    for group in groups.values():
        if len(group) < 2:
            continue
        group.sort(key=_survivor_key, reverse=True)
        for dup in group[1:]:
            dup.status = "archived"
            dup.superseded_by = group[0].id
            report["l1_duplicates"] += 1
            report["archived_ids"].append(dup.id)
    live = [it for it in live if it.status == "current"]

    # L2 相似聚类（无 embedder 时跳过，不丢数据）
    if embedder is not None and len(live) > 1:
        try:
            vecs = embedder.encode([it.text for it in live])
            import numpy as np
            vecs = np.asarray(vecs, dtype=float)
            norms = np.linalg.norm(vecs, axis=1)
            norms[norms == 0] = 1.0
            unit = vecs / norms[:, None]
            sims = unit @ unit.T
            taken = set()
            order = sorted(range(len(live)),
                           key=lambda i: _survivor_key(live[i]), reverse=True)
            for i in order:
                if i in taken or live[i].status != "current":
                    continue
                for j in order:
                    if j == i or j in taken:
                        continue
                    if live[j].layer != live[i].layer:
                        continue
                    if float(sims[i][j]) >= l2_threshold:
                        live[j].status = "archived"
                        live[j].superseded_by = live[i].id
                        taken.add(j)
                        report["l2_merged"] += 1
                        report["archived_ids"].append(live[j].id)
                taken.add(i)
        except Exception as e:  # L2 失败不影响 L1 结果，报告里明说
            report["l2_error"] = f"{type(e).__name__}: {e}"

    report["kept"] = sum(1 for it in items.values()
                         if it.status == "current")
    return report
