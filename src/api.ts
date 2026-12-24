import { http } from '@pterodactyl/sdk';

const BASE = '/api/admin/extensions/library';

export const GROUPS = ['minecraft', 'survival', 'shooters', 'sandbox', 'racing', 'voice', 'apps', 'web', 'databases', 'more'] as const;
export type Group = (typeof GROUPS)[number];
export type State = 'new' | 'there' | 'added' | 'update';
export type Check = 'yes' | 'no' | 'unknown';

export interface Title {
    id: string;
    name: string;
    art: string;
    recommended: string;
    /** Egg slug to the key of the sentence that says for whom it is. */
    eggs: Record<string, string>;
}

export interface Game {
    slug: string;
    name: string;
    group: Group;
    kind: string;
    famous: boolean;
    memory: number;
    disk: number;
    arch: string[];
    notes: string[];
    source: string;
    tried: boolean;
    state: State;
    egg: number | null;
    egg_name: string | null;
    servers: number;
}

export interface Detail extends Game {
    text: string;
    commit: string;
    path: string;
    sha256: string;
    author: string;
    images: Record<string, string>;
    gone: string[];
    ports: { env: string; name: string; default: number }[];
    downloads: string[];
    steam_app: number | null;
    ask: { env: string; name: string }[];
    checks: { image: Check; address: Check; start: Check; runtime?: Check };
    dead: string[];
    script: string;
    licence: string | null;
    extensions: string[];
    can_undo: boolean;
}

export interface Change {
    key: string;
    what: 'take' | 'both';
    mine: unknown;
    theirs: unknown;
}

export interface Form {
    name: string;
    me: User;
    memory: number;
    disk: number;
    cpu: number;
    images: string[];
    ports: { env: string; name: string; default: number }[];
    next_ports: number;
    notes: string[];
    ask: { env: string; name: string; help: string }[];
    nodes: { id: number; name: string; free_ports: number; memory_left: number; disk_left: number }[];
}

export interface User {
    id: number;
    username: string;
    email: string;
}

export interface NewServer {
    name: string;
    owner_id: number;
    node_id: number;
    memory: number;
    disk: number;
    cpu: number;
    image: string;
    environment: Record<string, string>;
}

export const GAMES = ['librx', 'games'] as const;
export const one = (slug: string) => ['librx', 'game', slug] as const;

export const api = {
    games: async () => (await http.get<{ eggs: Game[]; games: Title[] }>(`${BASE}/games`)).data,
    game: async (slug: string) => (await http.get<Detail>(`${BASE}/games/${slug}`)).data,
    add: async (slug: string, copy: boolean) => (await http.post<{ egg: number }>(`${BASE}/games/${slug}/add`, { copy })).data,
    remove: (egg: number, confirm: boolean) => http.delete(`${BASE}/eggs/${egg}`, { data: { confirm } }),
    changes: async (egg: number) => (await http.get<{ changes: Change[]; token: string }>(`${BASE}/eggs/${egg}/update`)).data,
    update: (egg: number, token: string, take: string[]) => http.post(`${BASE}/eggs/${egg}/update`, { token, take }),
    undo: (egg: number) => http.post(`${BASE}/eggs/${egg}/undo`),
    form: async (egg: number) => (await http.get<Form>(`${BASE}/eggs/${egg}/server`)).data,
    users: async (q: string) => (await http.get<{ users: User[] }>(`${BASE}/users`, { params: { q } })).data.users,
    create: async (egg: number, server: NewServer) => (await http.post<{ id: number; uuid: string; ports: number[] }>(`${BASE}/eggs/${egg}/server`, server)).data,
};

export function stopOf(error: unknown): string | null {
    const stop = (error as { response?: { data?: { stop?: unknown } } } | null)?.response?.data?.stop;
    return typeof stop === 'string' ? stop : null;
}

export function neededOf(error: unknown): number {
    return Number((error as { response?: { data?: { needed?: unknown } } } | null)?.response?.data?.needed ?? 0);
}
