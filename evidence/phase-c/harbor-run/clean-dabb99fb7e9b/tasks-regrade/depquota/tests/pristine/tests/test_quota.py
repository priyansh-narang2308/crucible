import humanize
import pytest

from depquota import Quota


def test_add_and_remaining():
    q = Quota(1000)
    q.add(250)
    assert q.used == 250 and q.remaining() == 750


def test_negative_add_rejected():
    with pytest.raises(ValueError):
        Quota(10).add(-1)


def test_limit_must_be_positive():
    with pytest.raises(ValueError):
        Quota(0)


def test_describe_uses_installed_humanize():
    # exercises the pinned dependency inside the environment
    q = Quota(10_000)
    q.add(1500)
    assert q.describe() == f"{humanize.naturalsize(1500)} used" == "1.5 kB used"
