"""Database-maintained versions prevent accepting stale specialist artifacts."""
from __future__ import annotations


def install(conn,*,postgres=False):
    if postgres:
        conn.execute("""CREATE OR REPLACE FUNCTION ovael_bump_curriculum() RETURNS trigger LANGUAGE plpgsql AS $$
            DECLARE scope text;
            BEGIN
              IF TG_OP='DELETE' THEN scope=OLD.subject_id; ELSE scope=NEW.subject_id; END IF;
              IF EXISTS(SELECT 1 FROM subjects WHERE subject_id=scope) THEN
                INSERT INTO curriculum_versions(subject_id,revision) VALUES(scope,1)
                ON CONFLICT(subject_id) DO UPDATE SET revision=curriculum_versions.revision+1;
              END IF;
              RETURN NULL;
            END; $$""")
        for table in ('concepts','knowledge_chunks'):
            conn.execute(f"CREATE OR REPLACE TRIGGER version_{table} AFTER INSERT OR UPDATE OR DELETE ON {table} FOR EACH ROW EXECUTE FUNCTION ovael_bump_curriculum()")
    else:
        for table in ('concepts','knowledge_chunks'):
            for event in ('INSERT','UPDATE','DELETE'):
                reference='old' if event=='DELETE' else 'new'
                conn.execute(f"""CREATE TRIGGER IF NOT EXISTS version_{table}_{event.lower()}
                    AFTER {event} ON {table} BEGIN
                    INSERT INTO curriculum_versions(subject_id,revision)
                    SELECT {reference}.subject_id,1 WHERE EXISTS(SELECT 1 FROM subjects WHERE subject_id={reference}.subject_id)
                    ON CONFLICT(subject_id) DO UPDATE SET revision=revision+1;
                    END""")
