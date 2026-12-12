"""Local-only evaluator contract tests. Never contact a provider."""
import asyncio
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from agent_eval import Player, policy
from provider import Budget

env = dict(OWNDESK_EVAL_APPROVAL="approved", OWNDESK_EVAL_MODEL="fixture", OPENAI_API_KEY=object(),
           OWNDESK_EVAL_MAX_CONTEXT="10000", OWNDESK_EVAL_INPUT_PER_MILLION="1",
           OWNDESK_EVAL_OUTPUT_PER_MILLION="5", OWNDESK_EVAL_USD=".021")
for invalid in ({}, dict(env, CI="true"), dict(env, OWNDESK_EVAL_USD="-1"),
                dict(env, OWNDESK_EVAL_APPROVAL=""), dict(env, OWNDESK_EVAL_INPUT_PER_MILLION="NaN")):
    try:
        Budget(invalid)
    except (KeyError, ValueError):
        continue
    raise AssertionError("missing approval or invalid budget accepted")

payload = dict(input=[], tool={"name": "python", "type": "function"})
budget = Budget(env)


def fixture(key, request):
    assert key is env["OPENAI_API_KEY"] and request["model"] == "fixture"
    assert not request["store"] and not request["parallel_tool_calls"]
    return dict(status="completed", usage=dict(input_tokens=1000, output_tokens=200), output=[])


assert budget.once(payload, fixture)["cost_upper_usd"] == "0.002"
assert budget.once(payload, fixture) == {"stop": "budget"}
budget = Budget(env)
try:
    budget.once(payload, lambda *_: 1/0)
except ZeroDivisionError:
    assert budget.left == budget.cap-budget.reserve
else:
    raise AssertionError("unknown provider result")


class Session:
    def __init__(self):
        self.calls = []

    async def list_tools(self):
        return SimpleNamespace(tools=[SimpleNamespace(name="python", inputSchema={}, description="fixture")])

    async def call_tool(self, name, args):
        self.calls.append((name, args["code"]))
        return SimpleNamespace(isError=False, content=[SimpleNamespace(type="text", text="synthetic")])


async def check(code, blocked):
    player = Player(dict(socket="unused"))
    driver = SimpleNamespace(session=Session(), url="", launches={("galculator",)})
    call = dict(type="function_call", call_id="test", name="python", arguments=json.dumps(dict(code=code)))

    async def offline(_socket, history, tool):
        assert tool["name"] == "python" and len(history) in (2, 4)
        prompt = history[1]["content"]
        assert "19" in prompt and "17" in prompt and "323" not in prompt
        assert "grader" not in str(history) and "receipt" not in prompt
        return dict(call=call if len(history) == 2 else None,
                    input_tokens=200, output_tokens=10, cost_upper_usd=".0001")

    with patch("agent_eval.predict", offline):
        try:
            await player.drive(driver, "calculator", Path("unused"), {}, [], [], 19, 17)
            assert not blocked and driver.session.calls == [("python", code)]
            assert player.metrics["input_tokens"] == 400 and player.metrics["model_requests"] == 2
        except policy.Bypass:
            assert blocked and driver.session.calls == []


asyncio.run(check("log(windows())", False))
asyncio.run(check("open('solution').read()", True))
print("PASS offline agent approval, budget, prompt and bypass controls. No model evaluated.")
