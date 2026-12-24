import { useDeferredValue, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Button, Input, PageContentBlock, PageHeading, Spinner } from '@pterodactyl/sdk';
import { api, GAMES, GROUPS, type Game, type Group, type State, type Title } from './api';
import { Art } from './art';
import listed from './list.json';
import { Details } from './Details';
import { Kinds } from './Kinds';
import { known, Status, Trouble } from './parts';
import { megabytes, useWords } from './words';

const STEP = 48;
/* The cards as they are packed with the extension: shown at once, before the panel has said what it has of them. */
const PACKED = {
    games: listed.games as unknown as Title[],
    eggs: listed.eggs.map((egg) => ({ ...egg, state: 'new', egg: null, egg_name: null, servers: 0 })) as unknown as Game[],
};
type Filter = Group | 'all' | 'mine';
interface Card {
    title: Title;
    eggs: Game[];
    first: Game;
    state: State;
    servers: number;
}

/* One card per game: it is in the panel when any of its eggs is. */
function cards(titles: Title[], eggs: Game[]): Card[] {
    const bySlug = new Map(eggs.map((egg) => [egg.slug, egg]));
    return titles.map((title) => {
        const own = Object.keys(title.eggs).map((slug) => bySlug.get(slug)!);
        const state: State = own.some((e) => e.state === 'update') ? 'update' : own.some((e) => e.state !== 'new') ? 'there' : 'new';
        return { title, eggs: own, first: bySlug.get(title.recommended)!, state, servers: own.reduce((all, e) => all + e.servers, 0) };
    });
}

export default function Page() {
    const { t, dir, problem, silent, locale } = useWords();
    const [search, setSearch] = useState('');
    const [filter, setFilter] = useState<Filter>('all');
    const [shown, setShown] = useState(STEP);
    const [game, setGame] = useState<string | null>(null);
    const [egg, setEgg] = useState<string | null>(null);
    const wanted = useDeferredValue(search.trim().toLowerCase());
    const { data, error, refetch } = useQuery({ queryKey: GAMES, queryFn: api.games });

    if (silent) return <PageContentBlock title=''><Spinner size='large' centered /></PageContentBlock>;

    const all = cards((data ?? PACKED).games, (data ?? PACKED).eggs);
    const within = (card: Card, id: Filter) => id === 'all' || (id === 'mine' ? card.state !== 'new' : card.first.group === id);
    const words = (card: Card) => `${card.title.name} ${card.eggs.map((e) => e.name).join(' ')} ${t(`groups.${card.first.group}`)} ${card.first.kind}`.toLowerCase();
    const found = all.filter((card) => within(card, filter) && (!wanted || words(card).includes(wanted)));
    const choose = (next: Filter) => {
        setFilter(next);
        setShown(STEP);
    };
    const opened = all.find((card) => card.title.id === game);
    const open = (card: Card) => (card.eggs.length > 1 ? setGame(card.title.id) : setEgg(card.title.recommended));
    const close = () => {
        setGame(null);
        setEgg(null);
    };
    return (
        <PageContentBlock title={t('title')}>
            <div dir={dir} className='librx-root'>
                <PageHeading title={t('title')} description={t('about')} />
                <div className='librx:flex librx:flex-col librx:gap-4'>
                        {error && <Trouble text={problem(error)} again={() => void refetch()} />}
                        <Input
                            type='search'
                            className='librx-search librx:min-h-10'
                            aria-label={t('search')}
                            placeholder={t('search')}
                            value={search}
                            onChange={(event) => {
                                setSearch(event.target.value);
                                setShown(STEP);
                            }}
                        />
                        <div className='librx-groups librx:flex librx:flex-wrap librx:gap-2' role='group' aria-label={t('groups_label')}>
                            {(['all', 'mine', ...GROUPS] as Filter[]).filter((id) => id === 'all' || id === 'mine' || all.filter((card) => within(card, id)).length > 1).map((id) => (
                                <button key={id} type='button' className='librx-chip' aria-pressed={filter === id} onClick={() => choose(id)}>
                                    {t(`groups.${id}`)}
                                    {(data || id !== 'mine') && <span className='librx-quiet librx:tabular-nums'>{all.filter((card) => within(card, id)).length}</span>}
                                </button>
                            ))}
                        </div>
                        {found.length === 0 ? (
                            <p className='librx-empty librx-quiet librx:py-10 librx:text-center'>{filter === 'mine' && !wanted ? (data ? t('empty_mine') : '') : t('empty', { text: search.trim() })}</p>
                        ) : (
                            <ul key={filter} className='librx-grid librx-rise'>
                                {found.slice(0, shown).map((card) => (
                                    <li key={card.title.id} className='librx:flex'>
                                        <button type='button' className='librx-card' onClick={() => open(card)}>
                                            <Art game={card.title.art} group={card.first.group} />
                                            <span className='librx:flex librx:flex-1 librx:flex-col librx:gap-1 librx:p-3'>
                                                <span className='librx-name librx:font-semibold librx:break-words'><bdi>{card.title.name}</bdi></span>
                                                <span className='librx-quiet librx:flex librx:flex-wrap librx:gap-x-3 librx:text-sm'>
                                                    {t(`groups.${card.first.group}`) !== card.title.name && <span>{t(`groups.${card.first.group}`)}</span>}
                                                    {card.eggs.length > 1 && <span className='librx:tabular-nums'>{t('kinds_count', { number: card.eggs.length })}</span>}
                                                </span>
                                                <span className='librx-needs librx-quiet librx:text-sm librx:tabular-nums'>{t('needs_short', { memory: megabytes(card.first.memory, locale), disk: megabytes(card.first.disk, locale) })}</span>
                                                <span className='librx-known librx-quiet librx:text-sm'>{known(t, card.eggs)}</span>
                                                <Status state={card.state} servers={card.servers} />
                                            </span>
                                        </button>
                                    </li>
                                ))}
                            </ul>
                        )}
                        {found.length > shown && (
                            <Button className='librx-more librx:min-h-10 librx:self-center' isSecondary onClick={() => setShown(shown + STEP)}>
                                {t('show_more', { number: found.length - shown })}
                            </Button>
                        )}
                </div>
                {opened && egg === null && <Kinds title={opened.title} eggs={opened.eggs} onPick={setEgg} onClose={close} />}
                {egg !== null && <Details slug={egg} art={all.find((card) => egg in card.title.eggs)?.title} onBack={opened ? () => setEgg(null) : undefined} onClose={close} />}
            </div>
        </PageContentBlock>
    );
}
