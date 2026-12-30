"""Exercise the headless tools with the independent MCP client."""
import asyncio
from contextlib import asynccontextmanager
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

TESTS = Path(__file__).resolve().parent
sys.path.insert(0, str(TESTS / ".venv/client"))
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


@asynccontextmanager
async def session(path):
    params = StdioServerParameters(command=str(TESTS.parent / "bench/agents/agent-work"), cwd=path)
    async with stdio_client(params) as pipes, ClientSession(*pipes) as client:
        await client.initialize()
        assert [t.name for t in (await client.list_tools()).tools] == ["python", "shell"]

        async def run(code, *, tool="python", failed=False):
            result = await client.call_tool(tool, {"code": code})
            assert result.isError == failed, result.content
            return result.content[0].text

        yield run


async def check(path):
    async with session(path) as first, session(path) as second:
        assert await first("import os, sys; answer=42; print(os.getcwd())") == f"{path}\n"
        assert await second("print('answer' in globals())") == "False\n"
        await first("import pickle, collections; Row=collections.namedtuple('Row', 'value')")
        assert await first("print(pickle.loads(pickle.dumps(Row(42))))") == "Row(value=42)\n"
        assert await first("import subprocess; subprocess.run(['printf','child']); os.write(2,b' err')") == "child err"
        assert "ValueError" in await first("raise ValueError('oops')", failed=True)
        assert "TimeoutError" in await first("import signal; signal.raise_signal(signal.SIGALRM)", failed=True)
        assert await first("print(answer, sys.stdin.read() == '')") == "42 True\n"
        text = await first("print('begin'); subprocess.run(['head','-c','4194304','/dev/zero']); print('end')")
        assert text.startswith("begin") and text.endswith("end\n") and "truncated" in text and len(text) < 33000
        assert await first("print('ready')") == "ready\n"

        await first("os.chdir('/'); os.environ['OW_TEST_PY'] = 'changed'")
        assert await first('pwd; test -z "$OW_TEST_PY" && cd /', tool="shell") == f"exit 0\n{path}\n"
        assert await first("echo bad >&2; exit 7", tool="shell", failed=True) == "exit 7\nbad\n"
        assert await first("pwd; printf hi > note", tool="shell") == f"exit 0\n{path}\n"
        assert await first("print(os.getcwd(), answer)") == "/ 42\n"
        assert await second("cat note", tool="shell") == "exit 0\nhi"


with TemporaryDirectory() as directory:
    asyncio.run(asyncio.wait_for(check(directory), timeout=30))
print("PASS headless shell, Python state, separate sessions, native output, errors and timeout recovery")
