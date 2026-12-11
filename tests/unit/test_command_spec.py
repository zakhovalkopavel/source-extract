"""CommandSpec.execute preserves internal ``_``-prefixed params for job logging."""

from __future__ import annotations

from source_extract.commands.command_spec import CommandSpec
from source_extract.params.param_spec import ParamSpec
from source_extract.params.param_type import ParamType


def test_execute_keeps_internal_log_append() -> None:
    seen: dict = {}

    def run(params: dict) -> int:
        seen.update(params)
        return 0

    spec = CommandSpec(
        command_id="auto",
        title="Auto",
        description="test",
        params=[ParamSpec(name="system", param_type=ParamType.STRING, required=True)],
        run=run,
    )
    logs: list[str] = []

    def log_append(line: str) -> None:
        logs.append(line)

    code = spec.execute({"system": "cao-sio2", "_log_append": log_append})
    assert code == 0
    assert seen["system"] == "cao-sio2"
    assert seen["_log_append"] is log_append
