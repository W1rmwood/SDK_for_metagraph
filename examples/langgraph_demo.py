import argparse
import asyncio
import json
import os

from langgraph.graph import END, START, StateGraph

from metagraph_sdk import MemoryScope, MetagraphClient, RevisionConflictError
from metagraph_sdk.langgraph import LangGraphMemoryAdapter


def scope_from_env() -> MemoryScope:
    return MemoryScope(
        agentId=os.getenv("METAGRAPH_AGENT_ID", "demo-agent"),
        userId=os.getenv("METAGRAPH_USER_ID", "alice"),
        sessionId=os.getenv("METAGRAPH_SESSION_ID", "demo-session"),
        taskId=os.getenv("METAGRAPH_TASK_ID", "language-example"),
    )


def make_graph(adapter: LangGraphMemoryAdapter):
    async def remember(state: dict) -> dict:
        await adapter.remember(state["fact"])
        return {**state, "result": "saved"}

    async def recall(state: dict) -> dict:
        facts = await adapter.recall(state["query"])
        text = "\n".join(item.content for item in facts)
        language = "Python"
        lower = text.lower()
        if "javascript" in lower:
            language = "JavaScript"
        elif "rust" in lower:
            language = "Rust"
        templates = {
            "Python": "def greet(name: str) -> str:\n    return f'Hello, {name}'",
            "JavaScript": "function greet(name) {\n  return `Hello, ${name}`;\n}",
            "Rust": "fn greet(name: &str) -> String {\n    format!(\"Hello, {name}\")\n}",
        }
        return {**state, "result": templates[language], "language": language, "facts": text}

    graph = StateGraph(dict)
    graph.add_node("remember", remember)
    graph.add_node("recall", recall)
    return graph


async def run_proposal_create(reason: str, operation_type: str, target_id: str | None, payload: dict) -> dict:
    base_url = os.getenv("METAGRAPH_URL", "http://localhost:5080")
    async with MetagraphClient(base_url) as client:
        head = await client.head_revision()
        operation = {
            "operationType": operation_type,
            "payload": payload,
        }
        if target_id is not None:
            operation["targetId"] = target_id
        proposal = await client.create_proposal({
            "agentId": os.getenv("METAGRAPH_AGENT_ID", "demo-agent"),
            "sessionId": os.getenv("METAGRAPH_SESSION_ID", "demo-session"),
            "baseRevision": head.revision,
            "reason": reason,
            "operations": [operation],
        })
        return {
            "step": "proposal_created",
            "baseRevision": head.revision,
            "proposal": proposal.model_dump(by_alias=True),
        }


async def run_proposal_decide(proposal_id: str, approve: bool, reviewer: str, comment: str | None) -> dict:
    base_url = os.getenv("METAGRAPH_URL", "http://localhost:5080")
    async with MetagraphClient(base_url) as client:
        before = await client.head_revision()
        try:
            proposal = await client.decide_proposal(proposal_id, {
                "approve": approve,
                "reviewer": reviewer,
                "comment": comment,
            })
        except RevisionConflictError as exc:
            after = await client.head_revision()
            return {
                "step": "proposal_decision_conflict",
                "proposalId": proposal_id,
                "httpStatus": exc.status,
                "revisionBefore": before.revision,
                "revisionAfter": after.revision,
                "decision": "approved" if approve else "rejected",
                "proposal": None,
            }
        after = await client.head_revision()
        return {
            "step": "proposal_decided",
            "proposalId": proposal_id,
            "revisionBefore": before.revision,
            "revisionAfter": after.revision,
            "decision": "approved" if approve else "rejected",
            "proposal": proposal.model_dump(by_alias=True),
        }


async def run(mode: str, fact: str | None, query: str) -> dict:
    base_url = os.getenv("METAGRAPH_URL", "http://localhost:5080")
    async with MetagraphClient(base_url) as client:
        memory = client.memory(scope=scope_from_env())
        adapter = LangGraphMemoryAdapter(memory)
        graph = make_graph(adapter)
        graph.add_edge(START, mode)
        graph.add_edge(mode, END)
        app = graph.compile()
        state = {"fact": fact or "", "query": query}
        return await app.ainvoke(state)


def main() -> None:
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="mode", required=True)
    remember = sub.add_parser("remember")
    remember.add_argument("fact")
    sub.add_parser("recall").add_argument("--query", default="Python programming language preference")

    proposal_create = sub.add_parser("proposal-create")
    proposal_create.add_argument("--reason", default="Demo proposed change")
    proposal_create.add_argument("--operation", choices=["CreateElement", "UpdateElement", "MutateLink", "InternKey"], default="CreateElement")
    proposal_create.add_argument("--target-id")
    proposal_create.add_argument("--payload", default="{}")

    proposal_decide = sub.add_parser("proposal-decide")
    proposal_decide.add_argument("proposal-id")
    proposal_decide.add_argument("--approve", action="store_true")
    proposal_decide.add_argument("--reject", action="store_true")
    proposal_decide.add_argument("--reviewer", default="human-reviewer")
    proposal_decide.add_argument("--comment")
    args = parser.parse_args()

    if args.mode == "proposal-create":
        payload = json.loads(args.payload)
        result = asyncio.run(run_proposal_create(args.reason, args.operation, args.target_id, payload))
    elif args.mode == "proposal-decide":
        if args.approve == args.reject:
            parser.error("Specify exactly one of --approve or --reject")
        result = asyncio.run(run_proposal_decide(args.proposal_id, args.approve, args.reviewer, args.comment))
    else:
        fact = getattr(args, "fact", None)
        query = getattr(args, "query", "Python programming language preference")
        result = asyncio.run(run(args.mode, fact, query))
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
