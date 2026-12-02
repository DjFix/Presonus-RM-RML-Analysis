import pathlib
import sqlite3
import unittest
import registry as r
import schema
import workflow as w
import test_workflow as fixtures

class SchemaTests(unittest.TestCase):
    setUp=fixtures.WorkflowTests.setUp
    def legacy(self):
        db=self.root/'legacy';w.working_copy(self.root/'baseline',db)
        c=sqlite3.connect(db)
        c.execute("UPDATE work_state SET assignment='preserved-owner',revision=7 WHERE record_id=1")
        c.execute("INSERT INTO requests VALUES ('old','digest','{}')")
        c.execute("INSERT INTO stages VALUES (1,'compiled','proof','sha','bounded')")
        c.execute("INSERT INTO evidence_checks VALUES ('old','source','sha','[]')")
        c.execute("INSERT INTO journal VALUES (1,'old',1,'actor','time','reason',6,7,'{}','{}','{}')")
        c.commit();c.close();return db
    def test_explicit_adoption_preserves_rows_triggers_indexes_and_backup(self):
        db=self.legacy()
        with r.connect(db) as c:before=schema.fingerprint(c)
        old=r.digest(db);plan=schema.upgrade(db);self.assertEqual(old,r.digest(db));self.assertEqual(len(plan['steps']),len(schema.REVISIONS))
        report=schema.upgrade(db,self.root/'backup',True)
        with r.connect(db) as c:
            schema.require_current(c);after=schema.fingerprint(c,set(before)-{'_objects'})
        for name,value in before.items():
            if name!='_objects':self.assertEqual(after[name],value)
        self.assertTrue(set(before['_objects'])<=set(after['_objects']))
        with r.connect(self.root/'backup') as c:self.assertEqual(schema.fingerprint(c),before)
        self.assertEqual(schema.upgrade(db,apply=True)['steps'],[])
        self.assertTrue(report['applied'])
    def test_failed_upgrade_rolls_back_ddl_data_and_version(self):
        db=self.legacy()
        with r.connect(db) as c:before=schema.fingerprint(c)
        with self.assertRaises(RuntimeError):schema.upgrade(db,self.root/'failed-backup',True,fail_after='0001_adopt')
        with r.connect(db) as c:self.assertEqual(schema.fingerprint(c),before)
        self.assertTrue((self.root/'failed-backup').exists())
    def test_existing_adoption_revision_upgrades_without_history_loss(self):
        db=self.legacy()
        schema.upgrade(db,self.root/'initial-backup',True)
        c=sqlite3.connect(db)
        c.execute('DROP VIEW symbol_implementation_status')
        c.execute('DROP TABLE implementation_bindings')
        c.execute('DROP TABLE implementation_observations')
        c.execute('DROP TABLE implementation_runs')
        c.execute('DROP VIEW symbol_declaration_status')
        c.execute('DROP TABLE declaration_assessments')
        c.execute('DROP TABLE provider_definitions')
        c.execute('DROP TABLE provider_imports')
        for name in ('workflow_assignment_lookup','workflow_blocker_lookup','workflow_stage_lookup'):
            c.execute('DROP INDEX '+name)
        # Construct the earlier supported revision as a test fixture only.
        c.execute('DROP TRIGGER migration_no_delete')
        c.execute("DELETE FROM migration_journal WHERE revision!='0001_adopt'")
        c.execute("CREATE TRIGGER migration_no_delete BEFORE DELETE ON migration_journal BEGIN SELECT RAISE(ABORT,'append-only migration journal'); END")
        c.execute("UPDATE alembic_version SET version_num='0001_adopt'");c.commit();c.close()
        schema.upgrade(db,self.root/'revision1-backup',True)
        with r.connect(db) as c:
            self.assertEqual(schema.revision(c),schema.CURRENT)
            self.assertEqual(c.execute('SELECT revision FROM migration_journal ORDER BY sequence').fetchall()[0][0],'0001_adopt')
            self.assertEqual(c.execute('SELECT count(*) FROM migration_journal').fetchone()[0],len(schema.REVISIONS))

    def test_baseline_and_newer_or_ambiguous_marker_rejected(self):
        with self.assertRaises(ValueError):schema.upgrade(self.root/'baseline',self.root/'no-backup',True)
        c=sqlite3.connect(self.db);c.execute("UPDATE alembic_version SET version_num='9999_future'");c.commit();c.close()
        with self.assertRaises(ValueError):r.connect(self.db)
        db=self.legacy();c=sqlite3.connect(db);c.execute('INSERT INTO schema_info VALUES (99,0)');c.commit();c.close()
        with self.assertRaises(ValueError):r.connect(db)

    def test_reuse_backup_and_reject_stale_backup(self):
        db=self.legacy();backup=self.root/'reusable'
        with sqlite3.connect(db) as source,sqlite3.connect(backup) as dest:
            source.backup(dest)
        backup_hash=r.digest(backup)
        schema.upgrade(db,backup,True,reuse_backup=True)
        self.assertEqual(r.digest(backup),backup_hash)
        other=self.root/'stale-work';w.working_copy(self.root/'baseline',other)
        with self.assertRaisesRegex(ValueError,'differs from locked'):
            schema.upgrade(other,backup,True,reuse_backup=True)

    def test_provider_revision_failure_rolls_back(self):
        db=self.legacy()
        with r.connect(db) as c:before=schema.fingerprint(c)
        with self.assertRaises(RuntimeError):
            schema.upgrade(db,self.root/'provider-backup',True,fail_after='0003_provider_definitions')
        with r.connect(db) as c:self.assertEqual(schema.fingerprint(c),before)

if __name__=='__main__':unittest.main()
