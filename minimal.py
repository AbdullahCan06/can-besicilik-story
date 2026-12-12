"""Sade story / Reels düzeni: üstte fiyat, altta başlık, altta kayan telefon bandı; yumuşak pop müzik."""
import os
import subprocess
import wave
import zlib

import numpy as np
from PIL import Image, ImageDraw

import story

W, H = 1080, 1920
SR = 44100
SPEED = 120            # kayan bant hızı (px/sn)
TICK_Y = 930           # kayan bant: ekranın ortası (alt kısım arayüzle kapanıyor)
ROOT = os.path.dirname(os.path.abspath(__file__))


def _gradient(ov, y0, y1, a_max, rev=False):
    g = Image.new('L', (1, H))
    for y in range(H):
        t = min(1.0, max(0.0, (y - y0) / (y1 - y0)))
        if rev:
            t = 1 - t
        g.putpixel((0, y), int(t * a_max))
    ov.paste(Image.new('RGBA', (W, H), (0, 0, 0, 255)), (0, 0), g.resize((W, H)))


def static_overlay(headline):
    """Logo, üstte fiyat, altta başlık (kayan bant ayrı katmanda)."""
    ov = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    _gradient(ov, 0, 520, 185, rev=True)        # üst hafif gölge: fiyat okunsun
    _gradient(ov, 1180, H, 190)                 # alt koyu geçiş
    d = ImageDraw.Draw(ov)
    L = 120
    lg = Image.open(story.LOGO).convert('RGB').resize((L, L), Image.LANCZOS)
    m = Image.new('L', (L * 4, L * 4), 0)
    ImageDraw.Draw(m).ellipse((0, 0, L * 4, L * 4), fill=255)
    m = m.resize((L, L), Image.LANCZOS)
    d.ellipse((58, 88, 58 + L + 8, 88 + L + 8), fill=(255, 255, 255, 255))
    ov.paste(lg, (62, 92), m)
    # üst fiyat: logonun sağında
    d.text((210, 112), "5.000 TL'den başlayan", font=story.font('Poppins-Bold.ttf', 46), fill=story.GOLD + (255,))
    d.text((210, 170), 'fiyatlarla', font=story.font('Poppins-Bold.ttf', 46), fill=story.GOLD + (255,))
    d.text((210, 236), 'Kesim ve paketleme ücretsiz', font=story.font('Poppins-Medium.ttf', 32),
           fill=story.CREAM + (255,))
    # alt başlık: ekran genişliğine sığacak şekilde küçülür (en çok 2 satır)
    M = 70
    size = 60
    while True:
        fh = story.font('Poppins-Bold.ttf', size)
        hl = story.wrap(d, headline, fh, W - 2 * M)
        fits = all(d.textlength(l, font=fh) <= W - 2 * M for l in hl)
        if (len(hl) <= 2 and fits) or size <= 40:
            break
        size -= 2
    lh = int(size * 1.14)
    y = 1600 - (len(hl) - 1) * lh
    for line in hl:
        d.text((M, y), line, font=fh, fill=story.CREAM + (255,))
        y += lh
    return ov


def ticker_png(path):
    """Tekrarlanan 'WhatsApp 0533 778 83 03' bandı. Döndürür: (dosya, birim genişlik)."""
    f = story.font('Poppins-Bold.ttf', 46)
    unit_text = 'WhatsApp  0533 778 83 03      •      '
    tmp = Image.new('RGBA', (10, 10))
    tw = int(ImageDraw.Draw(tmp).textlength(unit_text, font=f)) + 4
    reps = (W + tw) // tw + 2
    strip = Image.new('RGBA', (tw * reps, 90), (0, 0, 0, 150))
    d = ImageDraw.Draw(strip)
    for i in range(reps):
        d.text((i * tw, 18), unit_text, font=f, fill=story.CREAM + (255,))
    strip.save(path)
    return path, tw


# ---------------- müzik: yumuşak, pop tarzı ----------------

def _tone(freq, dur, amp, attack=0.12, release=0.5, vib=0.0):
    n = int(SR * dur)
    t = np.arange(n) / SR
    f = freq * (1 + vib * np.sin(2 * np.pi * 5.5 * t))
    phase = 2 * np.pi * np.cumsum(f) / SR
    sig = np.sin(phase) + 0.45 * np.sin(2 * phase) + 0.2 * np.sin(3 * phase)
    env = np.ones(n)
    a = min(n, int(SR * attack))
    env[:a] = np.linspace(0, 1, a)
    r = min(n, int(SR * release))
    env[n - r:] *= np.linspace(1, 0, r)
    return sig * env * amp


def _kick(dur=0.22):
    n = int(SR * dur)
    t = np.arange(n) / SR
    f = 120 * np.exp(-t * 14) + 45
    ph = 2 * np.pi * np.cumsum(f) / SR
    return np.sin(ph) * np.exp(-t * 16)


def _noise(dur, amp):
    n = int(SR * dur)
    x = np.random.uniform(-1, 1, n)
    x = np.diff(x, prepend=0)                  # yüksek geçiren: parlak ama yumuşak
    return x * np.exp(-np.arange(n) / SR * 40) * amp


def music(path, seconds, varyant=None):
    """Yumuşak, pop tarzı telifsiz müzik (her varyant farklı tempo/akor/melodi)."""
    rng = np.random.RandomState(zlib.crc32(str(varyant or 'x').encode()) % (2 ** 31))
    np.random.seed(rng.randint(0, 2 ** 31 - 1))
    bpm = int(rng.choice([96, 100, 104, 108, 112]))
    beat = 60 / bpm
    tr = int(rng.randint(-3, 4))
    progs = [[(60, 64, 67), (55, 59, 62), (57, 60, 64), (53, 57, 60)],   # I V vi IV
             [(60, 64, 67), (53, 57, 60), (57, 60, 64), (55, 59, 62)],   # I IV vi V
             [(57, 60, 64), (53, 57, 60), (60, 64, 67), (55, 59, 62)]]   # vi IV I V
    prog = progs[rng.randint(len(progs))]
    n = int(SR * (seconds + 1))
    mix = np.zeros(n)

    def add(sig, at, gain=1.0):
        i = int(at * SR)
        if i >= n:
            return
        j = min(n, i + len(sig))
        mix[i:j] += sig[:j - i] * gain

    beats = int(seconds / beat) + 2
    for b in range(beats):
        bar = (b // 4) % 4
        ch = [p + tr for p in prog[bar]]
        t0 = b * beat
        if b % 4 == 0:  # her ölçü başında akor dolgusu
            for p in ch:
                add(_tone(440 * 2 ** ((p - 69) / 12), beat * 4, 0.05, attack=0.35, release=0.9), t0, 1.0)
        # melodi: her vuruşta akor sesi (bazen üst oktav)
        note = ch[rng.randint(3)] + (12 if rng.rand() < 0.4 else 0)
        add(_tone(440 * 2 ** ((note - 69) / 12), beat * 0.9, 0.09, attack=0.03, release=0.25, vib=0.004),
            t0, 1.0)
        # bas: vuruşun kökü, bir oktav aşağı
        root = ch[0] - 12
        add(_tone(440 * 2 ** ((root - 69) / 12), beat * 0.9, 0.14, attack=0.02, release=0.2), t0)
        if b % 2 == 0:
            add(_kick(), t0, 0.55)
        if b % 2 == 1:
            add(_noise(0.12, 0.25), t0)
        add(_noise(0.04, 0.05), t0 + beat / 2)

    mix = mix[:int(SR * seconds)]
    fi, fo = int(SR * 0.8), int(SR * 1.5)
    mix[:fi] *= np.linspace(0, 1, fi)
    mix[-fo:] *= np.linspace(1, 0, fo)
    mix = np.tanh(mix * 1.2) / (np.max(np.abs(mix)) + 1e-9) * 0.8
    st = np.stack([mix, np.roll(mix, int(SR * 0.012))], axis=1)
    with wave.open(path, 'wb') as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((st * 32767).astype(np.int16).tobytes())


def _ticker_filter(tw, src_label, out_label, ticker_label):
    return (f"[{src_label}][{ticker_label}]overlay=x='-mod(t*{SPEED}\\,{tw})':y={TICK_Y}[{out_label}]")


def story_video(video, headline, out, sure=10, v=0):
    png = out[:-4] + '_kat.png'
    tpng, tw = ticker_png(out[:-4] + '_bant.png')
    wav = out[:-4] + '_muzik.wav'
    static_overlay(headline).save(png)
    music(wav, sure, varyant=os.path.basename(out))
    fc = (f'[0:v]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps=30,trim=duration={sure},'
          f'setpts=PTS-STARTPTS[v];[v][1:v]overlay=0:0[a];'
          f'[a][2:v]overlay=x=\'-mod(t*{SPEED}\\,{tw})\':y={TICK_Y},format=yuv420p[o]')
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-stream_loop', '-1', '-i', video, '-i', png, '-i', tpng,
                    '-i', wav, '-filter_complex', fc, '-map', '[o]', '-map', '3:a', '-t', str(sure),
                    '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '23', '-c:a', 'aac', '-b:a', '128k',
                    '-movflags', '+faststart', out], check=True)
    for p in (png, tpng, wav):
        os.remove(p)


def reel_build(name, slides, photo, outro_head):
    tmp = os.path.join(ROOT, 'reels', name + '_tmp')
    os.makedirs(tmp, exist_ok=True)
    tpng, tw = ticker_png(os.path.join(tmp, 'bant.png'))
    SL, LAST = 3.2, 3.0
    total = len(slides) * SL + LAST
    parts = []
    for k, (video, head) in enumerate(slides):
        png = os.path.join(tmp, f'k{k}.png')
        static_overlay(head).save(png)
        seg = os.path.join(tmp, f's{k}.mp4')
        vp = os.path.join(ROOT, 'videolar', video)
        dur = float(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration',
                                             '-of', 'csv=p=0', vp]).decode().strip())
        ss = min(1.0, max(0.0, dur - SL))
        fc = (f'[0:v]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps=30,'
              f'trim=duration={SL},setpts=PTS-STARTPTS,tpad=stop_mode=clone:stop_duration={SL}[v];'
              f'[v][1:v]overlay=0:0[a];[a][2:v]overlay=x=\'-mod(t*{SPEED}\\,{tw})\':y={TICK_Y},'
              f'trim=duration={SL},format=yuv420p[o]')
        subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-ss', str(ss), '-i', vp, '-i', png, '-i', tpng,
                        '-filter_complex', fc, '-map', '[o]', '-an', '-c:v', 'libx264', '-preset', 'veryfast',
                        '-crf', '22', seg], check=True)
        parts.append(seg)
    # kapanış: fotoğraf + aynı düzen (kayan telefon bandı dahil)
    ph = Image.open(os.path.join(ROOT, 'fotograflar', photo)).convert('RGB')
    r = max(W / ph.width, H / ph.height)
    ph = ph.resize((int(ph.width * r), int(ph.height * r)), Image.LANCZOS)
    x0, y0 = (ph.width - W) // 2, (ph.height - H) // 2
    ph = ph.crop((x0, y0, x0 + W, y0 + H)).convert('RGBA')
    ph.alpha_composite(static_overlay(outro_head))
    endp = os.path.join(tmp, 'kapanis.png')
    ph.convert('RGB').save(endp)
    seg = os.path.join(tmp, 'son.mp4')
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-loop', '1', '-i', endp, '-i', tpng, '-t', str(LAST),
                    '-filter_complex', f'[0:v]fps=30,format=rgba[b];[b][1:v]overlay=x=\'-mod(t*{SPEED}\\,{tw})\':y={TICK_Y},format=yuv420p[o]',
                    '-map', '[o]', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '22', seg], check=True)
    parts.append(seg)
    lst = os.path.join(tmp, 'liste.txt')
    open(lst, 'w').write(''.join(f"file '{p}'\n" for p in parts))
    silent = os.path.join(tmp, 'sessiz.mp4')
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', lst,
                    '-c', 'copy', silent], check=True)
    wav = os.path.join(tmp, 'muzik.wav')
    music(wav, total, varyant=name)
    out = os.path.join(ROOT, 'reels', name + '.mp4')
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', silent, '-i', wav, '-map', '0:v', '-map', '1:a',
                    '-shortest', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '128k', '-movflags', '+faststart', out],
                   check=True)
    import shutil
    shutil.rmtree(tmp)
    return out
