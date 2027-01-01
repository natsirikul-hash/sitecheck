"""Sun position from latitude and longitude (NOAA solar equations). No extra packages.

Azimuth is degrees clockwise from true north; altitude is degrees above the horizon.
Accurate to well under a degree, which is enough for site diagrams and shading studies.
"""
import math
from datetime import datetime, timedelta, timezone

# Key days of the year (northern-hemisphere names)
KEY_DAYS = {"Summer solstice": (6, 21), "Equinox": (3, 20), "Winter solstice": (12, 21)}


def _declination_eqtime(day_of_year, hour_utc=12.0):
    g = 2 * math.pi / 365 * (day_of_year - 1 + (hour_utc - 12) / 24)
    eqt = 229.18 * (0.000075 + 0.001868 * math.cos(g) - 0.032077 * math.sin(g)
                    - 0.014615 * math.cos(2 * g) - 0.040849 * math.sin(2 * g))
    dec = (0.006918 - 0.399912 * math.cos(g) + 0.070257 * math.sin(g) - 0.006758 * math.cos(2 * g)
           + 0.000907 * math.sin(2 * g) - 0.002697 * math.cos(3 * g) + 0.00148 * math.sin(3 * g))
    return dec, eqt


def sun_position(lat, lon, when_utc):
    """(azimuth, altitude) in degrees for a UTC datetime."""
    doy = when_utc.timetuple().tm_yday
    hour = when_utc.hour + when_utc.minute / 60 + when_utc.second / 3600
    dec, eqt = _declination_eqtime(doy, hour)
    tst = hour * 60 + eqt + 4 * lon               # true solar time, minutes
    ha = math.radians(tst / 4 - 180)
    phi = math.radians(lat)
    cz = math.sin(phi) * math.sin(dec) + math.cos(phi) * math.cos(dec) * math.cos(ha)
    cz = max(-1.0, min(1.0, cz))
    zen = math.acos(cz)
    az = math.degrees(math.atan2(math.sin(ha), math.cos(ha) * math.sin(phi) - math.tan(dec) * math.cos(phi))) + 180
    return az % 360, 90 - math.degrees(zen)


def day_summary(lat, lon, month, day, year=2027):
    """Sunrise/sunset azimuth and solar-noon azimuth/altitude for one day."""
    doy = datetime(year, month, day).timetuple().tm_yday
    dec, eqt = _declination_eqtime(doy)
    phi = math.radians(lat)
    # sunrise/sunset azimuth on a flat horizon (refraction ignored)
    c = max(-1.0, min(1.0, math.sin(dec) / math.cos(phi)))
    rise_az = math.degrees(math.acos(c))
    noon_utc_min = 720 - 4 * lon - eqt
    noon = datetime(year, month, day, tzinfo=timezone.utc) + timedelta(minutes=noon_utc_min)
    n_az, n_alt = sun_position(lat, lon, noon)
    return {"sunrise_az": rise_az, "sunset_az": 360 - rise_az, "noon_az": n_az, "noon_alt": n_alt,
            "solar_noon_utc": noon}


def key_days(lat, lon):
    return {name: day_summary(lat, lon, m, d) for name, (m, d) in KEY_DAYS.items()}


def day_path(lat, lon, month, day, step_min=30, year=2027):
    """List of (utc datetime, azimuth, altitude) for every step while the sun is up."""
    out = []
    noon = day_summary(lat, lon, month, day, year)["solar_noon_utc"]
    t = noon - timedelta(hours=12)
    for _ in range(int(24 * 60 / step_min) + 1):
        az, alt = sun_position(lat, lon, t)
        if alt > 0:
            out.append((t, az, alt))
        t += timedelta(minutes=step_min)
    return out
