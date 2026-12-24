#!/usr/bin/env bash
# real.sh <panel> slug...: adds each egg, creates a server, installs it, starts it, says what the panel shows, and takes
# the server and the egg away again, one at a time. Needs Docker images and time; never give it an egg that needs a
# licence or terms to be accepted. MEMORY=768 WAIT=30 (tries of 5 s for the start) IMAGE="Nodejs 22" can be set.
set -u; cd "$(dirname "$0")"; export MSYS_NO_PATHCONV=1
panel=${1:?which panel}; shift; box=$panel-panel-1; bad=0
docker cp live.php "$box":/tmp/library-live.php || exit 1
L() { docker exec -e IMAGE="${IMAGE:-}" "$box" timeout 120 php /tmp/library-live.php "$@" 2>&1; }
for slug in "$@"; do
    echo "=== $slug $(date +%T)"
    L make "$slug" "${MEMORY:-768}" | cut -c1-200
    for i in $(seq 1 90); do s=$(L look "$slug"); case "$s" in *installing*) sleep 8 ;; *) break ;; esac; done
    state=failed
    case "$s" in *" ready "*)
        # The two empty "your own program" eggs get a few lines that say the words they wait for.
        [ "$slug" = node-js-generic ] && L write "$slug" /index.js "require('http').createServer((q,r)=>r.end('ok')).listen(process.env.SERVER_PORT,()=>console.log('change this text 1'))" >/dev/null
        [ "$slug" = python-generic ] && L write "$slug" /app.py "print('change this part', flush=True); import time; time.sleep(3600)" >/dev/null
        [ "$slug" = rust-generic ] && L write "$slug" /Cargo.toml $'[package]\nname = "hello"\nversion = "0.1.0"\nedition = "2021"\n' >/dev/null &&
            L write "$slug" /src/main.rs 'fn main() { println!("change this part"); std::thread::sleep(std::time::Duration::from_secs(3600)); }' >/dev/null
        L start "$slug" >/dev/null
        for i in $(seq 1 "${WAIT:-30}"); do sleep 5; s=$(L look "$slug"); case "$s" in *" running "*) state=running; break ;; esac; done
        docker logs --tail 12 "${s%% *}" 2>&1 | cut -c1-200 ;;
    esac
    echo "$slug: $state (${s:0:120})"; [ $state = running ] || bad=1
    [ "${KEEP:-}" = 1 ] || { L stop "$slug" >/dev/null; sleep 6; L kill "$slug" >/dev/null; L drop "$slug" | tail -n 1; }
done
docker exec "$box" rm -f /tmp/library-live.php
exit $bad
