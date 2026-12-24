<?php
// Every packed egg against the panel's own reader and rules. Writes nothing.
//   docker cp catalog <panel>-panel-1:/tmp/library-catalog && docker cp tests/catalogue.php <panel>-panel-1:/tmp/library-catalogue.php
//   docker exec <panel>-panel-1 php /tmp/library-catalogue.php
require '/app/vendor/autoload.php';
$app = require '/app/bootstrap/app.php';
$app->make(Illuminate\Contracts\Console\Kernel::class)->bootstrap();

use Illuminate\Support\Facades\Validator;
use Pterodactyl\Data\EggImportData;

$dir = $argv[1] ?? '/tmp/library-catalog';
$list = json_decode(file_get_contents("$dir/catalog.json"), true)['eggs'];
$bad = [];
$defaults = [];
$kinds = [];
if (is_file('/app/vendor/composer/autoload_psr4.php') && ! class_exists('Plans\\Game')) {
    foreach (glob('/app/extensions/plans/php/Game.php') as $file) {
        require_once $file;
    }
}
foreach ($list as $entry) {
    $contents = file_get_contents("$dir/eggs/{$entry['slug']}.json");
    if (! hash_equals($entry['sha256'], hash('sha256', $contents))) {
        $bad[$entry['slug']] = 'hash';
        continue;
    }
    try {
        $data = EggImportData::fromJson($contents);
    } catch (Throwable $why) {
        $bad[$entry['slug']] = $why->getMessage();
        continue;
    }
    if (trim((string) $data->scriptInstall) === '' || trim((string) $data->startup) === '') {
        $bad[$entry['slug']] = 'no install script or no start line';
    }
    foreach ($data->variables as $variable) {
        if ($variable->defaultValue === '') {
            continue;
        }
        try {
            $check = Validator::make(['value' => $variable->defaultValue], ['value' => explode('|', $variable->rules)]);
            if ($check->fails()) {
                $defaults[$entry['slug']][] = $variable->environmentVariable;
            }
        } catch (Throwable) {
            $defaults[$entry['slug']][] = $variable->environmentVariable.' (rule cannot be read)';
        }
    }
    if (class_exists('Plans\\Game')) {
        $tags = GameTags($entry['kind']);
        $guess = Plans\Game::guess($data->features ?? [], array_merge($data->tags ?? [], $tags), (string) $data->startup, implode(' ', $data->dockerImages), $data->name);
        if ($guess !== $entry['kind']) {
            $kinds[] = [$entry['slug'], $entry['kind'], $guess];
        }
    }
}
function GameTags(string $kind): array
{
    return match ($kind) {
        'minecraft-java', 'minecraft-proxy' => ['minecraft'], 'minecraft-bedrock' => ['minecraft', 'bedrock'], 'rust' => ['rust'],
        'garrysmod' => ['garrysmod', 'srcds'], 'source', 'cs2' => ['srcds'], 'fivem' => ['fivem'], 'voice' => ['voice'],
        'database' => ['database'], 'web' => ['web'], 'bot' => ['bot'], default => [],
    };
}
echo json_encode(['eggs' => count($list), 'refused' => $bad, 'defaults_against_own_rules' => $defaults, 'plans_guesses_otherwise' => $kinds], JSON_PRETTY_PRINT), "\n";
echo count($list), ' asked, ', count($bad), " wrong\n";
exit($bad ? 1 : 0);
