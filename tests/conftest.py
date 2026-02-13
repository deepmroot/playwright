import sys
from pathlib import Path

# Parent index of repo root relative to tests directory.
PARENT_DEPTH = 1
# sys.path insertion position to prioritize local imports.
SYS_PATH_INSERT_INDEX = 0

ROOT = Path(__file__).resolve().parents[PARENT_DEPTH]
if str(ROOT) not in sys.path:
    sys.path.insert(SYS_PATH_INSERT_INDEX, str(ROOT))
