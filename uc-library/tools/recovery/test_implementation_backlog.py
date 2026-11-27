import unittest
from implementation_backlog import nm_definitions


class NmDefinitions(unittest.TestCase):
    def test_only_function_definitions_and_all_members_are_retained(self):
        text = '\n'.join([
            '/build/lib.a:first.cpp.o:00000010 T _ZN1A1fEv',
            '/build/lib.a:second.cpp.o:00000020 W _ZN1A1fEv',
            '/build/lib.a:second.cpp.o:00000030 D _ZN1A1xE',
            '/build/lib.a:second.cpp.o:                 U missing',
            '/build/lib.a:second.cpp.o:00000040 t static_body',
        ])
        result = nm_definitions(text)
        self.assertEqual(result['_ZN1A1fEv'], {'first.cpp.o','second.cpp.o'})
        self.assertEqual(result['static_body'], {'second.cpp.o'})
        self.assertNotIn('_ZN1A1xE',result)
        self.assertNotIn('missing',result)


if __name__ == '__main__':
    unittest.main()
