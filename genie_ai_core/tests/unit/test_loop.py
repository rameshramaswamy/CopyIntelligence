import pytest
from src.guardrails.slop_list import check_slop
from src.workflow.graph import app

def test_slop_detector():
    text = "We need to delve into the tapestry of the digital landscape."
    slop = check_slop(text)
    assert "delve" in slop
    assert "tapestry" in slop

@pytest.mark.asyncio
async def test_graph_flow_mock():
    # Note: This is an integration test. 
    # In a real CI env, you would mock the LLM calls inside 'nodes.py'
    # using 'unittest.mock.patch' to return a score < 85 first, then > 85.
    pass