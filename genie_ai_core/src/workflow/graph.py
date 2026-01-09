from langgraph.graph import StateGraph, END
from src.workflow.state import GraphState
from src.workflow.nodes import context_node, drafter_node, judge_node

# 1. Define Logic for Conditional Edges
def decide_next_step(state: GraphState):
    if state["is_shippable"]:
        return "end"
    
    if state["revision_count"] >= 3:
        # Stop infinite loops
        return "end"
    
    return "rewrite"

# 2. Build Graph
workflow = StateGraph(GraphState)

workflow.add_node("planner", context_node)
workflow.add_node("drafter", drafter_node)
workflow.add_node("judge", judge_node)

# 3. Define Flow
workflow.set_entry_point("planner")
workflow.add_edge("planner", "drafter")
workflow.add_edge("drafter", "judge")

workflow.add_conditional_edges(
    "judge",
    decide_next_step,
    {
        "end": END,
        "rewrite": "drafter"
    }
)

# 4. Compile
app = workflow.compile()