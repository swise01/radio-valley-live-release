"""Start the shared app behind Supervisor ingress with the private data volume."""
import json
import os
from pathlib import Path
import sys
import server
from sources import SupervisorReadSource

options=Path('/data/options.json')
settings=json.loads(options.read_text()) if options.is_file() else {}
sys.argv=[sys.argv[0],'--launch-mode','ingress','--data','/data/radio-valley','--admin-port','8099',
          '--viewer-port','8780','--single-wallboard','--artwork-config','/config']
if settings.get('lan_tv',True) is True:
    import ipaddress
    try:
        port=settings.get('tv_port',8780)
        if type(port) is not int or not 1024<=port<=65535 or port in (8781,8099):raise ValueError
        scope=settings.get('tv_subnet')
        if scope:
            network=ipaddress.IPv4Network(scope,strict=True)
            server.scoped_network(str(network.network_address),str(network))
        sys.argv.extend(['--lan-tv','--mapped-tv-port',str(port)])
        if scope:sys.argv.extend(['--addon-tv-subnet',str(network)])
        print(f'TV is read-only HTTP. Confirm Network maps 8780/tcp to {port}. Open Web UI for the address. Use only a trusted home network. Never forward the port.',flush=True)
    except (TypeError,ValueError):
        print('TV disabled. Check tv_port and tv_subnet in Configuration. Ingress remains available.',flush=True)
try:
    built_in=SupervisorReadSource(os.environ.pop('SUPERVISOR_TOKEN',''))
except ValueError:
    built_in=None
server.serve(supervisor_read_source=built_in)
