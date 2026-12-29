# Parallel checkout

The `checkouts` job in [the manual workflow](../.github/workflows/ci.yml) exercises three pinned open source trees. Each repository is cloned to a private, temporary bare repository. The test adds one, two or four detached worktrees at the same time with default Git, `-c checkout.workers=2` or `-c checkout.workers=0`. The latter asks Git to pick a worker count. No user or repository settings are changed.

```sh
python3 -B checkout/checkout.py /path/to/repo > run.jsonl
```

Choose a trusted local source with no submodules or external filters. Allow space on the temporary volume for the object database and four full checkouts. The driver uses a fresh directory for each run. Setup and cleanup are outside the timed section. Wall and CPU time include worktree creation and the first status in each tree. There are six rounds covering every permutation. The page cache stays warm between trials.

The verifier compares Git's index to the source tree, then hashes the actual checked out files with another empty index. Each worktree stages a different value under the same filename. All values must survive until verification. Trial rows are emitted only after these checks and removal of the disposable worktrees. A complete run has one metadata row and 54 trial rows per repository.
