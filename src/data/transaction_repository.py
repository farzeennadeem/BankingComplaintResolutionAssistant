from sqlalchemy import text


class TransactionRepository:
    def __init__(self, conn):
        self.conn = conn                        # shared connection from DatabaseManager.transaction()

    def get_for_account(self, account_id, limit=20):
        rows = self.conn.execute(
            text("SELECT transaction_id, account_id, transaction_type, amount, processed_at, "
                 "balance_before, balance_after, description "
                 "FROM transactions WHERE account_id = :account_id "
                 "ORDER BY processed_at DESC, transaction_id DESC LIMIT :limit"),   # newest first
            {"account_id": account_id, "limit": limit},
        ).mappings().fetchall()
        return [dict(r) for r in rows]          # [] if none

    def next_id(self):
        row = self.conn.execute(
            text("SELECT MAX(CAST(SUBSTR(transaction_id, 4) AS INTEGER)) AS highest FROM transactions")
        ).mappings().fetchone()                 # the highest number after "TXN"
        highest = row["highest"] or 0
        return f"TXN{highest + 1:03d}"          # TXN010 -> TXN011

    def add(self, transaction_id, account_id, transaction_type, amount, processed_at,
            balance_before, balance_after, description):
        # No commit here: the service's transaction decides whether it is saved.
        self.conn.execute(
            text("INSERT INTO transactions (transaction_id, account_id, transaction_type, amount, "
                 "processed_at, balance_before, balance_after, description) "
                 "VALUES (:transaction_id, :account_id, :transaction_type, :amount, "
                 ":processed_at, :balance_before, :balance_after, :description)"),
            {"transaction_id": transaction_id, "account_id": account_id,
             "transaction_type": transaction_type, "amount": amount, "processed_at": processed_at,
             "balance_before": balance_before, "balance_after": balance_after,
             "description": description},
        )
        return transaction_id
