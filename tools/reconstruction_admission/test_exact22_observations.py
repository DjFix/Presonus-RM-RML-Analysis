"""Isolated append-only transaction tests; no operational database used."""
from contextlib import closing
import copy,hashlib,json,pathlib,sqlite3,sys,unittest
from unittest.mock import patch
sys.dont_write_bytecode=True
R=pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0,str(R/'tools/reconstruction_admission'));sys.path.insert(0,str(R/'uc-library/tools/registry'))
import append_exact22_observations as m
import test_catalog,orm,adapter

class ScopedTests(unittest.TestCase):
 def setUp(self):
  self.fixture=test_catalog.CatalogTests();self.fixture.setUp();self.addCleanup(self.fixture.tearDown);self.fixture.init();self.root=self.fixture.root;self.db=self.fixture.db
  self.scope=json.loads((R/m.SCOPE_PLAN['path']).read_text());self.review=json.loads((R/'evidence/recovery/2026-12-04/final15-proof-plan01/ROOT-ENTRY-REVIEWS22-PRESEAL.json').read_text())
  self.review['reviewed']=True
  def put(relative,value,raw=False):
   p=self.root/relative;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(value)if raw else p.write_text(json.dumps(value));return dict(path=relative,sha256=hashlib.sha256(p.read_bytes()).hexdigest())
  self.put=put;put(m.SCOPE_PLAN['path'],(R/m.SCOPE_PLAN['path']).read_bytes(),True);reviewref=put('review.json',self.review)
  source=put('uc-library/src/Fixture.cpp',b'// metadata fixture only; no native or reconstruction proof\n',True)
  proof={'functions':[dict(original_elf_sha256=r['original_elf_sha256'],mangled=r['mangled'],cpp_compiled=True,mangling_namespace_checked=True,sources={'src/Fixture.cpp':source['sha256']})for r in self.review['records']]};proofref=put('uc-library/validation/proof.json',proof)
  # Root row fixtures point to the deliberately labelled test-only source; no production record is touched.
  for r in self.review['records']:r['production_body']['source']=source['path']
  reviewref=put('review.json',self.review);originals={(r['original']['elf_sha256'],r['original']['mangled']):r['original']for r in self.scope['entries']};requestrows=[]
  with closing(orm.Unit(self.db,write=True))as u:
   for index,r in enumerate(self.review['records']):
    e,n=r['original_elf_sha256'],r['mangled'];o=originals[e,n];anchor=hashlib.sha256((e+n).encode()).hexdigest()
    u.raw.execute('INSERT INTO catalog_symbols VALUES(?,?,?,?,?,?,?,?,?,?,?,?)',(anchor,e,o['role'],o['firmware'],n,n,o['address'],o['size'],json.dumps(o['section']),'STT_FUNC','STB_GLOBAL','application-or-other'))
    meta=dict(validation='validation/proof.json',validation_sha256=proofref['sha256'])
    u.session.add(orm.Record(status=r['classification'],ordinal=100+index,elf=e,mangled=n,proof=proofref['sha256'],metadata_json=json.dumps(meta)))
    requestrows.append(dict(original_elf_sha256=e,mangled=n,expected_record=dict(status=r['classification'],metadata_sha256=m.canonical_hash(meta),validation=proofref),expected_latest_observation=None,next_action=m.expected_action(r),reason='Fixture reviewed independent behavior/declaration axes.'))
   u.commit()
  with closing(orm.Unit(self.db))as u:self.guard=adapter.generation_guard(u.raw);u.rollback()
  self.request=dict(version=1,kind='exact22_postadmission_implementation_observations',approved=True,observed_at='2026-12-04T00:00:00+00:00',expected_registry_guard=self.guard,scope_plan=m.SCOPE_PLAN,root_entry_review=reviewref,supporting_evidence=[],rows=requestrows)
  self.producer=self.root/'tools/reconstruction_admission/append_exact22_observations.py';self.producer.parent.mkdir(parents=True);self.producer.write_bytes(pathlib.Path(m.__file__).read_bytes())
 def invoke(self,apply=False):
  ref=self.put('request.json',self.request)
  with patch.object(m,'__file__',str(self.producer)):return m.append(self.db,self.root/'request.json',ref['sha256'],apply,root=self.root)
 def count(self):
  with sqlite3.connect(self.db)as c:return c.execute('SELECT count(*)FROM implementation_observations').fetchone()[0]
 def test_dryrun_no_rows_or_guard_mutation(self):
  before=self.count();result=self.invoke();self.assertFalse(result['applied']);self.assertEqual(self.count(),before)
  with closing(orm.Unit(self.db))as u:self.assertEqual(adapter.generation_guard(u.raw),self.guard);u.rollback()
 def test_exact22_apply_idempotence_and_no_global_unknown(self):
  self.assertTrue(self.invoke(True)['applied']);self.assertEqual(self.count(),22);self.assertTrue(self.invoke(True)['idempotent']);self.assertEqual(self.count(),22)
  with sqlite3.connect(self.db)as c:
   self.assertEqual(c.execute("SELECT count(*)FROM implementation_observations WHERE next_action='repair_behavior_mismatch'").fetchone()[0],4)
   self.assertEqual(c.execute("SELECT count(*)FROM implementation_observations WHERE mangled='alias'").fetchone()[0],0)
   self.assertEqual(c.execute('SELECT count(*)FROM records').fetchone()[0],23)
 def test_guard_drift_rejects_all22(self):
  self.request['expected_registry_guard']='0'*64
  with self.assertRaisesRegex(ValueError,'Registry guard'):self.invoke(True)
  self.assertEqual(self.count(),0)
 def test_omitted_or_extra_identity_rejected(self):
  self.request['rows'].pop()
  with self.assertRaisesRegex(ValueError,'Exactly22'):self.invoke(True)
  self.assertEqual(self.count(),0)
 def test_current_proof_metadata_drift_rejected(self):
  self.request['rows'][0]['expected_record']['metadata_sha256']='0'*64
  with self.assertRaisesRegex(ValueError,'status/metadata'):self.invoke(True)
  self.assertEqual(self.count(),0)
 def test_behavior_not_relabelled_declaration(self):
  row=next(r for r in self.request['rows']if r['mangled']in m.BEHAVIOR4);row['next_action']='review_declaration'
  with self.assertRaisesRegex(ValueError,'separate reviewed'):self.invoke(True)
  self.assertEqual(self.count(),0)
 def test_latest_observation_guard_prevents_partial_append(self):
  row=self.request['rows'][-1];row['expected_latest_observation']=dict(run_id='not-current',sha256='0'*64)
  with self.assertRaisesRegex(ValueError,'Latest observation'):self.invoke(True)
  self.assertEqual(self.count(),0)
 def test_schema_axes_and_all_nonimplementation_tables_unchanged(self):
  def snapshot():
   with sqlite3.connect(self.db)as c:
    names=[r[0]for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")if not r[0].startswith(('implementation_','sqlite_'))]
    return {name:c.execute('SELECT * FROM "'+name+'" ORDER BY rowid').fetchall()for name in names}
  before=snapshot();self.invoke(True);self.assertEqual(snapshot(),before)
  with sqlite3.connect(self.db)as c:
   rows=c.execute("SELECT source_presence,build_presence,next_action FROM symbol_implementation_status WHERE mangled IN ('_ZN8Presonus2UC20NetworkClientManagerC1Ev','_ZN8Presonus2UC20NetworkClientManagerC2Ev')").fetchall()
   self.assertEqual(rows,[('source_files_observed','definition_observed','repair_behavior_mismatch')]*2)
 def test_stale_admitted_proof_rejected_before_append(self):
  (self.root/'uc-library/validation/proof.json').write_text('{}')
  with self.assertRaisesRegex(ValueError,'Stale evidence'):self.invoke(True)
  self.assertEqual(self.count(),0)
 def test_uncompiled_definition_cannot_be_observed(self):
  proofpath=self.root/'uc-library/validation/proof.json';proof=json.loads(proofpath.read_text());proof['functions'][0]['cpp_compiled']=False;new=self.put('uc-library/validation/proof.json',proof)
  for row in self.request['rows']:row['expected_record']['validation']=new
  with self.assertRaisesRegex(ValueError,'compiled definition'):self.invoke(True)
  self.assertEqual(self.count(),0)
 def test_compact_source_map_integrity_is_enforced(self):
  from source_map_fragments import compact_document
  path=self.root/'uc-library/validation/proof.json';compact=compact_document(json.loads(path.read_text()));key=next(iter(compact['shared_source_maps']['maps']));compact['shared_source_maps']['maps'][key]['src/Fixture.cpp']='0'*64;new=self.put('uc-library/validation/proof.json',compact)
  for row in self.request['rows']:row['expected_record']['validation']=new
  with self.assertRaises(ValueError):self.invoke(True)
  self.assertEqual(self.count(),0)
 def test_broad_scope_replacement_rejected(self):
  self.request['scope_plan']=dict(path='other.json',sha256='0'*64)
  with self.assertRaisesRegex(ValueError,'immutable final22'):self.invoke(True)
  self.assertEqual(self.count(),0)
if __name__=='__main__':unittest.main()
