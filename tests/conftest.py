"""공용 픽스처: 샘플 rbxlx 경로와 지문."""
from pathlib import Path

import pytest

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture
def fx():
    return lambda name: FIXTURES / name


@pytest.fixture
def prints():
    from rbxcopycheck.engine.fingerprint import fingerprint
    return {n: fingerprint(FIXTURES / f"{n}.rbxlx") for n in ("original", "copy", "unrelated")}
