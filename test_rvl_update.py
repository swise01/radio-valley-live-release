"""Local test keys and fictional releases only; no network or installed profiles."""
import io
import os
from pathlib import Path
import stat
import subprocess
import tempfile
import unittest
from unittest.mock import patch
from urllib.request import Request
from zipfile import ZipFile, ZipInfo

import rvl_update as u


def archive(version,extra=None):
    out=io.BytesIO()
    with ZipFile(out,'w') as bundle:
        program={name:b'fixture' for name in u.REQUIRED}
        program['server.py']=b'from sys import argv; assert argv[1:]==["--help"]'
        program[u.RECEIPT]=u.json_bytes(u.receipt(version))
        for n,value in program.items():
            bundle.writestr(n,value)
        if extra:
            bundle.writestr(*extra)
    return out.getvalue()


class StandaloneUpdateTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        env=patch.dict(os.environ,{'XDG_STATE_HOME':str(self.root/'state')})
        env.start()
        self.addCleanup(env.stop)
        self.source=self.root/'installed'
        self.source.mkdir()
        (self.source/u.RECEIPT).write_bytes(u.json_bytes(u.receipt('1.1.0')))
        (self.source/'server.py').write_text('original checkout does not get replaced')
        self.data=self.root/'private'
        self.data.mkdir()
        self.original=b'{"storage":"fixture-private-data","revision":29}'
        (self.data/'settings.json').write_bytes(self.original)
        self.signkey=self.root/'fake'
        subprocess.run(['/usr/bin/ssh-keygen','-q','-t','ed25519','-N','','-f',str(self.signkey)],check=True)
        self.pub=self.signkey.with_suffix('.pub').read_text()

    def signed_fixture(self,version,*,draft=False,prerelease=False,tamper=False,wrong_key=False,extra=None):
        artifact, manifest, sig = u.names(version)
        blob=archive(version,extra=extra)
        manifest_raw=u.json_bytes(u.manifest_for(version,blob))
        document=self.root/manifest
        document.write_bytes(manifest_raw)
        (self.root/sig).unlink(missing_ok=True)
        private=self.signkey
        if wrong_key:
            private=self.root/'other'
            subprocess.run(['/usr/bin/ssh-keygen','-q','-t','ed25519','-N','','-f',str(private)],check=True)
        subprocess.run(['/usr/bin/ssh-keygen','-q','-Y','sign','-f',str(private),'-n',u.NAMESPACE,str(document)],check=True,
                       stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        assets={artifact:blob[:-1]+bytes([blob[-1]^1]) if tamper else blob,manifest:manifest_raw,sig:(self.root/sig).read_bytes()}
        entries=[{'name':name,'browser_download_url':u.ORIGIN+'v'+version+'/'+name,'size':len(raw),'state':'uploaded'}
                 for name,raw in assets.items()]
        seen=[]
        def fetch(url,limit,**kwargs):
            seen.append(url)
            if url==u.API:
                return u.json_bytes({'tag_name':'v'+version,'draft':draft,'prerelease':prerelease,
                                     'published_at':'2026-01-01T00:00:00Z','assets':entries})
            return assets[url.rsplit('/',1)[-1]]
        return fetch,seen

    def manager(self,on=True):
        m=u.Managed(self.source,self.data,make=True)
        self.addCleanup(m.close)
        if on:
            m.enable(self.pub)
        return m

    def test_opt_out_does_not_read_metadata(self):
        m=self.manager(on=False)
        self.assertEqual(m.stage(fetch=lambda *_:self.fail('network used while disabled')),'disabled')
        self.assertEqual(m.activate(),self.source)

    def test_reject_drafts_prereleases_and_malformed_stable_versions(self):
        m=self.manager()
        for kwargs in ({'draft':True},{'prerelease':True}):
            f,seen=self.signed_fixture('1.2.0',**kwargs)
            with self.assertRaisesRegex(u.UpdateError,'published stable'):
                m.stage(force=True,fetch=f)
            self.assertEqual(seen,[u.API])
        for v in ('1.3.0-rc.1','v1.2.0','1.02.0','1.2','-1.2.0'):
            with self.assertRaises(u.UpdateError):
                u.stable_version(v)

    def test_signed_stage_activates_only_on_launch_and_rollback_keeps_data(self):
        m=self.manager()
        f,seen=self.signed_fixture('1.2.0')
        self.assertEqual(m.stage(force=True,fetch=f),'verified and staged 1.2.0 for next start')
        self.assertNotIn('active',m.state)
        self.assertEqual(m.state['pending'],'1.2.0')
        self.assertEqual(m.activate().parent.name,'1.2.0')
        self.assertEqual(m.rollback(),'1.1.0')
        self.assertEqual(m.activate(),self.source)
        self.assertEqual(m.stage(force=True,fetch=f),'no newer stable version')
        self.assertEqual((self.data/'settings.json').read_bytes(),self.original)
        self.assertEqual(list(self.data.iterdir()),[self.data/'settings.json'])
        self.assertEqual((self.source/'server.py').read_text(),'original checkout does not get replaced')
        self.assertGreater(len(seen),4)

    def test_wrong_signature_is_rejected_before_downloading_program(self):
        m=self.manager()
        f,seen=self.signed_fixture('1.2.0',wrong_key=True)
        with self.assertRaisesRegex(u.UpdateError,'Release signature'):
            m.stage(force=True,fetch=f)
        self.assertEqual(len(seen),3)
        self.assertNotIn('pending',m.state)
        self.assertEqual(m.activate(),self.source)

    def test_tampering_rejected_and_prior_code_not_touched(self):
        m=self.manager()
        f,_=self.signed_fixture('1.2.0',tamper=True)
        with self.assertRaisesRegex(u.UpdateError,'SHA-256'):
            m.stage(force=True,fetch=f)
        self.assertEqual(m.activate(),self.source)
        self.assertEqual((self.data/'settings.json').read_bytes(),self.original)

    def test_zip_traversal_and_symlink_rejected_even_with_valid_signature(self):
        m=self.manager()
        link=ZipInfo('viewer/owned.js');link.create_system=3
        link.external_attr=(stat.S_IFLNK|0o777)<<16
        for extra in [('../outside.py',b'fixture'),(link,b'/tmp/fixture'),('private-data/settings.json',b'fixture')]:
            f,_=self.signed_fixture('1.2.0',extra=extra)
            with self.assertRaisesRegex(u.UpdateError,'Unsafe update archive'):
                m.stage(force=True,fetch=f)
        self.assertEqual(list(m.slots.iterdir()),[])

    def test_move_only_across_allowed_github_asset_hosts(self):
        request=Request(u.ORIGIN+'v1.2.0/'+u.names('1.2.0')[0])
        rejected=('https://github.example.invalid/thing','http://objects.githubusercontent.com/x',
                  'https://evil@release-assets.githubusercontent.com/x','https://release-assets.githubusercontent.com:444/x')
        for url in rejected:
            with self.assertRaises(u.UpdateError):
                u.ReleaseRedirect(True).redirect_request(request,None,302,'test',{},url)
        with self.assertRaises(u.UpdateError):
            u.ReleaseRedirect(False).redirect_request(Request(u.API),None,302,'test',{},'https://objects.githubusercontent.com/x')
        self.assertNotEqual(u.ReleaseRedirect(True).redirect_request(request,None,302,'test',{},
                            'https://release-assets.githubusercontent.com/some/path').full_url,request.full_url)

    def test_rc_cannot_enroll_and_key_cannot_be_overwritten(self):
        m=self.manager()
        oth=self.root/'key-other'
        subprocess.run(['/usr/bin/ssh-keygen','-q','-t','ed25519','-N','','-f',str(oth)],check=True)
        with self.assertRaisesRegex(u.UpdateError,'already exists'):
            m.enable(oth.with_suffix('.pub').read_text())
        (self.source/u.RECEIPT).write_bytes(u.json_bytes({'channel':'rc','version':'1.2.0-rc.1'}))
        with self.assertRaisesRegex(u.UpdateError,'not on the stable channel'):
            m.enable(self.pub)

    def test_corrupt_slot_stays_inactive(self):
        m=self.manager()
        f,_=self.signed_fixture('1.2.0')
        m.stage(force=True,fetch=f)
        (m.slots/'1.2.0'/'program'/'server.py').write_text('corrupted')
        with self.assertRaisesRegex(u.UpdateError,'failed integrity'):
            m.activate()
        self.assertNotIn('active',m.state)


class VendorUpdateTests(unittest.TestCase):
    def test_only_the_expected_pure_python_vendor_family_is_allowed(self):
        self.assertTrue(u.allowed_file('vendor/websockets-16.0-py3-none-any.whl'))
        self.assertTrue(u.allowed_file('vendor/README.md'))
        self.assertFalse(u.allowed_file('vendor/unexpected-16.0-py3-none-any.whl'))
        self.assertFalse(u.allowed_file('vendor/websockets-16.0-cp311-linux-x86_64.whl'))
        self.assertFalse(u.allowed_file('vendor/../websockets-16.0-py3-none-any.whl'))


if __name__=='__main__':
    unittest.main()
