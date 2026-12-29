"""Generate six balanced orders with every pair of methods adjacent once."""
import sys

arms = ("t3os", "shell", "work", "t3os-group", "shell-group", "work-group")
offset = int(sys.argv[1])
for trial in range(6):
    for n in ([1, 2, 4] if trial % 2 == 0 else [4, 2, 1]):
        for task in (("coding", "analysis") if trial % 2 == 0 else ("analysis", "coding")):
            for step in (0, 1, 5, 2, 4, 3):
                index = (step + trial + n + int(task == "analysis")) % len(arms)
                print(arms[index], task, n, offset + trial * 10)
