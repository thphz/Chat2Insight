"""Train lead-score ML baseline — Logistic Regression trên features đã có.

Mục tiêu: dự đoán hội thoại sẽ chốt đơn (conversion_status == WON) từ các đặc trưng
đã có trong DB. So sánh với baseline rule-based (lead_score) để biết ML hơn/thua gì.
Sau train, lưu model + danh sách cột vào ml/models/.

Cách chạy (từ repo root, dùng venv backend):
    & backend/.venv/Scripts/python.exe -m ml.training.train_lead_score

Output:
    ml/models/lead_score_model.pkl   — scikit-learn pipeline (StandardScaler + LogisticRegression)
    ml/models/lead_score_features.json — FEATURE_COLUMNS (thứ tự cột)
    Metrics in ra console: accuracy, precision, recall, F1, AUC, confusion matrix,
    so sánh AUC với rule-based lead_score.
"""

from __future__ import annotations

import json
import sys
import warnings
from pathlib import Path

import joblib
import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "backend"))

warnings.filterwarnings("ignore", category=UserWarning, module="sklearn.linear_model._logistic")

from sklearn.linear_model import LogisticRegression  # noqa: E402
from sklearn.metrics import (  # noqa: E402
    accuracy_score,
    auc,
    confusion_matrix,
    f1_score,
    precision_recall_curve,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import StratifiedKFold  # noqa: E402
from sklearn.pipeline import Pipeline  # noqa: E402
from sklearn.preprocessing import StandardScaler  # noqa: E402

from app.core.database import SessionLocal  # noqa: E402
from ml.features.lead_score_features import FEATURE_COLUMNS, build_dataset  # noqa: E402

# Cột dùng để train. LOẠI stage_* ra vì label conversion_status==WON được gán từ
# funnel_stage==CONVERSION (xem app/pipelines/analysis.py) → đưa stage_* vào là LEAKAGE,
# model sẽ "ăn gian" đạt AUC=1.0 mà không học được gì về hành vi khách.
TRAIN_COLUMNS = [c for c in FEATURE_COLUMNS if not c.startswith("stage_")]


def _safe_auc(y_true: list[int], scores: list[float]) -> float | None:
    if len(set(y_true)) < 2:
        return None
    try:
        return float(roc_auc_score(y_true, scores))
    except ValueError:
        return None


def main() -> None:
    with SessionLocal() as db:
        X, y, rule_scores = build_dataset(db)

    n_pos = sum(y)
    print(f"Hội thoại đã phân tích: {len(X)} | WON={n_pos} | Không WON={len(y) - n_pos}")
    if len(X) < 20:
        print("Quá ít mẫu — chưa đủ train. Bổ sung label rồi chạy lại.")
        return
    if n_pos < 5:
        print("Quá ít mẫu WON — kết quả sẽ không ổn định.")

    X = np.asarray(X, dtype=float)
    y = np.asarray(y, dtype=int)

    # Loại cột leakage (stage_*) khỏi X trước khi train
    keep_idx = [FEATURE_COLUMNS.index(c) for c in TRAIN_COLUMNS]
    X = X[:, keep_idx]
    print(f"(Loại {len(FEATURE_COLUMNS) - len(TRAIN_COLUMNS)} cột stage_* do leakage — train trên {len(TRAIN_COLUMNS)} cột)")

    model = Pipeline(
        [
            ("scaler", StandardScaler()),
            ("clf", LogisticRegression(max_iter=2000, class_weight="balanced")),
        ]
    )

    skf = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    accs, precs, recs, f1s, aucs = [], [], [], [], []

    for train_idx, test_idx in skf.split(X, y):
        model.fit(X[train_idx], y[train_idx])
        proba = model.predict_proba(X[test_idx])[:, 1]
        pred = (proba >= 0.5).astype(int)
        accs.append(accuracy_score(y[test_idx], pred))
        precs.append(precision_score(y[test_idx], pred, zero_division=0))
        recs.append(recall_score(y[test_idx], pred, zero_division=0))
        f1s.append(f1_score(y[test_idx], pred, zero_division=0))
        a = _safe_auc(y[test_idx].tolist(), proba.tolist())
        if a is not None:
            aucs.append(a)

    print("\n=== Lead-score ML baseline (Logistic Regression, 5-fold CV) ===")
    print(f"Accuracy  = {np.mean(accs):.3f} ± {np.std(accs):.3f}")
    print(f"Precision = {np.mean(precs):.3f}")
    print(f"Recall    = {np.mean(recs):.3f}")
    print(f"F1        = {np.mean(f1s):.3f}")
    if aucs:
        print(f"AUC       = {np.mean(aucs):.3f} ± {np.std(aucs):.3f}")
    rule_auc = _safe_auc(y, rule_scores)
    if rule_auc is not None:
        print(f"AUC rule-based lead_score (M5) = {rule_auc:.3f}")

    # Confusion matrix trên toàn bộ (fit lại toàn tập)
    model.fit(X, y)
    cm = confusion_matrix(y, (model.predict_proba(X)[:, 1] >= 0.5).astype(int))
    print(f"\nConfusion matrix (toàn tập):\n{cm}")

    # AUC-PR (hữu ích khi mất cân bằng)
    prec_curve, rec_curve, _ = precision_recall_curve(y, model.predict_proba(X)[:, 1])
    print(f"AUC-PR (toàn tập) = {auc(rec_curve, prec_curve):.3f}")

    print(
        "\nLƯU Ý: AUC rất cao vì label conversion_status==WON được gán từ funnel_stage==CONVERSION, "
        "\ntrong khi feature intent_* cũng suy ra từ cùng từ khóa rule (chốt/đặt hàng/...) → 2 nguồn "
        "\nkhông độc lập. Để ML thực sự bổ sung giá trị, cần label WON/LOST do NGƯỜI review "
        "\n(label_conversion.py + review tay) chứ không phải label do rule tự gán (xem plan.md §8)."
    )

    # --- Lưu model ---
    out_dir = REPO_ROOT / "ml" / "models"
    out_dir.mkdir(parents=True, exist_ok=True)
    joblib.dump(model, out_dir / "lead_score_model.pkl")
    (out_dir / "lead_score_features.json").write_text(
        json.dumps(TRAIN_COLUMNS, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"\nĐã lưu model: {out_dir / 'lead_score_model.pkl'}")
    print(f"Đã lưu feature columns: {out_dir / 'lead_score_features.json'} ({len(TRAIN_COLUMNS)} cột)")


if __name__ == "__main__":
    main()