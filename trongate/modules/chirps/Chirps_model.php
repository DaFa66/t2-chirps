<?php
class Chirps_model extends Model {

    public function count_chirps(): int {
        $sql = 'SELECT COUNT(*) AS total FROM chirps';
        $rows = $this->db->query($sql, 'object');

        return (int) $rows[0]->total;
    }

    /**
     * One query for the page plus its authors, so there is no N+1.
     */
    public function get_page(int $page, int $per_page): array {
        $offset = ($page - 1) * $per_page;

        $sql = 'SELECT c.id, c.text, c.author_id, c.created_at, c.updated_at,
                       a.id AS author_id_ref, a.username AS author_username,
                       a.created_at AS author_created_at, a.updated_at AS author_updated_at
                FROM chirps c
                INNER JOIN authors a ON a.id = c.author_id
                ORDER BY c.id DESC
                LIMIT :limit OFFSET :offset';

        $rows = $this->db->query_bind($sql, ['limit' => $per_page, 'offset' => $offset], 'object');

        $chirps = [];

        foreach ($rows as $row) {
            $chirps[] = $this->shape($row);
        }

        return $chirps;
    }

    public function get_chirp(int $id): ?array {
        $sql = 'SELECT c.id, c.text, c.author_id, c.created_at, c.updated_at,
                       a.id AS author_id_ref, a.username AS author_username,
                       a.created_at AS author_created_at, a.updated_at AS author_updated_at
                FROM chirps c
                INNER JOIN authors a ON a.id = c.author_id
                WHERE c.id = :id
                LIMIT 1';

        $rows = $this->db->query_bind($sql, ['id' => $id], 'object');

        if (empty($rows)) {
            return null;
        }

        return $this->shape($rows[0]);
    }

    private function shape(object $row): array {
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

}
