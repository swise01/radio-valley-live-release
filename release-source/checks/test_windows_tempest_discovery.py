"""Windows Tempest cold-start regression; no network or live socket operations."""
import importlib
import json
from pathlib import Path
import subprocess
import sys
import threading
import time
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]/'tree'/'windows'
sys.path.insert(0,str(ROOT))
import tempest_windows as tw
import windows_tempest_admin as admin_module
import server

ROW={'Physical':True,'Profile':'Private','Domain':'None','Metric':25,
     'Index':14,'Interface':'Ethernet','Address':'192.168.50.17','Prefix':24,
     'Gateway':'192.168.50.1','Description':'Intel(R) PRO/1000 MT Network Connection'}


class InventoryTests(unittest.TestCase):
    def test_cold_inventory_timeout_is_bounded_and_actionable(self):
        with patch.object(tw.sys,'platform','win32'), patch.object(tw.subprocess,'run',side_effect=subprocess.TimeoutExpired('powershell',12)) as run:
            with self.assertRaisesRegex(tw.InventoryError,'timed out'):
                tw.inventory()
            self.assertEqual(run.call_args.kwargs['timeout'],45)
            self.assertIn("$ProgressPreference='SilentlyContinue'",run.call_args.args[0][-1])

    def test_valid_inventory_and_bad_output(self):
        with patch.object(tw.sys,'platform','win32'), patch.object(tw.subprocess,'run',return_value=subprocess.CompletedProcess([],0,json.dumps([ROW]),'')):
            self.assertEqual(tw.inventory(),[ROW])
        for output in ('invalid','{}','['+' '*33000+']'):
            with patch.object(tw.sys,'platform','win32'), patch.object(tw.subprocess,'run',return_value=subprocess.CompletedProcess([],0,output,'')):
                with self.assertRaisesRegex(tw.InventoryError,'incomplete'):
                    tw.inventory()

    def test_check_failures_have_no_raw_command_output(self):
        for failure,message in ((subprocess.CalledProcessError(1,'secret-command',stderr='sensitive'), 'could not read'),
                                (FileNotFoundError('sensitive'), 'could not start')):
            with patch.object(tw.sys,'platform','win32'),patch.object(tw.subprocess,'run',side_effect=failure):
                with self.assertRaisesRegex(tw.InventoryError,message) as err:
                    tw.inventory()
                self.assertNotIn('sensitive',str(err.exception))

    def test_scope_gates_unchanged(self):
        self.assertEqual(tw.eligible([ROW]),[ROW])
        for invalid in ({'Physical':False},{'Profile':'Public'},{'Domain':'DomainAuthenticated'},
                        {'Description':'Tailscale tunnel'},{'Gateway':'10.1.0.1'},{'Gateway':'0.0.0.0'},
                        {'Address':'192.0.2.4','Gateway':'192.0.2.1'},{'Prefix':31},{'Metric':True},{'Index':0}):
            self.assertEqual(tw.eligible([{**ROW,**invalid}]),[],invalid)
        scope=tw.WindowsScope.approved([ROW],'Ethernet','192.168.50.17','192.168.50.0/24')
        self.assertTrue(scope.accept('192.168.50.18',tw.IPv4Address('255.255.255.255'),14))
        self.assertFalse(scope.accept('192.168.50.18',tw.IPv4Address('255.255.255.255'),15))
        self.assertFalse(scope.accept('10.0.2.18',tw.IPv4Address('255.255.255.255'),14))
        self.assertFalse(scope.accept('192.168.50.18',tw.IPv4Address('192.168.50.99'),14))


class FakeStore:
    def __init__(self):self.revision=1;self.source='nws'
    def snapshot(self):return {'revision':self.revision,'settings':{'weather':{'temperatureSource':self.source}}}


class FakeControl:
    def __init__(self):self.opened=False;self.closed=False
    def listen(self):self.opened=True
    def status(self,*,candidates=False):return {'status':'listening' if self.opened and not self.closed else 'off','active':False,'station':None,'candidates':[]}
    def close(self):self.closed=True


class AsyncDiscoveryTests(unittest.TestCase):
    def setUp(self):
        self.app=server.App.__new__(server.App)
        self.app.camera_change=threading.Lock();self.app.store=FakeStore()
        self.admin=admin_module.WindowsTempestAdmin(Path('/unused'))
        self.app.windows_tempest=self.admin
        self.app.tempest=None
        self.choice={'interface':'Ethernet','address':'192.168.50.17','cidr':'192.168.50.0/24'}
        self.scope=tw.WindowsScope.approved([ROW],self.choice['interface'],self.choice['address'],self.choice['cidr'])
        self.control=FakeControl()
        self.calls=0
        self.controller_calls=0
        def controller(choice,scope):
            self.controller_calls+=1
            self.admin.choice=choice;self.admin.invalid=False;self.admin.message=''
            return self.control
        self.admin.controller=controller
        self.entered=threading.Event();self.release=threading.Event()
    def wait(self):
        end=time.monotonic()+3
        while self.admin.worker_running and time.monotonic()<end:time.sleep(.005)
        self.assertFalse(self.admin.worker_running)
    def delayed(self):
        self.calls+=1;self.entered.set();self.release.wait(2)
        return [(self.choice,self.scope)]
    def test_poll_and_duplicate_listen(self):
        with patch.object(admin_module,'adapter_choices',side_effect=self.delayed):
            result=self.app.tempest_source_action({'action':'listen'})
            self.assertTrue(result['networkPending'])
            self.assertTrue(self.entered.wait(1));self.assertTrue(self.app.tempest_status()['networkPending'])
            self.assertTrue(self.app.tempest_source_action({'action':'listen'})['networkPending'])
            self.assertEqual(self.calls,1)
            self.release.set();self.wait()
            result=self.app.tempest_status()
            self.assertEqual(result['status'],'listening');self.assertFalse(result['networkPending'])
            self.assertTrue(self.control.opened)
    def test_cancel_does_not_bind_late_or_duplicate_worker(self):
        with patch.object(admin_module,'adapter_choices',side_effect=self.delayed):
            self.app.tempest_source_action({'action':'listen'});self.assertTrue(self.entered.wait(1))
            self.assertFalse(self.app.tempest_source_action({'action':'cancel'})['networkPending'])
            self.assertFalse(self.app.tempest_source_action({'action':'listen'})['networkPending'])
            self.assertEqual(self.calls,1);self.release.set();self.wait()
            self.assertIsNone(self.app.tempest);self.assertFalse(self.control.opened)
    def test_settings_change_invalidates_pending(self):
        with patch.object(admin_module,'adapter_choices',side_effect=self.delayed):
            self.app.tempest_source_action({'action':'listen'});self.assertTrue(self.entered.wait(1))
            self.app.store.revision+=1;self.release.set();self.wait()
            self.assertIsNone(self.app.tempest)
            self.assertIn('Settings changed',self.app.tempest_status()['networkMessage'])
    def test_ambiguous_choices_persist_on_get(self):
        second={**self.choice,'interface':'Wi-Fi','address':'10.0.2.17','cidr':'10.0.2.0/24'}
        with patch.object(admin_module,'adapter_choices',return_value=[(self.choice,self.scope),(second,object())]):
            self.app.tempest_source_action({'action':'listen'});self.wait()
            self.assertEqual(self.app.tempest_status()['windowsAdapters'],[self.choice,second])
            self.assertIsNone(self.app.tempest)
            self.app.tempest_source_action({'action':'listen','adapter':self.choice});self.wait()
            self.assertTrue(self.control.opened)
    def test_timeout_status_not_generic_and_no_bind(self):
        with patch.object(admin_module,'adapter_choices',side_effect=tw.InventoryError('Windows network verification timed out. Retry Listen.')):
            self.app.tempest_source_action({'action':'listen'});self.wait()
            status=self.app.tempest_status()
            self.assertFalse(status['networkPending']);self.assertIn('timed out',status['networkMessage'])
            self.assertEqual(status['status'],'unavailable');self.assertIsNone(self.app.tempest)
    def test_startup_resume_uses_verified_options(self):
        self.app.store.source='tempest'
        with patch.object(admin_module,'adapter_choices',return_value=[(self.choice,self.scope)]),patch.object(self.admin,'resume',return_value=self.control) as resume:
            self.app.tempest_source_action({'action':'listen'});self.wait()
            resume.assert_called_once_with([(self.choice,self.scope)])


if __name__=='__main__':unittest.main()
