"""Evaluation harness — đo chất lượng nhận diện intent + trích xuất entity.

Chạy `analyze_message` trên dev set (ml/dataset/dev_set.jsonl) và báo:
- Intent F1 (macro)
- Entity F1 (khớp theo loại + giá trị, cho phép khớp một phần chuỗi)
- Bảng lỗi intent/entity để xem nhầm ở đâu

Cách chạy:
    python -m ml.evaluate            # hybrid (rule trước, LLM nếu có key)
    python -m ml.evaluate --rule     # chỉ rule-based (không gọi LLM)
    python -m ml.evaluate --debug    # in từng dòng predicted vs gold
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "backend"))

from app.ai import message_analysis  # noqa: E402


_VIET_BASE = {
    "á": "a", "à": "a", "ả": "a", "ã": "a", "ạ": "a",
    "ă": "a", "ắ": "a", "ằ": "a", "ẳ": "a", "ẵ": "a", "ặ": "a",
    "â": "a", "ấ": "a", "ầ": "a", "ẩ": "a", "ẫ": "a", "ậ": "a",
    "é": "e", "è": "e", "ẻ": "e", "ẽ": "e", "ẹ": "e",
    "ê": "e", "ế": "e", "ề": "e", "ể": "e", "ễ": "e", "ệ": "e",
    "í": "i", "ì": "i", "ỉ": "i", "ĩ": "i", "ị": "i",
    "ó": "o", "ò": "o", "ỏ": "o", "õ": "o", "ọ": "o",
    "ô": "o", "ố": "o", "ồ": "o", "ổ": "o", "ỗ": "o", "ộ": "o",
    "ơ": "o", "ớ": "o", "ờ": "o", "ở": "o", "ỡ": "o", "ợ": "o",
    "ú": "u", "ù": "u", "ủ": "u", "ũ": "u", "ụ": "u",
    "ư": "u", "ứ": "u", "ừ": "u", "ử": "u", "ữ": "u", "ự": "u",
    "ý": "y", "ỳ": "y", "ỷ": "y", "ỹ": "y", "ỵ": "y",
    "đ": "d",
}
_VIET_MAP = str.maketrans(
    {**{k: v for k, v in _VIET_BASE.items()},
     **{k.upper(): v.upper() for k, v in _VIET_BASE.items()}}
)


def _norm(v: str) -> str:
    return " ".join(str(v).lower().translate(_VIET_MAP).strip().split())


def _entity_matches(pred_val: str, gold_val: str) -> bool:
    """Khớp entity nếu giá trị dự đoán và gold trùng hoặc 1 bên chứa bên kia."""
    p, g = _norm(pred_val), _norm(gold_val)
    if not p or not g:
        return False
    return p == g or p in g or g in p


def load_dev_set(path: Path) -> list[dict]:
    rows = []
    with path.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def evaluate(dev_path: Path, use_rule_only: bool = False) -> dict:
    rows = load_dev_set(dev_path)

    # --- intent metrics (macro F1) ---
    pred_intents: list[str] = []
    gold_intents: list[str] = []
    class_stats: dict[str, dict] = {}  # tp/fp/fn theo class

    # --- entity metrics ---
    entity_tp = entity_fp = entity_fn = 0
    entity_by_type: dict[str, dict] = {}

    debug_lines: list[str] = []
    for row in rows:
        if use_rule_only:
            result = message_analysis._fallback_message_analysis(row["text"])
        else:
            result = message_analysis.analyze_message(row["text"])

        gold_intent = row["intent"]
        pred_intent = result["intent"]
        pred_intents.append(pred_intent)
        gold_intents.append(gold_intent)

        cls = class_stats.setdefault(
            gold_intent, {"tp": 0, "fp": 0, "fn": 0}
        )
        if pred_intent == gold_intent:
            cls["tp"] += 1
        else:
            cls["fn"] += 1
            class_stats.setdefault(pred_intent, {"tp": 0, "fp": 0, "fn": 0})["fp"] += 1

        # Entities: predicted {TYPE: val}, gold {TYPE: val}
        pred_entities = result["entities"] or {}
        gold_entities = row.get("entities") or {}

        pred_matched = set()
        for ptype, pval in pred_entities.items():
            if ptype in gold_entities and _entity_matches(pval, gold_entities[ptype]):
                entity_tp += 1
                pred_matched.add(ptype)
                e = entity_by_type.setdefault(ptype, {"tp": 0, "fp": 0, "fn": 0})
                e["tp"] += 1
            else:
                entity_fp += 1
                e = entity_by_type.setdefault(ptype, {"tp": 0, "fp": 0, "fn": 0})
                e["fp"] += 1
        for gtype, gval in gold_entities.items():
            if gtype not in pred_matched:
                entity_fn += 1
                e = entity_by_type.setdefault(gtype, {"tp": 0, "fp": 0, "fn": 0})
                e["fn"] += 1

        if args.debug:
            flags = []
            if pred_intent != gold_intent:
                flags.append(f"intent {gold_intent}->{pred_intent}")
            if pred_entities != {k: v for k, v in gold_entities.items()}:
                flags.append(f"entities {gold_entities} vs {pred_entities}")
            if flags:
                debug_lines.append(f"  [{' | '.join(flags)}] {row['text']}")

    # --- compute ---
    def f1(tp: int, fp: int, fn: int) -> tuple[float, float, float, float]:
        p = tp / (tp + fp) if (tp + fp) else 0.0
        r = tp / (tp + fn) if (tp + fn) else 0.0
        f = 2 * p * r / (p + r) if (p + r) else 0.0
        return p, r, f, tp

    intent_prec, intent_rec, intent_f1, _ = f1(
        sum(c["tp"] for c in class_stats.values()),
        sum(c["fp"] for c in class_stats.values()),
        sum(c["fn"] for c in class_stats.values()),
    )
    entity_prec, entity_rec, entity_f1, _ = f1(entity_tp, entity_fp, entity_fn)

    return {
        "n": len(rows),
        "intent": {
            "precision": round(intent_prec, 4),
            "recall": round(intent_rec, 4),
            "f1": round(intent_f1, 4),
            "by_class": {
                k: {"precision": round(f1(v["tp"], v["fp"], v["fn"])[0], 4),
                    "recall": round(f1(v["tp"], v["fp"], v["fn"])[1], 4),
                    "f1": round(f1(v["tp"], v["fp"], v["fn"])[2], 4)}
                for k, v in sorted(class_stats.items())
            },
        },
        "entity": {
            "precision": round(entity_prec, 4),
            "recall": round(entity_rec, 4),
            "f1": round(entity_f1, 4),
            "by_type": {
                k: {"precision": round(f1(v["tp"], v["fp"], v["fn"])[0], 4),
                    "recall": round(f1(v["tp"], v["fp"], v["fn"])[1], 4),
                    "f1": round(f1(v["tp"], v["fp"], v["fn"])[2], 4)}
                for k, v in sorted(entity_by_type.items())
            },
        },
        "debug": debug_lines,
    }


def main() -> None:
    global args
    parser = argparse.ArgumentParser(description="Evaluate intent/entity extraction")
    parser.add_argument("--dev", default=str(REPO_ROOT / "ml" / "dataset" / "dev_set.jsonl"))
    parser.add_argument("--rule", action="store_true", help="Chỉ dùng rule-based, không gọi LLM")
    parser.add_argument("--debug", action="store_true", help="In từng lỗi intent/entity")
    args = parser.parse_args()

    dev_path = Path(args.dev)
    if not dev_path.exists():
        print(f"Không tìm thấy dev set: {dev_path}")
        sys.exit(1)

    mode = "rule-only" if args.rule else "hybrid (rule + LLM)"
    print(f"Evaluating {dev_path} — mode: {mode}")
    report = evaluate(dev_path, use_rule_only=args.rule)

    print(f"\nN = {report['n']} messages")
    i = report["intent"]
    print(f"\n=== INTENT ===  precision={i['precision']:.2%}  recall={i['recall']:.2%}  F1={i['f1']:.2%}")
    for k, v in i["by_class"].items():
        print(f"  {k:<20} P={v['precision']:.2%} R={v['recall']:.2%} F1={v['f1']:.2%}")
    e = report["entity"]
    print(f"\n=== ENTITY === precision={e['precision']:.2%}  recall={e['recall']:.2%}  F1={e['f1']:.2%}")
    for k, v in e["by_type"].items():
        print(f"  {k:<10} P={v['precision']:.2%} R={v['recall']:.2%} F1={v['f1']:.2%}")

    if args.debug and report["debug"]:
        print("\n=== LỖI ===")
        for line in report["debug"]:
            print(line)

    print(
        f"\nKẾT LUẬN: intent F1={i['f1']:.2%}, entity F1={e['f1']:.2%} "
        f"(ngưỡng baseline chấp nhận: intent >= 70%, entity >= 60%)"
    )


if __name__ == "__main__":
    main()