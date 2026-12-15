from datetime import datetime
from sqlalchemy import text


class ComplaintRepository:
    def __init__(self, conn):
        self.conn = conn                        # shared connection; commit/rollback is NOT our job

    def get_by_id(self, complaint_id):
        row = self.conn.execute(
            text("SELECT * FROM complaint WHERE complaint_id = :complaint_id"),
            {"complaint_id": complaint_id},
        ).mappings().fetchone()
        return dict(row) if row else None

    def get_for_customer(self, customer_id):
        rows = self.conn.execute(
            text("SELECT * FROM complaint WHERE customer_id = :customer_id AND status != 'Deleted'"),  # soft-deleted complaints are hidden from lists
            {"customer_id": customer_id},
        ).mappings().fetchall()
        return [dict(r) for r in rows]

    def get_active(self, assigned_to=None):
        """Complaints still being worked on (not closed or deleted, any spelling), newest first.
        With assigned_to: only that analyst's complaints (their work queue)."""
        sql = "SELECT * FROM complaint WHERE UPPER(status) NOT IN ('CLOSED', 'DELETED')"
        params = {}
        if assigned_to:
            sql += " AND assigned_analyst_id = :assigned_to"
            params["assigned_to"] = assigned_to
        rows = self.conn.execute(text(sql + " ORDER BY received_at DESC"), params).mappings().fetchall()
        return [dict(r) for r in rows]

    def get_by_status(self, status):
        rows = self.conn.execute(
            text("SELECT * FROM complaint WHERE status = :status ORDER BY received_at"),
            {"status": status},
        ).mappings().fetchall()
        return [dict(r) for r in rows]

    def create(self, complaint_id, customer_id, account_id, channel, category, complaint_text, priority):
        # No commit here: whoever opened the transaction decides whether it is saved.
        self.conn.execute(
            text(
                "INSERT INTO complaint (complaint_id, customer_id, account_id, channel, category, "
                "complaint_text, priority, status, received_at) "
                "VALUES (:complaint_id, :customer_id, :account_id, :channel, :category, "
                ":complaint_text, :priority, 'Open', :received_at)"
            ),
            {
                "complaint_id": complaint_id,
                "customer_id": customer_id,
                "account_id": account_id,
                "channel": channel,
                "category": category,
                "complaint_text": complaint_text,
                "priority": priority,
                "received_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            },
        )
        return self.get_by_id(complaint_id)     # same connection, so it can see the new row

    def update_status(self, complaint_id, status):
        result = self.conn.execute(
            text("UPDATE complaint SET status = :status WHERE complaint_id = :complaint_id"),
            {"status": status, "complaint_id": complaint_id},
        )
        return result.rowcount      # how many rows changed

    def update_details(self, complaint_id, category, priority, complaint_text):
        result = self.conn.execute(
            text("UPDATE complaint SET category = :category, priority = :priority, "
                 "complaint_text = :complaint_text WHERE complaint_id = :complaint_id"),
            {"category": category, "priority": priority, "complaint_text": complaint_text,
             "complaint_id": complaint_id},
        )
        return result.rowcount

    def assign(self, complaint_id, analyst_id):
        result = self.conn.execute(
            text("UPDATE complaint SET assigned_analyst_id = :analyst_id WHERE complaint_id = :complaint_id"),
            {"analyst_id": analyst_id, "complaint_id": complaint_id},
        )
        return result.rowcount

    def next_id(self):
        row = self.conn.execute(
            text("SELECT MAX(CAST(SUBSTR(complaint_id, 4) AS INTEGER)) AS highest FROM complaint")
        ).mappings().fetchone()                 # the highest number after "CMP"
        highest = row["highest"] or 0           # 0 if the table is empty
        return f"CMP{highest + 1:03d}"          # CMP030 -> CMP031
