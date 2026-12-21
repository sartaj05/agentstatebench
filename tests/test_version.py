import pytest

from agentstatebench.cli import main


def test_cli_version_reports_package_version(capsys) -> None:
    with pytest.raises(SystemExit) as exc_info:
        main(["--version"])

    assert exc_info.value.code == 0
    assert capsys.readouterr().out.strip() == "agentstatebench 0.1.0"

