"""Checks every egg of the list without starting it, for a release:

    python -I scripts/check.py

1. Does each download address answer? Addresses built from the egg's own default values are filled in first, and for a
   GitHub project the newest release is asked for.
2. Does the runtime the panel would pick fit the newest version? Only where it can be read from what the makers publish:
   the version table of Mojang, the project list of PaperMC, the class version inside a jar, the runtime file inside a
   .NET archive, the engines line of a Node project. Archives are read in small pieces, never downloaded whole.
Everything that cannot be told stays "unknown". Nothing is run. Writes catalog/runtime.json and catalog/catalog.json.
GitHub is asked through `gh api` (its sign-in only raises the limit of questions)."""
import io, json, os, re, struct, subprocess, sys, urllib.error, urllib.request, zipfile
from concurrent.futures import ThreadPoolExecutor

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'catalog')
AGENT = {'User-Agent': 'egg-list-check'}


# Addresses that are only the beginning of one, or only fetched when the owner picks another branch: nothing to say about them.
NOT_ASKED = ('https://files.hypoglycemia.icu/v1/files/', 'https://raw.githubusercontent.com/PhantomBot/nightly-build/')


def get(url, headers=None, most=4_000_000):
    request = urllib.request.Request(url, headers={**AGENT, **(headers or {})})
    with urllib.request.urlopen(request, timeout=25) as answer:
        return answer.read(most)


def ask_json(url):
    try:
        return json.loads(get(url))
    except Exception:
        return None


def release(repo):
    """The newest release of a GitHub project, or None."""
    try:
        done = subprocess.run(['gh', 'api', f'repos/{repo}/releases/latest'], capture_output=True, timeout=40)
        return json.loads(done.stdout) if done.returncode == 0 else None
    except Exception:
        return None


class Remote(io.RawIOBase):
    """A file on a web server, read in pieces, so that zipfile can open it without downloading it."""

    def __init__(self, url):
        with urllib.request.urlopen(urllib.request.Request(url, headers={**AGENT, 'Range': 'bytes=0-0'}), timeout=25) as answer:
            self.url = answer.geturl()
            self.size = int(answer.headers['Content-Range'].split('/')[1])
        self.at, self.read_total, self.pieces = 0, 0, {}

    def seekable(self):
        return True

    def readable(self):
        return True

    def tell(self):
        return self.at

    def seek(self, to, whence=0):
        self.at = to + (0, self.at, self.size)[whence]
        return self.at

    def readinto(self, buffer):
        piece = 65536
        index = self.at // piece
        if self.at >= self.size:
            return 0
        if index not in self.pieces:
            self.read_total += piece
            if self.read_total > 24_000_000:
                raise OSError('too much to read')
            end = min(self.size, (index + 1) * piece) - 1
            self.pieces[index] = get(self.url, {'Range': f'bytes={index * piece}-{end}'}, piece)
        data = self.pieces[index][self.at - index * piece:][:len(buffer)]
        buffer[:len(data)] = data
        self.at += len(data)
        return len(data)


def java_of_jar(url):
    with zipfile.ZipFile(io.BufferedReader(Remote(url), 65536)) as jar:
        manifest = jar.read('META-INF/MANIFEST.MF').decode('utf8', 'replace').replace('\r\n ', '').replace('\n ', '')
        main = re.search(r'^Main-Class:\s*(\S+)', manifest, re.M).group(1)
        head = jar.read(main.replace('.', '/') + '.class')[:8]
        return struct.unpack('>H', head[6:8])[0] - 44


def dotnet_of_zip(url):
    with zipfile.ZipFile(io.BufferedReader(Remote(url), 65536)) as archive:
        for name in archive.namelist():
            if name.endswith('.runtimeconfig.json'):
                options = json.loads(archive.read(name).decode('utf-8-sig'))['runtimeOptions']
                if options.get('includedFrameworks'):
                    return 0  # brings its own runtime
                frameworks = options.get('frameworks') or [options['framework']]
                return max(int(f['version'].split('.')[0]) for f in frameworks)
    return None


def mojang():
    table = ask_json('https://piston-meta.mojang.com/mc/game/version_manifest_v2.json')
    latest = table['latest']['release']
    entry = next(v for v in table['versions'] if v['id'] == latest)
    return latest, ask_json(entry['url'])['javaVersion']['majorVersion']


def papermc(project):
    """(the newest version, the Java it asks for), from the public project list of PaperMC."""
    versions = ask_json(f'https://fill.papermc.io/v3/projects/{project}/versions')
    for item in (versions or {}).get('versions', []):
        builds = item.get('builds')
        java = ((item.get('version') or {}).get('java') or {}).get('version', {}).get('minimum')
        if builds and java:
            return item['version']['id'], java
    return None


# Eggs that fetch the newest Minecraft unless told otherwise.
NEWEST_MINECRAFT = ['paper', 'purpur', 'vanilla-minecraft', 'fabric', 'quilt', 'spigot', 'purpur-geyser-floodgate', 'canvasmc', 'forge-minecraft', 'neoforge', 'arclight', 'vanillacord']
PAPERMC = {'paper': 'paper', 'folia': 'folia', 'velocity': 'velocity', 'waterfall': 'waterfall', 'travertine': 'travertine'}
# Projects whose newest release on GitHub is what the egg fetches: slug -> (repository, pattern of the file).
JARS = {
    'mindustry': ('Anuken/Mindustry', r'^server-release\.jar$'), 'lavalink': ('lavalink-devs/Lavalink', r'^Lavalink\.jar$'),
    'jmusicbot': ('jagrosh/MusicBot', r'\.jar$'), 'viaproxy': ('ViaVersion/ViaProxy', r'^ViaProxy-[\d.]+\.jar$'),
    'phantombot': ('PhantomBot/PhantomBot', None), 'reposilite': ('dzikoysk/reposilite', r'-all\.jar$'),
    'glowstone': ('GlowstoneMC/Glowstone', r'\.jar$'), 'ree6': ('Ree6-Applications/Ree6', r'\.jar$'),
}
DOTNET = {
    'tshock': ('Pryaxis/TShock', r'linux-amd64.*\.zip$|linux-x64.*\.zip$'), 'among-us-impostor-server': ('Impostor/Impostor', r'linux[-_]x64\.tar|linux[-_]x64\.zip'),
    'assetto-corsa-freeroam-ai': ('compujuckel/AssettoServer', r'linux-x64\.zip$'), 'ksp-lmp': ('LunaMultiplayer/LunaMultiplayer', r'Server.*\.zip$'),
    'tmodloader': ('tModLoader/tModLoader', r'^tModLoader\.zip$'), 'rimworld-together': ('RimworldTogether/Rimworld-Together', r'linux.*x64.*\.zip$'),
}


NODE = {'bettercrewlink-server': 'OhMyGuus/BetterCrewLink-server', 'crewlink-server': 'ottomated/CrewLink-server', 'game-server-watcher': 'a-sync/game-server-watcher',
        'sogebot': 'sogebot/sogeBot', 'gryt-server': 'Gryt-chat/server', 'mendil': 'ulaski/mendil', 'clusterio': 'clusterio/clusterio', 'muse': 'museofficial/muse', 'voicetwine': 'Twijn/VoiceTwine', 'dynamica': 'Sorrow446/dynamica'}


def node_of(repo):
    """(majors the engines line allows, the line), from package.json of the project, or None."""
    package = ask_json(f'https://raw.githubusercontent.com/{repo}/HEAD/package.json')
    line = ((package or {}).get('engines') or {}).get('node')
    if not line:
        return None
    allowed = set()
    for part in str(line).split('||'):
        low, high = 0, 99
        for sign, major in re.findall(r'(>=|<=|>|<|\^|~|=)?\s*v?(\d+)(?:\.[\dx*]+)*', part):
            major = int(major)
            if sign in ('>=', '>'):
                low = major
            elif sign == '<':
                high = major - 1
            elif sign == '<=':
                high = major
            else:
                low = high = major
        allowed.update(range(low, high + 1))
    return sorted(allowed), str(line)


def offered(entry, family):
    """The versions of a runtime the egg offers, the default first."""
    return [int(m.group(1)) for image in entry['images'].values() if (m := re.search(family + r'_(\d+)', image))]


def runtime_of(entry, newest):
    slug = entry['slug']
    try:
        if slug in NODE and offered(entry, 'nodejs') and (found := node_of(NODE[slug])):
            have = offered(entry, 'nodejs')
            need = have[0] if have[0] in found[0] else next((m for m in sorted(have, reverse=True) if m in found[0]), found[0][0])
            return 'nodejs', need if have[0] not in found[0] else min(found[0]), f'engines "{found[1]}" of {NODE[slug]}'
        if offered(entry, 'java') or offered(entry, 'dotnet'):
            if slug in PAPERMC and (found := papermc(PAPERMC[slug])):
                return 'java', found[1], f'PaperMC project list, {found[0]}'
            if slug in NEWEST_MINECRAFT:
                return 'java', newest[1], f'version table of Mojang, {newest[0]}'
            table, family, read = (JARS, 'java', java_of_jar) if slug in JARS else (DOTNET, 'dotnet', dotnet_of_zip) if slug in DOTNET else (None, None, None)
            if table is None or table[slug][1] is None:
                return None
            latest = release(table[slug][0])
            asset = next((a for a in (latest or {}).get('assets', []) if re.search(table[slug][1], a['name'], re.I)), None)
            if asset is None or not asset['name'].lower().endswith(('.zip', '.jar')):
                return None
            need = read(asset['browser_download_url'])
            return (family, need, f"{table[slug][0]} {latest['tag_name']}, {asset['name']}") if need is not None else None
    except Exception as error:
        print('  cannot read', slug, type(error).__name__, str(error)[:90], file=sys.stderr)
    return None


def reach(url):
    for method in ('HEAD', 'GET'):
        try:
            request = urllib.request.Request(url, method=method, headers={**AGENT, 'Range': 'bytes=0-0'})
            with urllib.request.urlopen(request, timeout=12):
                return 'yes'
        except urllib.error.HTTPError as error:
            if method == 'GET':
                return 'no' if error.code in (404, 410) else 'unknown'
        except Exception:
            if method == 'GET':
                return 'unknown'
    return 'unknown'


def filled(egg):
    """(addresses with the egg's own default values filled in, GitHub projects whose releases the script asks for)."""
    script = str(egg['scripts']['installation'].get('script') or '').replace('\r', '').replace('\\\n', ' ')
    values = {v['env_variable']: str(v.get('default_value') or '') for v in egg['variables']}
    # Plain assignments of the script itself, one level deep.
    # "latest" is a word the script turns into something else, never part of an address.
    values = {name: value for name, value in values.items() if value.lower() not in ('latest', 'recommended', 'stable')}
    for name, value in re.findall(r'^\s*(?:export\s+)?([A-Za-z_]\w*)=["\']?([^"\'\s$`;()]+)["\']?\s*$', script, re.M):
        if value.lower() not in ('latest', 'recommended', 'stable'):
            values.setdefault(name, value)

    def fill(text):
        return re.sub(r'\$\{?([A-Za-z_]\w*)\}?|\{\{([A-Za-z_]\w*)\}\}', lambda m: values.get(m.group(1) or m.group(2)) or m.group(0), text)

    addresses, projects = set(), set()
    for line in script.split('\n'):
        if line.lstrip().startswith('#'):
            continue
        for repo in re.findall(r'api\.github\.com/repos/([^\s"\'`)/]+/[^\s"\'`)/]+)/releases', fill(line)):
            if not re.search(r'[$\[\]{}]', repo):
                projects.add(repo)
        if not re.search(r'\b(curl|wget|git\s+clone)\b', line):
            continue
        for url in re.findall(r"""https?://[^\s"'`)(<>|;\\]+""", fill(line)):
            url = url.rstrip('.,:')
            if not (url.endswith('/') or url.startswith(NOT_ASKED) or re.search(r'[$\[\]{}*^]|localhost|127\.0|0\.0\.0\.0|example\.com|/api/|api\.', url)):
                addresses.add(url)
    return sorted(addresses), sorted(projects)


def main():
    listing = json.load(open(os.path.join(OUT, 'catalog.json'), encoding='utf8'))
    entries = listing['eggs']
    eggs = {e['slug']: json.load(open(os.path.join(OUT, 'eggs', e['slug'] + '.json'), encoding='utf8')) for e in entries}
    found = {slug: filled(egg) for slug, egg in eggs.items()}
    urls = sorted({u for a, _ in found.values() for u in a})
    repos = sorted({r for _, p in found.values() for r in p})
    with ThreadPoolExecutor(8) as pool:
        answers = dict(zip(urls, pool.map(reach, urls)))
        releases = dict(zip(repos, pool.map(lambda r: 'yes' if release(r) else 'unknown', repos)))
    newest = mojang()
    with ThreadPoolExecutor(6) as pool:
        needs = dict(zip(eggs, pool.map(lambda e: runtime_of(e, newest), entries)))
    report = {}
    gone = {slug: [u for u in found[slug][0] if answers[u] == 'no'] for slug in found}
    left_file = os.path.join(OUT, 'left-out.json')
    left = json.load(open(left_file, encoding='utf8'))
    # The rule of the list: an egg whose file is gone cannot be installed, so it is not offered.
    for e in [e for e in entries if gone[e['slug']]]:
        print('left out', e['slug'], gone[e['slug']])
        left.append({'source': e['source'], 'path': e['path'], 'name': e['name'], 'why': 'a file its installation needs is gone: ' + ', '.join(gone[e['slug']])})
        os.remove(os.path.join(OUT, 'eggs', e['slug'] + '.json'))
        entries.remove(e)
    json.dump(left, open(left_file, 'w', encoding='utf8', newline='\n'), indent=1)
    eggs = {e['slug']: eggs[e['slug']] for e in entries}
    for e in entries:
        slug = e['slug']
        addresses, projects = found[slug]
        dead = [u for u in addresses if answers[u] == 'no']
        all_answers = [answers[u] for u in addresses] + [releases[r] for r in projects]
        e['dead'] = dead
        e['checks']['address'] = 'no' if dead else 'yes' if all_answers and all(a == 'yes' for a in all_answers) else 'unknown'
        need = needs[slug]
        e['checks']['runtime'] = 'unknown'
        e.pop('runtime', None)
        if need:
            family, major, source = need
            have = offered(e, family)
            if have and major:
                e['checks']['runtime'] = 'yes' if have[0] >= major else 'no'
                e['runtime'] = {'family': family, 'needs': major, 'offered': have[0], 'highest': max(have)}
            elif have:
                e['checks']['runtime'] = 'yes'
            report[slug] = {'name': e['name'], 'family': family, 'needs': major, 'default': have[0] if have else None, 'highest': max(have, default=None), 'read_from': source}
    json.dump(report, open(os.path.join(OUT, 'runtime.json'), 'w', encoding='utf8', newline='\n'), indent=1, sort_keys=True)
    json.dump(listing, open(os.path.join(OUT, 'catalog.json'), 'w', encoding='utf8', newline='\n'), ensure_ascii=False, separators=(',', ':'))
    subprocess.run([sys.executable, '-I', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'list.py')], check=True)
    for key in ('address', 'runtime'):
        values = [e['checks'][key] for e in entries]
        print(key, {v: values.count(v) for v in ('yes', 'no', 'unknown')})
    print('dead', {e['slug']: e['dead'] for e in entries if e['dead']})
    print('does not fit', {s: r for s, r in report.items() if r['needs'] and r['default'] and r['default'] < r['needs']})


main()
