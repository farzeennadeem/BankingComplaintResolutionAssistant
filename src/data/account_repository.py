from sqlalchemy import text


class AccountRepository:
    def __init__(self, conn):
        self.conn = conn                        # shared connection from DatabaseManager.transaction()

    def get_for_customer(self, customer_id):
        rows = self.conn.execute(
            text("SELECT * FROM account WHERE customer_id = :customer_id"),
            {"customer_id": customer_id},
        ).mappings().fetchall()
        return [dict(r) for r in rows]          # [] if none

    def get_by_id(self, account_id):
        row = self.conn.execute(
            text("SELECT * FROM account WHERE account_id = :account_id"),
            {"account_id": account_id},
        ).mappings().fetchone()
        return dict(row) if row else None       # None if not found

    def update_balance(self, account_id, new_balance):
        result = self.conn.execute(
            text("UPDATE account SET current_balance = :new_balance WHERE account_id = :account_id"),
            {"new_balance": new_balance, "account_id": account_id},
        )
        return result.rowcount
