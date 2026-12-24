#!/usr/bin/env bash
# startline.sh: runs the start line of the Node.js egg the way the image does (echo of STARTUP without quotes, then eval) in a
# folder with none, one and two JavaScript files, with node and ts-node only pretended. Needs bash and python, no panel.
# The few empty files it makes lie in one new folder of the system's temporary folder, which it names at the end.
set -u; cd "$(dirname "$0")/.."
python=$(command -v python3 || command -v python)
line=$("$python" -I -c "import json,sys; sys.stdout.write(json.load(open('catalog/eggs/node-js-generic.json', encoding='utf-8'))['startup'])")
d=$(mktemp -d) && d=$(cd "$d" && pwd) || exit 2; bad=0; n=0
line=${line//\/usr\/local\/bin\//}; line=${line//\/home\/container/.}
try() { # <what> <MAIN_FILE> <expected runner> <files...>
    local what=$1 main=$2 want=$3 got f; shift 3
    n=$((n + 1)); mkdir "$d/$n"; for f in "$@"; do : > "$d/$n/$f"; done
    got=$(cd "$d/$n" && STARTUP="$line" MAIN_FILE=$main AUTO_UPDATE=0 NODE_PACKAGES= UNNODE_PACKAGES= NODE_ARGS= bash -c '
        node() { echo "node $1"; }; ts-node() { echo "ts-node $2"; }; npm() { :; }
        M=$(echo -e ${STARTUP} | sed -e "s/{{/\${/g" -e "s/}}/}/g"); eval ${M}' 2>&1)
    if [ "$got" = "$want ./$main" ]; then echo "right: $what"; else echo "WRONG: $what: $(echo "$got" | head -n 2)"; bad=1; fi
}
try "no JavaScript file yet" index.js node
try "one file, the main one" index.js node index.js
try "one file, not the main one" main.js node app.js
try "two files" appsx_start.js node app.js appsx_start.js
try "TypeScript beside JavaScript" bot.ts ts-node bot.ts app.js helper.js
# Luanti with its console takes no command that stops it, so the node sends an interrupt. The image has no start helper: the signal
# reaches process 1 only, which has to be the game itself and not the shell of the image.
"$python" -I -c "import json,sys; e=json.load(open('catalog/eggs/minetest.json', encoding='utf-8')); sys.stdout.write(e['config']['stop'] + '\n' + e['startup'])" > "$d/luanti"
mkdir "$d/bin"; printf '#!/usr/bin/env bash\necho "game $$"\n' > "$d/bin/luanti"; chmod +x "$d/bin/luanti"
got=$(PATH="$d/bin:$PATH" STARTUP="$(tail -n 1 "$d/luanti")" bash -c 'echo "first $$"; M=$(echo -e ${STARTUP} | sed -e "s/{{/\${/g" -e "s/}}/}/g"); eval ${M}; :' 2>&1)
first=$(echo "$got" | awk '$1 == "first" {print $2}'); game=$(echo "$got" | awk '$1 == "game" {print $2}')
if [ "$(head -n 1 "$d/luanti")" = '^C' ] && [ -n "$game" ] && [ "$first" = "$game" ]; then echo "right: Luanti gets the signal that stops it"; else echo "WRONG: Luanti: stop $(head -n 1 "$d/luanti"), shell $first, game $game"; bad=1; fi
# Redis 6 and 7 wait in its command line, below the shell of the image: an interrupt reaches nobody, the word "exit" ends it.
for egg in redis-5 redis-6 redis-7; do
    stop=$("$python" -I -c "import json,sys; sys.stdout.write(json.load(open('catalog/eggs/$egg.json', encoding='utf-8'))['config']['stop'])")
    if [ "$stop" = exit ]; then echo "right: $egg is stopped by a word"; else echo "WRONG: $egg: stop $stop"; bad=1; fi
done
# Its command line waits in raw mode on a terminal, where the line break the panel sends is not "Enter": the word needs a plain
# terminal, where redis-cli reads whole lines.
for egg in redis-5 redis-6 redis-7; do
    if grep -q '"startup": .*TERM=dumb redis-cli -p {{SERVER_PORT}}' catalog/eggs/$egg.json; then echo "right: $egg reads whole lines"; else echo "WRONG: $egg: the word would never arrive"; bad=1; fi
done
echo "(folders of this run: $d)"
exit $bad
