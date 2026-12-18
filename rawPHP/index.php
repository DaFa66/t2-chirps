<?php
declare(strict_types=1);

function db(): PDO
{
    static $pdo = null;
    if ($pdo === null) {
        $pdo = new PDO(
            'mysql:host=127.0.0.1;port=3306;dbname=chirper_t2;charset=utf8mb4',
            'root',
            '',
            [
                PDO::ATTR_PERSISTENT => true,
                PDO::ATTR_ERRMODE => PDO::ERRMODE_EXCEPTION,
            ]
        );
    }
    return $pdo;
}

function shape(object $row): array
{
    return [
        'id' => (int) $row->id,
        'text' => $row->text,
        'author_id' => (int) $row->author_id,
        'created_at' => $row->created_at,
        'updated_at' => $row->updated_at,
        'author' => [
            'id' => (int) $row->author_id_ref,
            'username' => $row->author_username,
            'created_at' => $row->author_created_at,
            'updated_at' => $row->author_updated_at,
        ],
    ];
}

function send_json(array $payload): void
{
    header('Content-Type: application/json');
    echo json_encode($payload);
}

$select = 'SELECT c.id, c.text, c.author_id, c.created_at, c.updated_at,
                  a.id AS author_id_ref, a.username AS author_username,
                  a.created_at AS author_created_at, a.updated_at AS author_updated_at
           FROM chirps c
           INNER JOIN authors a ON a.id = c.author_id';

$path = trim(parse_url($_SERVER['REQUEST_URI'], PHP_URL_PATH) ?? '/', '/');
$segments = $path === '' ? [] : explode('/', $path);
$base = 'http://' . $_SERVER['HTTP_HOST'] . '/';

if ($segments === ['api', 'v1', 'chirps']) {
    $per_page = 50;
    $page = (int) ($_GET['page'] ?? 1);
    if ($page < 1) {
        $page = 1;
    }
    $pdo = db();
    $total = (int) $pdo->query('SELECT COUNT(*) AS total FROM chirps')->fetch(PDO::FETCH_OBJ)->total;
    $last_page = max(1, (int) ceil($total / $per_page));
    $offset = ($page - 1) * $per_page;
    $stmt = $pdo->prepare($select . ' ORDER BY c.id DESC LIMIT :limit OFFSET :offset');
    $stmt->bindValue(':limit', $per_page, PDO::PARAM_INT);
    $stmt->bindValue(':offset', $offset, PDO::PARAM_INT);
    $stmt->execute();
    $chirps = [];
    foreach ($stmt->fetchAll(PDO::FETCH_OBJ) as $row) {
        $chirps[] = shape($row);
    }
    send_json([
        'data' => $chirps,
        'current_page' => $page,
        'last_page' => $last_page,
        'per_page' => $per_page,
        'total' => $total,
        'next_page_url' => ($page < $last_page) ? $base . 'api/v1/chirps?page=' . ($page + 1) : null,
        'prev_page_url' => ($page > 1) ? $base . 'api/v1/chirps?page=' . ($page - 1) : null,
    ]);
    return;
}

if (count($segments) === 4 && $segments[0] === 'api' && $segments[1] === 'v1'
    && $segments[2] === 'chirps' && ctype_digit($segments[3])) {
    $id = (int) $segments[3];
    $stmt = db()->prepare($select . ' WHERE c.id = :id LIMIT 1');
    $stmt->bindValue(':id', $id, PDO::PARAM_INT);
    $stmt->execute();
    $row = $stmt->fetch(PDO::FETCH_OBJ);
    if ($row === false) {
        http_response_code(404);
        send_json(['message' => 'No query results for model [Chirp] ' . $id]);
        return;
    }
    send_json(shape($row));
    return;
}

http_response_code(404);
header('Content-Type: text/html');
echo 'Not found';
