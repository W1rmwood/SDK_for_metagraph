import argparse
import asyncio
import os

from langgraph.graph import END, START, StateGraph

from metagraph_sdk import MetagraphClient, MemoryScope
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
    if __name__ == "__main__":
        pass
    return graph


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
    args = parser.parse_args()

    fact = getattr(args, "fact", None)
    query = getattr(args, "query", "Python programming language preference")
    result = asyncio.run(run(args.mode, fact, query))
    print(result)


if __name__ == "__main__":
    main()
