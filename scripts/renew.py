#!/usr/bin/env python3
"""Renews the signed-off list of eggs for a release.

    python -I scripts/renew.py <folder with clones> [--registry] [--commit]

The folder holds one git clone per source, named owner_repo. Eggs are read from the commit named in
catalog/sources.json (--commit takes the clones' present commit and writes it there), copied byte for byte into
catalog/eggs and listed with their SHA-256 in catalog/catalog.json. --registry asks every container registry
whether the images exist and for which processors; without it catalog/images.json is used as it is.
Nothing from the repositories is run.
"""
import hashlib, json, os, re, subprocess, sys, urllib.error, urllib.request

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(HERE, 'catalog')
SOURCES = ['pterodactyl/game-eggs', 'pterodactyl/application-eggs', 'pterodactyl/generic-eggs',
           'pelican-eggs/games-steamcmd', 'pelican-eggs/minecraft', 'pelican-eggs/games-standalone', 'pelican-eggs/voice',
           'pelican-eggs/generic', 'pelican-eggs/chatbots', 'pelican-eggs/software', 'pelican-eggs/database',
           'pelican-eggs/storage', 'pelican-eggs/monitoring']
MAX_BYTES = 200_000

# Folders that are left out, with the reason.
SKIP = {'/discord/': 'made for another chat service; the Zrzur Bot egg is offered instead',
        '/outdated/': 'marked outdated by its collection', '/feather/': 'not in the form the panel reads'}
# Second copies under another name in the other collection.
# Started by us and did not come up, with no change of ours that would help.
BROKEN = dict.fromkeys(['application-eggs/rabbitmq/egg-rabbit-m-q.json', 'software/rabbitmq/egg-pterodactyl-rabbit-m-q.json'],
                       'started by us: the newest version needs a newer Erlang than the egg offers')
SKIP_PATHS = {'games-steamcmd/icarus/', 'database/nosql/mongodb/egg-mongo-d-b.json', 'database/sql/mariadb/egg-maria-d-b10-3', 'generic/java/'}

BROKEN.update(dict.fromkeys(['application-eggs/uptime-kuma/egg-uptime-kuma.json', 'software/uptime-kuma/egg-pterodactyl-uptime-kuma.json'], 'started by us: the newest version needs a newer Node.js than the egg offers'))

# The order in which the well known come first. Matched against the name, lower case.
FAMOUS = [r'^paper$', r'^purpur$', r'^vanilla minecraft|^minecraft vanilla', r'^fabric$', r'^forge minecraft$|^forge$|^forge enhanced', r'^neoforge', r'^vanilla bedrock$', r'^velocity',
          r'^rust$', r'^palworld$', r'^valheim vanilla|^valheim$', r'ark.*evolved', r'ark.*ascended', r'^counter.?strike ?2', r'^garr', r'^five ?m', r'^redm',
          r'terraria vanilla|^terraria$', r'tshock', r'tmodloader', r'7 days', r'project zomboid', r'^satisfactory', r'^factorio$', r'^dayz', r'^arma 3', r'reforger',
          r'^enshrouded', r'v ?rising', r'^unturned', r'conan exiles', r"don't starve", r'^team fortress', r'^squad$', r'scp', r'^hytale', r'^mumble', r'teamspeak 3 server$|^teamspeak ?3 ?$|teamspeak3',
          r'^node\.?js generic|nodejs', r'python', r'^java', r'mariadb 11\.4|mariadb', r'postgres 16', r'redis.?7', r'mongodb 8', r'^left 4 dead 2', r'sons of the forest', r'^the forest', r'satisfactory', r'^soulmask', r'^vintage', r'^core keeper', r'^barotrauma', r'^the isle', r'^space engineers', r'^mordhau', r'^insurgency']

GROUP_BY_FOLDER = {
    'survival': ['7_days_to_die', 'abiotic_factor', 'ark_survival_ascended', 'ark_survival_evolved', 'ark', 'aska', 'conan_exiles', 'core_keeper', 'craftopia', 'cryofall', 'dayz', 'dead_matter', 'dont_starve', 'empyrion', 'enshrouded', 'frozen_flame', 'humanitz', 'hurtworld', 'icarus', 'longvinter', 'myth_of_empires', 'night_of_the_dead', 'no_one_survived', 'palworld', 'pixark', 'plains_of_pain', 'project_zomboid', 'return_to_moria', 'smalland_survive_the_wilds', 'sonsoftheforest', 'soulmask', 'subnautica_nitrox_mod', 'sunkenland', 'the_forest', 'the_isle', 'thefront', 'unturned', 'valheim', 'vein', 'v_rising', 'windrose', 'path_of_titans', 'rust', 'scum', 'aloft', 'subsistence', 'runescape_dragonwilds', 'nightingale', 'romestead', 'solace_crafting', 'voyagers_of_nera', 'astroneer'],
    'shooters': ['americas_army', 'arma', 'banana_shooter', 'battalion_legacy', 'black_mesa', 'cod', 'contagion', 'counter_strike', 'cs2d', 'cubeengine', 'doom', 'fof', 'ground_branch', 'half_life_2_deathmatch', 'hlds_server', 'holdfast', 'insurgency_sandstorm', 'insurgency', 'killing_floor_2', 'left4dead', 'left4dead_2', 'mohaa', 'mordhau', 'nmrih', 'no_love_lost', 'open_fortress', 'openarena', 'onset', 'operation_harsh_doorstop', 'pavlov_vr', 'post_scriptum', 'quake_live', 'r5reloaded', 'scpsl', 'soldat', 'soldat_2', 'sourcecoop', 'squad', 'team_fortress_2', 'team_fortress_2_classic', 'urbanterror', 'wolfenstein_enemy_territory', 'xonotic', 'nazi_zombies_portable', 'sven_coop', 'svencoop', 'ddnet', 'ddracenetwork', 'teeworlds', 'military_conflict_vietnam', 'zombie_survival_game_online', 'chivalry'],
    'sandbox': ['Archean', 'archean', 'astro_colony', 'avorion', 'brickadia', 'citadel', 'classicube', 'colony_survival', 'cubic_odyssey', 'eco', 'factorio', 'fortresscraft_evolved', 'foundry', 'gmod', 'mindustry', 'minetest', 'necesse', 'rimworld', 'rising_world', 'satisfactory', 'space_engineers', 'starbound', 'starmade', 'starrupture', 'star_rupture', 'stationeers', 'stormworks', 'terraria', 'terratech_worlds', 'veloren', 'vintage_story', 'tower_unite', 'qanga', 'tiny_block', 'wurm_unlimited'],
    'racing': ['assetto_corsa', 'automobilista2', 'beamng', 'iosoccer', 'SuperTuxKart', 'supertuxkart', 'trackmania', 'trackmania2020', 'truck-simulator', 'wreckfest', 'wreckfest_2', 'carrier_command_2', 'ksp', 'openrct2', 'openttd', 'the_bus'],
}


def git(clone, *args):
    return subprocess.run(['git', '-C', clone, *args], capture_output=True, check=True).stdout


def norm(text):
    return re.sub(r'[^a-z0-9]', '', text.lower())


def slugify(text):
    return re.sub(r'[^a-z0-9]+', '-', text.lower()).strip('-')[:60]


def group_of(source, path, name):
    parts = path.split('/')
    if source.endswith('/minecraft') or parts[0] == 'minecraft':
        return 'minecraft'
    title = name.lower()
    if 'voice' in parts[:-1] or source.endswith('/voice') or re.search(r'teamspeak|mumble', title):
        return 'voice'
    if parts[0] == 'database' or source.endswith('/database') or re.search(r'mariadb|postgres|mongo|redis|rethink', title):
        return 'databases'
    if re.search(r'code.?server|gitea|forgejo|haste|reposilite|uptime|grafana|owncast|5e|foundry vtt|sftp|minio|website|yarr', title):
        return 'web'
    if source.split('/')[1] in ('generic-eggs', 'generic', 'chatbots', 'application-eggs', 'software', 'storage', 'monitoring') or parts[0] in ('bots', 'discord', 'twitch', 'among_us') and 'bot' in title:
        return 'apps'
    if path.startswith('catalog/own/') and 'bot' in title:
        return 'apps'
    for group, folders in GROUP_BY_FOLDER.items():
        if parts[0] in folders or (parts[0] == 'gta' and group == 'sandbox'):
            return group
    return 'more'


def kind_of(group, path, name):
    title = name.lower()
    if group == 'minecraft':
        if '/proxy/' in path or re.search(r'velocity|bungee|waterfall|waterdog|viaproxy|flexpipe|travertine', title):
            return 'minecraft-proxy'
        return 'minecraft-bedrock' if '/bedrock/' in path else 'minecraft-java'
    for kind, pattern in [('ark-sa', r'ascended'), ('ark-se', r'\bark\b'), ('cs2', r'counter.?strike ?2'), ('garrysmod', r'garr'), ('rust', r'^rust\b(?!.*generic)'),
                          ('palworld', r'palworld'), ('fivem', r'^five ?m|^redm'), ('valheim', r'valheim'), ('terraria', r'terraria|tshock|tmodloader'), ('7dtd', r'7 days'),
                          ('zomboid', r'zomboid'), ('satisfactory', r'satisfactory'), ('factorio', r'factorio|clusterio'), ('dayz', r'^dayz'), ('arma', r'arma'),
                          ('enshrouded', r'enshrouded'), ('vrising', r'v ?rising'), ('unturned', r'unturned'), ('conan', r'conan'), ('dst', r"don't starve"),
                          ('hytale', r'hytale'), ('squad', r'^squad'), ('scpsl', r'scp'), ('source', r'counter.?strike|team fortress|left 4 dead|insurgency$|day of defeat|half.?life|fortress forever')]:
        if re.search(pattern, title):
            return kind
    if group in ('voice',):
        return 'voice'
    if group == 'databases':
        return 'database'
    if group == 'web':
        return 'web'
    if group == 'apps':
        return 'bot'
    return 'other'


# Memory and disk in MB that we suggest as a start. Not the maker's figures: a person sets them in the card.
SUGGEST = {'minecraft': (4096, 10240), 'minecraft-proxy': (1024, 2048), 'ark-se': (8192, 61440), 'ark-sa': (16384, 81920), 'rust': (10240, 25600),
           'palworld': (8192, 20480), 'cs2': (4096, 61440), 'garrysmod': (4096, 20480), 'source': (2048, 30720), 'fivem': (4096, 15360), 'valheim': (4096, 5120),
           'terraria': (1024, 2048), '7dtd': (8192, 20480), 'zomboid': (6144, 10240), 'satisfactory': (8192, 20480), 'factorio': (2048, 3072), 'dayz': (6144, 30720),
           'arma': (6144, 40960), 'enshrouded': (8192, 10240), 'vrising': (6144, 10240), 'unturned': (2048, 10240), 'conan': (8192, 40960), 'dst': (2048, 5120),
           'voice': (512, 2048), 'bot': (512, 2048), 'web': (1024, 5120), 'database': (1024, 5120)}
BY_GROUP = {'survival': (6144, 20480), 'shooters': (4096, 30720), 'sandbox': (4096, 10240), 'racing': (4096, 20480), 'more': (4096, 20480)}

SUSPICIOUS = {
    'pipes a download straight into a shell': r'(curl|wget)\b[^\n|;&]*\|\s*(sudo\s+)?(ba|a|da|z)?sh\b',
    'runs text from a download': r'(\beval\b|\bsh\s+-c\b)[^\n]*\$\(\s*(curl|wget)|\bsource\s+<\(\s*(curl|wget)',
    'decodes hidden text into a command': r'base64\s+(-d|--decode)[^\n]*\|\s*(ba|a)?sh\b',
    'opens a connection back': r'/dev/tcp/|\bnc\s+(-\w*e)\b|\bncat\b[^\n]*-e\b|socat[^\n]*exec:',
    'looks like a coin miner': r'xmrig|stratum\+tcp|cryptonight|minerd\b',
    'removes the whole system': r'\brm\s+-\w*r\w*f\w*\s+/(\s|$|\*)|\brm\s+-\w*f\w*r\w*\s+/(\s|$|\*)',
    'reaches the container host': r'docker\.sock|/var/run/docker|\bnsenter\b',
    'asks for root in another way': r'\bsudo\b|chmod\s+[ug]\+s',
    'downloads from a paste or chat site': r'pastebin\.com|hastebin|cdn\.discordapp\.com|bit\.ly|tinyurl\.com',
    'downloads from a bare address': r'https?://\d{1,3}(\.\d{1,3}){3}',
    'does not check certificates': r'curl\s+[^\n]*(\s-[a-zA-Z]*k[a-zA-Z]*\s|--insecure)|--no-check-certificate',
    'downloads over plain http': r'\bhttp://(?!localhost|127\.|0\.0\.0\.0|www\.w3\.org|schemas\.)[\w.-]+\.[a-z]{2,}',
    'writes a shell profile or cron job': r'>>?\s*(~|/root)?/?\.(bashrc|profile)\b|crontab\s+-|/etc/cron',
    'sends data to a web hook': r'discord(app)?\.com/api/webhooks',
}


def notes_of(egg, kind, group, images, script):
    notes, ask, ports = [], [], []
    features = egg.get('features') or []
    variables = egg.get('variables') or []
    for v in variables:
        env, default, rules = v['env_variable'], str(v.get('default_value') or ''), v.get('rules') or ''
        rules = '|'.join(rules) if isinstance(rules, list) else rules
        needed = re.search(r'(^|\|)required(\||$)', rules) is not None
        if needed and (default == '' or default == 'your_steam_username'):
            ask.append({'env': env, 'name': v['name']})
        if 'PORT' in env and not re.search(r'SUPPORT|PASSPORT|REPORT|EXPORT|IMPORT|TRANSPORT|VIEWPORT', env) and default.isdigit() and 0 < int(default) <= 65535 and env != 'SERVER_PORT':
            ports.append({'env': env, 'name': v['name'], 'default': int(default)})
        if env == 'STEAM_USER' and needed and default != 'anonymous':
            notes.append('steam_login')
        if re.fullmatch(r'STEAM_ACC|STEAM_GSLT|GSLT|GSL_TOKEN|SRCDS_TOKEN|STEAM_TOKEN', env):
            notes.append('gslt')
        if env == 'FIVEM_LICENSE':
            notes.append('fivem_key')
        elif needed and default == '' and re.search(r'TOKEN|LICEN[CS]E|API_?KEY|SERIAL', env) and not re.search(r'GITHUB|STEAM|GSL|SRCDS', env):
            notes.append('own_key')
    # A proxy runs no game of Mojang's and asks for no EULA, though its egg carries the panel's feature for one.
    if kind != 'minecraft-proxy' and ('eula' in features or kind in ('minecraft-java', 'minecraft-bedrock')):
        notes.append('mojang_eula')
    if 'gsl_token' in features:
        notes.append('gslt')
    if kind == 'hytale':
        notes.append('hytale_account')
    joined = ' '.join(images.values()).lower()
    if re.search(r'wine|proton', joined):
        notes.append('windows')
    if re.search(SUSPICIOUS['downloads over plain http'], script):
        notes.append('plain_http')
    if re.search(SUSPICIOUS['does not check certificates'], script):
        notes.append('no_certificate_check')
    if re.search(SUSPICIOUS['pipes a download straight into a shell'], script):
        notes.append('runs_download')
    if re.search(SUSPICIOUS['downloads from a paste or chat site'], script):
        notes.append('paste_site')
    if 'change this' in str((egg.get('config') or {}).get('startup')):
        notes.append('edit_done')
    if egg.get('_unlisted'):
        notes.append('unlisted')
    if egg.get('_newer'):
        notes.append('changed_' + egg['_newer'])
    if egg.get('_chat'):
        notes.append('changed_chat')
    installs = str((egg.get('scripts') or {}).get('installation', {}).get('script'))
    if 'PROJECT}/versions/${VERSION}/builds/${BUILD}' in installs:
        notes.append('changed_download')
    if str(egg.get('name')).lower() == 'meilisearch':
        notes.append('changed_system')
    if any(v.get('env_variable') in ('TS3_LICENSE_ACCEPTED', 'TSSERVER_LICENSE_ACCEPTED') for v in egg.get('variables') or []):
        notes.append('licence_accept')
    if 'D_URL=packages/$COMMUNITY_GAME_AUTOR' in str((egg.get('scripts') or {}).get('installation', {}).get('script')):
        notes.append('changed_download')
    if '"${MAIN_FILE: -3}" == ".js" ]]' in str(egg.get('startup')) and str(egg.get('name')).lower() == 'node.js generic':
        notes.append('changed_js')
    if str(egg.get('startup')).startswith('exec luanti '):
        notes.append('changed_stop')
    if '--no-auth-warning ping' in str(egg.get('startup')):
        notes.append('changed_start')
    seen = set()
    ports = [p for p in ports if not (p['default'] in seen or seen.add(p['default']))]
    return sorted(set(notes)), ask, ports


def downloads_of(egg, script):
    text = script + '\n' + str(egg.get('startup') or '')
    hosts = set()
    for host in re.findall(r'https?://([A-Za-z0-9.-]+\.[A-Za-z]{2,})', text):
        host = host.lower().rstrip('.')
        if not re.search(r'(^|\.)(w3\.org|example\.com|localhost)$', host):
            hosts.add(host)
    appid = None
    for v in egg.get('variables') or []:
        if v['env_variable'] in ('SRCDS_APPID', 'APP_ID', 'STEAM_APPID') and str(v.get('default_value') or '').isdigit():
            appid = int(v['default_value'])
    if appid is None:
        found = re.search(r'\+app_update\s+(\d{2,})', script)
        appid = int(found.group(1)) if found else None
    if appid or 'steamcmd' in text.lower():
        hosts.add('steampowered.com (SteamCMD)')
    if re.search(r'\b(pip3?|npm|yarn|cargo|apt(-get)?|apk)\s+(install|add|ci)\b', script):
        hosts.add('package sources')
    return sorted(hosts), appid


def registry(image):
    """Whether the image exists, and its processors. Only the manifest is asked for, nothing is pulled."""
    name = image.strip().lstrip('~')
    host, _, rest = name.partition('/')
    if not rest or ('.' not in host and ':' not in host):
        host, rest = 'registry-1.docker.io', name if '/' in name else 'library/' + name
    if host == 'docker.io':
        host = 'registry-1.docker.io'
    repo, _, tag = rest.partition(':')
    tag = tag or 'latest'
    kinds = ','.join(['application/vnd.oci.image.index.v1+json', 'application/vnd.docker.distribution.manifest.list.v2+json',
                      'application/vnd.oci.image.manifest.v1+json', 'application/vnd.docker.distribution.manifest.v2+json'])

    def get(url, token=None, accept=kinds):
        request = urllib.request.Request(url, headers={'Accept': accept, 'User-Agent': 'egg-list-check', **({'Authorization': 'Bearer ' + token} if token else {})})
        return json.load(urllib.request.urlopen(request, timeout=20))

    try:
        auth = {'ghcr.io': f'https://ghcr.io/token?scope=repository:{repo}:pull', 'registry-1.docker.io': f'https://auth.docker.io/token?service=registry.docker.io&scope=repository:{repo}:pull',
                'quay.io': f'https://quay.io/v2/auth?service=quay.io&scope=repository:{repo}:pull'}.get(host)
        token = get(auth, accept='application/json').get('token') if auth else None
        manifest = get(f'https://{host}/v2/{repo}/manifests/{tag}', token)
        if 'manifests' in manifest:
            found = {m['platform']['architecture'] for m in manifest['manifests'] if m.get('platform', {}).get('os') == 'linux'}
        else:
            found = {get(f"https://{host}/v2/{repo}/blobs/{manifest['config']['digest']}", token, 'application/json').get('architecture', 'amd64')}
        return {'there': True, 'arch': sorted(a for a in found if a in ('amd64', 'arm64'))}
    except urllib.error.HTTPError as error:
        return {'there': False if error.code in (401, 403, 404) else None, 'arch': [], 'why': f'HTTP {error.code}'}
    except Exception as error:  # no answer is not "not there"
        return {'there': None, 'arch': [], 'why': type(error).__name__}


# The panel fills these in itself.
BUILT_IN = {'SERVER_MEMORY', 'SERVER_IP', 'SERVER_PORT', 'P_SERVER_UUID', 'P_SERVER_LOCATION', 'P_SERVER_ALLOCATION_LIMIT', 'TZ'}


def start_line(egg):
    """'yes' when there is a start line and every {{NAME}} in it is a variable of the egg or one the panel fills in."""
    startup = str(egg.get('startup') or '').strip()
    names = {v['env_variable'] for v in egg.get('variables') or []} | BUILT_IN
    missing = sorted(set(re.findall(r'\{\{\s*([A-Z0-9_]+)\s*\}\}', startup)) - names)
    return 'no' if not startup else 'unknown' if missing else 'yes'


DAEMON = '--daemonize yes && '
RUNTIME = 'ghcr.io/pterodactyl/yolks:'
# Settings that put a new server on a public list: (the setting, its value that lists, its value that does not).
UNLISTED = [
    ('PUBLIC_SERVER', '1', '0'), ('PUBLIC_SERVER', 'true', 'false'), ('VISIBLE', 'true', 'false'), ('SERVER_LIST', 'true', 'false'),
    ('advertise', 'true', 'false'), ('ADVERTISE', 'true', 'false'), ('ADVERTISE', '1', '0'), ('ADVERTISE_SERVER', 'true', 'false'),
    ('IS_VISIBLE', 'true', 'false'), ('SERVER_LISTED', 'true', 'false'), ('SERVER_LIST_PUBLIC', 'True', 'False'),
    ('SERVER_PUBLIC', 'true', 'false'), ('PRIVATE', 'false', 'true'), ('PRIVATE', '0', '1'), ('PRIVATE_SERVER', 'FALSE', 'TRUE'),
    ('SERVER_ANNOUNCE', 'true', 'false'), ('SERVER_ADVERTISE', 'true', 'false'), ('srv_advertise', 'true', 'false'),
    ('PUBLIC', 'True', 'False'), ('UNLISTED', '0', '1'), ('DEDICATED_TYPE', '2', '1'),
]


def read_needs():
    path = os.path.join(OUT, 'runtime.json')
    return {r['name'].lower(): r for r in json.load(open(path, encoding='utf8')).values()} if os.path.exists(path) else {}


NEEDS = {}


# We name and offer only our own messenger: the optional settings of games for another one are left out, the texts too.
CHAT_SETTINGS = {'DISCORD', 'DISCORD_SRV', 'DISCORD_BOT_TOKEN'}
CHAT_TEXTS = [(r'TO see the latest:\s*https://discord\.com/\S+\s*', ''), (r' and linking your Patreon to Discord\. Then you will be able to see the #headless-client channel and the password will be pinned in the command after -betapassword\.', '.'),
              (r'\s*Supports the discordia lua framework\.', ''), (r'SinisterRectus/discordia ', '')]


def only_our_chat(egg):
    changed = False
    left = {v['env_variable'] for v in egg.get('variables', []) if v.get('env_variable') in CHAT_SETTINGS}
    if left:
        egg['variables'] = [v for v in egg['variables'] if v['env_variable'] not in left]
        asks = tuple('env.%s}}' % name for name in left)
        files = json.loads(egg['config'].get('files') or '{}')
        for file in files.values():
            file['find'] = {key: value for key, value in file.get('find', {}).items() if not str(value).endswith(asks)}
        egg['config']['files'] = json.dumps(files, indent=4)
        install = egg['scripts']['installation']
        install['script'] = re.sub(r'(?m)^[ \t]*discord_token=.*\n', '', install['script'])
        changed = True
    for pattern, new in CHAT_TEXTS:
        for holder in [egg, *egg.get('variables', [])]:
            text = holder.get('description')
            if isinstance(text, str) and re.search(pattern, text):
                holder['description'] = re.sub(pattern, new, text)
                changed = True
    if changed:
        egg['_chat'] = True
    return changed


def own_changes(data, egg):
    """What we change in an egg, and why. Each change is said on the page (see notes_of)."""
    changed = unlisted = False
    newer = None
    was = list((egg.get('docker_images') or {}).values())[:1]
    name = str(egg.get('name')).lower()
    images = list((egg.get('docker_images') or {}).values())
    changed = only_our_chat(egg) or changed
    # A new server does not put itself on a public list; the owner turns that on.
    for variable in egg.get('variables', []):
        for env, listed, off in UNLISTED:
            if variable.get('env_variable') == env and str(variable.get('default_value')) == listed:
                variable['default_value'] = off
                changed = unlisted = True
                break
    # Teeworlds has the setting only as a console command: it becomes a setting of the egg, off.
    if name == 'teeworlds' and egg.get('startup') == './teeworlds_srv':
        egg['startup'] = './teeworlds_srv "sv_register {{SERVER_REGISTER}}"'
        egg['variables'].append({'name': 'Show in the public server list', 'description': '1 lists the server, 0 does not.', 'env_variable': 'SERVER_REGISTER',
                                 'default_value': '0', 'user_viewable': True, 'user_editable': True, 'rules': 'required|boolean', 'field_type': 'text'})
        changed = unlisted = True
    # Its line for "running" is only printed when the server registers itself: it waits for the line after loading instead.
    if name == 'teeworlds' and 'sending heartbeats' in str((egg.get('config') or {}).get('startup')):
        egg['config']['startup'] = json.dumps({'done': 'server name is'}, indent=4)
        changed = True
    # Luanti draws its own console, so its "Server for gameid" line never reaches the panel: the server stayed on Starting.
    if name == 'minetest' and '--terminal' in str(egg.get('startup') or egg.get('startup_commands')) and 'Server for gameid' in str((egg.get('config') or {}).get('startup')):
        egg['config']['startup'] = json.dumps({'done': 'Begin log output over terminal'}, indent=4)
        changed = True
    # PaperMC closed the address these two scripts ask (it answers 410): a jar full of an error message was saved.
    install = (egg.get('scripts') or {}).get('installation', {})
    script = str(install.get('script') or '')
    old = re.search(r'(?s)\tVER_EXISTS=.*?DOWNLOAD_URL=https://api\.papermc\.io/v2/\S+[ \t]*\r?\n', script)
    if old and re.search(r'PROJECT=(waterfall|travertine|folia)\b', script):
        new = ('\tVERSION=$(curl -s https://fill.papermc.io/v3/projects/${PROJECT} | jq -r --arg V "${MINECRAFT_VERSION}" \'[.versions[][]] as $all | if ($all | index($V)) then $V else $all[0] end\')\n'
               '\tBUILD=latest; if [[ "${BUILD_NUMBER}" =~ ^[0-9]+$ ]]; then BUILD=${BUILD_NUMBER}; fi\n'
               '\tDOWNLOAD_URL=$(curl -s https://fill.papermc.io/v3/projects/${PROJECT}/versions/${VERSION}/builds/${BUILD} | jq -r \'(.downloads["server:default"] // .downloads.application).url\')\n')
        install['script'] = script[:old.start()] + new + script[old.end():]
        changed = True
    # Meilisearch's newest binary asks for a newer C library than Debian 12 has.
    images = egg.get('docker_images') or {}
    newer_system = 'ghcr.io/pterodactyl/yolks:ubuntu_24.04'
    if name == 'meilisearch' and list(images.values())[:1] != [newer_system]:
        egg['docker_images'] = {'Ubuntu 24.04': newer_system, **images}
        changed = True
    # Nobody accepts a maker's licence for the owner: TeamSpeak eggs did, in the start line or as the value of the setting.
    for field in ('startup',):
        if 'license_accepted=1' in str(egg.get(field)):
            egg[field] = egg[field].replace('license_accepted=1', 'license_accepted={{TS3_LICENSE_ACCEPTED}}')
            egg['variables'] = [*egg.get('variables', []), {'name': 'Licence accepted', 'description': 'Set to 1 once you have read and accept the TeamSpeak server licence. 0 means not accepted.',
                                                          'env_variable': 'TS3_LICENSE_ACCEPTED', 'default_value': '0', 'user_viewable': True, 'user_editable': True, 'rules': 'required|in:0,1', 'field_type': 'text'}]
            changed = True
    for variable in egg.get('variables', []):
        if variable.get('env_variable') == 'TSSERVER_LICENSE_ACCEPTED' and variable.get('default_value') == 'accept':
            variable['default_value'] = 'deny'
            changed = True
    # The newest Mindustry needs Java 17 or later and the egg only offers Java 11.
    if name == 'mindustry' and images == [RUNTIME + 'java_11']:
        egg['docker_images'] = {'Java 21': RUNTIME + 'java_21', 'Java 11': RUNTIME + 'java_11'}
        changed = True
    # The newest TShock is built for .NET 9 and the egg only offers .NET 6.
    if name == 'tshock' and images == [RUNTIME + 'dotnet_6']:
        egg['docker_images'] = {'.NET 9': RUNTIME + 'dotnet_9', '.NET 6': RUNTIME + 'dotnet_6'}
        changed = True
    # What scripts/check.py read about the newest version: a runtime that fits is made the first choice, added if the egg lacks it.
    need = NEEDS.get(name)
    images = list((egg.get('docker_images') or {}).items())
    have = [int(m.group(1)) if need and (m := re.search(need['family'] + r'_(\d+)', image)) else None for _, image in images]
    if need and need['family'] in ('java', 'dotnet', 'nodejs') and have and have[0] is not None and have[0] < need['needs']:
        fits = sorted((major, i) for i, major in enumerate(have) if major is not None and major >= need['needs'])
        first = images[fits[0][1]] if fits else ({'java': 'Java', 'dotnet': '.NET', 'nodejs': 'Node.js'}[need['family']] + f" {need['needs']}", f"{RUNTIME}{need['family']}_{need['needs']}")
        egg['docker_images'] = dict([first, *[pair for pair in images if pair[1] != first[1]]])
        changed = True
    # With quotes the pattern is only the text "*.js", so every JavaScript file went to ts-node and crashed there.
    # A star in the start line is no better: the image reads the line without quotes, so it becomes the names of the files.
    for test in ('"${MAIN_FILE}" == "*.js" ]]', '"${MAIN_FILE}" == *.js ]]'):
        if test in egg.get('startup', ''):
            egg['startup'] = egg['startup'].replace(test, '"${MAIN_FILE: -3}" == ".js" ]]')
            changed = True
    # Luanti with its console takes no command that stops it. An interrupt does, but the image has no start helper: the
    # signal only reaches process 1, so the game takes the place of the shell of the image.
    if egg.get('startup', '').startswith('luanti '):
        egg['startup'] = 'exec ' + egg['startup']
        egg['config']['stop'] = '^C'
        changed = True
    # Luanti: the script picked the download address out of a web page that no longer has it, so no game was installed.
    script = str((egg.get('scripts') or {}).get('installation', {}).get('script') or '')
    if 'content.luanti.org/packages/' in script and 'egrep title=' in script:
        egg['scripts']['installation']['script'] = re.sub(r'D_URL=\$\(curl[^\r\n]*', 'D_URL=packages/$COMMUNITY_GAME_AUTOR/$COMMUNITY_GAME_NAME/download/', script)
        changed = True
    # The Redis eggs start the database in the background, so the line their done-text waits for is never seen and the panel
    # says Starting for ever. One question to the database is added to the start command; its answer is the sign.
    if re.match(r'^redis-\d', name) and DAEMON in egg.get('startup', '') and 'no-auth-warning ping' not in egg['startup']:
        egg['startup'] = egg['startup'].replace(DAEMON, DAEMON + 'sleep 1 && redis-cli -p ${SERVER_PORT} -a ${SERVER_PASSWORD} --no-auth-warning ping && ')
        egg['config']['startup'] = json.dumps({'done': 'PONG'}, indent=4)
        changed = True
    # redis-cli on a terminal waits for "Enter", which the line break the panel sends is not. On a plain terminal it reads lines.
    if re.match(r'^redis-\d', name) and 'TERM=dumb' not in egg.get('startup', ''):
        plain = re.sub(r'&& (redis-cli -p \{\{SERVER_PORT\}\}(?: -a \{\{SERVER_PASSWORD\}\})?(?:;| &&) )', r'&& TERM=dumb \1', egg.get('startup', ''), count=1)
        changed = changed or plain != egg.get('startup', '')
        egg['startup'] = plain or egg.get('startup', '')
    # The same eggs wait in redis-cli, below the shell of the image, so an interrupt reaches nobody. The word ends redis-cli,
    # and the start command saves and shuts the database down after it.
    if re.match(r'^redis-\d', name) and 'shutdown save' in egg.get('startup', '') and egg['config'].get('stop') == '^C':
        egg['config']['stop'] = 'exit'
        changed = True
    data = (json.dumps(egg, indent=4) + '\n').encode() if changed else data
    now = list((egg.get('docker_images') or {}).values())[:1]
    if now != was:
        newer = 'java' if 'java_' in now[0] else 'node' if 'nodejs_' in now[0] else 'dotnet'
    egg['_newer'] = newer
    egg['_unlisted'] = unlisted  # for the note on the page, never written into the file
    return data, egg


def addresses_of(script):
    """Files the script fetches by their full address, on a curl, wget or git clone line. Addresses put together
    from variables, and beginnings of addresses that something is added to later, cannot be asked for."""
    found = []
    for line in script.replace('\\\n', ' ').split('\n'):
        if line.lstrip().startswith('#') or not re.search(r'\b(curl|wget|git\s+clone)\b', line):
            continue
        for url in re.findall(r"""https?://[^\s"'`)(<>|;\\]+""", line):
            url = url.rstrip('.,:')
            if url.endswith('/') or re.search(r'[$\[\]{}*^]|localhost|127\.0|0\.0\.0\.0|example\.com|/api/|api\.', url):
                continue
            found.append(url)
    return sorted(set(found))


def reach(url):
    """'yes' it answers, 'no' it is not there, 'unknown' it cannot be told. Nothing is downloaded."""
    for method in ('HEAD', 'GET'):
        try:
            request = urllib.request.Request(url, method=method, headers={'User-Agent': 'egg-list-check', 'Range': 'bytes=0-0'})
            with urllib.request.urlopen(request, timeout=12):
                return 'yes'
        except urllib.error.HTTPError as error:
            if method == 'GET':
                return 'no' if error.code in (404, 410) else 'unknown'
        except urllib.error.URLError as error:
            if method == 'GET':
                return 'no' if 'getaddrinfo' in str(error.reason) or 'Name or service' in str(error.reason) else 'unknown'
        except Exception:
            if method == 'GET':
                return 'unknown'
    return 'unknown'


def check_addresses(entries):
    addresses_file = os.path.join(OUT, 'addresses.json')
    known = json.load(open(addresses_file, encoding='utf8')) if os.path.exists(addresses_file) else {}
    scripts = {}
    for e in entries:
        egg = json.load(open(os.path.join(OUT, 'eggs', e['slug'] + '.json'), 'rb'))
        scripts[e['slug']] = addresses_of(str(egg['scripts']['installation'].get('script') or '').replace('\r', ''))
    wanted = sorted({u for urls in scripts.values() for u in urls})
    if '--addresses' in sys.argv:
        from concurrent.futures import ThreadPoolExecutor
        ask_for = [u for u in wanted if u not in known]
        with ThreadPoolExecutor(8) as pool:
            known.update(zip(ask_for, pool.map(reach, ask_for)))
    json.dump({u: known[u] for u in wanted if u in known}, open(addresses_file, 'w', encoding='utf8', newline='\n'), indent=1, sort_keys=True)
    for e in entries:
        answers = [known.get(u, 'unknown') for u in scripts[e['slug']]]
        e['dead'] = [u for u in scripts[e['slug']] if known.get(u) == 'no']
        e['checks']['address'] = 'no' if e['dead'] else 'yes' if answers and all(a == 'yes' for a in answers) else 'unknown'


def main():
    NEEDS.update(read_needs())
    clones = sys.argv[1]
    os.makedirs(os.path.join(OUT, 'eggs'), exist_ok=True)
    os.makedirs(os.path.join(OUT, 'licences'), exist_ok=True)
    pins_file = os.path.join(OUT, 'sources.json')
    pins = json.load(open(pins_file, encoding='utf8')) if os.path.exists(pins_file) else {}
    if '--commit' in sys.argv or not pins:
        pins = {s: git(os.path.join(clones, s.replace('/', '_')), 'rev-parse', 'HEAD').decode().strip() for s in SOURCES}
        json.dump(pins, open(pins_file, 'w', encoding='utf8', newline='\n'), indent=1)

    files, left = [], []
    for source in SOURCES:
        clone, commit = os.path.join(clones, source.replace('/', '_')), pins[source]
        licence = git(clone, 'show', f'{commit}:LICENSE').decode('utf8')
        if 'Permission is hereby granted, free of charge' not in licence:
            sys.exit(f'{source}: its licence is no longer MIT, do not pack it')
        open(os.path.join(OUT, 'licences', source.replace('/', '_') + '.txt'), 'w', encoding='utf8', newline='\n').write(licence)
        for path in git(clone, 'ls-tree', '-r', '--name-only', '-z', commit).decode('utf8').split('\0'):
            if not path.endswith('.json'):
                continue
            data = git(clone, 'show', f'{commit}:{path}')
            if len(data) > MAX_BYTES:
                continue
            try:
                egg = json.loads(data)
            except ValueError:
                continue
            if not (isinstance(egg, dict) and isinstance(egg.get('meta'), dict) and 'scripts' in egg and 'variables' in egg):
                continue
            files.append((source, commit, path, data, egg))
    own = os.path.join(OUT, 'own')
    for file in sorted(os.listdir(own)):
        data = open(os.path.join(own, file), 'rb').read()
        files.append(('byteprinthq/library', '', 'catalog/own/' + file, data, json.loads(data)))

    entries, names, slugs, startups = [], set(), set(), set()
    for source, commit, path, data, egg in files:
        name = re.sub(r'\s+', ' ', egg['name']).strip()
        full = source.split('/')[1] + '/' + path
        reason = next((why for part, why in SKIP.items() if part in '/' + path.lower()), None)
        if egg['meta'].get('version') not in ('PTDL_v1', 'PTDL_v2'):
            reason = reason or 'not a format the panel reads'
        if any(part in full for part in SKIP_PATHS):
            reason = reason or 'the same as another entry'
        images = egg.get('docker_images')
        if not isinstance(images, dict) or not images:
            reason = reason or 'names no container image'
        second = source.startswith('pelican')
        same = (str(egg.get('startup')), egg['scripts']['installation'].get('script'))
        if second and (norm(name) in names or same in startups):
            reason = reason or 'already there from the first collection'
        if not reason and norm(name) in names and same in startups:
            reason = 'the same as another entry'
        keys = [v.get('env_variable') for v in egg.get('variables') or []]
        if len(keys) != len(set(keys)) or any(not isinstance(v.get('rules'), str) or not v.get('rules') for v in egg.get('variables') or []):
            reason = reason or 'the panel refuses it (a variable twice or without rules)'
        reason = reason or BROKEN.get(full)
        if reason:
            left.append({'source': source, 'path': path, 'name': name, 'why': reason})
            continue
        names.add(norm(name))
        startups.add(same)
        data, egg = own_changes(data, egg)
        slug = slugify(name) or slugify(path)
        number = 2
        while slug in slugs:
            slug = f'{slugify(name)}-{number}'
            number += 1
        slugs.add(slug)
        script = str(egg['scripts']['installation'].get('script') or '').replace('\r', '')
        group = 'web' if source.startswith('zrzur') and 'bot' not in name.lower() else group_of(source, path, name)
        kind = kind_of(group, path, name)
        if kind == 'other' and re.search(r'srcds_(run|linux)', str(egg.get('startup'))):
            kind = 'source'
        notes, ask, ports = notes_of(egg, kind, group, images, script)
        downloads, appid = downloads_of(egg, script)
        memory, disk = SUGGEST.get(kind) or SUGGEST.get(group) or BY_GROUP.get(group, (4096, 10240))
        if kind == 'minecraft-java':
            memory, disk = SUGGEST['minecraft']
        rank = next((place for place, pattern in enumerate(FAMOUS) if re.search(pattern, name.lower())), None)
        open(os.path.join(OUT, 'eggs', slug + '.json'), 'wb').write(data)
        entries.append({
            'slug': slug, 'name': name, 'group': group, 'kind': kind, 'rank': rank,
            'text': re.sub(r'\s+', ' ', str(egg.get('description') or '')).strip()[:600],
            'source': source, 'commit': commit, 'path': path, 'sha256': hashlib.sha256(data).hexdigest(), 'author': egg.get('author'),
            'images': {label: image for label, image in images.items()}, 'installer': egg['scripts']['installation'].get('container'),
            'variables': len(egg['variables']), 'ask': ask, 'ports': ports, 'downloads': downloads, 'steam_app': appid,
            'notes': notes, 'memory': memory, 'disk': disk, 'checks': {'start': start_line(egg)}, 'warnings': [what for what, pattern in SUSPICIOUS.items() if re.search(pattern, script, re.I | re.M)],
        })

    for file in os.listdir(os.path.join(OUT, 'eggs')):
        if file[:-5] not in slugs:
            os.remove(os.path.join(OUT, 'eggs', file))

    images_file = os.path.join(OUT, 'images.json')
    known = json.load(open(images_file, encoding='utf8')) if os.path.exists(images_file) else {}
    wanted = sorted({i for e in entries for i in [*e['images'].values(), e['installer']]})
    if '--registry' in sys.argv:
        from concurrent.futures import ThreadPoolExecutor
        ask_for = [i for i in wanted if known.get(i, {}).get('there') is not True]
        with ThreadPoolExecutor(4) as pool:
            for image, answer in zip(ask_for, pool.map(registry, ask_for)):
                known[image] = answer
    json.dump({i: known[i] for i in wanted if i in known}, open(images_file, 'w', encoding='utf8', newline='\n'), indent=1, sort_keys=True)
    for e in entries:
        offered = [known.get(i, {}) for i in e['images'].values()]
        e['gone'] = [label for label, image in e['images'].items() if known.get(image, {}).get('there') is False]
        arch = set()
        for answer in offered:
            arch |= set(answer.get('arch', []))
        setup = set(known.get(e['installer'], {}).get('arch', []))
        e['arch'] = sorted(arch & setup) if setup else sorted(arch)

    # Nothing that cannot run at all is offered.
    for e in [e for e in entries if len(e['gone']) == len(e['images']) or known.get(e['installer'], {}).get('there') is False]:
        left.append({'source': e['source'], 'path': e['path'], 'name': e['name'], 'why': 'its container image is not in the registry'})
        entries.remove(e)
        os.remove(os.path.join(OUT, 'eggs', e['slug'] + '.json'))

    tried_file = os.path.join(OUT, 'tried.json')
    tried = json.load(open(tried_file, encoding='utf8')) if os.path.exists(tried_file) else {}
    for e in entries:
        first = next(iter(e['images'].values()))
        there = [known.get(first, {}).get('there'), known.get(e['installer'], {}).get('there')]
        e['checks']['image'] = 'yes' if there == [True, True] else 'no' if False in there else 'unknown'
        # Only as long as it is the very file that was tried.
        e['tried'] = tried.get(e['slug'], {}).get('sha256') == e['sha256'] and tried[e['slug']].get('started') is True
    check_addresses(entries)
    for e in [e for e in entries if e['dead']]:
        left.append({'source': e['source'], 'path': e['path'], 'name': e['name'], 'why': 'a file its installation needs is gone: ' + ', '.join(e['dead'])})
        entries.remove(e)
        os.remove(os.path.join(OUT, 'eggs', e['slug'] + '.json'))

    entries.sort(key=lambda e: (e['rank'] is None, e['rank'] or 0, e['name'].lower()))
    json.dump({'version': 1, 'eggs': entries}, open(os.path.join(OUT, 'catalog.json'), 'w', encoding='utf8', newline='\n'), ensure_ascii=False, separators=(',', ':'))
    json.dump(left, open(os.path.join(OUT, 'left-out.json'), 'w', encoding='utf8', newline='\n'), indent=1)
    print(len(entries), 'eggs,', len(left), 'left out;', len(wanted), 'images,', sum(known.get(i, {}).get('there') is False for i in wanted), 'not there,',
          sum(known.get(i, {}).get('there') is None for i in wanted), 'not answered')


if __name__ == '__main__':
    main()
