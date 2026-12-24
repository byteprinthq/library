<?php

use GameLibrary\LibraryController;
use GameLibrary\ServerController;
use Illuminate\Support\Facades\Route;

// /api/admin/extensions/library: administrators only, the panel sees to it.
Route::get('/games', [LibraryController::class, 'games']);
Route::get('/users', [ServerController::class, 'users']);
Route::get('/games/{slug}', [LibraryController::class, 'game'])->where('slug', '[a-z0-9-]+');
Route::post('/games/{slug}/add', [LibraryController::class, 'add'])->where('slug', '[a-z0-9-]+');
Route::delete('/eggs/{egg}', [LibraryController::class, 'remove'])->whereNumber('egg');
Route::get('/eggs/{egg}/update', [LibraryController::class, 'changes'])->whereNumber('egg');
Route::post('/eggs/{egg}/update', [LibraryController::class, 'update'])->whereNumber('egg');
Route::post('/eggs/{egg}/undo', [LibraryController::class, 'undo'])->whereNumber('egg');
Route::get('/eggs/{egg}/server', [ServerController::class, 'form'])->whereNumber('egg');
Route::post('/eggs/{egg}/server', [ServerController::class, 'create'])->whereNumber('egg');
