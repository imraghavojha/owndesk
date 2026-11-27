# Benchmark

GPT-6 Luna Medium through Codex, 5 runs per task per configuration, on a 2-core Dell XPS with 4 private desktops in parallel. A hidden checker graded each run from the files and app state it left behind. Medians are per run. Input tokens include cached input.

## One tool against Cua-style drivers

Six shared tasks: web form, Obsidian notes, Galculator, Calc to PDF, schedule, budget.

| Configuration | Passes | Median input tokens | Median seconds | Median MCP calls |
|---|---:|---:|---:|---:|
| One `python` tool | 29/30 | 183,506 | 79.9 | 9.5 |
| Stock Cua Driver 0.57.0, code mode | 19/30 | 2,102,825 | 202.9 | 30 |
| Custom Cua wrapper | 3/30 | 393,141 | 72.7 | 14 |

Codex dropped the screenshots the custom wrapper returned, which explains much of its score. The stock driver had 208 undelivered screenshots across its runs.

## Text-first reads

Two releases of the same `python` tool on eight tasks: the six above plus a web shop and a docs lookup. The newer release added `browser()`, `ui()` and `windows()`.

| Release | Passes | Median seconds | Median input tokens | Median MCP calls |
|---|---:|---:|---:|---:|
| Screenshots only | 34/40 | 80.8 | 255,220 | 12.5 |
| Text-first reads | 38/40 | 61.0 | 196,978 | 9 |

The docs lookup moved from 2/5 to 5/5. These numbers come from the benchmark run before owndesk was extracted into this repository, using the same server design.
