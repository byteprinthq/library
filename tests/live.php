<?php

// A real try on a panel with a node: add an egg from the library and make a server of it through the extension's own
// routes, then look, start, stop and take away again.
// Usage, inside the panel: php live.php make <slug> [memory] | look <slug> | start <slug> | stop <slug> | drop <slug>
use GameLibrary\Added;
use Illuminate\Contracts\Http\Kernel;
use Illuminate\Http\Request;
use Pterodactyl\Contracts\Servers\DeletesServers;
use Pterodactyl\Facades\Daemon;
use Pterodactyl\Models\Egg;
use Pterodactyl\Models\Node;
use Pterodactyl\Models\Server;
use Pterodactyl\Models\User;

require '/app/vendor/autoload.php';
$app = require '/app/bootstrap/app.php';
$kernel = $app->make(Kernel::class);
$kernel->bootstrap();
$app->bind(Illuminate\Foundation\Http\Middleware\ValidateCsrfToken::class, fn () => new class
{
    public function handle($r, $n)
    {
        return $n($r);
    }
});
$admin = User::query()->where('root_admin', true)->firstOrFail();
$ask = function (string $how, string $path, array $body = []) use ($app, $kernel, $admin): array {
    $r = Request::create("/api/admin/extensions/library$path", $how, server: ['HTTP_ACCEPT' => 'application/json', 'CONTENT_TYPE' => 'application/json'], content: json_encode((object) $body));
    $app->instance('request', $r);
    $app['auth']->forgetGuards();
    $app['auth']->guard('web')->setUser($admin);
    $a = $kernel->handle($r);

    return [$a->getStatusCode(), json_decode((string) $a->getContent(), true)];
};
[, $do, $slug] = $argv;
$name = "libtest $slug";
if ($do === 'make') {
    [$code, $added] = $ask('POST', "/games/$slug/add", ['copy' => true]);
    echo "add $code ", json_encode($added), "\n";
    $egg = $added['egg'] ?? Added::query()->where('slug', $slug)->value('egg_id');
    [, $form] = $ask('GET', "/eggs/$egg/server");
    $images = $form['images'];
    [$code, $made] = $ask('POST', "/eggs/$egg/server", ['name' => $name, 'owner_id' => $admin->id, 'node_id' => Node::query()->value('id'),
        'memory' => (int) ($argv[3] ?? 1024), 'disk' => 4096, 'cpu' => 200, 'image' => getenv('IMAGE') ?: $images[0], 'environment' => json_decode($argv[4] ?? '{}', true)]);
    echo "make $code ", json_encode($made), "\n";
    exit;
}
$server = Server::query()->where('name', $name)->first();
if ($do === 'drop') {
    if ($server) {
        app(DeletesServers::class)->delete($server, true);
    }
    $egg = Added::query()->where('slug', $slug)->value('egg_id');
    if ($egg) {
        [$code] = $ask('DELETE', "/eggs/$egg", ['confirm' => true]);
        echo "egg $code\n";
    }
    echo "dropped\n";
    exit;
}
if ($do === 'write') {
    Daemon::server($server)->files()->putContent($argv[3], $argv[4]);
}
if ($do === 'start' || $do === 'stop' || $do === 'kill') {
    Daemon::server($server)->power($do);
    sleep(1);
}
$d = json_decode(json_encode(Daemon::server($server)->details()), true);
echo $server->uuid, ' ', $server->status ?? 'ready', ' ', $d['state'], ' ', $d['utilization']['memory_bytes'] >> 20, " MB\n";
