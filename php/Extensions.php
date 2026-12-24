<?php

declare(strict_types=1);

namespace GameLibrary;

use Pterodactyl\Services\Extensions\ExtensionRepository;

/** Which installed extensions say in their plans.json that they work with a kind of game. */
final class Extensions
{
    /** @return list<string> their names */
    public static function for(string $kind): array
    {
        $names = [];
        foreach (app(ExtensionRepository::class)->enabled() as $id => $manifest) {
            $path = $manifest->path('plans.json');
            if ($id === 'library' || ! is_file($path) || filesize($path) > 65536) {
                continue;
            }
            $games = json_decode((string) file_get_contents($path), true)['games'] ?? null;
            if ($games === 'all' || (is_array($games) && (in_array('all', $games, true) || in_array($kind, $games, true)))) {
                $names[] = $manifest->name;
            }
        }
        sort($names);

        return $names;
    }
}
