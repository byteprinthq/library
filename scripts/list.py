"""The cards of the page, taken out of the catalogue, so that the page shows its list before the panel has answered:

    python -I scripts/list.py

scripts/renew.py and scripts/check.py call it; tests/units.php says when it is out of date."""
import json, os

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main():
    read = lambda name: json.load(open(os.path.join(HERE, 'catalog', name), encoding='utf8'))
    entries = {e['slug']: e for e in read('catalog.json')['eggs']}
    games, taken = [], set()
    for game in read('games.json')['games']:
        eggs = {slug: about for slug, about in game['eggs'].items() if slug in entries}
        if eggs:
            recommended = game['recommended'] if game['recommended'] in eggs else next(iter(eggs))
            games.append({'id': game['id'], 'name': game['name'], 'art': game.get('art', game['id']), 'recommended': recommended, 'eggs': eggs})
            taken.update(eggs)
    games += [{'id': s, 'name': e['name'], 'art': s, 'recommended': s, 'eggs': {s: 'standard'}} for s, e in entries.items() if s not in taken]
    keys = ['slug', 'name', 'group', 'kind', 'memory', 'disk', 'tried']
    eggs = [{key: e[key] for key in keys} for e in entries.values()]
    with open(os.path.join(HERE, 'src', 'list.json'), 'w', encoding='utf8', newline='\n') as out:
        json.dump({'games': games, 'eggs': eggs}, out, ensure_ascii=False, separators=(',', ':'))


main()
