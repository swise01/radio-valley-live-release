# Optional NWS backend example

The basic kit runs offline. This separate example shows the same National Weather Service fetch and projection code used by the shipping Python server. Nothing here runs when you start the basic kit.

## Try it once

From this directory, with Python 3.11 or later and an internet connection:

    python3 example.py --identify "your-app.example" 38.8895 -77.0353

The coordinates are a public landmark example. Replace them with a point you choose. Replace the example identifier with your own application website or contact. Running this explicitly sends the rounded coordinates and User-Agent to NWS; the browser does not send either. You can instead run **python3 -m unittest -v** for a network-free fixture. On Windows use **py -3** if needed. If integrating the full polling helper, ensure your Python installation has an IANA time-zone database available.

## How the shipping server uses it

1. Ask **/points/{lat},{lon}** for the forecast and observation-stations URLs and time zone. Don't guess grid IDs.
2. Read the forecast URL, and use the returned observation stations to look up recent observations. Ask **/alerts/active?point=lat,lon** for point-based alerts, separately from current temperature.
3. Send an identifying User-Agent and use GeoJSON. The module only accepts HTTPS URLs at **api.weather.gov**, rejects redirects and bounds JSON size and fetch time. It does not proxy arbitrary supplied URLs.
4. The full **PointWeather.poll()** caches data and gives each feed its own cadence: point metadata 6 hours, forecast 15 minutes, observations 5 minutes, and alerts 1 minute. The CLI example is one shot. **live**, **stale**, and **unknown** are distinct; unknown or failed coverage is not an all-clear.
5. The installed server calls **choose_outside()** and **current_weather()** so a local Tempest or Home Assistant sensor can supply current conditions while NWS remains the source of official forecasts and alerts. The full viewer applies alert presentation. This sample has no alert UI, warning automation, or guarantee of coverage; use official alerts for safety.

For a fork, map only chosen observation values into the starter **readings.json** shape, keep official alert status separate, and retain the freshness gates. Do not bypass Val's suppression on alerts or unknown state. See the [official NWS API documentation](https://www.weather.gov/documentation/services-web-api) and the [shipping source](https://github.com/swise01/radio-valley-live-release/blob/v1.1.0/release-source/tree/linux/weather.py).
