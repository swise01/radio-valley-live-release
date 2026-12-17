"""Print a fictional selection with no server, network or device access."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'starter-kit'))
from val import captions

if __name__ == '__main__':
    settings = {'val': {'enabled': True, 'scenes': {'comfort': True}}}
    frame = captions(settings, ['comfort'], {'comfort': 'sample'}, '2026-01-01')
    assert frame['comfort']['sample']
    assert not captions(settings, ['comfort'], {})
    print('Fictional example | Val |', frame['comfort']['text'])
