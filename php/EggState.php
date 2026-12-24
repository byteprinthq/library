<?php

declare(strict_types=1);

namespace GameLibrary;

use Pterodactyl\Data\EggImportData;
use Pterodactyl\Data\EggImportVariable;
use Pterodactyl\Models\Egg;
use Pterodactyl\Models\EggVariable;
use Pterodactyl\Models\ServerVariable;

/**
 * An egg as plain values, so that three can be compared: what was added (base), what the panel holds now (mine) and
 * what the new list brings (theirs). Only what an import sets is compared.
 */
final class EggState
{
    public const array FIELDS = ['name', 'description', 'features', 'docker_images', 'file_denylist', 'update_url', 'startup',
        'config_files', 'config_startup', 'config_logs', 'config_stop', 'script_install', 'script_container', 'script_entry'];

    private const array VARIABLE = ['name', 'description', 'env_variable', 'default_value', 'user_viewable', 'user_editable', 'rules'];

    /** @return array{fields: array<string, mixed>, variables: array<string, array<string, mixed>>} */
    public static function of(Egg $egg): array
    {
        $fields = [];
        foreach (self::FIELDS as $field) {
            $fields[$field] = self::plain($egg->getAttribute($field));
        }
        // The panel reads these two through the egg they are copied from; an imported egg copies from nothing.
        foreach (['script_install', 'script_container', 'script_entry'] as $field) {
            $fields[$field] = self::plain($egg->getRawOriginal($field));
        }
        $variables = [];
        foreach (EggVariable::query()->where('egg_id', $egg->id)->orderBy('id')->get() as $variable) {
            $variables[$variable->env_variable] = self::variable($variable->getAttributes());
        }

        return ['fields' => $fields, 'variables' => $variables];
    }

    /** @return array{fields: array<string, mixed>, variables: array<string, array<string, mixed>>} */
    public static function ofFile(EggImportData $data): array
    {
        $attributes = $data->attributes();
        $fields = [];
        foreach (self::FIELDS as $field) {
            $fields[$field] = self::plain($attributes[$field] ?? null);
        }
        $variables = [];
        foreach ($data->variables as $variable) {
            /** @var EggImportVariable $variable */
            $variables[$variable->environmentVariable] = self::variable($variable->attributes());
        }

        return ['fields' => $fields, 'variables' => $variables];
    }

    /**
     * What an update would do. "take": only the list changed it. "both": the owner changed it too, theirs stays unless
     * they ask otherwise. A value the owner changed and the list did not is never touched.
     *
     * @return list<array{key: string, what: string, mine: mixed, theirs: mixed}>
     */
    public static function changes(array $base, array $mine, array $theirs, Egg $egg): array
    {
        $changes = [];
        foreach (self::FIELDS as $field) {
            [$b, $m, $t] = [$base['fields'][$field] ?? null, $mine['fields'][$field] ?? null, $theirs['fields'][$field] ?? null];
            if ($t !== $b && $t !== $m) {
                $changes[] = ['key' => $field, 'what' => $m === $b ? 'take' : 'both', 'mine' => $m, 'theirs' => $t];
            }
        }
        $names = array_unique([...array_keys($base['variables']), ...array_keys($theirs['variables'])]);
        foreach ($names as $name) {
            $b = $base['variables'][$name] ?? null;
            $m = $mine['variables'][$name] ?? null;
            $t = $theirs['variables'][$name] ?? null;
            if ($t === $b || $t === $m) {
                continue;
            }
            $what = match (true) {
                // The owner removed it: it stays removed unless asked.
                $m === null && $b !== null => 'both',
                $t === null => $m === $b && ! self::used($egg, $name) ? 'take' : 'both',
                $m === $b => 'take',
                default => 'both',
            };
            $changes[] = ['key' => 'variable:'.$name, 'what' => $what, 'mine' => $m, 'theirs' => $t];
        }

        return $changes;
    }

    /** Whether a server holds a value of its own for this variable: removing it would lose that. */
    private static function used(Egg $egg, string $name): bool
    {
        $variable = EggVariable::query()->where('egg_id', $egg->id)->where('env_variable', $name)->first();

        return $variable !== null && ServerVariable::query()->where('variable_id', $variable->id)->where('variable_value', '!=', (string) $variable->default_value)->exists();
    }

    /** Writes the chosen values. $values is keyed like the changes; a null variable is removed. */
    public static function write(Egg $egg, array $values): void
    {
        $fields = [];
        foreach ($values as $key => $value) {
            if (str_starts_with($key, 'variable:')) {
                $name = substr($key, 9);
                if ($value === null) {
                    EggVariable::query()->where('egg_id', $egg->id)->where('env_variable', $name)->delete();
                } else {
                    EggVariable::unguarded(fn () => EggVariable::query()->updateOrCreate(['egg_id' => $egg->id, 'env_variable' => $name], $value));
                }
            } elseif (in_array($key, self::FIELDS, true)) {
                $fields[$key] = $value ?? (in_array($key, ['features', 'file_denylist'], true) ? [] : null);
            }
        }
        if ($fields !== []) {
            $egg->forceFill($fields)->save();
        }
    }

    private static function variable(array $attributes): array
    {
        $one = [];
        foreach (self::VARIABLE as $key) {
            $value = $attributes[$key] ?? null;
            $one[$key] = in_array($key, ['user_viewable', 'user_editable'], true) ? (bool) $value : str_replace("\r\n", "\n", (string) $value);
        }

        return $one;
    }

    /** The same value however the database gave it back. */
    private static function plain(mixed $value): mixed
    {
        if (is_string($value)) {
            $value = str_replace("\r\n", "\n", $value);
        }
        if (is_array($value) && ! array_is_list($value)) {
            ksort($value);
        }

        return $value === '' || $value === [] ? null : $value;
    }
}
