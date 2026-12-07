from sqlalchemy import text


class AuditRepository:
    """Writes to audit_log: who did what to which record, and when."""
    def __init__(self, conn):
        self.conn = conn

    def add(self, entity_name, entity_id, action_type, performed_by, event_timestamp, details):
        result = self.conn.execute(
            text("INSERT INTO audit_log (entity_name, entity_id, action_type, performed_by, "
                 "event_timestamp, details) "
                 "VALUES (:entity_name, :entity_id, :action_type, :performed_by, "
                 ":event_timestamp, :details)"),
            {"entity_name": entity_name, "entity_id": entity_id, "action_type": action_type,
             "performed_by": performed_by, "event_timestamp": event_timestamp, "details": details},
        )
        return result.lastrowid                 # the new audit_id
