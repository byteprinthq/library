<?php

// The two things that decide: what an update may take, and which ports a new server gets. The database is rolled back.
// Usage, inside a panel with the extension: php units.php
use GameLibrary\EggState;
use GameLibrary\ServerController;
use Illuminate\Contracts\Console\Kernel;
use Illuminate\Support\Facades\DB;
use Pterodactyl\Models\Allocation;
use Pterodactyl\Models\Egg;
use Pterodactyl\Models\Node;

require '/app/vendor/autoload.php';
$app = require '/app/bootstrap/app.php';
$app->make(Kernel::class)->bootstrap();
$wrong = $asked = 0;
$fact = function (string $name, mixed $want, mixed $got) use (&$wrong, &$asked): void {
    $asked++;
    if ($want !== $got) {
        $wrong++;
        echo "WRONG $name: wanted ".json_encode($want).', got '.json_encode($got)."\n";
    }
};
$state = fn (string $startup, array $variables = []): array => ['fields' => ['startup' => $startup], 'variables' => $variables];
$what = fn (array $base, array $mine, array $theirs): array => array_column(EggState::changes($base, $mine, $theirs, new Egg), 'what', 'key');

$fact('nothing new', [], $what($state('a'), $state('a'), $state('a')));
$fact('only the owner changed', [], $what($state('a'), $state('mine'), $state('a')));
$fact('only the library changed', ['startup' => 'take'], $what($state('a'), $state('a'), $state('b')));
$fact('both changed', ['startup' => 'both'], $what($state('a'), $state('mine'), $state('b')));
$fact('both to the same', [], $what($state('a'), $state('b'), $state('b')));
$fact('a new setting', ['variable:NEW' => 'take'], $what($state('a'), $state('a'), $state('a', ['NEW' => 1])));
$fact('the owner removed a setting that changed', ['variable:X' => 'both'], $what($state('a', ['X' => 1]), $state('a'), $state('a', ['X' => 2])));
$fact('a setting the owner added stays', [], $what($state('a'), $state('a', ['OWN' => 1]), $state('a')));

DB::beginTransaction();
$node = Node::query()->firstOrFail()->id;
$pick = new ReflectionMethod(ServerController::class, 'pick');
$picker = (new ReflectionClass(ServerController::class))->newInstanceWithoutConstructor();
$ports = function (array $free, int $next, int $more) use ($node, $pick, $picker): ?array {
    Allocation::query()->whereNull('server_id')->delete();
    foreach ($free as $address) {
        [$ip, $port] = explode(':', $address);
        Allocation::query()->forceCreate(['node_id' => $node, 'ip' => $ip, 'port' => (int) $port]);
    }
    $got = $pick->invoke($picker, $node, $next, $more);

    return $got ? [$got[0]->port, ...$got[1]->pluck('port')->all()] : null;
};
$fact('one port', [27000], $ports(['10.0.0.1:27000'], 0, 0));
$fact('none free', null, $ports([], 0, 0));
$fact('the one after it too', [27001, 27002], $ports(['10.0.0.1:26990', '10.0.0.1:27001', '10.0.0.1:27002'], 1, 0));
$fact('no two in a row', null, $ports(['10.0.0.1:27000', '10.0.0.1:27005'], 1, 0));
$fact('two more, any', [27000, 27005, 27009], $ports(['10.0.0.1:27000', '10.0.0.1:27005', '10.0.0.1:27009'], 0, 2));
$fact('all on one address', null, $ports(['10.0.0.1:27000', '10.0.0.2:27005'], 0, 1));
DB::rollBack();
echo "$asked asked, $wrong wrong\n";
exit($wrong ? 1 : 0);
