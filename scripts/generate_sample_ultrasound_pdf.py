"""Generate a 100% synthetic ultrasound PDF for testing the Perinatology parser."""
from __future__ import annotations

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.ginecobstetra.routes import build_sample_ultrasound_pdf_bytes


def main() -> None:
    out_path = ROOT / "instance" / "synthetic_ultrasound_sample.pdf"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(build_sample_ultrasound_pdf_bytes())
    print(f"Generated synthetic sample ultrasound PDF at: {out_path}")


if __name__ == "__main__":
    main()
