import pytest

from retail_bi.exceptions import WarehouseError
from retail_bi.utils import refresh_lock


def test_second_refresh_is_blocked_and_lock_is_released(tmp_path):
    lock = tmp_path / "refresh.lock"

    with refresh_lock(lock):
        with pytest.raises(WarehouseError):
            with refresh_lock(lock):
                pass

    assert not lock.exists()
    with refresh_lock(lock):       # can be taken again after release
        pass