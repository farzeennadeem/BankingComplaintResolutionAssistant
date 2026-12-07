from sqlalchemy import text


class FeeRepository:
    def __init__(self, conn):
        self.conn = conn

    def get_by_id(self, fee_id):
        row = self.conn.execute(
            text("SELECT * FROM fee WHERE fee_id = :fee_id"),
            {"fee_id": fee_id},
        ).mappings().fetchone()
        return dict(row) if row else None       # None if not found

    def mark_reversed(self, fee_id):
        result = self.conn.execute(
            text("UPDATE fee SET reversed_flag = 1 WHERE fee_id = :fee_id"),
            {"fee_id": fee_id},
        )
        return result.rowcount
