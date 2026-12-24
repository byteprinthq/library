<?php

declare(strict_types=1);

namespace GameLibrary;

use Closure;
use Illuminate\Contracts\Cache\LockTimeoutException;
use Illuminate\Http\JsonResponse;
use Illuminate\Http\Request;
use Illuminate\Support\Facades\Cache;
use Illuminate\Support\Facades\DB;
use Pterodactyl\Contracts\Eggs\DeletesEggs;
use Pterodactyl\Contracts\Eggs\ImportsEggs;
use Pterodactyl\Data\EggImportData;
use Pterodactyl\Facades\Activity;
use Pterodactyl\Models\Egg;
use Pterodactyl\Models\Server;
use Pterodactyl\Models\Tag;

/** The list, and what is done with one entry of it. The panel lets only administrators in here. */
final class LibraryController
{
    public function games(): JsonResponse
    {
        $states = Library::states();
        $games = [];
        foreach (Catalog::all() as $slug => $entry) {
            $games[] = [
                'slug' => $slug, 'name' => $entry['name'], 'group' => $entry['group'], 'kind' => $entry['kind'], 'famous' => $entry['rank'] !== null,
                'memory' => $entry['memory'], 'disk' => $entry['disk'], 'arch' => $entry['arch'], 'notes' => $entry['notes'],
                'source' => $entry['source'], 'tried' => $entry['tried'], ...$states[$slug],
            ];
        }

        return new JsonResponse(['eggs' => $games, 'games' => Catalog::games()]);
    }

    public function game(string $slug): JsonResponse
    {
        $entry = Catalog::find($slug) ?? abort(404);
        $data = json_decode(Catalog::file($entry), true);

        return new JsonResponse([
            ...$entry,
            ...Library::states()[$slug],
            'script' => (string) ($data['scripts']['installation']['script'] ?? ''),
            'licence' => Catalog::licence($entry['source']),
            'extensions' => Extensions::for($entry['kind']),
            'can_undo' => Added::query()->where('slug', $slug)->whereNotNull('undo')->exists(),
        ]);
    }

    /** Imports the egg through the panel's own importer. It always makes a new egg; an egg of the owner is never touched. */
    public function add(Request $request, ImportsEggs $importer, string $slug): JsonResponse
    {
        $entry = Catalog::find($slug) ?? abort(404);
        $copy = (bool) ($request->validate(['copy' => ['sometimes', 'boolean']])['copy'] ?? false);

        return $this->locked($slug, function () use ($importer, $entry, $slug, $copy): JsonResponse {
            $state = Library::states()[$slug];
            if ($state['state'] === 'added' || $state['state'] === 'update' || ($state['state'] === 'there' && ! $copy)) {
                return new JsonResponse(['stop' => 'there', 'egg' => $state['egg']], 409);
            }
            $parsed = EggImportData::fromJson(Catalog::file($entry));
            $egg = DB::transaction(function () use ($importer, $parsed, $entry, $slug, $copy): Egg {
                $egg = $importer->importParsed($parsed);
                if ($copy) {
                    $egg->forceFill(['name' => mb_substr($egg->name, 0, 170).' (Game Library)'])->save();
                }
                $egg->tags()->syncWithoutDetaching(Tag::findOrCreateFromSlugs(self::tags($entry))->modelKeys());
                Added::query()->create(['slug' => $slug, 'egg_id' => $egg->id, 'sha256' => $entry['sha256'], 'base' => EggState::of($egg->fresh())]);

                return $egg;
            });
            Activity::event('library:egg.add')->subject($egg)->property('name', $egg->name)->log();

            return new JsonResponse(['egg' => $egg->id]);
        });
    }

    /** Takes an added egg out again, as the panel deletes eggs: not while a server uses it. */
    public function remove(Request $request, DeletesEggs $deleter, int $egg): JsonResponse
    {
        $row = $this->row($egg);

        return $this->locked($row->slug, function () use ($request, $deleter, $row): JsonResponse {
            $egg = Egg::query()->findOrFail($row->egg_id);
            if (Server::query()->where('egg_id', $egg->id)->exists()) {
                return new JsonResponse(['stop' => 'servers'], 409);
            }
            if (! $request->boolean('confirm') && EggState::of($egg) !== $row->base) {
                return new JsonResponse(['stop' => 'changed'], 409);
            }
            $name = $egg->name;
            $deleter->delete($egg);
            $row->delete();
            Activity::event('library:egg.remove')->property('name', $name)->log();

            return new JsonResponse(['ok' => true]);
        });
    }

    /** What an update would change. Nothing is written. */
    public function changes(int $egg): JsonResponse
    {
        $row = $this->row($egg);
        [$entry, $model, $mine, $theirs] = $this->compare($row);

        return new JsonResponse([
            'changes' => EggState::changes($row->base, $mine, $theirs, $model),
            'token' => self::token($mine, $entry),
        ]);
    }

    public function update(Request $request, int $egg): JsonResponse
    {
        $input = $request->validate(['token' => ['required', 'string', 'size:64'], 'take' => ['present', 'array', 'list'], 'take.*' => ['string', 'max:200']]);
        $row = $this->row($egg);

        return $this->locked($row->slug, function () use ($input, $row): JsonResponse {
            return DB::transaction(function () use ($input, $row): JsonResponse {
                Egg::query()->whereKey($row->egg_id)->lockForUpdate()->first();
                [$entry, $model, $mine, $theirs] = $this->compare($row);
                if (! hash_equals(self::token($mine, $entry), $input['token'])) {
                    return new JsonResponse(['stop' => 'moved'], 409);
                }
                $values = [];
                foreach (EggState::changes($row->base, $mine, $theirs, $model) as $change) {
                    if ($change['what'] === 'take' || in_array($change['key'], $input['take'], true)) {
                        $values[$change['key']] = $change['theirs'];
                    }
                }
                EggState::write($model, $values);
                $after = EggState::of($model->fresh());
                $row->fill(['base' => $theirs, 'sha256' => $entry['sha256'], 'undo' => ['base' => $row->base, 'sha256' => $row->sha256, 'before' => $mine, 'after' => $after, 'keys' => array_keys($values)]])->save();
                Activity::event('library:egg.update')->subject($model)->property('name', $model->name)->log();

                return new JsonResponse(['changed' => count($values)]);
            });
        });
    }

    /** Puts back what the last update changed, as long as nobody changed the egg since. */
    public function undo(int $egg): JsonResponse
    {
        $row = $this->row($egg);

        return $this->locked($row->slug, function () use ($row): JsonResponse {
            return DB::transaction(function () use ($row): JsonResponse {
                $model = Egg::query()->lockForUpdate()->findOrFail($row->egg_id);
                $undo = $row->undo ?? abort(404);
                if (EggState::of($model) !== $undo['after']) {
                    return new JsonResponse(['stop' => 'changed'], 409);
                }
                $values = [];
                foreach ($undo['keys'] as $key) {
                    $values[$key] = str_starts_with($key, 'variable:') ? ($undo['before']['variables'][substr($key, 9)] ?? null) : ($undo['before']['fields'][$key] ?? null);
                }
                EggState::write($model, $values);
                $row->fill(['base' => $undo['base'], 'sha256' => $undo['sha256'], 'undo' => null])->save();
                Activity::event('library:egg.undo')->subject($model)->property('name', $model->name)->log();

                return new JsonResponse(['ok' => true]);
            });
        });
    }

    private function row(int $egg): Added
    {
        return Added::query()->where('egg_id', $egg)->firstOrFail();
    }

    /** @return array{array<string, mixed>, Egg, array<string, mixed>, array<string, mixed>} */
    private function compare(Added $row): array
    {
        $entry = Catalog::find($row->slug) ?? abort(404);
        $model = Egg::query()->findOrFail($row->egg_id);

        return [$entry, $model, EggState::of($model), EggState::ofFile(EggImportData::fromJson(Catalog::file($entry)))];
    }

    private static function token(array $mine, array $entry): string
    {
        return hash('sha256', json_encode($mine, JSON_THROW_ON_ERROR).$entry['sha256']);
    }

    /** @return list<string> what Plans and the panel know a game by */
    public static function tags(array $entry): array
    {
        return match ($entry['kind']) {
            'minecraft-java', 'minecraft-proxy' => ['minecraft'],
            'minecraft-bedrock' => ['minecraft', 'bedrock'],
            'rust' => ['rust'],
            'garrysmod' => ['garrysmod', 'srcds'],
            'source', 'cs2' => ['srcds'],
            'fivem' => ['fivem'],
            'voice' => ['voice'],
            'database' => ['database'],
            'web' => ['web'],
            'bot' => ['bot'],
            default => [],
        };
    }

    /** One change to one entry at a time, also when two press at once. */
    private function locked(string $slug, Closure $do): JsonResponse
    {
        try {
            return Cache::lock('librx:'.$slug, 30)->block(5, $do);
        } catch (LockTimeoutException) {
            return new JsonResponse(['stop' => 'busy'], 409);
        }
    }
}
