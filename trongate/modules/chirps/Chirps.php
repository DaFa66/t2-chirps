<?php
class Chirps extends Trongate {

    private int $per_page = 50;

    /**
     * GET /api/v1/chirps?page=N
     * Paginated feed, newest chirps first, author eager-loaded in the same query.
     */
    public function index(): void {
        $page = (int) ($_GET['page'] ?? 1);

        if ($page < 1) {
            $page = 1;
        }

        $total = $this->model->count_chirps();
        $last_page = max(1, (int) ceil($total / $this->per_page));

        $payload = [
            'data' => $this->model->get_page($page, $this->per_page),
            'current_page' => $page,
            'last_page' => $last_page,
            'per_page' => $this->per_page,
            'total' => $total,
            'next_page_url' => ($page < $last_page) ? $this->page_url($page + 1) : null,
            'prev_page_url' => ($page > 1) ? $this->page_url($page - 1) : null,
        ];

        $this->send_json($payload);
    }

    /**
     * GET /api/v1/chirps/{id}
     */
    public function show(): void {
        $id = (int) segment(3);

        $chirp = $this->model->get_chirp($id);

        if ($chirp === null) {
            http_response_code(404);
            $this->send_json(['message' => 'No query results for model [Chirp] ' . $id]);
            return;
        }

        $this->send_json($chirp);
    }

    private function page_url(int $page): string {
        return BASE_URL . 'api/v1/chirps?page=' . $page;
    }

    private function send_json(array $payload): void {
        header('Content-Type: application/json');
        echo json_encode($payload);
    }

}
