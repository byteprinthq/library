<?php

declare(strict_types=1);

namespace GameLibrary;

use Illuminate\Support\Facades\Event;
use Illuminate\Translation\FileLoader;
use Pterodactyl\Events\Extensions\ExtensionRemoving;
use Pterodactyl\Extensions\ExtensionProvider;

final class GameLibraryProvider extends ExtensionProvider
{
    public function boot(): void
    {
        $this->loadExtensionTranslations();
        // The activity log of the panel only reads its own language files. This adds ours: resources/activity/<language>/activity.php.
        $loader = $this->app->make('translator')->getLoader();
        if ($loader instanceof FileLoader) {
            $loader->addPath($this->extensionPath('resources', 'activity'));
        }
        // Only for our own addresses: routes nobody asks for make every page of the panel slower.
        if (OwnRoutes::needed($this->id())) {
            $this->registerApiRoutes();
        }
        // Removing the extension drops its own table. The eggs it added stay: they are the owner's.
        Event::listen(ExtensionRemoving::class, function (ExtensionRemoving $event): void {
            if ($event->manifest->id === $this->id()) {
                rescue(fn () => $this->app->make('migrator')->reset([$this->extensionPath('database', 'migrations')]));
            }
        });
    }
}
