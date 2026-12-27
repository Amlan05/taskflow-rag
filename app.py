"""Dashboard: python app.py, then open http://127.0.0.1:5000"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))  # works without installing the package

from jobhunt.web.server import main  # noqa: E402

if __name__ == "__main__":
    main()
