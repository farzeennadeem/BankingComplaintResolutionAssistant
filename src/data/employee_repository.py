from sqlalchemy import text


class EmployeeRepository:
    def __init__(self, conn):
        self.conn = conn

    def get_by_id(self, employee_id):
        row = self.conn.execute(
            text("SELECT employee_id, first_name, last_name, role FROM employee "
                 "WHERE employee_id = :employee_id"),   # no email: not needed
            {"employee_id": employee_id},
        ).mappings().fetchone()
        return dict(row) if row else None
