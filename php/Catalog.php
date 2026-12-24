<?php

declare(strict_types=1);

namespace GameLibrary;

use Pterodactyl\Services\Extensions\ExtensionRepository;
use RuntimeException;

/**
 * The signed-off list that is packed with the extension. Nothing is fetched: an egg is read from the package and its
 * SHA-256 has to be the one in the list, so what the owner adds is what was checked for this release.
 */
final class Catalog
{
    private const int MAX_BYTES = 200_000;

    /** @var array<string, array<string, mixed>>|null */
    private static ?array $all = null;

    /** @return array<string, array<string, mixed>> by slug, the well known first */
    public static function all(): array
    {
        if (self::$all === null) {
            $list = json_decode((string) file_get_contents(self::path('catalog.json')), true, flags: JSON_THROW_ON_ERROR);
            self::$all = array_column($list['eggs'], null, 'slug');
        }

        return self::$all;
    }

    /**
     * The games a person looks for, the famous first, each with its eggs; every other egg is a game of its own.
     *
     * @return list<array{id: string, name: string, art: string, recommended: string, eggs: array<string, string>}>
     */
    public static function games(): array
    {
        $all = self::all();
        $named = json_decode((string) file_get_contents(self::path('games.json')), true, flags: JSON_THROW_ON_ERROR)['games'];
        $games = [];
        foreach ($named as $game) {
            // An egg a later list no longer has is left out, and with it a game that has none.
            $eggs = array_intersect_key($game['eggs'], $all);
            if ($eggs !== []) {
                $recommended = isset($eggs[$game['recommended']]) ? $game['recommended'] : array_key_first($eggs);
                $games[] = ['id' => $game['id'], 'name' => $game['name'], 'art' => $game['art'] ?? $game['id'], 'recommended' => $recommended, 'eggs' => $eggs];
            }
        }
        $taken = array_merge([], ...array_column($games, 'eggs'));
        foreach (array_diff_key($all, $taken) as $slug => $entry) {
            $games[] = ['id' => $slug, 'name' => $entry['name'], 'art' => $slug, 'recommended' => $slug, 'eggs' => [$slug => 'standard']];
        }

        return $games;
    }

    /** @return array<string, mixed>|null */
    public static function find(string $slug): ?array
    {
        return self::all()[$slug] ?? null;
    }

    /** The egg file of an entry, as it was checked. */
    public static function file(array $entry): string
    {
        $path = self::path('eggs', $entry['slug'].'.json');
        $contents = is_file($path) && filesize($path) <= self::MAX_BYTES ? (string) file_get_contents($path) : '';
        if (! hash_equals($entry['sha256'], hash('sha256', $contents))) {
            throw new RuntimeException("The packed egg file of {$entry['slug']} is not the one that was checked.");
        }

        return $contents;
    }

    public static function licence(string $source): ?string
    {
        $path = self::path('licences', str_replace('/', '_', $source).'.txt');

        return is_file($path) ? (string) file_get_contents($path) : null;
    }

    private static function path(string ...$parts): string
    {
        return app(ExtensionRepository::class)->enabled()->get('library')->path(implode('/', ['catalog', ...$parts]));
    }
}
