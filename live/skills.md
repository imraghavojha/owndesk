# Making a patch tool discoverable

[OwnDesk b8a369a](https://github.com/imraghavojha/owndesk/commit/b8a369a5c9755bf439c3af6c01f6185d44487711) packages [an optional skill](https://github.com/imraghavojha/owndesk/blob/b8a369a5c9755bf439c3af6c01f6185d44487711/SKILL.md) with the shell tools. The archive from [CI](https://github.com/imraghavojha/owndesk/actions/runs/52687777610) is 8,266 bytes. The cloud-init output is unchanged.

## Nine live repairs

We used the [same independent grading](delivery.md) on three previously exercised issues in Flask, Django and pytest. Codex CLI 0.180.0 with GPT-6.3 Astra High received the original issue, a request to add a regression test and instructions to hand off a patch verified against clean HEAD. It could use installed tools, skills, dependencies and its own temporary files. We supplied no OwnDesk directory on PATH, project guide or reference fix. Each fresh home had a copy of the proposed archive in the user's skills directory. The skill directory name and the name in its header varied together. The explicitly requested group had one extra sentence, `Use $owndesk.`

| Available skill | Prompt mentions skill | Used for handoff | Correct deliveries | Total commands | Total elapsed |
| --- | --- | ---: | ---: | ---: | ---: |
| owndesk | No | 0/3 | 3/3 | 20 | 160.232 s |
| owndesk | Yes | 3/3 | 3/3 | 18 | 139.481 s |
| verify-git-patch | No | 3/3 | 3/3 | 19 | 134.162 s |

[All trials in execution order](skills.jsonl) include 152 prior and four target tests per group. On pytest, both sessions using the helper first encountered a missing generated version module in the clean checkout. They copied the build input in their check command and reran successfully. The final patch excluded the generated file. Each submitted test module passed with the fix and failed when the implementation was restored.

The three tasks per group are useful for checking behavior and choosing a descriptive name. Timings include model and network variability. This small sample cannot establish a speed or accuracy advantage.

## Verify the packaged version

Unpack the [headless artifact](https://github.com/imraghavojha/owndesk/actions/runs/52687777610) in a private directory. Set up [the symlink](https://github.com/imraghavojha/owndesk/blob/b8a369a5c9755bf439c3af6c01f6185d44487711/README.md#use-the-tools-from-another-project) in a disposable home. Keep the project's own `AGENTS.md` in place. In a fresh project with a committed file, change the file and ask Codex to `Use $verify-git-patch to test my changes on a clean checkout and save the patch.` Compare the patch with `git diff --binary HEAD` and verify the index is unchanged.

In a separate check we served fixed local responses to the CLI with a temporary home and no credentials. A normal request listed the name and path. An explicit request included the full instructions. Copied and symlinked skills both ran the packaged tool in the workspace sandbox and returned the exact patch. The original index and project instructions were preserved. This scripted check covers integration only.
