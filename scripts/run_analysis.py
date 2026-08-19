"""CLI chạy AI analysis cho conversation (chạy đồng bộ, không cần Celery).

Chạy: cd backend && python ../scripts/run_analysis.py [--limit N]

Không có OPENROUTER_API_KEY → dùng rule-based fallback.
"""

import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.core.database import SessionLocal  # noqa: E402
from app.pipelines.analysis import analyze_all  # noqa: E402

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger("run_analysis")


def main() -> int:
    limit = None
    workers = 6
    force = "--force" in sys.argv
    for i, arg in enumerate(sys.argv):
        if arg == "--limit" and i + 1 < len(sys.argv):
            limit = int(sys.argv[i + 1])
        if arg == "--workers" and i + 1 < len(sys.argv):
            workers = int(sys.argv[i + 1])
    with SessionLocal() as db:
        stats = analyze_all(db, limit=limit, force=force, workers=workers)
    logger.info("Analysis xong: %s", stats)
    return 0


if __name__ == "__main__":
    sys.exit(main())