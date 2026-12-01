import os
import subprocess
import sys
import tempfile
from pathlib import Path


def run_tests(root: Path, timeout: float = 20) -> dict:
    return _run_pytest(root, "tests", timeout)


def _run_pytest(root: Path, test_path: str, timeout: float = 20) -> dict:
    """Internal runner. Only the external evaluator supplies an alternate test path."""
    # Fixed command, no shell, no arguments supplied by the model, no API credentials.
    env = {k: v for k, v in os.environ.items()
           if k.upper() in {"SYSTEMROOT", "WINDIR", "TEMP", "TMP", "PATH"}}
    env.update(PYTEST_DISABLE_PLUGIN_AUTOLOAD="1", PYTHONIOENCODING="utf-8")
    with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
        process = subprocess.Popen(
            [sys.executable, "-I", "-m", "pytest", "-q", "-p", "no:cacheprovider",
             "--import-mode=importlib", "-c", "pytest.ini", test_path],
            cwd=root, env=env, stdout=out, stderr=err, shell=False,
        )
        timed_out = False
        try:
            process.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            timed_out = True
            process.kill()
            process.wait()
        out.seek(0); err.seek(0)
        return {"exit_code": process.returncode, "timed_out": timed_out,
                "stdout": out.read(16000).decode("utf-8", errors="replace"),
                "stderr": err.read(16000).decode("utf-8", errors="replace")}
