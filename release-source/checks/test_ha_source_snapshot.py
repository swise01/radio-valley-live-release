import ast
import copy
import pathlib
import types
import unittest

TREE=pathlib.Path(__file__).resolve().parents[1]/'tree'

class SnapshotTest(unittest.TestCase):
    def test_signed_in_projection_keeps_settings_revision(self):
        for platform in ('windows','linux','pi','radio_valley_live/app'):
            source=ast.parse((TREE/platform/'server.py').read_text())
            app=next(n for n in source.body if isinstance(n,ast.ClassDef) and n.name=='App')
            method=next(n for n in app.body if isinstance(n,ast.FunctionDef) and n.name=='ha_source')
            scope={};exec(compile(ast.fix_missing_locations(ast.Module(body=[method],type_ignores=[])),str(platform),'exec'),scope)
            for token in (None,'fictional-test-token'):
                with self.subTest(platform=platform,has_token=bool(token)):
                    document={'revision':7,'settings':{'useHomeAssistant':False,'ha_url':''},'secrets':{'ha_token':'manual-fixture'}}
                    before=copy.deepcopy(document)
                    app=types.SimpleNamespace(supervisor_read_source=None,sign_in=types.SimpleNamespace(token=lambda settings:(token,3)))
                    projected=scope['ha_source'](app,document)
                    self.assertEqual(document,before)
                    self.assertEqual(projected['revision'],(7,3,bool(token)))
                    self.assertEqual(projected['secrets']['ha_token'],token or 'manual-fixture')
                    self.assertEqual(document['revision'],7)
                    self.assertIsNot(projected['secrets'],document['secrets'])

if __name__=='__main__':unittest.main()
