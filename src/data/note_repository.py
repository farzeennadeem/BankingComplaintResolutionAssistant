from sqlalchemy import text


class NoteRepository:
    """Notes on a complaint. Add-only: there is no update or delete, so the record can't be rewritten."""
    def __init__(self, conn):
        self.conn = conn

    def add(self, complaint_id, author_id, note_text, created_at):
        result = self.conn.execute(
            text("INSERT INTO complaint_note (complaint_id, author_id, note_text, created_at) "
                 "VALUES (:complaint_id, :author_id, :note_text, :created_at)"),
            {"complaint_id": complaint_id, "author_id": author_id,
             "note_text": note_text, "created_at": created_at},
        )
        return result.lastrowid                 # the new note_id

    def get_for_complaint(self, complaint_id):
        rows = self.conn.execute(
            text("SELECT note_id, complaint_id, author_id, note_text, created_at FROM complaint_note "
                 "WHERE complaint_id = :complaint_id ORDER BY created_at, note_id"),   # oldest first
            {"complaint_id": complaint_id},
        ).mappings().fetchall()
        return [dict(r) for r in rows]
