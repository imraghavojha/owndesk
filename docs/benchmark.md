# Benchmark

For the current deterministic GUI tasks and repeatable installed checks, see [verification](verification.md). The results below are historical model runs. The [release review](https://github.com/imraghavojha/owndesk/blob/cloud/owndesk-release-candidate/docs/round2.md) separates live Luna trials on earlier builds, replays and deterministic release checks.

Run on a 2-core Dell XPS between 22 and 28 November 2026, before the code was extracted into this repository. The model was GPT-6 Luna Medium through Codex 0.171. Each configuration ran each of its tasks 5 times in a fresh session, with up to 4 desktops in parallel. A hidden checker graded each run from the files and app state it left behind, and a run that reached the result outside its assigned tool counted as a failure. Tokens, seconds and calls are medians per run. Tokens are input tokens and include cached input.

## Process

1. **Cua Driver behind a custom wrapper.** The first build put Cua Driver behind a wrapper that grew to 4,500 lines. On this private X11 desktop a screenshot, click, type, screenshot round trip took about 3.5 s through Cua against about 0.7 s with plain XTEST, and many of the screenshots the wrapper returned never reached the model.
2. **Bake-off.** Six tool designs, each in up to two Codex tool modes, on six tasks: web form, Obsidian notes, Galculator, Calc to PDF, schedule, budget.
3. **Text reads.** The winning tool then gained `browser()`, `ui()` and `windows()`, and the two releases were compared on eight tasks.

## Bake-off

| Design | Passes of 30 | Input tokens | MCP calls |
|---|---:|---:|---:|
| One `python` tool, as shipped | 27 | 197k | 9 |
| Two tools, one action per call | 27 | 604k | 27 |
| Microsoft HCU, stock | 22 | 495k | 20.5 |
| Stock Cua Driver 0.57.0 † | 19 | 2.10M | 30 |
| Cua computer-server | 17 | 487k | 24.5 |
| Custom Cua wrapper † | 4 | 261k | 8 |

† At least 208 of the stock driver's screenshots and 68 of the wrapper's never reached the model, so these scores partly reflect the client.

The `python` row is the configuration that shipped. Every other row is that design's better Codex tool mode where two were tested. The first version of the `python` tool scored 26, and the shipped version scored 29 with a Codex setting that was not kept.

## Decision

The `python` tool matched the per-action design on passes with a third of the tokens and calls. Its first version was 99 lines. It follows OpenAI's [code-execution recipe](https://developers.openai.com/api/docs/guides/tools-computer-use-integration#expose-a-code-execution-tool) and the [OSWorld](https://github.com/xlang-ai/OSWorld) PyAutoGUI action space.

## Text reads

| Release | Passes of 40 | Seconds | Input tokens | MCP calls |
|---|---:|---:|---:|---:|
| Screenshots only | 34 | 80.8 | 255k | 12.5 |
| Text first | 38 | 61.0 | 197k | 9 |

Text reads were kept for the time and tokens. The releases also differ in other fixes, and 38 against 34 passes is not a significant difference (Fisher exact p = 0.26).

## Limits

- Five runs per task, so small gaps in passes are not meaningful. 27 against 22 of 30 has p = 0.18.
- One model, short local tasks, no real logins.
- The raw runs are not in this repository.
