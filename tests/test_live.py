import pytest

from cases import CASES
from live import run


@pytest.mark.live
@pytest.mark.parametrize("case", CASES, ids=[c["id"] for c in CASES])
def test_live(case):
    problems, log = run(case)
    assert not problems, "\n".join(problems) + "\n--- log tail ---\n" + log[-3000:]
