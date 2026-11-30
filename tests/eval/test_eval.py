"""ADK AgentEvaluator wrapper over the LCA & LCI golden dataset."""

from pathlib import Path

import pytest
from google.adk.evaluation.agent_evaluator import AgentEvaluator


@pytest.mark.eval
@pytest.mark.asyncio
async def test_lca_lci_golden_evalset():
    data_dir = Path(__file__).resolve().parent / "data"
    await AgentEvaluator.evaluate(
        agent_module="lca_lci_advisor",
        eval_dataset_file_path_or_dir=str(data_dir / "lca_lci_golden.evalset.json"),
        config_file_path=str(data_dir / "test_config.json"),
        num_runs=1,
    )
