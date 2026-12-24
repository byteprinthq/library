<?php

declare(strict_types=1);

namespace GameLibrary;

use Illuminate\Support\Collection;
use Pterodactyl\Models\Egg;
use Pterodactyl\Models\Server;

/** What the panel already has of the list. */
final class Library
{
    /**
     * For each entry: "new", "there" (the panel has an egg of this game that we did not add), "added" or "update".
     *
     * @return array<string, array{state: string, egg: int|null, egg_name: string|null, servers: int}>
     */
    public static function states(): array
    {
        $eggs = Egg::query()->get(['id', 'name', 'update_url'])->keyBy('id');
        $servers = Server::query()->selectRaw('egg_id, count(*) as many')->groupBy('egg_id')->pluck('many', 'egg_id');
        // The owner may have deleted an egg we added: then it is simply new again.
        Added::query()->whereNotIn('egg_id', $eggs->keys())->delete();
        /** @var Collection<string, Added> $added */
        $added = Added::query()->orderBy('id')->get()->keyBy('slug');
        $ours = Added::query()->pluck('egg_id')->flip();
        $byName = [];
        $byUrl = [];
        foreach ($eggs as $egg) {
            if (! isset($ours[$egg->id])) {
                $byName[self::norm($egg->name)] ??= $egg;
                if ($egg->update_url) {
                    $byUrl[$egg->update_url] ??= $egg;
                }
            }
        }

        $states = [];
        foreach (Catalog::all() as $slug => $entry) {
            $row = $added->get($slug);
            $egg = $row ? $eggs->get($row->egg_id) : ($byName[self::norm($entry['name'])] ?? null);
            $states[$slug] = [
                'state' => $row ? ($row->sha256 === $entry['sha256'] ? 'added' : 'update') : ($egg ? 'there' : 'new'),
                'egg' => $egg?->id,
                'egg_name' => $egg?->name,
                'servers' => $egg ? (int) ($servers[$egg->id] ?? 0) : 0,
            ];
        }

        return $states;
    }

    /** What we know about an egg the owner brought along: the card shows its needs, so a new server starts with them. */
    public static function known(Egg $egg): ?array
    {
        $name = self::norm($egg->name);
        foreach (Catalog::all() as $entry) {
            if ($name !== '' && self::norm($entry['name']) === $name) {
                return $entry;
            }
        }

        return null;
    }

    public static function norm(string $name): string
    {
        return preg_replace('/[^a-z0-9]+/', '', mb_strtolower($name));
    }
}
