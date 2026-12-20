from dotenv import load_dotenv
from langchain_core.messages import SystemMessage
from langchain_core.messages import HumanMessage
from langgraph.graph import StateGraph, MessagesState, START
from langgraph.prebuilt import ToolNode, tools_condition
from databricks_langchain import ChatDatabricks
from tools import get_order_details, get_city_summary, get_customer_orders
from langgraph.checkpoint.memory import MemorySaver
from langchain_core.messages import SystemMessage, HumanMessage, ToolMessage
from langgraph.graph import StateGraph, MessagesState, START, END
from langgraph.prebuilt import ToolNode
from tools import get_order_details, get_city_summary, get_customer_orders, issue_refund
import mlflow

load_dotenv()



mlflow.set_tracking_uri("databricks")
mlflow.set_experiment("/Shared/orders-agent")
mlflow.langchain.autolog()

read_tools = [get_order_details, get_city_summary, get_customer_orders]
all_tools = read_tools + [issue_refund]

llm = ChatDatabricks(endpoint="databricks-meta-llama-3-3-70b-instruct")
llm_with_tools = llm.bind_tools(all_tools)

SYSTEM_PROMPT = SystemMessage(
    content="You are an orders support assistant. Use the tools to look up real data. "
            "Never guess values. Amounts are in INR. "
            "If the question refers to a person, order or city that was not mentioned "
            "earlier in this conversation (for example 'he' or 'that order' with no prior context), "
            "do not guess. Ask the user to clarify. "
            "Only call issue_refund when the user explicitly asks for a refund."
            "If a tool returns 'not found', tell the user that no data exists. Never invent values. "
)


def call_llm(state: MessagesState):
    reply = llm_with_tools.invoke([SYSTEM_PROMPT] + state["messages"])
    return {"messages": [reply]}


def route(state: MessagesState):
    last = state["messages"][-1]
    if not last.tool_calls:
        return END
    if any(c["name"] == "issue_refund" for c in last.tool_calls):
        return "refund_tools"
    return "tools"


graph = StateGraph(MessagesState)
graph.add_node("llm", call_llm)
graph.add_node("tools", ToolNode(read_tools))
graph.add_node("refund_tools", ToolNode([issue_refund]))

graph.add_edge(START, "llm")
graph.add_conditional_edges("llm", route, ["tools", "refund_tools", END])
graph.add_edge("tools", "llm")
graph.add_edge("refund_tools", "llm")

agent = graph.compile(
    checkpointer=MemorySaver(),
    interrupt_before=["refund_tools"],
)


def _reply(config):
    state = agent.get_state(config)
    if state.next:
        call = state.values["messages"][-1].tool_calls[0]
        return f"APPROVAL_NEEDED: refund for {call['args']}"
    return state.values["messages"][-1].content


def ask(question: str, thread_id: str = "default") -> str:
    config = {"configurable": {"thread_id": thread_id}}
    agent.invoke({"messages": [HumanMessage(content=question)]}, config)
    return _reply(config)


def approve(thread_id: str, ok: bool) -> str:
    config = {"configurable": {"thread_id": thread_id}}
    if not ok:
        last = agent.get_state(config).values["messages"][-1]
        rejected = [
            ToolMessage(content="Refund rejected by a human", tool_call_id=c["id"])
            for c in last.tool_calls
        ]
        agent.update_state(config, {"messages": rejected}, as_node="refund_tools")
    agent.invoke(None, config)
    return _reply(config)

def ask_stream(question: str, thread_id: str = "default"):
    config = {"configurable": {"thread_id": thread_id}}
    for chunk, meta in agent.stream(
        {"messages": [HumanMessage(content=question)]},
        config,
        stream_mode="messages",
    ):
        if meta.get("langgraph_node") == "llm" and chunk.content:
            yield chunk.content

    state = agent.get_state(config)
    if state.next:
        call = state.values["messages"][-1].tool_calls[0]
        yield f"APPROVAL_NEEDED: refund for {call['args']}"

