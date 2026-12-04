"""Narrow external compiler-header binding policy; no assembly/test programs."""
import pathlib,sys,unittest
from unittest.mock import patch
R=pathlib.Path(__file__).resolve().parents[2];sys.path.insert(0,str(R/'tools/reconstruction_admission'))
import assemble_final22 as m
class ExternalDependencyTests(unittest.TestCase):
 def test_actual_system_header_allowed_and_fresh(self):
  p=pathlib.Path('/usr/include/stdio.h').resolve();self.assertEqual(m.require_external_dependency(p,p.stat().st_mtime_ns),p)
 def test_gcc_internal_header_prefix_allowed(self):self.assertTrue(m.external_toolchain_dependency_allowed('/usr/lib/gcc/x86_64-linux-gnu/13/include/stddef.h'))
 def test_user_and_temp_paths_rejected(self):
  for p in('/home/user/secret.h','/tmp/header.h','/opt/unreviewed/include/x.h'):
   with self.subTest(path=p):self.assertFalse(m.external_toolchain_dependency_allowed(p))
 def test_prefix_spoof_rejected(self):
  for p in('/usr/include-evil/x.h','/usr/lib/gcc-evil/a/1/include/x.h','/usr/lib/gcc/a/1/lib/libgcc.a','/usr/lib/libssl.so'):
   with self.subTest(path=p):self.assertFalse(m.external_toolchain_dependency_allowed(p))
 def test_header_newer_than_object_rejected(self):
  p=pathlib.Path('/usr/include/stdio.h').resolve()
  with self.assertRaisesRegex(AssertionError,'older than external'):m.require_external_dependency(p,p.stat().st_mtime_ns-1)
 def test_directory_is_not_header(self):
  with self.assertRaises(AssertionError):m.require_external_dependency('/usr/include',2**63)
 def test_general_repository_guard_not_broadened(self):
  source=pathlib.Path(m.__file__).read_text();self.assertIn('assert path.is_relative_to(root)',source);self.assertIn('path = repository_path(value)',source)
if __name__=='__main__':unittest.main()
