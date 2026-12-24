import { Button, Dialog } from '@pterodactyl/sdk';
import type { Game, Title } from './api';
import { Art } from './art';
import { known, Status } from './parts';
import { useWords } from './words';

/* The kinds of one game, each with one sentence for whom it is right. The recommended one stands first. */
export function Kinds({ title, eggs, onPick, onClose }: { title: Title; eggs: Game[]; onPick: (slug: string) => void; onClose: () => void }) {
    const { t, dir } = useWords();
    return (
        <Dialog open onClose={onClose} title={title.name}>
            <div dir={dir} className='librx-dialog librx:flex librx:flex-col librx:gap-4'>
                <Art game={title.art} group={eggs[0]!.group} className='librx:h-24 librx:shrink-0 librx:rounded-lg' />
                <p className='librx-quiet librx:text-sm'>{t('choose_kind')}</p>
                <ul className='librx:flex librx:flex-col librx:gap-2'>
                    {eggs.map((egg) => (
                        <li key={egg.slug}>
                            <button type='button' className={`librx-kind${egg.slug === title.recommended ? ' librx-kind-first' : ''}`} onClick={() => onPick(egg.slug)}>
                                <span className='librx:flex librx:flex-wrap librx:items-baseline librx:justify-between librx:gap-x-3'>
                                    <span className='librx:font-semibold librx:break-words'><bdi>{egg.name}</bdi></span>
                                    {egg.slug === title.recommended && <span className='librx-best librx:text-sm'>{t('recommended')}</span>}
                                </span>
                                <span className='librx-quiet librx:text-sm'>{t(`kind.${title.eggs[egg.slug]}`)}</span>
                                <span className='librx-quiet librx:text-sm'>{known(t, [egg])}</span>
                                <Status state={egg.state} servers={egg.servers} />
                            </button>
                        </li>
                    ))}
                </ul>
                <Dialog.Footer>
                    <Button isSecondary className='librx:min-h-10' onClick={onClose}>
                        {t('close')}
                    </Button>
                </Dialog.Footer>
            </div>
        </Dialog>
    );
}
