"""python3 main.py [inbox] [output]: opens the window."""
import sys
from pathlib import Path

from pcr_app.gui import main

if __name__ == "__main__":
    here = Path(__file__).resolve().parent
    folders = [Path(value) for value in sys.argv[1:3]]
    main(*(folders + [here / "demo/inbox", here / "out"][len(folders):]))
