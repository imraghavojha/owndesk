#!/usr/bin/env bash
# Opt-in diagnostic on an isolated runner. Trace source coordinates only, never command text or values.
case ${0##*/} in
    agent-desktop|session|chrome-launch)
        set -T
        # shellcheck disable=SC2016
        trap 'printf "%s %s %s %s %s\\n" "$EPOCHREALTIME" "$BASHPID" "${BASH_SOURCE[0]##*/}" "${FUNCNAME[0]:-main}" "$LINENO" >> "$HOME/coordinates"' DEBUG
        ;;
esac
