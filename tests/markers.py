import importlib.metadata

import pytest
from packaging import version


def _plugin_missing(name: str) -> bool:
    """
    Installed plugins will have their name listed as a pytest11 entry point
    This function returns False for installed plugins.
    """
    plugins = importlib.metadata.entry_points(group="pytest11")
    return all(ep.name != name for ep in plugins)

require_pytest_7_3 = pytest.mark.skipif(
    version.parse(pytest.__version__) < version.parse("7.3.0"),
    reason="summary message only supported on pytest7.3+",
)

require_pytest_reportlog = pytest.mark.skipif(
    _plugin_missing("pytest_reportlog"),
    reason="requires pytest-reportlog",
)

require_pytest_run_parallel = pytest.mark.skipif(
    _plugin_missing("run-parallel"),
    reason="requires pytest-run-parallel",
)

require_pytest_swarm = pytest.mark.skipif(
    _plugin_missing("pytest-swarm"),
    reason="requires pytest-swarm",
)

require_pytest_freethreaded = pytest.mark.skipif(
    _plugin_missing("freethreaded"),
    reason="requires pytest-freethreaded",
)
