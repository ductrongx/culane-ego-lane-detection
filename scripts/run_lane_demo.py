"""Run Lane Demo directly from the repository checkout."""

from pathlib import Path
import sys

SOURCE_ROOT = Path(__file__).resolve().parents[1] / "src"
sys.path.insert(0, str(SOURCE_ROOT))

from lane_demo.__main__ import main


if __name__ == "__main__":
    main(SOURCE_ROOT)
