import sys
import types
from pathlib import Path

# Parent index of repo root relative to tests directory.
PARENT_DEPTH = 1
# sys.path insertion position to prioritize local imports.
SYS_PATH_INSERT_INDEX = 0

ROOT = Path(__file__).resolve().parents[PARENT_DEPTH]
if str(ROOT) not in sys.path:
    sys.path.insert(SYS_PATH_INSERT_INDEX, str(ROOT))

try:
    import playwright.async_api  # type: ignore  # noqa: F401
except ModuleNotFoundError:
    playwright_module = types.ModuleType("playwright")
    async_api_module = types.ModuleType("playwright.async_api")

    async def _missing_async_playwright(*args, **kwargs):  # type: ignore[no-untyped-def]
        raise RuntimeError("playwright is not installed in this test environment")

    class _DummyTimeoutError(Exception):
        pass

    async_api_module.async_playwright = _missing_async_playwright
    async_api_module.TimeoutError = _DummyTimeoutError
    playwright_module.async_api = async_api_module
    sys.modules["playwright"] = playwright_module
    sys.modules["playwright.async_api"] = async_api_module
