<?php

// Every egg of a list, one at a time, on a test panel with a node: add it, make a server, install, start, stop as the panel's
// button does, and take everything away again. Every wait has a limit. One line of JSON for each egg.
// Usage, inside the panel: php sweep.php <file with one slug a line> <file for the results> [minutes in all]
// It stops by itself before the disk has less than 20 GB, and when the file <results>.stop appears.
use GameLibrary\Added;
use GameLibrary\Catalog;
use Illuminate\Contracts\Console\Kernel as Console;
use Illuminate\Contracts\Http\Kernel;
use Illuminate\Http\Request;
use Illuminate\Support\Facades\Cache;
use Illuminate\Support\Facades\DB;
use Pterodactyl\Contracts\Servers\DeletesServers;
use Pterodactyl\Facades\Daemon;
use Pterodactyl\Models\Node;
use Pterodactyl\Models\Server;
use Pterodactyl\Models\User;
use Pterodactyl\Services\Daemon\DaemonConnection;

require '/app/vendor/autoload.php';
$app = require '/app/bootstrap/app.php';
$app->make(Console::class)->bootstrap();
$kernel = $app->make(Kernel::class);
$app->bind(Illuminate\Foundation\Http\Middleware\ValidateCsrfToken::class, fn () => new class
{
    public function handle($r, $n)
    {
        return $n($r);
    }
});
config(['cache.limiter' => 'array']);
$admin = User::query()->where('root_admin', true)->firstOrFail();
$ask = function (string $how, string $path, array $body = []) use ($app, $kernel, $admin): array {
    $app->forgetScopedInstances();
    $r = Request::create("/api/admin/extensions/library$path", $how, server: ['HTTP_ACCEPT' => 'application/json', 'CONTENT_TYPE' => 'application/json'], content: json_encode((object) $body));
    $app->instance('request', $r);
    $app['auth']->forgetGuards();
    $app['auth']->guard('web')->setUser($admin);
    $a = $kernel->handle($r);

    return [$a->getStatusCode(), json_decode((string) $a->getContent(), true)];
};
[, $list, $out] = $argv;
$until = time() + 60 * (int) ($argv[3] ?? 240);
$state = function (Server $server): string {
    try {
        return (string) (json_decode((string) json_encode(Daemon::server($server)->details()), true)['state'] ?? '?');
    } catch (Throwable) {
        return '?';
    }
};
$tail = function (Server $server): string {
    try {
        $lines = DaemonConnection::forNode($server->node)->request('GET', "/api/servers/$server->uuid/logs", ['query' => ['size' => 12], 'timeout' => 15])->json('data') ?? [];

        return mb_substr(trim((string) preg_replace(['/\e\[[0-9;?]*[A-Za-z]/', '/[^\P{C}\n]/u'], '', mb_scrub(implode("\n", $lines)))), -500);
    } catch (Throwable) {
        return '';
    }
};
$drop = function (string $slug) use ($ask): void {
    foreach (Server::query()->where('name', "libtest $slug")->get() as $server) {
        rescue(fn () => Daemon::server($server)->power('kill'), report: false);
        rescue(fn () => app(DeletesServers::class)->withForce()->delete($server), report: false);
    }
    foreach (Added::query()->where('slug', $slug)->pluck('egg_id') as $egg) {
        $ask('DELETE', "/eggs/$egg", ['confirm' => true]);
    }
};
// The two or three lines a generic egg needs to have something to run.
$programs = [
    'node-js-generic' => ['/index.js' => "require('http').createServer((q,r)=>r.end('ok')).listen(process.env.SERVER_PORT,()=>console.log('change this text 1'))"],
    'python-generic' => ['/app.py' => "print('change this part', flush=True); import time; time.sleep(3600)"],
    'rust-generic' => ['/Cargo.toml' => "[package]\nname = \"hello\"\nversion = \"0.1.0\"\nedition = \"2021\"\n", '/src/main.rs' => 'fn main() { println!("change this part"); std::thread::sleep(std::time::Duration::from_secs(3600)); }'],
];

foreach (array_filter(array_map(trim(...), file($list))) as $slug) {
    if (time() > $until || is_file("$out.stop") || disk_free_space('/') < 20 * 2 ** 30) {
        break;
    }
    $row = ['slug' => $slug, 'at' => date('H:i:s')];
    $began = time();
    try {
        DB::reconnect();
        Cache::flush();
        $drop($slug);
        $entry = app(Catalog::class)->find($slug);
        [$code, $added] = $ask('POST', "/games/$slug/add", ['copy' => true]);
        if (! isset($added['egg'])) {
            throw new RuntimeException("add $code ".json_encode($added));
        }
        [, $form] = $ask('GET', "/eggs/{$added['egg']}/server");
        $environment = [];
        foreach ($entry['ask'] ?? [] as $one) {
            $environment[$one['env']] = str_contains($one['env'], 'PORT') ? '27999' : 'bptest'.bin2hex(random_bytes(5));
        }
        [$code, $made] = $ask('POST', "/eggs/{$added['egg']}/server", ['name' => "libtest $slug", 'owner_id' => $admin->id, 'node_id' => Node::query()->value('id'),
            'memory' => max(512, min(4096, (int) ($entry['memory'] ?? 1024))), 'disk' => max(4096, (int) ($entry['disk'] ?? 4096)), 'cpu' => 300, 'image' => $form['images'][0], 'environment' => (object) $environment]);
        $server = Server::query()->where('name', "libtest $slug")->first();
        if (! $server) {
            throw new RuntimeException("make $code ".mb_substr(json_encode($made), 0, 200));
        }
        $limit = time() + (empty($entry['steam_app']) ? 420 : 600);
        while (($status = $server->fresh()->status) === 'installing' && time() < $limit) {
            sleep(5);
        }
        $row['install'] = time() - $began;
        if ($status !== null) {
            $row['result'] = $status === 'installing' ? 'install not done in time' : $status;
        } else {
            $server = $server->fresh();
            foreach ($programs[$slug] ?? [] as $path => $content) {
                Daemon::server($server)->files()->putContent($path, $content);
            }
            $from = time();
            Daemon::server($server)->power('start');
            sleep(4);
            $seen = '';
            $gone = 0;
            while (time() < $from + (int) ($argv[4] ?? 180)) {
                $seen = $state($server);
                $gone = $seen === 'offline' ? $gone + 1 : 0;
                if ($seen === 'running' || $gone >= 8) {
                    break;
                }
                sleep(3);
            }
            $row['start'] = time() - $from;
            if ($seen !== 'running') {
                $row['result'] = $gone >= 8 ? 'stops by itself' : 'stays Starting';
                $row['log'] = $tail($server);
            } else {
                // A moment for the game to be ready for a command, then the stop the panel's button does.
                sleep(6);
                if ($state($server) !== 'running') {
                    $row['result'] = 'stops by itself';
                    $row['log'] = $tail($server);
                } else {
                    $from = time();
                    Daemon::server($server)->power('stop');
                    do {
                        sleep(2);
                        $seen = $state($server);
                    } while ($seen !== 'offline' && time() < $from + 75);
                    $row['stop'] = time() - $from;
                    $row['result'] = $seen === 'offline' ? 'works' : 'does not stop';
                    $row['how'] = $server->egg->config_stop;
                    if ($seen !== 'offline') {
                        $row['log'] = $tail($server);
                    }
                }
            }
        }
    } catch (Throwable $problem) {
        $row['result'] = 'error';
        $row['log'] = mb_substr($problem->getMessage(), 0, 300);
    }
    rescue(fn () => $drop($slug), report: false);
    file_put_contents($out, json_encode($row, JSON_INVALID_UTF8_SUBSTITUTE | JSON_UNESCAPED_SLASHES)."\n", FILE_APPEND);
}
file_put_contents($out, json_encode(['slug' => '', 'result' => 'end', 'at' => date('H:i:s')])."\n", FILE_APPEND);
