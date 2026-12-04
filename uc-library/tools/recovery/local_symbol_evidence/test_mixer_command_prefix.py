import importlib.util,json,pathlib,tempfile,unittest,hashlib
ROOT=next(p for p in pathlib.Path(__file__).resolve().parents if (p/'uc-library').is_dir())
spec=importlib.util.spec_from_file_location('producer',pathlib.Path(__file__).parent/'prepare_mixer_local5.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
class ImmutablePrefix(unittest.TestCase):
 def test_parent_completion_append_preserves_actual_binding(self):
  base=ROOT/'temp/test-work/mixer-prefix';base.mkdir(parents=True,exist_ok=True)
  with tempfile.TemporaryDirectory(dir=base) as td:
   root=pathlib.Path(td);e=root/'e';o=root/'o';e.mkdir();o.mkdir()
   commands=[dict(label=k,argv=['actual',k],start_utc='actual-time',returncode=0) for k in ['inventory','tests','seal','install']]
   raw=(json.dumps(commands,indent=2)+'\n').encode();(e/'commands.json').write_bytes(raw)
   captured=m.freeze_integration_command_prefix(e,o);expected=hashlib.sha256(raw).hexdigest()
   commands.append(dict(label='local-symbol-mixer-role',argv=['actual-role'],returncode=0));(e/'commands.json').write_text(json.dumps(commands,indent=2)+'\n')
   self.assertEqual(hashlib.sha256(captured.read_bytes()).hexdigest(),expected)
   self.assertNotEqual(hashlib.sha256((e/'commands.json').read_bytes()).hexdigest(),expected)
   self.assertEqual(captured.read_bytes(),raw)
   with self.assertRaises(FileExistsError):m.freeze_integration_command_prefix(e,o)
 def test_failed_or_duplicate_prefix_rejected(self):
  base=ROOT/'temp/test-work/mixer-prefix';base.mkdir(parents=True,exist_ok=True)
  with tempfile.TemporaryDirectory(dir=base) as td:
   root=pathlib.Path(td);e=root/'e';o=root/'o';e.mkdir();o.mkdir();commands=[dict(label=k,returncode=0) for k in ['inventory','tests','seal','install']]
   commands[0]['returncode']=1;(e/'commands.json').write_text(json.dumps(commands))
   with self.assertRaises(AssertionError):m.freeze_integration_command_prefix(e,o)
   commands[0]['returncode']=0;commands.append(commands[0]);(e/'commands.json').write_text(json.dumps(commands))
   with self.assertRaises(AssertionError):m.freeze_integration_command_prefix(e,o)
if __name__=='__main__':unittest.main()
