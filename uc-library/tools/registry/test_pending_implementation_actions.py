"""Isolated working-copy migration tests; never use the operational database."""
from contextlib import closing
import sqlite3
import unittest
from unittest.mock import patch
import implementation_presence
import orm
import registry
import schema
import test_catalog


class PendingImplementationActionsTests(unittest.TestCase):
    def setUp(self):
        # Exercise the actual historical005 migration, then the new006 step.
        with patch.object(schema, 'REVISIONS', schema.REVISIONS[:-1]), patch.object(
                schema, 'CURRENT', '0005_implementation_presence'):
            test_catalog.CatalogTests.setUp(self)
            test_catalog.CatalogTests.init(self)
        self.addCleanup(self.temp.cleanup)
        with sqlite3.connect(self.db) as c:
            c.execute("INSERT INTO records(status,ordinal,elf,mangled,proof,metadata) VALUES ('pending',10,?,'alias','proof','{}')", ('a'*64,))
            c.execute("INSERT INTO records(status,ordinal,elf,mangled,proof,metadata) VALUES ('pending',11,?,'_ZN8Presonus1fEPN4Core1AE','proof','{}')", ('a'*64,))
            c.execute("INSERT INTO records(status,ordinal,elf,mangled,proof,metadata) VALUES ('ready',0,?,'alias','proof','{}')", ('b'*64,))

    def observe(self, run, action, elf=None):
        with closing(orm.Unit(self.db, write=True)) as unit:
            unit.session.add(orm.ImplementationRun(id=run, observed_at='same-time',
                report_path='isolated-fixture', report_sha256=run, coverage_json='{}'))
            unit.session.flush()
            unit.session.add(orm.ImplementationObservation(run_id=run,
                elf=elf or 'a'*64, mangled='alias', source_presence='source_files_observed',
                build_presence='definition_observed', next_action=action,
                reason='explicit fixture behavior mismatch' if action=='repair_behavior_mismatch' else 'later reviewed fixture',
                evidence_json='{}'))
            unit.commit()

    def action(self, elf='a'*64, name='alias'):
        with sqlite3.connect(self.db) as c:
            return c.execute('SELECT next_action FROM symbol_implementation_status WHERE elf=? AND mangled=?', (elf, name)).fetchone()[0]

    def test_guarded_upgrade_preserves_data_and_reports_explicit_pending_repair(self):
        self.observe('repair', 'repair_behavior_mismatch')
        self.observe('ready-repair', 'repair_behavior_mismatch', 'b'*64)
        self.assertEqual(self.action(), 'review_declaration')
        with registry.connect(self.db) as c:
            before=schema.fingerprint(c)
            old_view=c.execute("SELECT sql FROM sqlite_master WHERE name='symbol_implementation_status'").fetchone()[0]
        old_hash=registry.digest(self.db)
        plan=schema.upgrade(self.db)
        self.assertEqual(plan['steps'], ['0006_implementation_pending_actions'])
        self.assertEqual(registry.digest(self.db), old_hash)
        backup=self.root/'before006.sqlite'
        schema.upgrade(self.db, backup, True)
        with registry.connect(self.db) as c:
            after=schema.fingerprint(c, set(before)-{'_objects'})
            for key in before:
                if key not in ('_objects','alembic_version','migration_journal'):
                    self.assertEqual(after[key], before[key], key)
            self.assertEqual(c.execute('SELECT count(*) FROM declaration_assessments').fetchone()[0], 0)
        with registry.connect(backup) as c:
            self.assertEqual(schema.fingerprint(c), before)
            self.assertEqual(c.execute("SELECT sql FROM sqlite_master WHERE name='symbol_implementation_status'").fetchone()[0], old_view)
        self.assertEqual(self.action(), 'repair_behavior_mismatch')
        self.assertEqual(self.action('b'*64), 'none')
        self.assertEqual(self.action(name='_ZN8Presonus1fEPN4Core1AE'), 'review_declaration')
        self.assertEqual(self.action(name='_ZN4Core1fEv'), 'use_source_provider')
        repairs=[r for r in implementation_presence.summary(self.db) if r['next_action']=='repair_behavior_mismatch']
        self.assertEqual(len(repairs), 1)
        self.assertEqual((repairs[0]['identities'], repairs[0]['names']), (1,1))
        self.assertEqual(schema.upgrade(self.db, apply=True)['steps'], [])

    def test_latest_observation_controls_explicit_repair_without_reclassifying_pending(self):
        schema.upgrade(self.db, self.root/'before006.sqlite', True)
        self.observe('old', 'repair_behavior_mismatch')
        self.observe('new', 'review_existing')
        self.assertEqual(self.action(), 'review_declaration')
        self.assertFalse(any(r['next_action']=='repair_behavior_mismatch'
                             for r in implementation_presence.summary(self.db)))
        self.observe('last', 'repair_behavior_mismatch')
        self.assertEqual(self.action(), 'repair_behavior_mismatch')

    def test_failed_upgrade_rolls_back_view_and_append_only_history(self):
        with registry.connect(self.db) as c:
            before=schema.fingerprint(c)
            view=c.execute("SELECT sql FROM sqlite_master WHERE name='symbol_implementation_status'").fetchone()[0]
        with self.assertRaises(RuntimeError):
            schema.upgrade(self.db, self.root/'rollback-backup.sqlite', True,
                           fail_after='0006_implementation_pending_actions')
        with registry.connect(self.db) as c:
            self.assertEqual(schema.fingerprint(c), before)
            self.assertEqual(c.execute("SELECT sql FROM sqlite_master WHERE name='symbol_implementation_status'").fetchone()[0], view)

    def test_unknown_predecessor_view_is_preserved_and_rejected(self):
        with sqlite3.connect(self.db) as c:
            c.execute('DROP VIEW symbol_implementation_status')
            c.execute('CREATE VIEW symbol_implementation_status AS SELECT 1 AS unexpected')
        with self.assertRaisesRegex(ValueError, 'Unexpected implementation-status view'):
            schema.upgrade(self.db, self.root/'unknown-backup.sqlite', True)
        with sqlite3.connect(self.db) as c:
            self.assertEqual(c.execute('SELECT * FROM symbol_implementation_status').fetchone(), (1,))
            self.assertEqual(c.execute('SELECT version_num FROM alembic_version').fetchone()[0], '0005_implementation_presence')


if __name__=='__main__':
    unittest.main()
