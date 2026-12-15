-- Sprint 3: notes on a complaint (add-only: no update or delete, like an audit trail).
-- Written by staff (POST /complaints/{id}/notes) and automatically by the investigation workflow.
CREATE TABLE IF NOT EXISTS complaint_note (
    note_id INTEGER PRIMARY KEY AUTOINCREMENT,
    complaint_id TEXT NOT NULL,
    author_id TEXT NOT NULL,
    note_text TEXT NOT NULL,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (complaint_id) REFERENCES complaint(complaint_id),
    FOREIGN KEY (author_id) REFERENCES employee(employee_id)
);
