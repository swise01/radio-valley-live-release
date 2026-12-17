"""Check the four bundled fictional recipes without loading a dashboard."""
import json
from pathlib import Path

root = Path(__file__).resolve().parents[2]
files = sorted((root / 'release-source/tree/linux/optional-cards').glob('*.json.example'))
assert len(files) == 4
for path in files:
    data = json.loads(path.read_text(encoding='utf-8'))
    assert data['schema'] == 1 and data['cards']
    for card in data['cards']:
        assert card['enabled'] is False
        assert card['entity'].startswith(('sensor.rvl_example_', 'binary_sensor.rvl_example_'))
    print(path.name, 'OK')
