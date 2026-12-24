<?php

// Every route, asked as nobody, a person who is no administrator and an administrator, with wrong input, and the whole
// round of add, compare, update, undo and remove. The database is rolled back; no server is made.
// Usage, inside a panel with the extension: php ask.php
use GameLibrary\Added;
use GameLibrary\Catalog;
use Illuminate\Contracts\Http\Kernel;
use Illuminate\Http\Request;
use Illuminate\Support\Facades\Cache;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Queue;
use Pterodactyl\Models\Egg;
use Pterodactyl\Models\EggVariable;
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
$person = User::query()->where('root_admin', false)->firstOrFail();
DB::beginTransaction();
Queue::fake();
Cache::setDefaultDriver('array');
config(['cache.limiter' => 'array']);

$last = null;
$ask = function (?User $user, string $how, string $path, array $body = []) use ($app, $kernel, &$last): string {
    $r = Request::create("/api/admin/extensions/library$path", $how, $how === 'GET' ? $body : [], server: ['HTTP_ACCEPT' => 'application/json', 'CONTENT_TYPE' => 'application/json'], content: $how === 'GET' ? null : json_encode((object) $body));
    $app->instance('request', $r);
    $app['auth']->forgetGuards();
    if ($user) {
        $app['auth']->guard('web')->setUser($user->fresh());
    }
    $a = $kernel->handle($r);
    $last = json_decode((string) $a->getContent(), true);

    return $a->getStatusCode().' '.substr((string) $a->getContent(), 0, 300);
};
$wrong = $asked = 0;
$see = function (string $name, string $want, string $got) use (&$wrong, &$asked): void {
    $asked++;
    if (! str_starts_with($got, $want)) {
        $wrong++;
        echo "WRONG $name: wanted $want, got $got\n";
    }
};
$fact = function (string $name, mixed $want, mixed $got) use (&$wrong, &$asked): void {
    $asked++;
    if ($want !== $got) {
        $wrong++;
        echo "WRONG $name: wanted ".json_encode($want).', got '.json_encode($got)."\n";
    }
};

$see('nobody sees the list', '401', $ask(null, 'GET', '/games'));
foreach ([['GET', '/games'], ['GET', '/games/paper'], ['POST', '/games/paper/add'], ['GET', '/users'], ['DELETE', '/eggs/1'], ['GET', '/eggs/1/update'], ['POST', '/eggs/1/update'], ['POST', '/eggs/1/undo'], ['GET', '/eggs/1/server'], ['POST', '/eggs/1/server']] as [$how, $path]) {
    $see("no administrator: $how $path", '403', $ask($person, $how, $path));
}

$see('the list', '200', $ask($admin, 'GET', '/games'));
$fact('every entry is in it', count(Catalog::all()), count($last['eggs']));
$inGames = array_merge([], ...array_map(fn (array $game): array => array_keys($game['eggs']), $last['games']));
$fact('every egg is in exactly one game', [count(Catalog::all()), count(Catalog::all())], [count($inGames), count(array_unique($inGames))]);
$named = json_decode(file_get_contents('/app/extensions/library/catalog/games.json'), true)['games'];
$fact('every egg the games name is in the list', [], array_values(array_diff(array_merge([], ...array_map(fn (array $game): array => array_keys($game['eggs']), $named)), array_keys(Catalog::all()))));
$fact('Minecraft stands first, Paper recommended', ['minecraft', 'paper'], [$last['games'][0]['id'], $last['games'][0]['recommended']]);
$see('no such game', '404', $ask($admin, 'GET', '/games/no-such-game'));
$see('a path as a name', '404', $ask($admin, 'GET', '/games/..%2F..%2Fetc'));
$see('one game', '200', $ask($admin, 'GET', '/games/paper'));
$fact('its licence comes with it', true, str_contains((string) $last['licence'], 'Permission is hereby granted'));

$slug = 'mindustry';
$before = Egg::query()->count();
$see('add', '200', $ask($admin, 'POST', "/games/$slug/add"));
$id = $last['egg'];
$fact('one egg more', $before + 1, Egg::query()->count());
$fact('tagged', [], Egg::query()->findOrFail($id)->tags->pluck('slug')->sort()->values()->all());
$see('add again', '409', $ask($admin, 'POST', "/games/$slug/add"));
$see('add again as a copy while ours is there', '409', $ask($admin, 'POST', "/games/$slug/add", ['copy' => true]));
$see('wrong input', '422', $ask($admin, 'POST', "/games/$slug/add", ['copy' => 'perhaps']));

// An egg of the owner with the same name is left alone.
$own = Egg::query()->findOrFail($id)->replicate(['uuid']);
$own->name = Catalog::find('velocity')['name'];
$own->save();
$see('there already', '409', $ask($admin, 'POST', '/games/velocity/add'));
$see('a copy beside it', '200', $ask($admin, 'POST', '/games/velocity/add', ['copy' => true]));
$fact('the owner egg is as it was', $own->startup, Egg::query()->findOrFail($own->id)->startup);

$see('nothing to update', '200', $ask($admin, 'GET', "/eggs/$id/update"));
$fact('no changes', [], $last['changes']);
$see('an egg we did not add', '404', $ask($admin, 'GET', "/eggs/{$own->id}/update"));

// As if the list had moved on: what was added had an older start line and description.
$row = Added::query()->where('egg_id', $id)->firstOrFail();
$base = $row->base;
$base['fields']['startup'] = 'older start';
$base['fields']['description'] = 'older words';
$row->fill(['base' => $base, 'sha256' => str_repeat('0', 64)])->save();
Egg::query()->whereKey($id)->update(['startup' => 'older start', 'description' => 'the owner wrote this']);
$see('the list says there is an update', '200', $ask($admin, 'GET', "/games/$slug"));
$fact('state', 'update', $last['state']);
$see('compare', '200', $ask($admin, 'GET', "/eggs/$id/update"));
$fact('one to take, one the owner changed too', ['description' => 'both', 'startup' => 'take'], collect($last['changes'])->pluck('what', 'key')->sortKeys()->all());
$token = $last['token'];
$see('a wrong token', '409', $ask($admin, 'POST', "/eggs/$id/update", ['token' => str_repeat('a', 64), 'take' => []]));
$see('update', '200', $ask($admin, 'POST', "/eggs/$id/update", ['token' => $token, 'take' => []]));
$egg = Egg::query()->findOrFail($id);
$fact('the new start line', true, $egg->startup !== 'older start');
$fact('what the owner wrote stays', 'the owner wrote this', $egg->description);
$see('take the update back', '200', $ask($admin, 'POST', "/eggs/$id/undo"));
$fact('the old start line', 'older start', Egg::query()->findOrFail($id)->startup);
$see('nothing left to take back', '404', $ask($admin, 'POST', "/eggs/$id/undo"));

$see('remove an egg the owner changed', '409', $ask($admin, 'DELETE', "/eggs/$id"));
$see('form for a new server', '200', $ask($admin, 'GET', "/eggs/$id/server"));
// An egg the panel had before us starts with the needs its card shows.
$mumble = Egg::query()->where('name', 'Mumble Server')->whereNotIn('id', DB::table('librx_added')->pluck('egg_id'))->value('id');
if ($mumble) {
    $form = $ask($admin, 'GET', "/eggs/$mumble/server");
    $fact('the needs of an egg the owner brought', true, str_contains($form, '"memory":512,"disk":2048,'));
}
$see('no name', '422', $ask($admin, 'POST', "/eggs/$id/server", []));
$see('an image the egg does not have', '422', $ask($admin, 'POST', "/eggs/$id/server", ['name' => 'x', 'owner_id' => $admin->id, 'node_id' => DB::table('nodes')->value('id'), 'memory' => 1, 'disk' => 1, 'cpu' => 0, 'image' => 'evil:latest']));
DB::table('allocations')->whereNull('server_id')->delete();
$see('no free port', '422 {"stop":"ports"', $ask($admin, 'POST', "/eggs/$id/server", ['name' => 'x', 'owner_id' => $admin->id, 'node_id' => DB::table('nodes')->value('id'), 'memory' => 1, 'disk' => 1, 'cpu' => 0, 'image' => array_key_first($egg->docker_images)]));
$see('remove, confirmed', '200', $ask($admin, 'DELETE', "/eggs/$id", ['confirm' => true]));
$fact('gone', null, Egg::query()->find($id));
$fact('its variables too', 0, EggVariable::query()->where('egg_id', $id)->count());
$see('the server form of a gone egg', '404', $ask($admin, 'GET', "/eggs/$id/server"));
$see('search people', '200', $ask($admin, 'GET', '/users', ['q' => "%' or 1=1 --"]));
$fact('nobody is called that', [], $last['users']);

DB::rollBack();
echo "$asked asked, $wrong wrong\n";
exit($wrong ? 1 : 0);
