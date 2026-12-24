<?php

declare(strict_types=1);

namespace GameLibrary;

use Illuminate\Database\Eloquent\Model;

/**
 * @property int $id
 * @property string $slug
 * @property int $egg_id
 * @property string $sha256
 * @property array<string, mixed> $base
 * @property array<string, mixed>|null $undo
 */
final class Added extends Model
{
    protected $table = 'librx_added';

    protected $guarded = [];

    protected function casts(): array
    {
        return ['base' => 'array', 'undo' => 'array'];
    }
}
