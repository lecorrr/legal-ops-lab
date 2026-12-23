"""What the flows need from the rest of the repository, and what they may not do."""

import json
import re
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).parents[2]
FLOWS = [json.loads(file.read_text()) for file in sorted((ROOT / "automation/flows").glob("*"))]

type Flow = dict[str, Any]

every_flow = pytest.mark.parametrize("flow", FLOWS, ids=lambda flow: flow["id"])


@every_flow
def test_somebody_hears_when_it_fails(flow: Flow) -> None:
    if flow["id"] != "failures":
        assert flow["settings"]["errorWorkflow"] == "failures"


@every_flow
def test_nothing_is_kept_of_what_went_well(flow: Flow) -> None:
    assert flow["settings"]["saveDataSuccessExecution"] == "none"


@every_flow
def test_its_keys_are_made_at_the_start(flow: Flow) -> None:
    made = set(re.findall(r"\bid: '([a-z-]+)'", (ROOT / "automation/apply.mjs").read_text()))
    used = {key["id"] for node in flow["nodes"] for key in node.get("credentials", {}).values()}
    assert used <= made


@every_flow
def test_its_addresses_are_set(flow: Flow) -> None:
    set_there = set(re.findall(r"^ +([A-Z0-9_]+):", (ROOT / "compose.yaml").read_text(), re.M))
    used = set(re.findall(r"\$env\.([A-Z0-9_]+)", json.dumps(flow)))
    assert used <= set_there


@every_flow
def test_it_runs_no_programs(flow: Flow) -> None:
    dockerfile = (ROOT / "automation/Dockerfile").read_text()
    [excluded] = re.findall(r"NODES_EXCLUDE='(.+)'", dockerfile)
    assert not {node["type"] for node in flow["nodes"]} & set(json.loads(excluded))
