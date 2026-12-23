#!/usr/bin/env python3
"""Erzeugt die erste Tonspur von Watch It rein rechnerisch (keine fremden Dateien, keine Lizenzfrage).

Aufruf (aus dem Repo-Wurzelordner):  python tools/audio/gen_audio.py [--out godot/assets/audio] [--check]

- Braucht nur numpy. Fester Startwert: gleicher Aufruf = gleiche Dateien (bitgenau).
- 16 bit PCM, 44.1 kHz (Radiostuecke 11 kHz: schmales Band, kleine Dateien). Loops sind periodisch gerechnet (Rauschen wird im Frequenzraum ueber die ganze
  Loop-Laenge gefiltert, Huellkurven haben ganzzahlige Perioden, Ereignisse laufen ueber das Ende in den
  Anfang hinein) und tragen einen 'smpl'-Block, damit Godot die Schleife beim Import erkennt.
- Gibt je Datei Dauer, Spitzen- und RMS-Pegel aus, bei Loops zusaetzlich den Sprung an der Naht im
  Verhaeltnis zum groessten Sprung zwischen zwei Nachbar-Samples im Inneren (<= 1 heisst: Naht nicht
  auffaelliger als der Rest). Exit-Code 1, wenn eine Pruefung fehlschlaegt.
- Spielt nichts ab. Lautstaerken im Spiel stehen in data/tuning.json -> audio.
"""
import argparse
import struct
import sys
import zlib
from pathlib import Path

import numpy as np

SR = 44100
SEED = 20261221
ROOT = Path(__file__).resolve().parents[2]


# ---------------------------------------------------------------- Bausteine

def rng_for(name):
    return np.random.default_rng([SEED, zlib.crc32(name.encode())])


def db(x):
    return 20.0 * np.log10(max(float(x), 1e-12))


def band(x, lo=None, hi=None, order=2.0):
    """Nullphasen-Filter im Frequenzraum (Butterworth-Betrag). Zyklisch: das Ergebnis ist ueber die Laenge periodisch."""
    n = x.shape[-1]
    f = np.fft.rfftfreq(n, 1.0 / SR)
    g = np.ones_like(f)
    if lo:
        g *= 1.0 / np.sqrt(1.0 + (lo / np.maximum(f, 1e-6)) ** (2 * order))
    if hi:
        g *= 1.0 / np.sqrt(1.0 + (f / hi) ** (2 * order))
    g[0] = 0.0
    return np.fft.irfft(np.fft.rfft(x, axis=-1) * g, n, axis=-1)


def unit(x):
    return x / (np.sqrt(np.mean(x * x)) + 1e-12)


def slow(n, rng, max_cycles, tilt=1.0):
    """Langsame, periodische Zufallskurve 0..1 mit hoechstens max_cycles Schwingungen ueber die ganze Laenge."""
    spec = np.zeros(n // 2 + 1, dtype=complex)
    k = np.arange(1, max_cycles + 1)
    spec[1:max_cycles + 1] = np.exp(1j * rng.uniform(0, 2 * np.pi, max_cycles)) / k ** tilt
    y = np.fft.irfft(spec, n)
    return (y - y.min()) / (y.max() - y.min())


def tone(freq, harmonics=((1, 1.0),)):
    """Sinus mit Obertoenen; freq ist ein Skalar-Array je Sample (Hz)."""
    phase = 2 * np.pi * np.cumsum(freq) / SR
    return sum(a * np.sin(h * phase) for h, a in harmonics)


def ar(n, attack_s, decay_s):
    """Huellkurve: weicher Anstieg, exponentielles Ausklingen."""
    t = np.arange(n) / SR
    return np.minimum(t / max(attack_s, 1e-4), 1.0) ** 2 * np.exp(-np.maximum(t - attack_s, 0) / decay_s)


def hann(n):
    return 0.5 - 0.5 * np.cos(2 * np.pi * np.arange(n) / max(n - 1, 1))


def fade_ends(x, s=0.006):
    k = int(s * SR)
    y = x.copy()
    ramp = np.linspace(0.0, 1.0, k)
    y[..., :k] *= ramp
    y[..., -k:] *= ramp[::-1]
    return y


def place(buf, start, sig, gain=1.0, pan=0.0, wrap=True):
    """Addiert sig ab Sample start in buf (mono: (n,), stereo: (2,n)). pan -1..1. wrap: ueber das Ende in den Anfang."""
    n = buf.shape[-1]
    idx = int(start) + np.arange(len(sig))
    if wrap:
        idx %= n
    else:
        keep = idx < n
        idx, sig = idx[keep], sig[keep]
    if buf.ndim == 1:
        np.add.at(buf, idx, sig * gain)
    else:
        a = (pan + 1.0) * np.pi / 4.0
        np.add.at(buf[0], idx, sig * gain * np.cos(a))
        np.add.at(buf[1], idx, sig * gain * np.sin(a))


def normalize(x, peak_db):
    return x * (10 ** (peak_db / 20.0) / np.max(np.abs(x)))


# ---------------------------------------------------------------- Ambiente

def amb_wind_forest_loop(rng):
    """Sanfter Wind in Nadelbaeumen: dunkler Grund, Mitten und 'Nadelrauschen' atmen mit langsamen Boeen."""
    n = 20 * SR
    gust = slow(n, rng, 9, 0.8)            # Boeen, bis ca. 0.45 Hz
    flutter = slow(n, rng, 50, 0.5)        # feines Flattern
    shared = rng.standard_normal((3, n))
    out = np.zeros((2, n))
    for ch in range(2):
        own = rng.standard_normal((3, n))
        src = 0.75 * shared + 0.55 * own   # teils gemeinsam (Mitte), teils eigen (Breite)
        g = np.clip(gust + 0.12 * (slow(n, rng, 12) - 0.5), 0, 1)
        body = unit(band(src[0], 90, 520, 1.5))
        mid = unit(band(src[1], 350, 1700, 1.5))
        needles = unit(band(src[2], 1600, 5200, 1.5))
        out[ch] = (body * (0.5 + 0.5 * g)
                   + mid * 0.55 * (0.15 + 0.85 * g ** 1.5)
                   + needles * 0.2 * (0.1 + 0.9 * g ** 2.0) * (0.8 + 0.2 * flutter))
    return normalize(out, -8.0)


def _bird_whistle(rng):
    """Zweitoniger, absteigender Pfiff."""
    f1 = rng.uniform(3000, 3400)
    f2 = f1 * rng.uniform(0.80, 0.86)
    parts = []
    for f, d in ((f1, 0.36), (f2, 0.44)):
        m = int(d * SR)
        t = np.arange(m) / SR
        freq = f * (1 - 0.015 * t / d) + 12 * np.sin(2 * np.pi * 6 * t)
        parts.append(tone(freq, ((1, 1.0), (2, 0.08))) * hann(m) ** 0.7)
        parts.append(np.zeros(int(0.07 * SR)))
    return np.concatenate(parts)


def _bird_trill(rng):
    """Kurzer Triller aus schnellen, fallenden Tschilp-Lauten, schwillt an und ab."""
    count = int(rng.integers(8, 12))
    m = int(0.045 * SR)
    gap = int(rng.uniform(0.068, 0.082) * SR)
    f0 = rng.uniform(3300, 3900)
    out = np.zeros(gap * count + m)
    for i in range(count):
        freq = np.linspace(f0 * 1.12, f0 * 0.9, m)
        out[i * gap:i * gap + m] += tone(freq, ((1, 1.0), (2, 0.06))) * hann(m) * np.sin(np.pi * (i + 0.5) / count) ** 0.8
    return out


def _bird_tweet(rng):
    """Zwei bis drei aufsteigende Zwitscher-Laute."""
    out = []
    f0 = rng.uniform(2300, 2800)
    for i in range(int(rng.integers(2, 4))):
        m = int(rng.uniform(0.09, 0.13) * SR)
        freq = np.linspace(f0, f0 * rng.uniform(1.35, 1.55), m) ** 1.0
        out.append(tone(freq, ((1, 1.0), (2, 0.1))) * hann(m))
        out.append(np.zeros(int(rng.uniform(0.07, 0.12) * SR)))
    return np.concatenate(out)


def _bird_coo(rng):
    """Tiefer, weicher Doppelruf (taubenartig): der warme Gegenpol zu den hohen Stimmen."""
    f = rng.uniform(560, 640)
    out = []
    for ratio, d in ((1.0, 0.30), (0.8, 0.46)):
        m = int(d * SR)
        t = np.arange(m) / SR
        freq = f * ratio * (1 - 0.03 * t / d)
        out.append(tone(freq, ((1, 1.0), (2, 0.22), (3, 0.06))) * hann(m) ** 0.6)
        out.append(np.zeros(int(0.11 * SR)))
    return np.concatenate(out) * 1.3


def amb_birds_day_loop(rng):
    """Vereinzelte Vogelrufe, vier Arten, mit Pausen. Jeder Ruf hat Richtung, Entfernung und ein leises Wald-Echo."""
    n = 20 * SR
    out = np.zeros((2, n))
    species = [_bird_whistle, _bird_tweet, _bird_coo, _bird_trill, _bird_whistle, _bird_coo, _bird_tweet]
    slots = 8
    quiet = set(rng.choice(slots, 2, replace=False).tolist())   # zwei Luecken, damit es nicht pausenlos zwitschert
    k = 0
    for s in range(slots):
        if s in quiet:
            continue
        start = (s + rng.uniform(0.15, 0.7)) * n / slots
        call = species[k % len(species)](rng)
        k += 1
        far = rng.uniform(0.0, 1.0)                              # 0 = nah, 1 = fern
        pad = np.concatenate([np.zeros(256), call, np.zeros(2048)])
        pad = band(pad, 250, 5200 - 2600 * far, 1.0)             # fern = dumpfer
        gain = 1.0 - 0.72 * far
        pan = rng.uniform(-0.85, 0.85)
        place(out, start, pad, gain, pan)
        echo = band(pad, 300, 1900, 1.0)
        place(out, start + rng.uniform(0.11, 0.19) * SR, echo, gain * 0.22, -pan * 0.6)
        place(out, start + rng.uniform(0.27, 0.36) * SR, echo, gain * 0.10, pan * 0.3)
    return normalize(out, -9.0)


def amb_crickets_night_loop(rng):
    """Grillen: mehrere Tiere mit eigener Tonhoehe und eigenem Takt, dazu ein ganz leiser Dauer-Triller."""
    n = 12 * SR
    dur = n / SR
    out = np.zeros((2, n))
    for chirps in (23, 26, 19, 29, 21):                          # ganzzahlig je Loop: der Takt laeuft ueber die Naht weiter
        f = rng.uniform(3500, 4400)
        pulses = int(rng.integers(3, 5))
        plen = int(rng.uniform(0.014, 0.020) * SR)
        pgap = rng.uniform(0.027, 0.034)
        pan = rng.uniform(-0.9, 0.9)
        gain = rng.uniform(0.35, 1.0)
        active = np.clip(slow(n, rng, 3) * 2.6 - 0.7, 0, 1)      # jede Grille setzt zwischendurch aus
        offset = rng.uniform(0, dur / chirps)
        burst = tone(np.full(plen, f), ((1, 1.0), (2, 0.05))) * hann(plen)
        for c in range(chirps):
            t0 = offset + c * dur / chirps + rng.normal(0, 0.006)
            level = gain * active[int(t0 * SR) % n] * rng.uniform(0.85, 1.0)
            if level < 0.02:
                continue
            for p in range(pulses):
                place(out, (t0 + p * pgap) * SR, burst, level * (0.7 + 0.3 * p / max(pulses - 1, 1)), pan)
    # Dauer-Triller (Baumgrille), tiefer und sehr leise
    count = int(dur * 42)
    plen = int(0.013 * SR)
    burst = tone(np.full(plen, 2650.0)) * hann(plen)
    swell = 0.5 + 0.5 * slow(n, rng, 4)
    for i in range(count):
        s = i * n / count
        place(out, s, burst, 0.07 * swell[int(s) % n], 0.25 * np.sin(2 * np.pi * i / count))
    out = band(out, 900, 6500, 1.5)
    return normalize(out, -10.0)


def amb_owl_night(rng):
    """Einzelner Eulenruf: hu, hu-hu, huuu. Tief, hauchig, mit Ausklang."""
    n = int(3.2 * SR)
    out = np.zeros(n)
    f0 = 345.0
    for start, d, level in ((0.05, 0.30, 0.8), (0.62, 0.20, 0.7), (0.90, 0.24, 0.85), (1.42, 0.62, 1.0)):
        m = int(d * SR)
        t = np.arange(m) / SR
        freq = f0 * (1.0 + 0.03 * np.sin(np.pi * t / d) - 0.05 * t / d)
        note = tone(freq, ((1, 1.0), (2, 0.10), (3, 0.03))) * hann(m) ** 0.55
        breath = band(rng.standard_normal(m), 300, 900, 1.0) * hann(m) * 0.05
        place(out, start * SR, note + breath, level, wrap=False)
    echo = band(out, 150, 700, 1.0)
    wet = np.zeros(n)
    place(wet, 0.21 * SR, echo, 0.20, wrap=False)
    place(wet, 0.47 * SR, echo, 0.09, wrap=False)
    return normalize(fade_ends(band(out + wet, 120, 2400, 1.0)), -6.0)


# ---------------------------------------------------------------- Feuer und Lampe

def fire_crackle_loop(rng):
    """Lagerfeuer: tiefes Fauchen, leises Zischen, viele kleine Knister-Impulse und ein paar groessere Knacker."""
    n = 10 * SR
    bed = unit(band(rng.standard_normal(n), 55, 650, 1.0)) * (0.65 + 0.35 * slow(n, rng, 35, 0.4))
    hiss = unit(band(rng.standard_normal(n), 1400, 5000, 1.5)) * (0.5 + 0.5 * slow(n, rng, 60, 0.3))
    out = 0.085 * bed + 0.022 * hiss
    for _ in range(150):                                         # Knistern
        tau = rng.uniform(0.0012, 0.005)
        m = int(tau * 7 * SR)
        centre = rng.uniform(1200, 4500)
        b = band(rng.standard_normal(m), centre * 0.6, centre * 1.6, 1.0) * np.exp(-np.arange(m) / (tau * SR))
        b[:8] *= np.linspace(0, 1, 8)
        place(out, rng.uniform(0, n), b, 0.05 + 0.35 * rng.random() ** 3)
    for _ in range(11):                                          # Knacker
        tau = rng.uniform(0.008, 0.022)
        m = int(tau * 7 * SR)
        b = band(rng.standard_normal(m), 350, 2600, 1.0) * np.exp(-np.arange(m) / (tau * SR))
        b[:16] *= np.linspace(0, 1, 16)
        place(out, rng.uniform(0, n), b, rng.uniform(0.45, 0.9))
    out = np.tanh(out * 1.4)                                     # Spitzen weich begrenzen
    return normalize(band(out, 45, 7000, 1.0), -6.0)


def amb_brook_loop(rng):
    """Bach: weiches Rauschen und viele kleine Blasen, deren Ton beim Platzen kurz steigt (das macht das Plaetschern)."""
    n = 14 * SR
    wash = unit(band(rng.standard_normal(n), 350, 2600, 1.2)) * (0.75 + 0.25 * slow(n, rng, 40, 0.5))
    body = unit(band(rng.standard_normal(n), 110, 420, 1.0)) * (0.7 + 0.3 * slow(n, rng, 22, 0.5))
    out = 0.050 * wash + 0.040 * body
    for _ in range(1500):
        f = 320 * 2 ** rng.uniform(0, 2.6)
        tau = 2.6 / f * rng.uniform(1.5, 4.0)
        m = int(min(tau * 6, 0.12) * SR)
        t = np.arange(m) / SR
        b = np.sin(2 * np.pi * f * (t + rng.uniform(1.0, 5.0) * t * t)) * np.exp(-t / tau)
        b[:12] *= np.linspace(0, 1, 12)
        place(out, rng.uniform(0, n), b, 0.02 + 0.16 * rng.random() ** 3 * (420 / f) ** 0.4)
    out = np.tanh(out * 1.3)
    return normalize(band(out, 90, 6000, 1.2), -9.0)


def lamp_hiss_loop(rng):
    """Petrollampe: ganz leises, gleichmaessiges Zischen mit einem Hauch Atmen."""
    n = 8 * SR
    hiss = unit(band(rng.standard_normal(n), 1800, 4200, 2.0)) * (0.86 + 0.14 * slow(n, rng, 24, 0.5))
    breath = unit(band(rng.standard_normal(n), 250, 800, 1.0)) * (0.6 + 0.4 * slow(n, rng, 6))
    return normalize(hiss + 0.3 * breath, -12.0)


def clock_tick_loop(rng):
    """Wanduhr: Tick und Tack im Sekundentakt, kurz und trocken (Klick plus kleiner Resonanzton), sehr leise."""
    n = 8 * SR
    out = np.zeros(n)
    for second in range(8):
        f = 2350.0 if second % 2 == 0 else 1980.0
        gain = 1.0 + rng.uniform(-0.08, 0.08)
        click = band(rng.standard_normal(int(0.03 * SR)), 1800, 6500, 2.0)
        place(out, second * SR, unit(click) * ar(len(click), 0.0008, 0.004), 0.55 * gain, wrap=False)
        place(out, second * SR, _note(f, 0.05, 0.007, harmonics=((1, 1.0), (2.7, 0.25))), 0.35 * gain, wrap=False)
    return normalize(out, -14.0)


# ---------------------------------------------------------------- Schritte

def step_grass(rng):
    """Schritt im Gras: weiches Rauschen mit Ferse und Ballen, dazu zwei, drei trockene Halme."""
    n = int(0.34 * SR)
    lo, hi = rng.uniform(220, 380), rng.uniform(1300, 2100)
    noise = band(rng.standard_normal(n), lo, hi, 2.0)
    env = ar(n, 0.010, rng.uniform(0.040, 0.055))
    toe = int(rng.uniform(0.065, 0.10) * SR)
    env[toe:] += 0.65 * ar(n - toe, 0.012, rng.uniform(0.055, 0.075))
    out = unit(noise) * env
    for _ in range(int(rng.integers(2, 5))):
        m = int(0.008 * SR)
        b = band(rng.standard_normal(m), 1200, 3600, 2.0) * np.exp(-np.arange(m) / (0.0015 * SR))
        place(out, rng.uniform(0.01, 0.2) * SR, b, rng.uniform(0.15, 0.4), wrap=False)
    return normalize(fade_ends(out), -6.0)


def step_wood(rng):
    """Schritt auf Holz: dumpfer Schlag, kurze Brett-Resonanz, kleiner Absatz-Klick, leiser Nachtritt."""
    n = int(0.32 * SR)
    f0, f1 = rng.uniform(105, 140), rng.uniform(260, 420)

    def hit(m):
        tt = np.arange(m) / SR
        thump = np.sin(2 * np.pi * f0 * tt * (1 + 0.25 * np.exp(-tt / 0.02))) * np.exp(-tt / 0.032)
        board = np.sin(2 * np.pi * f1 * tt) * np.exp(-tt / rng.uniform(0.016, 0.026)) * 0.7
        knock = band(rng.standard_normal(m), 500, 2400, 1.0) * np.exp(-tt / 0.006) * 1.6
        h = thump + board + knock
        h[:64] *= np.linspace(0, 1, 64)
        return h

    out = hit(n)
    toe = int(rng.uniform(0.055, 0.085) * SR)
    out[toe:] += 0.32 * hit(n - toe)
    return normalize(fade_ends(band(out, 70, 3000, 1.0)), -6.0)


# ---------------------------------------------------------------- Kurze Klaenge

def _note(f, d, decay, harmonics=((1, 1.0), (2, 0.18), (3, 0.05)), attack=0.004):
    m = int(d * SR)
    return tone(np.full(m, float(f)), harmonics) * ar(m, attack, decay)


def ui_gather(rng):
    """Aufheben: kurzes Rascheln und zwei weiche, aufsteigende Holzplaettchen-Toene."""
    n = int(0.36 * SR)
    out = np.zeros(n)
    rustle = band(rng.standard_normal(int(0.12 * SR)), 700, 3600, 1.0)
    place(out, 0, unit(rustle) * ar(len(rustle), 0.006, 0.03), 0.10, wrap=False)
    place(out, 0.012 * SR, _note(587.33, 0.30, 0.060), 0.8, wrap=False)
    place(out, 0.085 * SR, _note(880.00, 0.26, 0.075), 1.0, wrap=False)
    return normalize(fade_ends(out), -6.0)


def ui_mark(rng):
    """Markieren: Holz-Tick und ein kurzer, warmer Glockenton."""
    n = int(0.42 * SR)
    out = np.zeros(n)
    tick = band(rng.standard_normal(int(0.02 * SR)), 1200, 4200, 1.0)
    place(out, 0, unit(tick) * np.exp(-np.arange(len(tick)) / (0.003 * SR)), 0.16, wrap=False)
    place(out, 0.004 * SR, _note(783.99, 0.40, 0.11, ((1, 1.0), (2, 0.25), (3.01, 0.07))), 1.0, wrap=False)
    return normalize(fade_ends(out), -6.0)


def ui_report_radio(rng):
    """Melden: Squelch-Klick, kurzes Funkrauschen, Klick, leiser Quittungston. Alles im Funk-Band 300-3000 Hz."""
    n = int(0.80 * SR)
    t = np.arange(n) / SR
    out = np.zeros(n)
    click = np.exp(-np.arange(int(0.012 * SR)) / (0.0016 * SR)) * rng.standard_normal(int(0.012 * SR))
    place(out, 0.01 * SR, click, 1.0, wrap=False)
    static = rng.standard_normal(n) * (0.75 + 0.25 * slow(n, rng, 40, 0.3))
    env = np.clip((t - 0.02) / 0.01, 0, 1) * np.where(t < 0.42, 1.0, np.exp(-(t - 0.42) / 0.012))
    out += static * env * 0.42
    place(out, 0.45 * SR, click, 0.8, wrap=False)
    beep = _note(1175.0, 0.16, 0.05, ((1, 1.0), (2, 0.1)), attack=0.008)
    place(out, 0.52 * SR, beep, 0.9, wrap=False)
    out = band(np.concatenate([out, np.zeros(2048)]), 320, 2900, 2.0)[:n]
    return normalize(fade_ends(np.tanh(out * 1.2)), -7.0)


def ui_notice(rng):
    """Hinweis: zwei sehr weiche Toene (Quinte aufwaerts)."""
    n = int(0.62 * SR)
    out = np.zeros(n)
    soft = ((1, 1.0), (2, 0.08))
    place(out, 0.0, _note(523.25, 0.5, 0.14, soft, attack=0.012), 0.8, wrap=False)
    place(out, 0.13 * SR, _note(783.99, 0.48, 0.16, soft, attack=0.012), 1.0, wrap=False)
    return normalize(fade_ends(out), -9.0)


def _pluck(f, d, rng, decay=0.9965):
    """Gezupfte Saite (Karplus-Strong), blockweise gerechnet."""
    period = int(round(SR / f))
    buf = rng.uniform(-1, 1, period)
    for _ in range(4):                                           # weicher Anschlag: Anregung glaetten
        buf = 0.5 * (buf + np.roll(buf, 1))
    buf -= buf.mean()
    blocks = int(np.ceil(d * SR / period))
    out = np.empty(blocks * period)
    prev, last = buf, 0.0
    for k in range(blocks):
        out[k * period:(k + 1) * period] = prev
        shifted = np.concatenate(([last], prev[:-1]))
        last = prev[-1]
        prev = decay * 0.5 * (prev + shifted)
    out = out[:int(d * SR)]
    out[:96] *= np.linspace(0, 1, 96)
    return unit(out) * ar(len(out), 0.002, d * 0.45)


def wake_morning(rng):
    """Wecken: vier gezupfte Toene, G-Dur aufwaerts (G3, D4, G4, H4), der letzte klingt aus."""
    n = int(3.4 * SR)
    out = np.zeros(n)
    for i, (f, level) in enumerate(((196.00, 0.9), (293.66, 0.8), (392.00, 0.85), (493.88, 1.0))):
        start = 0.03 + i * 0.30 + (0.06 if i == 3 else 0.0)
        place(out, start * SR, _pluck(f, n / SR - start - 0.02, rng), level, wrap=False)
    out = band(np.concatenate([out, np.zeros(4096)]), 110, 3800, 1.0)[:n]
    k = int(0.5 * SR)
    out[-k:] *= np.linspace(1, 0, k) ** 2
    return normalize(fade_ends(out), -5.0)


# ---------------------------------------------------------------- Ausgabe

# ---------------------------------------------------------------- Wetter

def amb_rain_loop(rng):
    """Landregen: breites Rauschen mit dunklem Grund, darin viele kleine Tropfen-Ticks links und rechts."""
    n = 12 * SR
    swell = slow(n, rng, 5, 0.8)
    shared = rng.standard_normal((2, n))
    out = np.zeros((2, n))
    for ch in range(2):
        own = rng.standard_normal((2, n))
        src = 0.6 * shared + 0.8 * own
        wash = unit(band(src[0], 300, 4200, 1.5))
        body = unit(band(src[1], 90, 500, 1.0))
        out[ch] = (0.1 * wash + 0.06 * body) * (0.82 + 0.18 * swell)
    for _ in range(2600):                                        # Tropfen
        tau = rng.uniform(0.0005, 0.0018)
        m = int(tau * 8 * SR)
        centre = rng.uniform(1200, 4200)
        b = band(rng.standard_normal(m), centre * 0.6, centre * 1.5, 1.0) * np.exp(-np.arange(m) / (tau * SR))
        b[:6] *= np.linspace(0, 1, 6)
        place(out, rng.uniform(0, n), b, 0.02 + 0.12 * rng.random() ** 4, pan=rng.uniform(-0.9, 0.9))
    out = np.tanh(out * 1.2)
    return normalize(band(out, 60, 7000, 1.5), -9.0)


def thunder(rng):
    """Donner: je nach Variante ein naher Knall mit Nachkrachen oder nur fernes Grollen, dann langes Rollen in der Tiefe."""
    n = int(7.0 * SR)
    t = np.arange(n) / SR
    env = np.zeros(n)
    for _ in range(int(rng.integers(3, 6))):                     # mehrere Wellen des Rollens
        at = rng.uniform(0.05, 2.2)
        k = int(at * SR)
        env[k:] += rng.uniform(0.4, 1.0) * ar(n - k, rng.uniform(0.08, 0.35), rng.uniform(0.7, 1.6))
    rumble = unit(band(rng.standard_normal(n), 22, 190, 2.0)) * env
    grit = unit(band(rng.standard_normal(n), 180, 900, 1.5)) * env ** 1.6
    out = 0.5 * rumble + 0.12 * grit
    if rng.random() < 0.6:                                       # naher Einschlag: Knall und kurzes Krachen
        m = int(0.6 * SR)
        crack = band(rng.standard_normal(m), 160, 3200, 1.0) * ar(m, 0.002, 0.09)
        for _ in range(int(rng.integers(2, 5))):
            s = int(rng.uniform(0.02, 0.25) * SR)
            crack[s:] += band(rng.standard_normal(m - s), 250, 2500, 1.0) * ar(m - s, 0.001, 0.04) * rng.uniform(0.3, 0.7)
        place(out, int(rng.uniform(0.0, 0.08) * SR), unit(crack) * 0.55, wrap=False)
    out = out * np.exp(-np.maximum(t - 5.0, 0) / 0.5)            # sicher ausklingen lassen
    out = np.tanh(out * 1.1)
    stereo = np.stack([out, band(np.roll(out, int(0.011 * SR)), 20, 6000, 1.0)])
    return normalize(fade_ends(stereo, 0.02), -4.0)


# ---------------------------------------------------------------- Bauen

def _knock(rng, body, d=0.16, decay=0.030, bright=0.5):
    """Hammerschlag auf Holz: heller Anschlag, zwei gedaempfte Brettmoden, dumpfer Koerper."""
    m = int(d * SR)
    out = np.zeros(m)
    snap = band(rng.standard_normal(int(0.012 * SR)), 1500, 5200, 1.0)
    place(out, 0, unit(snap) * np.exp(-np.arange(len(snap)) / (0.0022 * SR)), bright, wrap=False)
    for ratio, g, k in ((1.0, 1.0, 1.0), (2.31, 0.42, 0.6), (3.87, 0.18, 0.4)):
        place(out, 0, _note(body * ratio, d, decay * k, ((1, 1.0),), attack=0.0012), g, wrap=False)
    thump = band(rng.standard_normal(m), 60, 260, 1.0)
    return out + unit(thump) * ar(m, 0.002, decay * 0.9) * 0.55


def build_wood(rng):
    """Holzteil setzen: aufsetzen, dann zwei bis drei Hammerschlaege, der letzte sitzt."""
    n = int(0.72 * SR)
    out = np.zeros(n)
    body = rng.uniform(205, 260)
    place(out, 0, _knock(rng, body * 0.62, 0.22, 0.045, 0.15), 0.9, wrap=False)
    at = 0.17
    for g in (0.62, 0.78, 1.0)[int(rng.integers(0, 2)):]:
        place(out, at * SR, _knock(rng, body * rng.uniform(0.97, 1.04)), g, wrap=False)
        at += rng.uniform(0.115, 0.145)
    return normalize(fade_ends(out), -5.0)


def build_stone(rng):
    """Stein oder Kies setzen: kurzes Schaben, dumpfer Aufschlag, ein paar Koerner rieseln nach."""
    n = int(0.62 * SR)
    out = np.zeros(n)
    m = int(0.16 * SR)
    scrape = band(rng.standard_normal(m), 500, 2600, 1.0) * (0.5 + 0.5 * slow(m, rng, 14, 0.4))
    place(out, 0, unit(scrape) * hann(m), 0.22, wrap=False)
    m = int(0.24 * SR)
    place(out, 0.13 * SR, unit(band(rng.standard_normal(m), 50, 320, 1.0)) * ar(m, 0.002, 0.045), 0.9, wrap=False)
    place(out, 0.13 * SR, _note(rng.uniform(620, 760), 0.08, 0.012, ((1, 1.0), (2.7, 0.5)), attack=0.001), 0.30, wrap=False)
    for _ in range(9):
        g = band(rng.standard_normal(int(0.008 * SR)), 1800, 5000, 1.0)
        place(out, rng.uniform(0.18, 0.46) * SR, unit(g) * np.exp(-np.arange(len(g)) / (0.0015 * SR)), rng.uniform(0.03, 0.10), wrap=False)
    return normalize(fade_ends(out), -5.0)


def build_metal(rng):
    """Blech oder Beschlag setzen: Klack mit kurz ausklingenden, unharmonischen Toenen und ein Nachschlag."""
    n = int(0.80 * SR)
    out = np.zeros(n)
    f = rng.uniform(410, 470)
    for at, g in ((0.0, 0.7), (0.19, 1.0)):
        for ratio, k, d in ((1.0, 1.0, 0.10), (2.76, 0.55, 0.075), (5.40, 0.28, 0.045), (8.93, 0.12, 0.025)):
            place(out, at * SR, _note(f * ratio * rng.uniform(0.995, 1.005), 0.5, d, ((1, 1.0),), attack=0.001), 0.5 * g * k, wrap=False)
        place(out, at * SR, _knock(rng, 150, 0.14, 0.022, 0.35), 0.55 * g, wrap=False)
    return normalize(fade_ends(out), -6.0)


def _creak(rng, d, f0, f1):
    """Holzknarren: dichte Folge kleiner Rucke, deren Takt von f0 nach f1 wandert, durch Brettmoden gefaerbt."""
    m = int(d * SR)
    t = np.arange(m) / SR
    rate = f0 + (f1 - f0) * (t / d) + 9.0 * (slow(m, rng, 9, 0.3) - 0.5)
    phase = np.cumsum(rate) / SR
    pulses = np.zeros(m)
    hits = np.nonzero(np.diff(np.floor(phase)) > 0)[0]
    pulses[hits] = rng.uniform(0.5, 1.0, len(hits))
    out = band(pulses, 380, 1500, 1.0) + 0.6 * band(pulses, 1500, 3000, 1.0)
    return unit(out) * hann(m) ** 0.6


def build_remove(rng):
    """Abbauen: Nagel zieht mit Knarren aus dem Holz, das Brett faellt dumpf auf den Stapel."""
    n = int(0.80 * SR)
    out = np.zeros(n)
    place(out, 0, _creak(rng, 0.34, rng.uniform(46, 58), rng.uniform(80, 100)), 0.20, wrap=False)
    place(out, 0.36 * SR, _knock(rng, rng.uniform(150, 185), 0.22, 0.042, 0.25), 1.0, wrap=False)
    place(out, 0.47 * SR, _knock(rng, rng.uniform(190, 230), 0.16, 0.026, 0.20), 0.45, wrap=False)
    return normalize(fade_ends(out), -6.0)


def door_move(rng):
    """Tuer, Tor, Falltuer: Klinke, kurzes Knarren der Angel, weicher Anschlag."""
    n = int(0.95 * SR)
    out = np.zeros(n)
    place(out, 0, _note(1350, 0.05, 0.008, ((1, 1.0), (2.4, 0.4)), attack=0.001), 0.30, wrap=False)
    place(out, 0.05 * SR, _creak(rng, 0.52, rng.uniform(38, 46), rng.uniform(60, 74)), 0.17, wrap=False)
    place(out, 0.58 * SR, _knock(rng, rng.uniform(120, 145), 0.26, 0.050, 0.12), 1.0, wrap=False)
    return normalize(fade_ends(out), -7.0)


def paint_stroke(rng):
    """Pinselstrich auf Holz: Borsten streifen hin und zurueck, feucht und leise, beim Absetzen ein kleiner Tupfer."""
    n = int(0.46 * SR)
    out = np.zeros(n)
    for at, d, g in ((0.0, 0.20, 0.8), (0.19, 0.23, 1.0)):
        m = int(d * SR)
        t = np.linspace(0, 1, m)
        bristle = band(rng.standard_normal(m), 700, rng.uniform(3000, 3600), 1.0) * (0.55 + 0.45 * slow(m, rng, 55, 0.5))
        wet = band(rng.standard_normal(m), 260, 800, 1.0) * (0.4 + 0.6 * slow(m, rng, 24, 0.5))
        place(out, at * SR, (unit(bristle) * 0.6 + unit(wet) * 0.5) * np.sin(np.pi * t ** 0.7) ** 1.4 * g, 1.0, wrap=False)
    place(out, 0.40 * SR, _knock(rng, rng.uniform(210, 260), 0.05, 0.010, 0.05), 0.12, wrap=False)
    return normalize(fade_ends(out), -9.0)


def axe_chop(rng):
    """Axt im Stamm: trockener, heller Biss, dumpfer Stamm darunter, ein paar Spaene."""
    n = int(0.42 * SR)
    out = np.zeros(n)
    place(out, 0, _knock(rng, rng.uniform(135, 165), 0.24, 0.042, 0.8), 1.0, wrap=False)
    m = int(0.05 * SR)
    place(out, 0.004 * SR, unit(band(rng.standard_normal(m), 900, 3200, 1.0)) * ar(m, 0.001, 0.010), 0.45, wrap=False)
    for _ in range(5):
        g = band(rng.standard_normal(int(0.007 * SR)), 1800, 5500, 1.0)
        place(out, rng.uniform(0.05, 0.28) * SR, unit(g) * np.exp(-np.arange(len(g)) / (0.0014 * SR)), rng.uniform(0.02, 0.07), wrap=False)
    return normalize(fade_ends(out), -5.0)


def pick_stone(rng):
    """Spitzhacke auf Fels: heller Klang des Eisens, harter Aufschlag, Splitter rieseln."""
    n = int(0.5 * SR)
    out = np.zeros(n)
    f = rng.uniform(1750, 2050)
    for ratio, g, d in ((1.0, 0.5, 0.045), (1.52, 0.3, 0.030), (2.67, 0.18, 0.018)):
        place(out, 0, _note(f * ratio, 0.3, d, ((1, 1.0),), attack=0.0008), g, wrap=False)
    m = int(0.14 * SR)
    place(out, 0, unit(band(rng.standard_normal(m), 90, 700, 1.0)) * ar(m, 0.001, 0.022), 0.8, wrap=False)
    for _ in range(10):
        g = band(rng.standard_normal(int(0.008 * SR)), 1600, 5200, 1.0)
        place(out, rng.uniform(0.05, 0.4) * SR, unit(g) * np.exp(-np.arange(len(g)) / (0.0015 * SR)), rng.uniform(0.03, 0.10), wrap=False)
    return normalize(fade_ends(out), -6.0)


def tree_crack(rng):
    """Baum bricht: einzelne Fasern reissen, dann ein langes, tiefer werdendes Knarren und das Rauschen der Krone."""
    n = int(2.1 * SR)
    out = np.zeros(n)
    for k in range(7):
        place(out, (0.02 + 0.09 * k * rng.uniform(0.8, 1.2)) * SR, _knock(rng, rng.uniform(170, 320), 0.12, 0.018, 0.9), 0.35 + 0.09 * k, wrap=False)
    place(out, 0.35 * SR, _creak(rng, 1.2, 46, 20), 0.55, wrap=False)
    rush = unit(band(rng.standard_normal(n), 350, 3800, 1.0)) * np.linspace(0, 1, n) ** 2.2 * (0.7 + 0.3 * slow(n, rng, 7, 0.4))
    out += rush * 0.35
    return normalize(fade_ends(out, 0.03), -5.0)


def tree_thud(rng):
    """Aufschlag: tiefer, langer Rumms, Aeste brechen, Nadeln rieseln aus."""
    n = int(1.9 * SR)
    out = np.zeros(n)
    m = int(0.9 * SR)
    place(out, 0, unit(band(rng.standard_normal(m), 32, 150, 1.0)) * ar(m, 0.006, 0.17), 1.0, wrap=False)
    place(out, 0, unit(band(rng.standard_normal(m), 150, 900, 1.0)) * ar(m, 0.003, 0.06), 0.45, wrap=False)
    for _ in range(12):
        place(out, abs(rng.normal(0.05, 0.16)) * SR, _knock(rng, rng.uniform(240, 520), 0.09, 0.012, 0.9), rng.uniform(0.08, 0.26), wrap=False)
    out += unit(band(rng.standard_normal(n), 700, 4500, 1.0)) * ar(n, 0.02, 0.42) * 0.22
    return normalize(fade_ends(out, 0.05), -4.0)


def bell_ring(rng):
    """Turmglocke: zwei Schlaege, Teiltoene einer kleinen Bronzeglocke (Unterton, Prime, Terz, Quinte, Oktave), langer Ausklang."""
    n = int(4.2 * SR)
    out = np.zeros(n)
    prime = 587.33
    partials = ((0.5, 0.45, 1.30), (1.0, 0.80, 0.95), (1.19, 0.50, 0.75), (1.5, 0.35, 0.55), (2.0, 0.70, 0.50), (2.52, 0.25, 0.30), (3.01, 0.20, 0.22), (4.17, 0.12, 0.12))
    for at, g in ((0.0, 0.85), (0.62, 1.0)):
        d = (n / SR) - at
        for ratio, k, decay in partials:
            for off in (-0.45, 0.45):  # leichte Schwebung wie bei einer echten Glocke
                place(out, at * SR, _note(prime * ratio + off, d, decay, ((1, 1.0),), attack=0.002), 0.5 * g * k, wrap=False)
        tick = band(rng.standard_normal(int(0.02 * SR)), 2000, 6000, 1.0)
        place(out, at * SR, unit(tick) * np.exp(-np.arange(len(tick)) / (0.003 * SR)), 0.20 * g, wrap=False)
    return normalize(fade_ends(out, 0.05), -5.0)


# ---------------------------------------------------------------- Radio

RADIO_SR = 11025                                                 # Mittelwellen-Klang: ueber 3.6 kHz ist ohnehin nichts


def _reed(f, d, odd, rng):
    """Blasinstrument (odd=True: Klarinette, nur ungerade Teiltoene; sonst Mundharmonika) mit weichem Einsatz und leichtem Vibrato."""
    n = int(d * SR)
    t = np.arange(n) / SR
    ph = 2 * np.pi * f * (t + 0.0035 / 5.2 * np.sin(2 * np.pi * 5.2 * t + rng.uniform(0, 6)) * np.minimum(1, t / 0.5))
    parts = ((1, 1.0), (3, 0.42), (5, 0.16), (7, 0.05)) if odd else ((1, 0.8), (2, 0.55), (3, 0.4), (4, 0.22), (5, 0.12), (6, 0.06))
    x = sum(a * np.sin(k * ph) for k, a in parts)
    a, r = int(0.045 * SR), int(min(0.12, d * 0.3) * SR)
    env = np.ones(n)
    env[:a] = np.sin(np.linspace(0, np.pi / 2, a)) ** 2
    env[-r:] *= np.cos(np.linspace(0, np.pi / 2, r)) ** 2
    return unit(x * env)


def _hz(midi):
    return 440.0 * 2 ** ((midi - 69) / 12)


def _string(midi, d, rng, decay=0.9965):
    """Gezupfte Saite, gestimmt: Der Glaettungsfilter in _pluck verlaengert die Periode um einen halben Abtastwert."""
    return _pluck(SR / (SR / _hz(midi) - 0.5), d, rng, decay)


def _melody(rng, chords, beats, scale, lo, hi, rhythms, last):
    """Melodie ueber eine Akkordfolge: Takt fuer Takt ein Rhythmus, auf der Eins ein Akkordton, dazwischen Schritte der Tonleiter.
    Rueckgabe: (Schlag, Dauer in Schlaegen, Tonhoehe)."""
    notes = [m for m in range(lo, hi + 1) if m % 12 in scale]
    here, out = notes[len(notes) // 2], []
    for bar, chord in enumerate(chords):
        if bar == len(chords) - 1:                               # Schlusston: Grundton, gehalten
            goal = min((m for m in notes if m % 12 == last), key=lambda m: abs(m - here))
            out.append((bar * beats, beats - 0.25, goal))
            break
        at = 0.0
        for d in rhythms[int(rng.integers(len(rhythms)))]:
            if at in (0.0, beats / 2 if beats == 4 else -1):
                near = sorted((m for m in notes if m % 12 in chord), key=lambda m: abs(m - here))
                here = near[int(rng.integers(min(3, len(near))))]
            else:
                i = notes.index(here) + int(rng.choice([-1, 1, 1, -1, 2, -2]))
                here = notes[max(0, min(len(notes) - 1, i))]
            out.append((bar * beats + at, d, here))
            at += d
    return out


def radio_tune(rng, beat_s, beats, song, scale, last, lead, comp, rhythms, lo, hi):
    """Eigenes kleines Stueck in der Form AABA (je acht Takte), klingt wie aus einem Kofferradio: schmales Band, etwas Rauschen."""
    maj = {0: (0, 4, 7), 1: (0, 3, 7)}
    chord = lambda c: tuple((c[0] + k) % 12 for k in maj[c[1]])
    a, b = song
    part = {"A": (a, _melody(rng, [chord(c) for c in a], beats, scale, lo, hi, rhythms, last)),
            "B": (b, _melody(rng, [chord(c) for c in b], beats, scale, lo + 2, hi + 3, rhythms, (last + 7) % 12))}
    form = "AABA"
    n = int(round(len(form) * 8 * beats * beat_s * RADIO_SR)) * (SR // RADIO_SR)
    out = np.zeros(n)
    bar = 0
    for part_no, key in enumerate(form):
        chords, tune = part[key]
        base = bar * beats
        for at, d, m in tune:
            start = (base + at + (0.12 if beats == 4 and at % 1 == 0.5 else 0)) * beat_s + rng.uniform(0, 0.012)
            sig = _string(m, d * beat_s + 0.7, rng) if lead == "pluck" else _reed(_hz(m), d * beat_s * 0.96, lead == "clarinet", rng)
            place(out, start * SR, sig, (0.60 if lead != "pluck" else 0.95) * rng.uniform(0.85, 1.0))
        for i, c in enumerate(chords):
            root = 36 + (c[0] - 0) % 12
            root += 12 if root < 40 else 0
            tones = [m for m in range(52, 70) if m % 12 in chord(c)][:4]
            for q in range(beats):
                at = (base + i * beats + q) * beat_s
                if comp == "walk":
                    step = (0, maj[c[1]][1], 7, 9 if c[1] == 0 else 10)[q]
                    place(out, at * SR, _string(root + step, 0.7, rng, 0.992), 0.85)
                elif q == 0 or (beats == 4 and q == 2):
                    place(out, at * SR, _string(root + (7 if q else 0), 1.3, rng, 0.995), 0.85)
                if q % 2 == 1 or (beats == 3 and q):
                    for k, m in enumerate(tones):
                        place(out, (at + k * 0.011) * SR, _string(m, 0.45 if comp != "slow" else 1.1, rng, 0.99), 0.24)
        bar += 8
    out = band(out, 230, 3300, 2.0)
    out = np.tanh(out / (np.max(np.abs(out)) + 1e-9) * 2.0)      # kleiner Lautsprecher: leicht gestaucht
    hiss = band(rng.normal(0, 1, n), 700, 3000, 1.0)
    out = band(out * (0.94 + 0.06 * slow(n, rng, 9)) + unit(hiss) * 0.010, 230, 3600, 2.0)
    out = out[::SR // RADIO_SR]
    return out * min(0.1 / np.sqrt(np.mean(out * out)), 0.66 / np.max(np.abs(out)))          # alle Stuecke gleich laut (-20 dB RMS)


MAJOR = lambda k: tuple((k + s) % 12 for s in (0, 2, 4, 5, 7, 9, 11))


def radio_1(rng):
    """Walzer in G: Zupfgitarre ueber Bass und zwei Nachschlaegen."""
    G, C, D, Em, Am = (7, 0), (0, 0), (2, 0), (4, 1), (9, 1)
    return radio_tune(rng, 0.50, 3, ([G, G, C, G, Em, Am, D, G], [C, C, G, G, Am, Am, D, D]), MAJOR(7), 7, "pluck", "waltz",
                      ((1, 1, 1), (2, 1), (1.5, .5, 1), (1, .5, .5, 1)), 62, 81)


def radio_2(rng):
    """Langsames Abendlied in D: Mundharmonika ueber Gitarre."""
    D, G, A, Bm, Em = (2, 0), (7, 0), (9, 0), (11, 1), (4, 1)
    return radio_tune(rng, 0.62, 4, ([D, G, D, A, Bm, G, A, D], [G, G, D, D, Em, Em, A, A]), MAJOR(2), 2, "harp", "slow",
                      ((2, 2), (2, 1, 1), (1.5, .5, 2), (3, 1)), 62, 79)


def radio_3(rng):
    """Beschwingtes Stueck in F: Klarinette ueber gehendem Bass."""
    F, Bb, C, Dm, Gm = (5, 0), (10, 0), (0, 0), (2, 1), (7, 1)
    return radio_tune(rng, 0.42, 4, ([F, Dm, Gm, C, F, Dm, C, F], [Bb, Bb, F, F, Gm, Gm, C, C]), MAJOR(5), 5, "clarinet", "walk",
                      ((1, .5, .5, 1, 1), (1.5, .5, 1, 1), (.5, .5, 1, 2), (1, 1, 1.5, .5)), 60, 78)


def hen_cluck(rng):
    """Henne: zwei bis vier kurze, naeselnde Laute, jeder faellt in der Tonhoehe; der letzte manchmal lang und fragend nach oben."""
    count = int(rng.integers(2, 5))
    out = np.zeros(int(1.5 * SR))
    at, f0 = 0.02, rng.uniform(400, 470)
    for i in range(count):
        long = i == count - 1 and rng.random() < 0.6
        d = rng.uniform(0.26, 0.36) if long else rng.uniform(0.06, 0.10)
        m = int(d * SR)
        t = np.linspace(0, 1, m)
        bend = 0.92 + 0.42 * t ** 1.6 - 0.10 * t ** 6 if long else 1.12 - 0.30 * t
        freq = f0 * rng.uniform(0.94, 1.06) * bend * (1 + 0.012 * slow(m, rng, 40, 0.5))
        voice = tone(freq, ((1, 0.55), (2, 1.0), (3, 0.80), (4, 0.42), (5, 0.22), (6, 0.10)))
        throat = unit(band(rng.standard_normal(m), 700, 2600, 1.0)) * 0.10
        shape = np.minimum(1, t * d / 0.008) * (np.sin(np.pi * np.clip(t, 0, 1) ** 0.6) ** 0.8 if long else np.exp(-3.2 * t)) * np.minimum(1, (1 - t) * d / 0.012)
        place(out, at * SR, (voice + throat) * shape, 1.0 if long else rng.uniform(0.6, 0.9), wrap=False)
        at += d + rng.uniform(0.05, 0.16)
    out = band(out, 240, 4200, 1.0)[: int(min(1.5, at + 0.06) * SR)]
    return normalize(fade_ends(out), -9.0)


def cat_purr(rng):
    """Schnurren: rund 25 weiche Stoesse je Sekunde aus dunklem Rauschen und Brustton, Ausatmen etwas tiefer und lauter als Einatmen."""
    n = int(3.8 * SR)
    t = np.arange(n) / SR
    breath = np.sin(2 * np.pi * t / 1.9)
    rate = 25.0 - 2.0 * np.tanh(3 * breath) + 0.8 * slow(n, rng, 6)
    pulse = np.maximum(0, np.sin(2 * np.pi * np.cumsum(rate) / SR)) ** 2.2
    noise = unit(band(rng.standard_normal(n), 60, 420, 1.0)) + 0.30 * unit(band(rng.standard_normal(n), 420, 1500, 1.0))
    chest = tone(rate * 3.0, ((1, 0.8), (2, 0.5), (3, 0.25)))
    level = (0.62 + 0.38 * np.tanh(3 * breath) * 0.6) * (0.35 + 0.65 * np.minimum(1, np.abs(breath) * 4))
    out = (noise * pulse + 0.35 * chest * (0.4 + 0.6 * pulse)) * level * np.minimum(1, t / 0.35) * np.minimum(1, (t[-1] - t) / 0.7)
    return normalize(fade_ends(band(out, 45, 1800, 1.0)), -10.0)


def cat_meow(rng):
    """Kurzes, freundliches Miauen: Ton steigt und faellt, der Mund oeffnet und schliesst sich (Formant wandert)."""
    d = rng.uniform(0.42, 0.66)
    m = int(d * SR)
    t = np.linspace(0, 1, m)
    f0 = rng.uniform(560, 680)
    freq = f0 * (0.86 + 0.30 * np.sin(np.pi * t ** 0.75) - 0.10 * t) * (1 + 0.008 * np.sin(2 * np.pi * 6.5 * t * d))
    mouth = np.sin(np.pi * t ** 0.8)
    voice = tone(freq, ((1, 1.0),)) + (0.25 + 0.75 * mouth) * tone(freq, ((2, 0.55),)) + mouth ** 2 * tone(freq, ((3, 0.32), (4, 0.14)))
    air = unit(band(rng.standard_normal(m), 1500, 4200, 1.0)) * 0.035 * mouth
    shape = np.minimum(1, t * d / 0.05) * (0.45 + 0.55 * mouth) * np.minimum(1, (1 - t) * d / 0.14)
    return normalize(fade_ends(band((voice + air) * shape, 300, 5200, 1.0)), -10.0)


def curio_found(rng):
    """Fundstueck: vier Toene einer kleinen Spieluhr, der letzte klingt aus."""
    out = np.zeros(int(1.9 * SR))
    for k, (at, f) in enumerate(((0.0, 1046.50), (0.13, 1318.51), (0.26, 1567.98), (0.44, 2093.00))):
        place(out, at * SR, _note(f, 1.9 - at, 0.16 + 0.10 * (k == 3) + 0.03 * k, ((1, 1.0), (2.76, 0.16), (5.4, 0.05)), attack=0.002), 0.75 + 0.08 * k, wrap=False)
        place(out, at * SR, unit(band(rng.standard_normal(int(0.012 * SR)), 3000, 7000, 1.0)) * np.linspace(1, 0, int(0.012 * SR)), 0.05, wrap=False)
    return normalize(fade_ends(out, 0.05), -9.0)


def wind_chime(rng):
    """Windspiel: zwei bis fuenf Messingrohre einer Fuenftonleiter, vom Kloeppel locker nacheinander getroffen, lange ausklingend."""
    out = np.zeros(int(4.2 * SR))
    tubes = [523.25, 587.33, 659.26, 783.99, 880.00, 1046.50]
    at = 0.02
    for k in range(int(rng.integers(2, 6))):
        f = tubes[int(rng.integers(0, len(tubes)))] * rng.uniform(0.998, 1.002)
        place(out, at * SR, _note(f, 4.2 - at, 0.85 * (523.25 / f) ** 0.5, ((1, 1.0), (2.756, 0.34), (5.404, 0.10), (1.003, 0.35)), attack=0.004), rng.uniform(0.45, 1.0), wrap=False)
        at += rng.uniform(0.10, 0.55)
    return normalize(fade_ends(band(out, 300, 7000, 1.0), 0.25), -12.0)


def page(rng):
    """Umschlag auf, Bogen auseinandergefaltet: zwei kurze, trockene Papierzuege mit feinem Knistern."""
    out = np.zeros(int(0.55 * SR))
    for at, d, g in ((0.01, 0.16, 0.7), (0.20, 0.30, 1.0)):
        m = int(d * rng.uniform(0.9, 1.1) * SR)
        t = np.linspace(0, 1, m)
        rustle = unit(band(rng.standard_normal(m), 1400, rng.uniform(5200, 6800), 1.0)) * (0.35 + 0.65 * slow(m, rng, 40, 0.5))
        place(out, at * SR, rustle * np.sin(np.pi * t ** 0.6) ** 1.6 * 0.6, g, wrap=False)
        for _ in range(int(rng.integers(5, 9))):
            c = int(0.006 * SR)
            snap = unit(band(rng.standard_normal(c), 1800, 6000, 1.0)) * np.exp(-6 * np.linspace(0, 1, c))
            place(out, (at + rng.uniform(0.05, 0.85) * d) * SR, snap, 0.5 * g * rng.uniform(0.4, 1.0), wrap=False)
    return normalize(fade_ends(out), -12.0)


def camera_shutter(rng):
    """Verschluss einer alten Sucherkamera: Klack, kurz danach der zweite Vorhang, dann surrt das Federwerk aus."""
    out = np.zeros(int(0.42 * SR))
    for at, f, g in ((0.004, 1900, 1.0), (0.052, 1500, 0.75)):
        m = int(0.035 * SR)
        t = np.linspace(0, 1, m)
        snap = unit(band(rng.standard_normal(m), 900, 6500, 1.0)) * np.exp(-9 * t)
        place(out, at * SR, snap * 0.8 + np.sin(2 * np.pi * f * t * 0.035) * np.exp(-14 * t) * 0.35, g, wrap=False)
        place(out, at * SR, _knock(rng, f * 0.18, 0.05, 0.010, 0.05), 0.5 * g, wrap=False)
    m = int(0.24 * SR)
    t = np.linspace(0, 1, m)
    ticks = 0.5 + 0.5 * np.sign(np.sin(2 * np.pi * np.cumsum(62 - 26 * t) / SR))
    place(out, 0.13 * SR, unit(band(rng.standard_normal(m), 1200, 4200, 1.0)) * ticks * (1 - t) ** 1.4, 0.13, wrap=False)
    return normalize(fade_ends(out), -9.0)


SOUNDS = [
    # Name, Funktion, Loop
    ("amb_wind_forest_loop", amb_wind_forest_loop, True),
    ("amb_birds_day_loop", amb_birds_day_loop, True),
    ("amb_crickets_night_loop", amb_crickets_night_loop, True),
    ("amb_owl_night", amb_owl_night, False),
    ("fire_crackle_loop", fire_crackle_loop, True),
    ("lamp_hiss_loop", lamp_hiss_loop, True),
    ("clock_tick_loop", clock_tick_loop, True),
    *[(f"step_grass_{i}", step_grass, False) for i in range(1, 5)],
    *[(f"step_wood_{i}", step_wood, False) for i in range(1, 5)],
    ("ui_gather", ui_gather, False),
    ("ui_mark", ui_mark, False),
    ("ui_report_radio", ui_report_radio, False),
    ("ui_notice", ui_notice, False),
    ("wake_morning", wake_morning, False),
    ("amb_rain_loop", amb_rain_loop, True),
    *[(f"thunder_{i}", thunder, False) for i in range(1, 4)],
    *[(f"build_wood_{i}", build_wood, False) for i in range(1, 5)],
    *[(f"build_stone_{i}", build_stone, False) for i in range(1, 4)],
    *[(f"build_metal_{i}", build_metal, False) for i in range(1, 3)],
    *[(f"build_remove_{i}", build_remove, False) for i in range(1, 3)],
    *[(f"door_move_{i}", door_move, False) for i in range(1, 3)],
    *[(f"paint_stroke_{i}", paint_stroke, False) for i in range(1, 4)],
    ("bell_ring", bell_ring, False),
    *[(f"hen_cluck_{i}", hen_cluck, False) for i in range(1, 5)],
    ("camera_shutter", camera_shutter, False),
    ("curio_found", curio_found, False),
    *[(f"page_{i}", page, False) for i in range(1, 4)],
    *[(f"wind_chime_{i}", wind_chime, False) for i in range(1, 5)],
    ("cat_purr", cat_purr, False),
    *[(f"cat_meow_{i}", cat_meow, False) for i in range(1, 4)],
    *[(f"axe_chop_{i}", axe_chop, False) for i in range(1, 4)],
    *[(f"pick_stone_{i}", pick_stone, False) for i in range(1, 3)],
    ("tree_crack", tree_crack, False),
    ("tree_thud", tree_thud, False),
    ("amb_brook_loop", amb_brook_loop, True),
    ("radio_1", radio_1, True),
    ("radio_2", radio_2, True),
    ("radio_3", radio_3, True),
]
RATES = {"radio_1": RADIO_SR, "radio_2": RADIO_SR, "radio_3": RADIO_SR}      # alles andere mit SR
MUSIC_S = (40.0, 90.0)                                                       # Musik darf laenger dauern als ein Geraeusch-Loop


def to_pcm(x):
    """float (n,) oder (2,n) -> int16, Kanaele verschachtelt."""
    frames = x.T if x.ndim == 2 else x
    return np.round(np.clip(frames, -1.0, 1.0) * 32767.0).astype("<i2")


def wav_bytes(pcm, loop, sr=SR):
    channels = pcm.shape[1] if pcm.ndim == 2 else 1
    frames = pcm.shape[0]
    raw = pcm.tobytes()
    fmt = b"fmt " + struct.pack("<IHHIIHH", 16, 1, channels, sr, sr * channels * 2, channels * 2, 16)
    data = b"data" + struct.pack("<I", len(raw)) + raw
    smpl = b""
    if loop:  # ein Vorwaerts-Loop ueber die ganze Datei
        smpl = b"smpl" + struct.pack("<I", 60) + struct.pack("<9I", 0, 0, int(1e9 / sr), 60, 0, 0, 0, 1, 0) \
               + struct.pack("<6I", 0, 0, 0, frames - 1, 0, 0)
    body = b"WAVE" + fmt + data + smpl
    return b"RIFF" + struct.pack("<I", len(body)) + body


def measure(pcm, loop, sr=SR):
    x = pcm.astype(np.float64) / 32768.0
    frames = x if x.ndim == 2 else x[:, None]
    peak = np.max(np.abs(frames))
    rms = np.sqrt(np.mean(frames ** 2))
    res = {"dur": frames.shape[0] / sr, "ch": frames.shape[1], "peak_db": db(peak), "rms_db": db(rms),
           "clipped": int(np.sum(np.abs(pcm.astype(np.int32)) >= 32767)), "dc": float(np.max(np.abs(frames.mean(axis=0))))}
    if loop:
        inner = np.max(np.abs(np.diff(frames, axis=0)))
        seam = np.max(np.abs(frames[0] - frames[-1]))
        # Steigung ueber die Naht: zweite Differenz an der Naht gegen die groesste im Inneren
        ring = np.concatenate([frames[-2:], frames[:2]])
        seam2 = np.max(np.abs(np.diff(ring, 2, axis=0)))
        inner2 = np.max(np.abs(np.diff(frames, 2, axis=0)))
        res["seam"] = seam / inner
        res["seam2"] = seam2 / inner2
    else:
        res["edge_db"] = db(max(np.max(np.abs(frames[0])), np.max(np.abs(frames[-1]))))
    return res


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", default=str(ROOT / "godot" / "assets" / "audio"))
    ap.add_argument("--check", action="store_true", help="nichts schreiben, nur rechnen und mit vorhandenen Dateien vergleichen")
    args = ap.parse_args()
    out_dir = Path(args.out)
    if not args.check:
        out_dir.mkdir(parents=True, exist_ok=True)

    problems = []
    print(f"{'Datei':30} {'Dauer':>7} {'Kan':>3} {'Spitze':>8} {'RMS':>8}  Naht/Rand")
    for name, fn, loop in SOUNDS:
        pcm = to_pcm(fn(rng_for(name)))
        sr = RATES.get(name, SR)
        blob = wav_bytes(pcm, loop, sr)
        m = measure(pcm, loop, sr)
        path = out_dir / f"{name}.wav"
        if args.check:
            if not path.exists() or path.read_bytes() != blob:
                problems.append(f"{name}: Datei fehlt oder weicht vom Skript ab")
        else:
            path.write_bytes(blob)
        if loop:
            tail = f"Sprung {m['seam']:.2f}x, Kruemmung {m['seam2']:.2f}x des Maximums im Inneren"
            if m["seam"] > 1.0 or m["seam2"] > 1.0:
                problems.append(f"{name}: Loop-Naht auffaellig ({tail})")
            lo, hi = MUSIC_S if name in RATES else (8.0, 20.0)
            if not lo <= m["dur"] <= hi:
                problems.append(f"{name}: Loop-Dauer {m['dur']:.1f} s ausserhalb {lo:.0f}-{hi:.0f} s")
        else:
            tail = f"Rand {m['edge_db']:.0f} dBFS"
            if m["edge_db"] > -60.0:
                problems.append(f"{name}: beginnt oder endet nicht bei Stille")
        print(f"{name + '.wav':30} {m['dur']:6.2f}s {m['ch']:>3} {m['peak_db']:7.1f}dB {m['rms_db']:7.1f}dB  {tail}")
        if m["clipped"]:
            problems.append(f"{name}: {m['clipped']} Samples am Anschlag")
        if m["peak_db"] > -3.0:
            problems.append(f"{name}: Spitze {m['peak_db']:.1f} dBFS, weniger als 3 dB Reserve")
        if m["dc"] > 0.002:
            problems.append(f"{name}: Gleichanteil {m['dc']:.4f}")

    for p in problems:
        print("FEHLER " + p)
    print("AUDIO OK" if not problems else f"AUDIO FEHLER: {len(problems)}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
