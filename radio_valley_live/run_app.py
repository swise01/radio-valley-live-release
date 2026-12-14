"""Start the shared app behind Supervisor ingress with the private data volume."""
import json
from pathlib import Path
import sys
import server

options=Path('/data/options.json')
settings=json.loads(options.read_text()) if options.is_file() else {}
sys.argv=[sys.argv[0],'--launch-mode','ingress','--data','/data/radio-valley','--admin-port','8099',
          '--viewer-port','8780','--artwork-config','/config']
if settings.get('lan_tv') is True:
    sys.argv.append('--lan-tv')
server.serve()
