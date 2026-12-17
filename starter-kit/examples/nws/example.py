"""Explicit, one-shot NWS example. Importing it does not use the network."""
import argparse
import json

from weather import PointWeather

def run(latitude, longitude, identification, *, polling=PointWeather):
    if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
        raise ValueError('Latitude/longitude outside valid bounds')
    point = dict(enabled=True, latitude=latitude, longitude=longitude,
                 identification=identification.strip())
    if not point['identification'] or not point['identification'].isascii() or not point['identification'].isprintable():
        raise ValueError('Supply a printable ASCII app/contact identifier for the NWS')
    meta = polling.fetch('point', point, None)
    result = {}
    for name in ('forecast', 'observation', 'alerts'):
        try:
            result[name] = {'status': 'live', 'value': polling.fetch(name, point, meta)}
        except (OSError, ValueError, KeyError, TypeError):
            result[name] = {'status': 'unknown', 'value': None}
    return result

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('latitude', type=float)
    parser.add_argument('longitude', type=float)
    parser.add_argument('--identify', required=True, help='Your app website or contact')
    options = parser.parse_args()
    try:
        print(json.dumps(run(options.latitude, options.longitude, options.identify),
                         ensure_ascii=False, indent=2, allow_nan=False))
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.exit(1, f'NWS point unavailable: {error}\n')
