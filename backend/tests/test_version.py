import pytest

from agentstatebench import __version__
from agentstatebench.cli import main


def test_cli_version_reports_package_version(capsys) -> None:
    with pytest.raises(SystemExit) as exc_info:
        main(["--version"])

    assert exc_info.value.code == 0
    assert capsys.readouterr().out.strip() == f"agentstatebench {__version__}"

