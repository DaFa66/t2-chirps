<?php
/**
 * Add these routes to your Trongate v2 application's config/custom_routing.php.
 *
 * Merge into the existing array rather than replacing it, or you will lose the
 * framework's own routes.
 */
$routes = [
    'api/v1/chirps' => 'chirps/index',
    'api/v1/chirps/(:num)' => 'chirps/show/$1'
];

define('CUSTOM_ROUTES', $routes);
