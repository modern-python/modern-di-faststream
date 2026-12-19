import sys
import sysconfig
import typing

import faststream
import pytest
from faststream.nats import NatsBroker
from modern_di import Container

from modern_di_faststream import setup_di
from tests.dependencies import Dependencies


@pytest.fixture
async def app() -> faststream.FastStream:
    app_ = faststream.FastStream(NatsBroker())
    setup_di(app_, container=Container(groups=[Dependencies]))
    return app_


@pytest.fixture(scope="session", autouse=True)
def _check_gil_after_tests() -> typing.Iterator[None]:
    yield
    assert (
        sys.version_info < (3, 13) or not sysconfig.get_config_var("Py_GIL_DISABLED") or not sys._is_gil_enabled()  # noqa: SLF001
    ), "GIL was enabled during the test session"
