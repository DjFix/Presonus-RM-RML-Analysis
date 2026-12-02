import json
from contextlib import closing
import sqlite3
import unittest
import orm
import schema
import registry
import workflow
import test_catalog


class PresenceTests(unittest.TestCase):
    setUp = test_catalog.CatalogTests.setUp
    tearDown = test_catalog.CatalogTests.tearDown
    init = test_catalog.CatalogTests.init

    def add_run(self,name,source,build,action):
        with closing(orm.Unit(self.db,write=True)) as unit:
            unit.session.add(orm.ImplementationRun(id=name,observed_at='test',report_path='report',report_sha256=name,coverage_json='{}'))
            unit.session.flush()
            unit.session.add(orm.ImplementationObservation(run_id=name,elf='a'*64,mangled='alias',source_presence=source,
                build_presence=build,next_action=action,reason='test presence only',evidence_json='{}'))
            unit.commit()

    def test_unknown_latest_observation_history_and_no_admission(self):
        self.init()
        with sqlite3.connect(self.db) as c:
            before=c.execute('SELECT count(*) FROM records').fetchone()[0]
            self.assertEqual(c.execute("SELECT source_presence,admission_status,next_action FROM symbol_implementation_status WHERE elf=? AND mangled='alias'",('a'*64,)).fetchone(),
                ('unknown','not_admitted','inspect_implementation_presence'))
        self.add_run('one','candidate_source_observed','not_observed_in_checked_archives','integrate_candidate')
        self.add_run('two','source_files_observed','definition_observed','review_existing')
        with sqlite3.connect(self.db) as c:
            self.assertEqual(c.execute("SELECT run_id,next_action FROM symbol_implementation_status WHERE elf=? AND mangled='alias'",('a'*64,)).fetchone(),('two','review_existing'))
            self.assertEqual(c.execute('SELECT count(*) FROM records').fetchone()[0],before)
            self.assertEqual(c.execute('SELECT count(*) FROM implementation_observations').fetchone()[0],2)
            with self.assertRaises(sqlite3.IntegrityError):c.execute('DELETE FROM implementation_observations')
            c.execute("INSERT INTO records(status,ordinal,elf,mangled,proof,metadata) VALUES ('ready',0,?,'alias','proof','{}')",('a'*64,))
            self.assertEqual(c.execute("SELECT admission_status,next_action FROM symbol_implementation_status WHERE elf=? AND mangled='alias'",('a'*64,)).fetchone(),('ready','none'))
            self.assertEqual(c.execute("SELECT next_action FROM symbol_implementation_status WHERE mangled='_ZN4Core1fEv' LIMIT 1").fetchone()[0],'use_source_provider')

    def test_import_hash_guard_idempotence_and_original_admission_separation(self):
        import implementation_presence as tool
        from unittest.mock import patch
        self.init()
        cpp=self.root/'uc-library/src/Example.cpp';cpp.parent.mkdir(parents=True)
        cpp.write_text('int example() { return 7; }')
        handoff=self.root/'uc-library/candidates/example/HANDOFF.json';handoff.parent.mkdir(parents=True)
        source={'path':'uc-library/src/Example.cpp','sha256':tool.digest(cpp)}
        handoff.write_text(json.dumps({'originals':[{'elf_sha256':'a'*64,'mangled':'alias'}],'artifacts':[source]}))
        snapshot=self.root/'snapshot.json';snapshot.write_text('{}')
        producer=self.root/'producer.py';producer.write_text('# fixture producer')
        listing=self.root/'paths.txt';listing.write_text(str(handoff)+'\n')
        ref=lambda path:{'path':str(path.relative_to(self.root)),'sha256':tool.digest(path)}
        report=self.root/'report.json'
        report.write_text(json.dumps({'producer':ref(producer),'source_snapshot':ref(snapshot),
            'handoff_list':ref(listing),'archives':{},'handoff_search':{'structured':1},'limitations':['fixture'],
            'records':[{'elf':'a'*64,'mangled':'alias','role':'client','address':64,'size':4,
                'archive_members':[],'possible_canonical_sources':[],
                'handoffs':[{**ref(handoff),'source_hashes_match':True,'sources':[source],'workspace':'.'}]}]}))
        with patch.object(tool,'ROOT',self.root):
            before=registry.digest(self.db)
            self.assertFalse(tool.import_report(self.db,report)['applied'])
            self.assertEqual(registry.digest(self.db),before)
            result=tool.import_report(self.db,report,True)
            self.assertTrue(result['applied']);self.assertFalse(result['readiness_changed'])
            self.assertTrue(tool.import_report(self.db,report,True)['idempotent'])
            cpp.write_text('changed')
            before=registry.digest(self.db)
            with self.assertRaisesRegex(ValueError,'Stale evidence'):
                tool.import_report(self.db,report,True)
            self.assertEqual(registry.digest(self.db),before)

    def test_failed_migration_rolls_back_tables_and_view(self):
        db=self.root/'old-working.sqlite'
        workflow.working_copy(self.root/'baseline.sqlite',db)
        with registry.connect(db) as c:before=schema.fingerprint(c)
        with self.assertRaises(RuntimeError):schema.upgrade(db,self.root/'rollback-backup',True,fail_after='0005_implementation_presence')
        with registry.connect(db) as c:
            self.assertEqual(schema.fingerprint(c),before)
            self.assertIsNone(c.execute("SELECT name FROM sqlite_master WHERE name='symbol_implementation_status'").fetchone())


if __name__=='__main__':unittest.main()
