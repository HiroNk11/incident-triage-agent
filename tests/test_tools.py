import os
import pytest
from tools.filesystem import Sandbox
from tools.patcher import Patcher
from tools.runner import run_tests


def test_reject_escape_and_protected_write(target):
    sandbox = Sandbox(target)
    for path in ("../secret", str(target.resolve() / "orders.py")):
        with pytest.raises(ValueError):
            sandbox.read_file(path)
    with pytest.raises(ValueError):
        Patcher(sandbox, {"orders.py"}).write_file("tests/test_orders.py", "")
    assert sandbox.search_code("def subtotal")["matches"][0]["path"] == "orders.py"


def test_reject_symlink(target, tmp_path):
    outside = tmp_path / "outside.py"
    outside.write_text("secret")
    try:
        (target / "linked.py").symlink_to(outside)
    except OSError:
        pytest.skip("OS requires symlink privileges")
    with pytest.raises(ValueError):
        Sandbox(target).read_file("linked.py")


def test_reject_hardlink(target, tmp_path):
    outside = tmp_path / "outside.py"
    outside.write_text("secret")
    os.link(outside, target / "hardlinked.py")
    with pytest.raises(ValueError, match="Hard links"):
        Sandbox(target).read_file("hardlinked.py")


def test_baseline_and_timeout(target):
    result = run_tests(target)
    assert result["exit_code"] == 1
    assert "1 failed" in result["stdout"]
    assert run_tests(target, timeout=0.001)["timed_out"]
