# -*- coding: utf-8 -*-
"""Media facts that decide which success criteria apply: duration, audio stream, loudness (silent = video-only).

    python media_check.py [--reports reports] [--json reports/_media.json] [URL …]

Without URLs it reads the media inventory of the harness (reports/*/patterns.json, check `media-inventory`) and
probes every <video>/<audio> source with ffprobe and ffmpeg (volumedetect; the stream is read over HTTP, nothing is
saved). A video whose audio track is missing or silent (max volume below -60 dB) is video-only: 1.2.1 (text or audio
alternative) applies, not 1.2.2 captions — an audited site 2026-10-05: a 3-minute purchase demo with a silent track
(−91 dB) was flagged by `media-no-captions`. A source the site's CSP blocks still plays here; read csp.json too.
"""
import glob, json, os, re, subprocess, sys, urllib.parse

sys.stdout.reconfigure(encoding='utf-8')


def run(cmd, timeout=600):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=timeout)
    except (OSError, subprocess.TimeoutExpired) as e:
        return subprocess.CompletedProcess(cmd, 1, '', str(e))


def probe(url):
    r = run(['ffprobe', '-v', 'error', '-show_entries', 'stream=codec_type,codec_name,channels:format=duration', '-of', 'json', url], 180)
    try:
        info = json.loads(r.stdout or '{}')
    except ValueError:
        info = {}
    streams = info.get('streams', [])
    res = {'url': url, 'duration_s': round(float((info.get('format') or {}).get('duration') or 0), 1),
           'video': [s.get('codec_name') for s in streams if s.get('codec_type') == 'video'],
           'audio': [s.get('codec_name') for s in streams if s.get('codec_type') == 'audio']}
    if r.returncode and not streams:
        res['error'] = (r.stderr or '').strip()[:200]
        return res
    if res['audio']:
        v = run(['ffmpeg', '-v', 'info', '-nostats', '-vn', '-i', url, '-af', 'volumedetect', '-f', 'null', '-'])
        mean = re.search(r'mean_volume:\s*(-?[\d.]+|-inf) dB', v.stderr or '')
        mx = re.search(r'max_volume:\s*(-?[\d.]+|-inf) dB', v.stderr or '')
        res['mean_db'] = mean.group(1) if mean else None
        res['max_db'] = mx.group(1) if mx else None
        mxv = float('-inf') if not mx or mx.group(1) == '-inf' else float(mx.group(1))
        res['silent'] = mxv < -60
    else:
        res['silent'] = True
    if res['video']:
        res['verdict'] = ('video-only (audio missing or silent): 1.2.1 applies — text alternative or audio track; 1.2.2 captions do not'
                          if res['silent'] else 'video with sound: check speech → 1.2.2 captions, 1.2.3/1.2.5 audio description')
    else:
        res['verdict'] = 'audio-only: 1.2.1 transcript' if not res['silent'] else 'audio stream silent — check the source'
    return res


def sources(reports):
    out = {}
    for f in sorted(glob.glob(os.path.join(reports, '*', 'patterns.json'))):
        state = os.path.basename(os.path.dirname(f))
        summ = os.path.join(os.path.dirname(f), 'summary.json')
        base = (json.load(open(summ, encoding='utf-8')).get('finalUrl') if os.path.exists(summ) else '') or ''
        for c in json.load(open(f, encoding='utf-8')):
            if c.get('check') != 'media-inventory':
                continue
            for m in c.get('media', []):
                if m.get('kind') in ('video', 'audio') and m.get('src'):
                    out.setdefault(urllib.parse.urljoin(base, m['src']), set()).add(state)
    return out


def main():
    a = sys.argv[1:]
    opt = lambda k, d=None: a[a.index(k) + 1] if k in a else d
    urls = [x for i, x in enumerate(a) if not x.startswith('--') and (i == 0 or not a[i - 1].startswith('--'))]
    found = {u: {'(argument)'} for u in urls} or sources(opt('--reports', 'reports'))
    if not found:
        print('no <video>/<audio> sources in the media inventory')
        return
    results = []
    for u, states in found.items():
        r = probe(u)
        r['states'] = sorted(states)
        results.append(r)
        print(f"{u}\n  {r.get('duration_s')} s, video {r.get('video')}, audio {r.get('audio')}, mean {r.get('mean_db')} dB, max {r.get('max_db')} dB"
              + (f"\n  ERROR {r['error']}" if r.get('error') else '') + f"\n  → {r.get('verdict', '')}  (states: {', '.join(r['states'])})")
    if opt('--json'):
        json.dump(results, open(opt('--json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)


if __name__ == '__main__':
    main()
