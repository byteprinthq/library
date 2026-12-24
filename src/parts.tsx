import { Button } from '@pterodactyl/sdk';
import type { State } from './api';
import type { Say } from './words';
import { useWords } from './words';

export function Trouble({ text, again }: { text: string; again?: () => void }) {
    const { t } = useWords();
    return (
        <div role='alert' className='librx-problem librx:flex librx:flex-wrap librx:items-center librx:justify-between librx:gap-3'>
            <p className='librx-error librx:min-w-0 librx:flex-1'>{text}</p>
            {again && (
                <Button className='librx:min-h-10' isSecondary onClick={again}>
                    {t('again')}
                </Button>
            )}
        </div>
    );
}

export function Status({ state, servers = 0 }: { state: State; servers?: number }) {
    const { t } = useWords();
    if (state === 'new') return null;
    return (
        <span className='librx-status librx:mt-1 librx:flex librx:items-center librx:gap-2 librx:text-sm'>
            <span aria-hidden className={`librx-dot librx-dot-${state}`} />
            <span className='librx:flex librx:flex-wrap librx:gap-x-3'>
                <span>{t(`state.${state}`)}</span>
                {servers > 0 ? <span className='librx-quiet'>{t('servers', { number: servers })}</span> : null}
            </span>
        </span>
    );
}

/* What we know of a game's eggs: started by us, or only checked by a program. */
export function known(t: Say, eggs: { tried: boolean }[]): string {
    const started = eggs.filter((egg) => egg.tried).length;
    if (started === 0) return t('known.checked');
    return started === eggs.length ? t('known.started') : t('known.some', { number: started, total: eggs.length });
}
