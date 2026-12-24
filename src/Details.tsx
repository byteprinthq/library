import { useState, type ReactNode } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Button, Dialog, PanelLink, Spinner, toast } from '@pterodactyl/sdk';
import { api, GAMES, one, stopOf, type Detail, type Title } from './api';
import { Art } from './art';
import { Create } from './Create';
import { Status, Trouble } from './parts';
import { Update } from './Update';
import { listed, megabytes, useWords } from './words';

type View = 'about' | 'update' | 'server' | 'remove';

export function Details({ slug, art, onBack, onClose }: { slug: string; art?: Title; onBack?: () => void; onClose: () => void }) {
    const { t, dir, problem } = useWords();
    const [view, setView] = useState<View>('about');
    const { data, error, refetch, fetchStatus } = useQuery({ queryKey: one(slug), queryFn: () => api.game(slug) });
    return (
        <Dialog open onClose={onClose} title={data?.name ?? t('loading')}>
            <div dir={dir} className='librx-dialog'>
                {error ? (
                    <Trouble text={problem(error)} again={() => void refetch()} />
                ) : !data && fetchStatus === 'paused' ? (
                    <Trouble text={t('trouble.away')} again={() => void refetch()} />
                ) : !data ? (
                    <Spinner size='large' centered />
                ) : view === 'server' && data.egg !== null ? (
                    <Create egg={data.egg} onBack={() => setView('about')} onClose={onClose} />
                ) : view === 'update' && data.egg !== null ? (
                    <Update egg={data.egg} detail={data} onBack={() => setView('about')} />
                ) : (
                    <About data={data} art={art?.art ?? data.slug} back={onBack && art ? { name: art.name, go: onBack } : undefined} asking={view === 'remove'} onView={setView} onClose={onClose} />
                )}
            </div>
        </Dialog>
    );
}

export function useRefresh(slug: string) {
    const client = useQueryClient();
    return () => Promise.all([client.invalidateQueries({ queryKey: GAMES }), client.invalidateQueries({ queryKey: one(slug) })]);
}

const Part = ({ title, children }: { title: string; children: ReactNode }) => (
    <section className='librx-part librx:flex librx:flex-col librx:gap-1.5'>
        <h3 className='librx:text-sm librx:font-semibold'>{title}</h3>
        {children}
    </section>
);

const Line = ({ label, children }: { label: string; children: ReactNode }) => (
    <div className='librx-fact librx:flex librx:flex-wrap librx:justify-between librx:gap-x-4 librx:text-sm'>
        <dt className='librx-quiet'>{label}</dt>
        <dd className='librx:min-w-0 librx:text-end librx:break-words librx:tabular-nums'>
            <bdi>{children}</bdi>
        </dd>
    </div>
);

function About({ data, art, back, asking, onView, onClose }: { data: Detail; art: string; back?: { name: string; go: () => void }; asking: boolean; onView: (view: View) => void; onClose: () => void }) {
    const { t, locale, problem } = useWords();
    const refresh = useRefresh(data.slug);
    const add = useMutation({
        mutationFn: (copy: boolean) => api.add(data.slug, copy),
        onSuccess: async () => {
            await refresh();
            toast.success(t('added_toast', { name: data.name }));
        },
        onError: () => void refresh(),
    });
    const remove = useMutation({
        mutationFn: (confirm: boolean) => api.remove(data.egg!, confirm),
        onSuccess: async () => {
            await refresh();
            onView('about');
            toast.success(t('removed_toast', { name: data.name }));
        },
    });
    const mine = data.state === 'added' || data.state === 'update';
    const changed = stopOf(remove.error) === 'changed';
    const failure = add.error ?? (changed ? null : remove.error);
    const checks = ['image', 'start', 'address', 'runtime'] as const;

    return (
        <div className='librx:flex librx:flex-col librx:gap-5'>
            {back && (
                <button type='button' className='librx-link librx:self-start librx:text-sm' onClick={back.go}>
                    {t('back_to_kinds', { name: back.name })}
                </button>
            )}
            <Art game={art} group={data.group} className='librx:h-24 librx:shrink-0 librx:rounded-lg' />
            <div className='librx:flex librx:flex-wrap librx:items-center librx:justify-between librx:gap-2'>
                <Status state={data.state} servers={data.servers} />
                {data.egg !== null && (
                    <PanelLink destination={{ to: '/panel/eggs/$eggId', params: { eggId: String(data.egg) } }} className='librx-link librx:text-sm'>
                        {t('open_egg')}
                    </PanelLink>
                )}
            </div>
            {data.text && (
                <p className='librx-text librx:text-sm'>
                    <bdi>{data.text}</bdi>
                </p>
            )}

            {data.notes.length > 0 && (
                <Part title={t('before')}>
                    <ul className='librx:flex librx:flex-col librx:gap-2'>
                        {data.notes.map((note) => (
                            <li key={note} className='librx:flex librx:items-start librx:gap-2 librx:text-sm'>
                                <span aria-hidden className='librx-dot librx-dot-warn librx:mt-1.5' />
                                <span>{t(`notes.${note}`)}</span>
                            </li>
                        ))}
                    </ul>
                </Part>
            )}

            <Part title={t('needs')}>
                <dl className='librx:flex librx:flex-col librx:gap-1'>
                    <Line label={t('memory')}>{megabytes(data.memory, locale)}</Line>
                    <Line label={t('disk')}>{megabytes(data.disk, locale)}</Line>
                    <Line label={t('ports')}>{data.ports.length ? t('ports_more', { number: data.ports.length, names: data.ports.map((p) => `${p.name} ${p.default}`).join(', ') }) : t('ports_one')}</Line>
                    <Line label={t('processor')}>{data.arch.length ? listed(data.arch, locale) : t('unknown')}</Line>
                    {data.ask.length > 0 && <Line label={t('you_fill')}>{listed(data.ask.map((a) => a.name), locale)}</Line>}
                </dl>
                <p className='librx-quiet librx:text-xs'>{t('suggested')}</p>
            </Part>

            <Part title={t('checked')}>
                <ul className='librx:flex librx:flex-col librx:gap-1'>
                    {[...checks.filter((check) => data.checks[check]).map((check) => ({ key: check, is: data.checks[check]! })), { key: 'tried' as const, is: data.tried ? ('yes' as const) : ('unknown' as const) }].map(({ key, is }) => (
                        <li key={key} className='librx:flex librx:items-start librx:gap-2 librx:text-sm'>
                            <span aria-hidden className={`librx-dot librx-dot-${is} librx:mt-1.5`} />
                            <span>{t(`check.${key}_${is}`)}</span>
                        </li>
                    ))}
                </ul>
                {data.dead.length > 0 && <pre className='librx-pre'>{data.dead.join('\n')}</pre>}
            </Part>

            <Part title={t('downloads')}>
                <p className='librx:text-sm librx:break-words'>
                    <bdi>{data.downloads.length ? listed(data.downloads, locale) : t('nothing_down')}</bdi>
                </p>
                {data.steam_app !== null && <p className='librx-quiet librx:text-sm'>{t('steam_app', { id: String(data.steam_app) })}</p>}
                <p className='librx-quiet librx:text-sm'>
                    {t('image')} <bdi className='librx:break-all'>{listed(Object.values(data.images).slice(0, 3), locale)}</bdi>
                </p>
            </Part>

            <Part title={t('works_with')}>
                <p className='librx:text-sm'>
                    <bdi>{data.extensions.length ? listed(data.extensions, locale) : t('works_none')}</bdi>
                </p>
            </Part>

            <Part title={t('origin')}>
                <dl className='librx:flex librx:flex-col librx:gap-1'>
                    <Line label={t('collection')}>{data.source}</Line>
                    <Line label={t('licence')}>MIT</Line>
                    <Line label={t('author')}>{data.author}</Line>
                    <Line label='SHA-256'>{data.sha256.slice(0, 16)}</Line>
                </dl>
                {data.commit && (
                    <a className='librx-link librx:text-sm' href={`https://github.com/${data.source}/blob/${data.commit}/${data.path.split('/').map(encodeURIComponent).join('/')}`} target='_blank' rel='noreferrer'>
                        {t('open_source')}
                    </a>
                )}
                {data.licence && (
                    <details>
                        <summary className='librx-link librx:text-sm'>{t('read_licence')}</summary>
                        <pre className='librx-pre'>{data.licence}</pre>
                    </details>
                )}
                <details>
                    <summary className='librx-link librx:text-sm'>{t('script')}</summary>
                    <pre className='librx-pre'>{data.script}</pre>
                </details>
            </Part>

            {data.state === 'there' && <p className='librx-there librx-quiet librx:text-sm'>{t('there_text', { name: data.egg_name ?? data.name })}</p>}
            {failure && <Trouble text={problem(failure)} />}

            {asking ? (
                <div className='librx-ask librx-rise librx:flex librx:flex-col librx:gap-3'>
                    <p className='librx:text-sm'>{changed ? t('remove_changed') : t('remove_ask', { name: data.egg_name ?? data.name })}</p>
                    <Dialog.Footer>
                        <Button isSecondary className='librx:min-h-10' onClick={() => { remove.reset(); onView('about'); }}>
                            {t('keep')}
                        </Button>
                        <Button color='red' className='librx:min-h-10' isLoading={remove.isPending} onClick={() => remove.mutate(changed)}>
                            {t('remove')}
                        </Button>
                    </Dialog.Footer>
                </div>
            ) : (
                <Dialog.Footer>
                    <Button isSecondary className='librx:min-h-10' onClick={onClose}>
                        {t('close')}
                    </Button>
                    {mine && data.servers === 0 && (
                        <Button isSecondary className='librx:min-h-10' onClick={() => onView('remove')}>
                            {t('remove')}
                        </Button>
                    )}
                    {data.state === 'added' && (
                        <Button isSecondary className='librx:min-h-10' onClick={() => onView('update')}>
                            {t('compare')}
                        </Button>
                    )}
                    {data.state === 'there' && (
                        <Button isSecondary className='librx:min-h-10' isLoading={add.isPending} onClick={() => add.mutate(true)}>
                            {t('add_copy')}
                        </Button>
                    )}
                    {data.state === 'new' && (
                        <Button className='librx:min-h-10' isLoading={add.isPending} onClick={() => add.mutate(false)}>
                            {t('add')}
                        </Button>
                    )}
                    {data.state === 'update' && (
                        <Button className='librx:min-h-10' onClick={() => onView('update')}>
                            {t('update')}
                        </Button>
                    )}
                    {data.egg !== null && (
                        <Button isSecondary={data.state === 'update'} className='librx:min-h-10' onClick={() => onView('server')}>
                            {t('create_server')}
                        </Button>
                    )}
                </Dialog.Footer>
            )}
        </div>
    );
}
