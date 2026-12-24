import { useId, useState, type ReactNode } from 'react';
import { useMutation, useQuery } from '@tanstack/react-query';
import { Button, Dialog, Input, PanelLink, Select, Spinner } from '@pterodactyl/sdk';
import { api, neededOf, stopOf, type Form, type NewServer } from './api';
import { Trouble } from './parts';
import { megabytes, useWords } from './words';

const ACCOUNTS = ['changed_start', 'changed_stop', 'changed_java', 'changed_dotnet', 'changed_node', 'changed_download', 'changed_system', 'licence_accept', 'changed_js', 'edit_done', 'unlisted', 'runs_download', 'paste_site', 'mojang_eula', 'steam_login', 'fivem_key', 'gslt', 'own_key', 'hytale_account'];

export function Create({ egg, onBack, onClose }: { egg: number; onBack: () => void; onClose: () => void }) {
    const { t, problem } = useWords();
    const { data, error, refetch, fetchStatus } = useQuery({ queryKey: ['librx', 'server', egg], queryFn: () => api.form(egg), gcTime: 0 });
    if (error) return <Trouble text={problem(error)} again={() => void refetch()} />;
    if (!data) return fetchStatus === 'paused' ? <Trouble text={t('trouble.away')} again={() => void refetch()} /> : <Spinner size='large' centered />;
    return <CreateForm egg={egg} form={data} onBack={onBack} onClose={onClose} />;
}

const Field = ({ label, help, children }: { label: string; help?: string; children: ReactNode }) => (
    <label className='librx-field librx:flex librx:min-w-0 librx:flex-col librx:gap-1.5'>
        <span className='librx:text-sm librx:font-medium'>{label}</span>
        {children}
        {help && <span className='librx-quiet librx:text-xs'><bdi>{help}</bdi></span>}
    </label>
);

function Choice({ label, children }: { label: string; children: (id: string) => ReactNode }) {
    const id = useId();
    return (
        <div className='librx-field librx:flex librx:min-w-0 librx:flex-col librx:gap-1.5'>
            <label htmlFor={id} className='librx:text-sm librx:font-medium'>
                {label}
            </label>
            {children(id)}
        </div>
    );
}

function CreateForm({ egg, form, onBack, onClose }: { egg: number; form: Form; onBack: () => void; onClose: () => void }) {
    const { t, problem, locale } = useWords();
    const node = form.nodes.find((n) => n.free_ports > 0) ?? form.nodes[0];
    const [search, setSearch] = useState('');
    const [draft, setDraft] = useState({
        name: form.name,
        owner: String(form.me.id),
        node: String(node?.id ?? ''),
        memory: String(form.memory),
        disk: String(form.disk),
        cpu: String(form.cpu),
        image: form.images[0] ?? '',
        environment: {} as Record<string, string>,
    });
    const set = (next: Partial<typeof draft>) => setDraft((now) => ({ ...now, ...next }));
    const users = useQuery({ queryKey: ['librx', 'users', search], queryFn: () => api.users(search) });
    const create = useMutation({ mutationFn: (server: NewServer) => api.create(egg, server) });
    const chosen = form.nodes.find((n) => String(n.id) === draft.node);
    const ports = 1 + form.ports.length + form.next_ports;

    if (create.data)
        return (
            <div className='librx-made librx-rise librx:flex librx:flex-col librx:gap-4'>
                <p className='librx:font-semibold'>{t('server.made', { name: draft.name })}</p>
                <p className='librx:text-sm'>
                    {t('server.made_ports')} <bdi className='librx:tabular-nums'>{create.data.ports.join(', ')}</bdi>
                </p>
                <p className='librx-quiet librx:text-sm'>{t('server.made_help')}</p>
                <Dialog.Footer>
                    <Button isSecondary className='librx:min-h-10' onClick={onClose}>
                        {t('close')}
                    </Button>
                    <PanelLink destination={{ to: '/server/$id', params: { id: create.data.uuid } }}>
                        <Button className='librx:min-h-10'>{t('server.open')}</Button>
                    </PanelLink>
                </Dialog.Footer>
            </div>
        );

    const failure = create.error ? (stopOf(create.error) === 'ports' ? t('stops.ports', { number: neededOf(create.error) }) : problem(create.error)) : null;
    const owners = users.data ?? [];
    const options = owners.some((u) => String(u.id) === draft.owner) ? owners : [form.me, ...owners];
    return (
        <form
            className='librx-create librx-rise librx:flex librx:flex-col librx:gap-4'
            onSubmit={(event) => {
                event.preventDefault();
                create.mutate({
                    name: draft.name,
                    owner_id: Number(draft.owner),
                    node_id: Number(draft.node),
                    memory: Number(draft.memory),
                    disk: Number(draft.disk),
                    cpu: Number(draft.cpu),
                    image: draft.image,
                    environment: draft.environment,
                });
            }}
        >
            {form.notes
                .filter((n) => ACCOUNTS.includes(n))
                .map((note) => (
                    <p key={note} className='librx:flex librx:items-start librx:gap-2 librx:text-sm'>
                        <span aria-hidden className='librx-dot librx-dot-warn librx:mt-1.5' />
                        <span>{t(`notes.${note}`)}</span>
                    </p>
                ))}
            <Field label={t('server.name')}>
                <Input required maxLength={191} className='librx:min-h-10' value={draft.name} onChange={(e) => set({ name: e.target.value })} />
            </Field>
            <Choice label={t('server.owner')}>
                {(id) => <Select id={id} value={draft.owner} onSearchChange={setSearch} searchPlaceholder={t('server.find_owner')} onChange={(value) => set({ owner: String(value) })} options={options.map((u) => ({ value: String(u.id), label: `${u.username} (${u.email})` }))} />}
            </Choice>
            <Choice label={t('server.node')}>{(id) => <Select id={id} value={draft.node} onChange={(value) => set({ node: String(value) })} options={form.nodes.map((n) => ({ value: String(n.id), label: n.name }))} />}</Choice>
            {chosen && (
                <p className='librx-quiet librx:text-sm librx:tabular-nums'>
                    {t('server.node_has', { memory: megabytes(Math.max(0, chosen.memory_left), locale), disk: megabytes(Math.max(0, chosen.disk_left), locale), ports: chosen.free_ports })}
                </p>
            )}
            {chosen && Number(draft.memory) > chosen.memory_left && <p className='librx-error librx:text-sm'>{t('server.too_much')}</p>}
            <div className='librx:grid librx:gap-4 librx:sm:grid-cols-3'>
                <Field label={t('server.memory')}>
                    <Input type='number' min={0} required className='librx:min-h-10' value={draft.memory} onChange={(e) => set({ memory: e.target.value })} />
                </Field>
                <Field label={t('server.disk')}>
                    <Input type='number' min={0} required className='librx:min-h-10' value={draft.disk} onChange={(e) => set({ disk: e.target.value })} />
                </Field>
                <Field label={t('server.cpu')} help={t('server.cpu_help')}>
                    <Input type='number' min={0} required className='librx:min-h-10' value={draft.cpu} onChange={(e) => set({ cpu: e.target.value })} />
                </Field>
            </div>
            {form.images.length > 1 && <Choice label={t('server.image')}>{(id) => <Select id={id} value={draft.image} onChange={(value) => set({ image: String(value) })} options={form.images.map((i) => ({ value: i, label: i }))} />}</Choice>}
            {form.ask.map((ask) => (
                <Field key={ask.env} label={ask.name} help={ask.help}>
                    <Input className='librx:min-h-10' required dir='ltr' value={draft.environment[ask.env] ?? ''} onChange={(e) => set({ environment: { ...draft.environment, [ask.env]: e.target.value } })} />
                </Field>
            ))}
            <p className='librx-quiet librx:text-sm'>{t('server.ports', { number: ports })}</p>
            {(chosen?.free_ports ?? 0) < ports && <p className='librx-error librx:text-sm'>{t('stops.ports', { number: ports })}</p>}
            {failure && <Trouble text={failure} />}
            <Dialog.Footer>
                <Button type='button' isSecondary className='librx:min-h-10' onClick={onBack}>
                    {t('back')}
                </Button>
                <Button type='submit' className='librx:min-h-10' isLoading={create.isPending} disabled={!draft.node}>
                    {t('create_server')}
                </Button>
            </Dialog.Footer>
        </form>
    );
}
