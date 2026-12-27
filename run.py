"""Command line: python run.py --help. The Windows scheduled tasks call this file."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))  # works without installing the package

from jobhunt.cli import main  # noqa: E402

if __name__ == "__main__":
    main()
