from pathlib import Path

import pytest

ob = pytest.importorskip("crucible.agents.ollama_bash")


def test_block_extracts_first_bash_block():
    reply = "Let me look.\n```bash\nls src\n```\nthen\n```bash\nrm -rf /\n```"
    assert ob.BLOCK.search(reply).group(1).strip() == "ls src"
    assert ob.BLOCK.search("```\npwd\n```").group(1).strip() == "pwd"
    assert ob.BLOCK.search("DONE") is None


def test_truncate_keeps_both_ends():
    text = "a" * 5000 + "b" * 5000
    out = ob.truncate(text, 1000)
    assert out.startswith("a" * 500) and out.endswith("b" * 500)
    assert "9000 characters omitted" in out
    assert ob.truncate("short", 1000) == "short"


def test_context_keeps_task_and_recent_exchanges(tmp_path):
    agent = ob.OllamaBashAgent(logs_dir=Path(tmp_path), model_name="m")
    head = [{"role": "system", "content": "S"}, {"role": "user", "content": "T"}]
    rest = [{"role": r, "content": str(i)} for i in range(40) for r in ("assistant", "user")]
    ctx = agent._context(head + rest)
    assert ctx[:2] == head
    assert ctx[2]["content"] == f"({40 - ob.KEEP_EXCHANGES} earlier steps omitted)"
    assert len(ctx) == 3 + 2 * ob.KEEP_EXCHANGES
    assert agent._context(head + rest[:4]) == head + rest[:4]
