<?php

declare(strict_types=1);

namespace GameLibrary;

use Illuminate\Http\JsonResponse;
use Illuminate\Http\Request;
use Illuminate\Support\Collection;
use Illuminate\Support\Facades\Cache;
use Illuminate\Support\Facades\Validator;
use Pterodactyl\Contracts\Servers\CreatesServers;
use Pterodactyl\Facades\Activity;
use Pterodactyl\Models\Allocation;
use Pterodactyl\Models\Egg;
use Pterodactyl\Models\Node;
use Pterodactyl\Models\Server;
use Pterodactyl\Models\User;

/** "Create a server now", with the panel's own way of creating servers. */
final class ServerController
{
    /** Games that expect further ports right after the main one, whatever their settings say. */
    private const array NEXT_PORTS = ['valheim' => 2, 'squad' => 1];

    public function users(Request $request): JsonResponse
    {
        $q = trim((string) $request->query('q', ''));
        $users = User::query()
            ->when($q !== '', fn ($query) => $query->where(fn ($inner) => $inner->where('username', 'like', '%'.addcslashes($q, '%_\\').'%')->orWhere('email', 'like', '%'.addcslashes($q, '%_\\').'%')))
            ->orderBy('username')->limit(20)->get(['id', 'username', 'email']);

        return new JsonResponse(['users' => $users]);
    }

    public function form(Request $request, int $egg): JsonResponse
    {
        $egg = Egg::query()->with('variables')->findOrFail($egg);
        $entry = $this->entry($egg);
        $used = Server::query()->selectRaw('node_id, sum(memory) as memory, sum(disk) as disk')->groupBy('node_id')->get()->keyBy('node_id');
        $free = Allocation::query()->whereNull('server_id')->selectRaw('node_id, count(*) as many')->groupBy('node_id')->pluck('many', 'node_id');

        return new JsonResponse([
            'name' => $egg->name,
            'me' => $request->user()->only(['id', 'username', 'email']),
            'memory' => $entry['memory'] ?? 4096,
            'disk' => $entry['disk'] ?? 10240,
            'cpu' => 0,
            'images' => array_values(array_diff(array_keys((array) $egg->docker_images), $entry['gone'] ?? [])),
            'ports' => $this->portSettings($egg, $entry),
            'next_ports' => self::NEXT_PORTS[$entry['kind'] ?? ''] ?? 0,
            'notes' => $entry['notes'] ?? [],
            'ask' => $egg->variables->filter(fn ($v): bool => $this->asked($v->rules, (string) $v->default_value))
                ->map(fn ($v): array => ['env' => $v->env_variable, 'name' => $v->name, 'help' => $v->description])->values(),
            'nodes' => Node::query()->orderBy('name')->get()->map(fn (Node $node): array => [
                'id' => $node->id, 'name' => $node->name, 'free_ports' => (int) ($free[$node->id] ?? 0),
                'memory_left' => $node->memory - (int) ($used[$node->id]->memory ?? 0), 'disk_left' => $node->disk - (int) ($used[$node->id]->disk ?? 0),
            ])->values(),
        ]);
    }

    public function create(Request $request, CreatesServers $creator, int $egg): JsonResponse
    {
        $egg = Egg::query()->with('variables')->findOrFail($egg);
        $input = $request->validate([
            'name' => ['required', 'string', 'max:191'],
            'owner_id' => ['required', 'integer', 'exists:users,id'],
            'node_id' => ['required', 'integer', 'exists:nodes,id'],
            'memory' => ['required', 'integer', 'between:0,10000000'],
            'disk' => ['required', 'integer', 'between:0,100000000'],
            'cpu' => ['required', 'integer', 'between:0,100000'],
            'image' => ['required', 'string'],
            'environment' => ['sometimes', 'array'],
            'environment.*' => ['nullable', 'string', 'max:2000'],
        ]);
        $images = (array) $egg->docker_images;
        abort_unless(isset($images[$input['image']]), 422);
        $entry = $this->entry($egg);

        // Two presses at once would pick the same ports.
        return Cache::lock('librx:ports:'.$input['node_id'], 60)->block(10, function () use ($creator, $egg, $input, $entry, $images): JsonResponse {
            $settings = $this->portSettings($egg, $entry);
            $next = self::NEXT_PORTS[$entry['kind'] ?? ''] ?? 0;
            $picked = $this->pick((int) $input['node_id'], $next, count($settings));
            if ($picked === null) {
                return new JsonResponse(['stop' => 'ports', 'needed' => 1 + $next + count($settings)], 422);
            }
            [$main, $extra] = $picked;
            $environment = [];
            foreach ($egg->variables as $variable) {
                $environment[$variable->env_variable] = $input['environment'][$variable->env_variable] ?? (string) $variable->default_value;
            }
            foreach (array_values($settings) as $place => $port) {
                $environment[$port['env']] = (string) $extra[$next + $place]->port;
            }
            $server = $creator->create([
                'name' => $input['name'], 'description' => '', 'owner_id' => $input['owner_id'], 'egg_id' => $egg->id,
                'image' => $images[$input['image']], 'startup' => (string) $egg->startup, 'environment' => $environment,
                'memory' => $input['memory'], 'swap' => 0, 'disk' => $input['disk'], 'io' => 500, 'cpu' => $input['cpu'],
                'database_limit' => 0, 'allocation_limit' => $extra->count(), 'backup_limit' => 2,
                'allocation_id' => $main->id, 'allocation_additional' => $extra->pluck('id')->all(),
                'start_on_completion' => false,
            ]);
            Activity::event('library:server.create')->subject($server)->property('name', $server->name)->log();

            return new JsonResponse(['id' => $server->id, 'uuid' => $server->uuidShort, 'ports' => [$main->port, ...$extra->pluck('port')->all()]]);
        });
    }

    /**
     * A main port, the ports that have to follow it, and one for each port setting, all on the same address.
     *
     * @return array{Allocation, Collection<int, Allocation>}|null
     */
    private function pick(int $node, int $next, int $settings): ?array
    {
        $free = Allocation::query()->where('node_id', $node)->whereNull('server_id')->orderBy('ip')->orderBy('port')->get();
        foreach ($free->groupBy('ip') as $onAddress) {
            $byPort = $onAddress->keyBy('port');
            foreach ($onAddress as $main) {
                $following = $next > 0 ? collect(range(1, $next))->map(fn (int $step) => $byPort->get($main->port + $step)) : collect();
                if ($following->contains(null)) {
                    continue;
                }
                $taken = [$main->id, ...$following->pluck('id')->all()];
                $rest = $onAddress->whereNotIn('id', $taken)->take($settings);
                if ($rest->count() === $settings) {
                    return [$main, $following->concat($rest)->values()];
                }
            }
        }

        return null;
    }

    /** Port settings of the egg that the list knows as ports and the egg still has. */
    private function portSettings(Egg $egg, ?array $entry): array
    {
        $names = $egg->variables->pluck('env_variable')->flip();

        return array_values(array_filter($entry['ports'] ?? [], fn (array $port): bool => isset($names[$port['env']])));
    }

    /** The entry an egg came from; a server can be made from any egg we added. */
    private function entry(Egg $egg): ?array
    {
        $row = Added::query()->where('egg_id', $egg->id)->first();

        return $row ? Catalog::find($row->slug) : Library::known($egg);
    }

    /** Whether the person has to type it: needed and empty, or the egg's own default does not pass its own rules. */
    private function asked(mixed $rules, string $default): bool
    {
        $rules = is_array($rules) ? $rules : explode('|', (string) $rules);
        if ($default === '') {
            return in_array('required', $rules, true);
        }

        return rescue(fn (): bool => Validator::make(['value' => $default], ['value' => $rules])->fails(), false, false);
    }
}
