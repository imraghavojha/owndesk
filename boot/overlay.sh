# shellcheck shell=bash disable=SC2016
set -euo pipefail
# Sourced by the upstream VM test after the stock checks. Only a clean, disposable guest.
cd "$GITHUB_WORKSPACE"
box 'python3 - installed' < boot/inventory.py | tee reports/installed.jsonl
# Copy the same files as the focused CI package into an unprivileged account.
(
    cd focused
    sed '/^# Private desktop/,$d' AGENTS.md > shell.md
    git archive --format=tar.gz --prefix=owndesk/ --add-file=shell.md -o ../tools.tar.gz HEAD -- \
        LICENSE bin/agent-capacity bin/agent-check bin/owndesk-job
)
box 'test ! -e owndesk && tar xzf -' < tools.tar.gz
tar -cf - source | box 'tar xf -'
# No change to the agent manifest, shell startup or system services.
box 'export PATH="$HOME/owndesk/bin:$PATH"; bash -s -- own' < boot/verify.sh | tee reports/verified.txt
sed 's/sudo -n loginctl enable-linger "\$USER"/loginctl show-user "$USER" -p Linger | grep -Fx Linger=yes/' boot/jobs.sh | \
    box 'export PATH="$HOME/owndesk/bin:$PATH"; bash -s -- start linger'
sleep 31
box 'export PATH="$HOME/owndesk/bin:$PATH"; bash -s -- check linger' < boot/jobs.sh | tee reports/jobs.txt
box 'python3 - final' < boot/inventory.py | tee reports/final.jsonl
echo "Stock checks and user tools passed"
