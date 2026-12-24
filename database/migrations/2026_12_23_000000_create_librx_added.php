<?php

use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\Schema;

/** What Game Library added: which egg, from which file, and what it looked like then. No link to the eggs table: a deleted egg just drops out. */
return new class extends Migration
{
    public function up(): void
    {
        Schema::create('librx_added', function (Blueprint $table): void {
            $table->id();
            $table->string('slug', 80);
            $table->unsignedBigInteger('egg_id')->unique();
            $table->char('sha256', 64);
            $table->longText('base');
            $table->longText('undo')->nullable();
            $table->timestamps();
            $table->index('slug');
        });
    }

    public function down(): void
    {
        Schema::dropIfExists('librx_added');
    }
};
