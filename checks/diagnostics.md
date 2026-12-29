# Failure context

[LogChunks 1.0.0](https://zenodo.org/records/3632351) by Carolin Brandt, Annibale Panichella and Moritz Beller provides 797 historical build logs from 80 repositories in 29 languages with human-labelled failure excerpts (CC BY 4.0). We replayed them as bytes through [agent-check](https://github.com/imraghavojha/owndesk/blob/0d9b73307b820a9a020dc5ac7b1634e34e8ab1f2/bin/agent-check) on Linux, without executing anything in the logs.

[The driver](retention.py) alternated two runs per log. Each simulated command printed the log and exited 7. The second strategy used `2>&1 | tee full` on the same output. Both strategies returned the same preview and identified all 797 failures and exit codes. Every saved file matched the source byte for byte. The median invocation cost was 12.76 ms for a regular preview and 13.87 ms with tee. These times include writing the log through the command. The replay excludes actual build time and model interaction.

We also tried alternative previews. Each one had a 4,096 byte budget. To compare the text with the human labels we decoded HTML entities, lowercased and removed punctuation and whitespace. The complete normalized excerpt occurred in 794 original logs. Three annotations could not be located. [The records](retained.jsonl) contain measurements and match flags without the log text.

| Strategy | Complete excerpt visible out of 794 |
| --- | ---: |
| Last 4 KiB | 401 |
| First 1 KiB and last 3 KiB | 344 |
| First recognized failure and last 3 KiB when the marker precedes the tail | 421 |
| Full log available on disk on request | 794 |

The marker strategy recovered 38 labels and displaced 18 relative to the tail. These scores measure text availability. They do not establish whether a model would diagnose or repair a failure. All of these archived logs exceed 4 KiB. The full logs total 182,494,552 bytes. Keep only what the task requires and remove it when finished. The default preview remains unchanged.

To repeat, download `LogChunks.zip` from the linked record. The driver verifies its SHA-256. Pass the path of the installed command or a checkout of the linked revision.

```sh
python3 checks/retention.py LogChunks.zip "$(command -v agent-check)" > run.jsonl
```
