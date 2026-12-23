"""Sun position at the Ka'bah (NOAA algorithm, accurate to ~0.01 degrees for 1800-2100).

    python3 tools/sun.py          table of sunrise/sunset through the year

    from sun import sunpos, local
    elev, az = sunpos(local(datetime.date(2026, 12, 20), 17, 30))   # degrees; az clockwise from north
"""
import math, datetime as dt
LAT, LON, TZ = 21.42250, 39.82620, 3.0
def sunpos(t):  # t = aware UTC datetime
    jd = t.timestamp()/86400 + 2440587.5
    T = (jd - 2451545.0)/36525
    L0 = (280.46646 + T*(36000.76983 + T*0.0003032)) % 360
    M = 357.52911 + T*(35999.05029 - 0.0001537*T)
    e = 0.016708634 - T*(0.000042037 + 0.0000001267*T)
    Mr = math.radians(M)
    C = math.sin(Mr)*(1.914602 - T*(0.004817 + 0.000014*T)) + math.sin(2*Mr)*(0.019993 - 0.000101*T) + math.sin(3*Mr)*0.000289
    true_long = L0 + C
    omega = 125.04 - 1934.136*T
    lam = true_long - 0.00569 - 0.00478*math.sin(math.radians(omega))
    eps0 = 23 + (26 + (21.448 - T*(46.815 + T*(0.00059 - T*0.001813)))/60)/60
    eps = eps0 + 0.00256*math.cos(math.radians(omega))
    decl = math.degrees(math.asin(math.sin(math.radians(eps))*math.sin(math.radians(lam))))
    y = math.tan(math.radians(eps/2))**2
    L0r = math.radians(L0)
    eqt = 4*math.degrees(y*math.sin(2*L0r) - 2*e*math.sin(Mr) + 4*e*y*math.sin(Mr)*math.cos(2*L0r) - 0.5*y*y*math.sin(4*L0r) - 1.25*e*e*math.sin(2*Mr))
    mins = t.hour*60 + t.minute + t.second/60
    tst = (mins + eqt + 4*LON) % 1440
    ha = tst/4 - 180
    latr, dr, har = map(math.radians, (LAT, decl, ha))
    cz = math.sin(latr)*math.sin(dr) + math.cos(latr)*math.cos(dr)*math.cos(har)
    zen = math.degrees(math.acos(max(-1, min(1, cz))))
    az = (math.degrees(math.atan2(math.sin(har), math.cos(har)*math.sin(latr) - math.tan(dr)*math.cos(latr))) + 180) % 360
    elev = 90 - zen
    if elev > -0.575:  # refraction
        te = math.tan(math.radians(elev))
        r = (58.1/te - 0.07/te**3 + 0.000086/te**5) if elev > 5 else (1735 + elev*(-518.2 + elev*(103.4 + elev*(-12.79 + elev*0.711)))) if elev > -0.575 else 0
        elev += r/3600
    return elev, az
def local(d, hh, mm):
    return dt.datetime(d.year, d.month, d.day, hh, mm, tzinfo=dt.timezone(dt.timedelta(hours=TZ))).astimezone(dt.timezone.utc)
def events(d):
    out = {}
    prev = None
    for m in range(4*60, 20*60):
        e, a = sunpos(local(d, m//60, m%60))
        if prev is not None:
            for name, thr in (('rise', -0.833), ('set', -0.833), ('civil_end', -6)):
                if name == 'rise' and prev < thr <= e: out[name] = (m, a)
                if name != 'rise' and prev >= thr > e: out[name] = (m, a)
        prev = e
    return out
if __name__ == '__main__':
    fmt = lambda m: '%02d:%02d' % (m//60, m%60)
    print('date        sunrise(az)     sunset(az)     civil end   noon elev')
    for mo, da in [(1,15),(2,15),(3,20),(4,15),(5,15),(6,21),(7,15),(8,15),(9,22),(10,15),(11,15),(12,1),(12,20),(12,31)]:
        d = dt.date(2026, mo, da); ev = events(d)
        noon = max(sunpos(local(d, m//60, m%60))[0] for m in range(11*60, 13*60+30))
        print(d, '%s (%5.1f)  %s (%5.1f)  %s  %5.1f' % (fmt(ev['rise'][0]), ev['rise'][1], fmt(ev['set'][0]), ev['set'][1], fmt(ev['civil_end'][0]), noon))
