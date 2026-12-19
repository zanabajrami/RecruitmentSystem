import asyncio
from typing import Annotated, List, Optional, TypedDict

from langchain_core.messages import AIMessage, AnyMessage, HumanMessage
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages
from pydantic_ai.exceptions import ModelUnavailableError

from app.services.agent_memory import get_async_postgres_checkpointer
from app.services.recruiter_agent import AgentDeps, AgentResponseSchema, recruiter_agent


class RecruiterGraphState(TypedDict):
    """State persisted in Supabase PostgreSQL via LangGraph checkpointer."""

    messages: Annotated[List[AnyMessage], add_messages]
    reply: str
    referenced_ids: List[int]
    requires_confirmation: bool
    pending_action: Optional[str]


async def _run_pydantic_agent_with_retry(
    prompt: str,
    deps: AgentDeps,
    max_retries: int = 3,
) -> AgentResponseSchema:
    """Execute the PydanticAI recruiter agent with retry on transient 503 errors."""
    for attempt in range(1, max_retries + 1):
        try:
            result = await recruiter_agent.run(prompt, deps=deps)
            return result.output
        except ModelUnavailableError:
            if attempt == max_retries:
                raise
            await asyncio.sleep(1.5 * attempt)


def _build_prompt_from_state(state: RecruiterGraphState) -> str:
    """Format recent conversation messages into a clean prompt for the agent."""
    recent_messages = state.get("messages", [])[-10:]
    if not recent_messages:
        return ""
    if len(recent_messages) == 1:
        return str(recent_messages[-1].content)

    history_lines = []
    for msg in recent_messages[:-1]:
        role = "USER" if isinstance(msg, HumanMessage) else "ASSISTANT"
        history_lines.append(f"{role}: {msg.content}")

    current_message = recent_messages[-1].content
    return (
        "Conversation history:\n"
        + "\n".join(history_lines)
        + f"\n\nCurrent user message: {current_message}"
    )


def _make_agent_node(deps: AgentDeps):
    """Factory that creates the main agent node bound to request-scoped dependencies."""

    async def call_agent(state: RecruiterGraphState) -> dict:
        prompt = _build_prompt_from_state(state)
        output = await _run_pydantic_agent_with_retry(prompt, deps=deps)
        return {
            "messages": [AIMessage(content=output.reply)],
            "reply": output.reply,
            "referenced_ids": output.referenced_ids,
            "requires_confirmation": output.requires_confirmation,
            "pending_action": output.pending_action,
        }

    return call_agent


def verify_response_node(state: RecruiterGraphState) -> dict:
    """Guardrail verification node ensuring destructive actions always require confirmation."""
    pending_action = state.get("pending_action")
    requires_confirmation = state.get("requires_confirmation", False)

    if pending_action and pending_action.startswith("DELETE_JOB:"):
        requires_confirmation = True

    return {
        "requires_confirmation": requires_confirmation,
        "pending_action": pending_action,
    }


async def run_recruiter_graph(
    user_id: int,
    session_id: str,
    message: str,
    deps: AgentDeps,
) -> AgentResponseSchema:
    """Run the LangGraph workflow with persistent Supabase PostgreSQL checkpointing."""
    workflow = StateGraph(RecruiterGraphState)
    workflow.add_node("agent", _make_agent_node(deps))
    workflow.add_node("verify", verify_response_node)

    workflow.add_edge(START, "agent")
    workflow.add_edge("agent", "verify")
    workflow.add_edge("verify", END)

    # Namespace thread_id by user_id so users never share session memory
    thread_id = f"user:{user_id}:session:{session_id}"
    config = {"configurable": {"thread_id": thread_id}}

    async with get_async_postgres_checkpointer() as checkpointer:
        graph = workflow.compile(checkpointer=checkpointer)
        final_state = await graph.ainvoke(
            {"messages": [HumanMessage(content=message)]},
            config=config,
        )

    return AgentResponseSchema(
        reply=final_state["reply"],
        referenced_ids=final_state.get("referenced_ids", []),
        requires_confirmation=final_state.get("requires_confirmation", False),
        pending_action=final_state.get("pending_action"),
    )