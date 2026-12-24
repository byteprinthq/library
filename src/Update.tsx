import { useState } from 'react';
import { useMutation, useQuery } from '@tanstack/react-query';
import { Button, Checkbox, Dialog, Spinner, toast } from '@pterodactyl/sdk';
import { api, type Change, type Detail } from './api';
import { useRefresh } from './Details';
import { Trouble } from './parts';
import { useWords } from './words';

const shown = (value: unknown) => (value === null || value === undefined ? '' : typeof value === 'string' ? value : JSON.stringify(value, null, 2));

export function Update({ egg, detail, onBack }: { egg: number; detail: Detail; onBack: () => void }) {
    const { t, problem } = useWords();
    const refresh = useRefresh(detail.slug);
    const [take, setTake] = useState<string[]>([]);
    const { data, error, refetch, fetchStatus } = useQuery({ queryKey: ['librx', 'changes', egg], queryFn: () => api.changes(egg), gcTime: 0 });
    const apply = useMutation({
        mutationFn: () => api.update(egg, data!.token, take),
        onSuccess: async () => {
            await refresh();
            toast.success(t('updated_toast'));
            onBack();
        },
        onError: () => void refetch(),
    });
    const undo = useMutation({
        mutationFn: () => api.undo(egg),
        onSuccess: async () => {
            await refresh();
            toast.success(t('undone_toast'));
            onBack();
        },
    });
    const label = (change: Change) => (change.key.startsWith('variable:') ? t('change.variable', { name: change.key.slice(9) }) : t(`change.${change.key}`));
    const count = data ? data.changes.filter((c) => c.what === 'take' || take.includes(c.key)).length : 0;

    if (error) return <Trouble text={problem(error)} again={() => void refetch()} />;
    if (!data) return fetchStatus === 'paused' ? <Trouble text={t('trouble.away')} again={() => void refetch()} /> : <Spinner size='large' centered />;
    return (
        <div className='librx-update librx-rise librx:flex librx:flex-col librx:gap-4'>
            <p className='librx:text-sm'>{data.changes.length ? t('update_about') : t('update_none')}</p>
            <ul className='librx:flex librx:flex-col librx:gap-3'>
                {data.changes.map((change) => (
                    <li key={change.key} className='librx-check'>
                        {change.what === 'both' ? (
                            <label className='librx:flex librx:min-h-10 librx:items-center librx:gap-3 librx:text-sm'>
                                <Checkbox checked={take.includes(change.key)} onChange={(on) => setTake(on ? [...take, change.key] : take.filter((k) => k !== change.key))} />
                                <span>{t('change.both', { what: label(change) })}</span>
                            </label>
                        ) : (
                            <p className='librx:text-sm librx:font-medium'>{label(change)}</p>
                        )}
                        <details>
                            <summary className='librx-link librx:text-sm'>{t('change.see')}</summary>
                            <p className='librx-quiet librx:text-xs'>{t('change.now')}</p>
                            <pre className='librx-pre'>{shown(change.mine)}</pre>
                            <p className='librx-quiet librx:mt-2 librx:text-xs'>{t('change.new')}</p>
                            <pre className='librx-pre'>{shown(change.theirs)}</pre>
                        </details>
                    </li>
                ))}
            </ul>
            {(apply.error || undo.error) && <Trouble text={problem(apply.error ?? undo.error)} />}
            <Dialog.Footer>
                <Button isSecondary className='librx:min-h-10' onClick={onBack}>
                    {t('back')}
                </Button>
                {detail.can_undo && (
                    <Button isSecondary className='librx:min-h-10' isLoading={undo.isPending} onClick={() => undo.mutate()}>
                        {t('undo_update')}
                    </Button>
                )}
                {count > 0 && (
                    <Button className='librx:min-h-10' isLoading={apply.isPending} onClick={() => apply.mutate()}>
                        {t('apply', { number: count })}
                    </Button>
                )}
            </Dialog.Footer>
        </div>
    );
}
