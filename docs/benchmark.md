# Benchmark

Run on a 2-core Dell XPS between 22 and 28 November 2026, before the code was extracted into this repository. The model was GPT-6 Luna Medium through Codex 0.171. Each configuration ran every task 5 times in a fresh session, with up to 4 desktops in parallel. A hidden checker graded each run from the files and app state it left behind. Token counts are median input per run and include cached input.

## Process

1. **Cua Driver behind a custom wrapper.** The first build put Cua Driver behind a wrapper that grew to 4,500 lines. On this private X11 desktop Cua's foreground input took 3.4 s per click-and-type round trip against 0.7 s for plain XTEST, and Codex dropped most of the screenshots the wrapper returned.
2. **Bake-off.** Six tool designs, each in up to two Codex tool modes, on six tasks: web form, Obsidian notes, Galculator, Calc to PDF, schedule, budget.
3. **Text reads.** The winning tool then gained `browser()`, `ui()` and `windows()`, and the two releases were compared on eight tasks.

## Bake-off

| Design | Passes of 30 | Input tokens | MCP calls |
|---|---:|---:|---:|
| One `python` tool, as shipped | 27 | 197k | 9 |
| Two tools, one action per call | 27 | 604k | 27 |
| Microsoft HCU, stock | 22 | 495k | 20.5 |
| Stock Cua Driver 0.57.0 † | 19 | 2.10M | 30 |
| Custom Cua wrapper † | 4 | 261k | 8 |

† Codex dropped screenshots from these two, so the model worked mostly blind. Their scores say more about the client than the tool.

Each row is the better of that design's two tool modes. The first version of the `python` tool scored 26, and the shipped version scored 29 with a Codex setting that was not kept.

## Decision

The `python` tool matched the per-action design on passes with a third of the tokens and calls, in 99 lines of code. It follows OpenAI's [code-execution recipe](https://developers.openai.com/api/docs/guides/tools-computer-use-integration#expose-a-code-execution-tool) and the [OSWorld](https://github.com/xlang-ai/OSWorld) PyAutoGUI action space.

## Text reads

| Release | Passes of 40 | Seconds | Input tokens | MCP calls |
|---|---:|---:|---:|---:|
| Screenshots only | 34 | 80.8 | 255k | 12.5 |
| Text first | 38 | 61.0 | 197k | 9 |

Text reads were kept for the time and tokens. The difference in passes is within noise.

## Limits

- Five runs per task. A gap of fewer than about six passes in 30 is not meaningful.
- One model, short local tasks, no real logins.
- The raw runs are not in this repository.
