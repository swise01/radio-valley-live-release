# Weather layout (1.4 candidate)
After confirming a supported U.S. location and enabling weather, setup can use the National Weather Service point forecast and nearby station observations. A personal station and Home Assistant are optional. No location is assumed. Existing settings and source selection remain unchanged; new profiles suggest NWS. Forecast day/night periods are grouped by date in the point timezone; missing highs/lows or precipitation stay absent, not zero.

The current conditions panel identifies the observation source and observation time. Optional manually mapped Home Assistant weather sensors take precedence for their compatible fresh fields; the outside-temperature selector and fallback retain their configured behavior. Daily rain and UV require a suitable explicitly mapped sensor; the NWS latest observation alone is not a daily rain total. Station data can differ from on-site readings. Missing/stale values are omitted or labeled unavailable. An unavailable forecast never changes independent point-filtered alert priority. Public demo readings are fictional.

See [NWS API documentation](https://www.weather.gov/documentation/services-web-api).
