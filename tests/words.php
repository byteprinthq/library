<?php
// Every language has every word, and no word is left in none. Usage: php words.php <the extension's folder>
$root = ($argv[1] ?? '/app/extensions/library').'/resources/lang';
$flat = function (array $words, string $at = '') use (&$flat): array {
    $out = [];
    foreach ($words as $key => $value) {
        $out += is_array($value) ? $flat($value, "$at$key.") : ["$at$key" => $value];
    }

    return $out;
};
$english = $flat(require "$root/en/ui.php");
$wrong = $asked = 0;
foreach (['ar', 'de', 'fr', 'es', 'ru', 'zh-Hans'] as $language) {
    $words = $flat(require "$root/$language/ui.php");
    foreach ($english as $key => $text) {
        $asked++;
        if (trim((string) ($words[$key] ?? '')) === '') {
            $wrong++;
            echo "WRONG $language has no $key\n";
        }
    }
}
echo "$asked asked, $wrong wrong\n";
exit($wrong ? 1 : 0);
