#!/usr/bin/env bash
# run.sh <panel> [part ...]: every test of Game Library on a test panel with the extension installed (byteprint-live2 ...).
# Takes away only what it made (the route tests work in a transaction that is rolled back). Never point it at a panel
# people use. Parts: list start words units catalogue routes. Real starts take long and are not part of it: see tests/real.sh.
set -u; cd "$(dirname "$0")"; export MSYS_NO_PATHCONV=1
panel=${1:?which panel, e.g. byteprint-live2}; shift; box=$panel-panel-1
parts=${*:-list start words units catalogue routes}
dir=/tmp/library-run$$-$RANDOM
bad=0
docker exec "$box" php -v >/dev/null 2>&1 || { echo "setup: the panel $box does not answer"; exit 1; }
docker exec "$box" test -d /app/extensions/library || { echo "setup: Game Library is not installed on $panel"; exit 1; }
tidy() { docker exec "$box" rm -rf "$dir"; }
trap 'tidy; exit 143' INT TERM HUP
docker exec "$box" mkdir -p "$dir" && tar -C .. -cf - catalog tests resources | docker exec -i "$box" tar -C "$dir" -xf - || { echo "setup: the files could not be copied"; tidy; exit 1; }
inside() { local most=$1; shift; docker exec "$box" timeout "$most" php "$@" 2>&1; }
# One line for each part: what it counted. Only an exit code of 0 with nothing wrong is right.
told() { # <part> <code> <output>
    local end; end=$(echo "$3" | grep -E '^[0-9]+ asked, [0-9]+ wrong$' | tail -n 1)
    if [ "$2" = 0 ] && [ "${end#* asked, }" = "0 wrong" ]; then echo "$1: ${end%% *} right"
    elif [ -n "$end" ]; then echo "$1: WRONG, $end"; echo "$3" | grep '^WRONG' | head -n 8; bad=1
    else echo "$1: did not run to the end (code $2)"; echo "$3" | grep -v '^ *$' | tail -n 8; bad=1; fi
}
for part in $parts; do
    case $part in
        list)
            python=$(command -v python3 || command -v python)
            if [ -z "$python" ]; then echo "list: skipped, there is no python on this computer"; bad=1; continue; fi
            cp ../src/list.json ../src/list.json.was && "$python" -I ../scripts/list.py
            if cmp -s ../src/list.json ../src/list.json.was; then echo "list: the page's cards are those of the catalogue"
            else echo "list: WRONG, src/list.json was out of date (now written again, build and install anew)"; bad=1; fi
            rm -f ../src/list.json.was
            # We name and offer only our own messenger; the one word left is a build switch that turns the other one off.
            named=$(grep -rIoi 'discord[a-z_]*' ../catalog/eggs ../catalog/catalog.json ../catalog/games.json ../catalog/own ../src ../resources ../README.md | grep -v 'DISCORD_RPC$' | head -n 5)
            accepted=$(grep -rlE 'license_accepted=1|"default_value": *"accept"|eula=true' ../catalog/eggs | head -n 5)
            if [ -z "$accepted" ]; then echo "licences: none is accepted for the owner"; else echo "licences: WRONG, accepted in: $accepted"; bad=1; fi
            if [ -z "$named" ]; then echo "names: no other messenger is named"; else echo "names: WRONG, another messenger is named:"; echo "$named"; bad=1; fi ;;
        start) if bash startline.sh; then echo "start: the Node.js start line is right"; else echo "start: WRONG"; bad=1; fi ;;
        words) out=$(inside 120 "$dir/tests/words.php" "$dir"); told words $? "$out" ;;
        units) out=$(inside 200 "$dir/tests/units.php"); told units $? "$out" ;;
        catalogue) out=$(inside 300 "$dir/tests/catalogue.php" "$dir/catalog"); told catalogue $? "$out" ;;
        routes) out=$(inside 400 "$dir/tests/ask.php"); told routes $? "$out" ;;
        *) echo "$part: there is no such part"; bad=1 ;;
    esac
done
tidy
exit $bad
