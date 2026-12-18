<?php
$root = '/home/simon/bench/c-lad-fp';
foreach (array_merge(
    glob($root . '/engine/*.php'),
    glob($root . '/engine/tg_helpers/*.php'),
    glob($root . '/modules/chirps/*.php')
) as $f) {
    if (!opcache_compile_file($f)) {
        error_log("preload failed: $f");
    }
}
