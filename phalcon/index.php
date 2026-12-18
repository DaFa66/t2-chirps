<?php
declare(strict_types=1);

use Phalcon\Db\Adapter\Pdo\Mysql as DbAdapter;
use Phalcon\Db\Column;
use Phalcon\Db\Enum;
use Phalcon\Di\FactoryDefault;
use Phalcon\Http\Response;
use Phalcon\Mvc\Micro;

$di = new FactoryDefault();
$di->setShared('db', function () {
    return new DbAdapter([
        'host' => '127.0.0.1',
        'port' => 3306,
        'username' => 'root',
        'password' => '',
        'dbname' => 'chirper_t2',
        'charset' => 'utf8mb4',
        'options' => [
            PDO::ATTR_PERSISTENT => true,
            PDO::ATTR_ERRMODE => PDO::ERRMODE_EXCEPTION,
        ],
    ]);
});

$select = 'SELECT c.id, c.text, c.author_id, c.created_at, c.updated_at,
                  a.id AS author_id_ref, a.username AS author_username,
                  a.created_at AS author_created_at, a.updated_at AS author_updated_at
           FROM chirps c
           INNER JOIN authors a ON a.id = c.author_id';

$shape = function (array $row): array {
    return [
        'id' => (int) $row['id'],
        'text' => $row['text'],
        'author_id' => (int) $row['author_id'],
        'created_at' => $row['created_at'],
        'updated_at' => $row['updated_at'],
        'author' => [
            'id' => (int) $row['author_id_ref'],
            'username' => $row['author_username'],
            'created_at' => $row['author_created_at'],
            'updated_at' => $row['author_updated_at'],
        ],
    ];
};

$json = function (array $payload, int $status = 200): Response {
    $response = new Response();
    $response->setStatusCode($status);
    $response->setContentType('application/json');
    $response->setContent(json_encode($payload));
    return $response;
};

$app = new Micro($di);

$app->get('/api/v1/chirps', function () use ($di, $select, $shape, $json) {
    $per_page = 50;
    $page = (int) ($_GET['page'] ?? 1);
    if ($page < 1) {
        $page = 1;
    }
    $db = $di->getShared('db');
    $row = $db->fetchOne('SELECT COUNT(*) AS total FROM chirps', Enum::FETCH_ASSOC);
    $total = (int) $row['total'];
    $last_page = max(1, (int) ceil($total / $per_page));
    $offset = ($page - 1) * $per_page;
    $rows = $db->fetchAll(
        $select . ' ORDER BY c.id DESC LIMIT :limit OFFSET :offset',
        Enum::FETCH_ASSOC,
        ['limit' => $per_page, 'offset' => $offset],
        ['limit' => Column::BIND_PARAM_INT, 'offset' => Column::BIND_PARAM_INT]
    );
    $chirps = [];
    foreach ($rows as $r) {
        $chirps[] = $shape($r);
    }
    $base = 'http://' . $_SERVER['HTTP_HOST'] . '/';
    return $json([
        'data' => $chirps,
        'current_page' => $page,
        'last_page' => $last_page,
        'per_page' => $per_page,
        'total' => $total,
        'next_page_url' => ($page < $last_page) ? $base . 'api/v1/chirps?page=' . ($page + 1) : null,
        'prev_page_url' => ($page > 1) ? $base . 'api/v1/chirps?page=' . ($page - 1) : null,
    ]);
});

$app->get('/api/v1/chirps/{id:[0-9]+}', function ($id) use ($di, $select, $shape, $json) {
    $id = (int) $id;
    $db = $di->getShared('db');
    $rows = $db->fetchAll(
        $select . ' WHERE c.id = :id LIMIT 1',
        Enum::FETCH_ASSOC,
        ['id' => $id],
        ['id' => Column::BIND_PARAM_INT]
    );
    if (!$rows) {
        return $json(['message' => 'No query results for model [Chirp] ' . $id], 404);
    }
    return $json($shape($rows[0]));
});

$app->handle($_SERVER['REQUEST_URI']);
