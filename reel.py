"""Fotoğraflardan Reels videosu (1080x1920, 30 fps, yavaş yakınlaşma + yazı + kapanış kartı).

reels/<ad>.json dosyasındaki tanımdan reels/<ad>.mp4 üretir:
{"slaytlar": [["foto04.jpg", "Üst yazı", "Büyük başlık"], ...],
 "kapanis": ["foto17.jpg", "Etiket", "Başlık", "Metin"]}
"""
import json
import os
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageOps

import story

ROOT = os.path.dirname(os.path.abspath(__file__))
W, H, FPS = 1080, 1920, 30
SLIDE, LAST, FADE = 3.2, 4.0, 0.5
CREAM = story.CREAM


def overlay(top, head, v=None, sablon=None):
    """Şeffaf yazı katmanı: üstte logo, ortanın altında yeşil bant üzerinde yazı."""
    if story.sade_aktif():
        import sablonlar
        return sablonlar.overlay(sablon or 'sade', head, v, hareketli=True)
    ov = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    # alt kısım yeşil geçiş
    grad = Image.new('L', (1, H))
    for y in range(H):
        a = 0 if y < H * 0.36 else min(1, (y - H * 0.36) / (H * 0.20)) ** 1.1 * 238
        a = max(a, max(0, 1 - y / 480) * 150)
        grad.putpixel((0, y), int(a))
    ov.paste(Image.new('RGBA', (W, H), story.GREEN + (255,)), (0, 0), grad.resize((W, H)))
    d = ImageDraw.Draw(ov)

    L = 170
    logo = Image.open(story.LOGO).convert('RGB').resize((L, L), Image.LANCZOS)
    m = Image.new('L', (L * 4, L * 4), 0)
    ImageDraw.Draw(m).ellipse((0, 0, L * 4, L * 4), fill=255)
    m = m.resize((L, L), Image.LANCZOS)
    lx, ly = (W - L - 12) // 2, 170
    d.ellipse((lx, ly, lx + L + 12, ly + L + 12), fill=CREAM + (255,))
    ov.paste(logo, (lx + 6, ly + 6), m)

    kamp = story.variant(v)
    d = ImageDraw.Draw(ov)
    if kamp.get('serit'):
        story.ribbon(d, ly + L + 12 + 20, kamp['serit'], size=38)

    M = 80
    fh = story.font('Poppins-Bold.ttf', 92)
    ft = story.font('Poppins-Medium.ttf', 38)
    hl = story.wrap(d, head, fh, W - 2 * M - 120)
    y = 1040 - (len(hl) - 1) * 104
    x = M
    for ch in top.upper():
        d.text((x, y), ch, font=ft, fill=story.GOLD + (255,))
        x += d.textlength(ch, font=ft) + 5
    y += 62
    for line in hl:
        d.text((M, y), line, font=fh, fill=CREAM + (255,))
        y += 104
    y += 20
    y = story.price_block(d, M, y, big=64) + 22
    d.text((M, y), 'Kesim ücretsiz  •  Kredi kartı  •  Ankara içi eve hizmet',
           font=story.font('Poppins-Medium.ttf', 30), fill=CREAM + (255,))
    y += 52
    d.text((M, y), 'WhatsApp: ' + story.CFG['whatsapp'], font=story.font('Poppins-Bold.ttf', 44),
           fill=CREAM + (255,))
    return ov


def base_photo(path, xbias, ybias, scale=1.12):
    im = ImageOps.exif_transpose(Image.open(path)).convert('RGB')
    return story.cover(im, int(W * scale), int(H * scale), ybias, xbias)


def slide_frames(path, xbias, ybias, top, head, n, zoom_in=True, v=None, sablon=None):
    big = base_photo(path, xbias, ybias)
    ov = overlay(top, head, v, sablon)
    BW, BH = big.size
    for i in range(n):
        t = i / max(1, n - 1)
        z = (1 - t) if zoom_in else t           # 1 -> tüm görüntü, 0 -> en yakın
        cw = int(W + (BW - W) * z)
        ch = int(H + (BH - H) * z)
        x0 = (BW - cw) // 2
        y0 = (BH - ch) // 2
        fr = big.crop((x0, y0, x0 + cw, y0 + ch)).resize((W, H), Image.BILINEAR).convert('RGBA')
        fr.alpha_composite(ov)
        yield np.asarray(fr.convert('RGB'))


def build_video(name, spec):
    """Videolardan Reels: her slayt 3,5 sn video + yazı katmanı, sonda kapanış kartı, gömülü müzik."""
    tema = spec.get('tema')
    tmp = os.path.join(ROOT, 'reels', name + '_tmp')
    os.makedirs(tmp, exist_ok=True)
    parts = []
    for k, (video, top, head) in enumerate(spec['slaytlar']):
        story.set_tema(tema)
        png = os.path.join(tmp, f'k{k}.png')
        overlay(top, head, (spec.get('v', 0) + k) if 'v' in spec else None, spec.get('sablon')).save(png)
        seg = os.path.join(tmp, f's{k}.mp4')
        vp = os.path.join(ROOT, 'videolar', video)
        dur = float(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration',
                                             '-of', 'csv=p=0', vp]).decode().strip())
        ss = min(1.0, max(0.0, dur - SLIDE))
        subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-ss', str(ss), '-i', vp, '-i', png,
                        '-filter_complex',
                        f'[0:v]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps={FPS},'
                        f'trim=duration={SLIDE},setpts=PTS-STARTPTS,tpad=stop_mode=clone:stop_duration={SLIDE}[v];'
                        f'[v][1:v]overlay=0:0,trim=duration={SLIDE},format=yuv420p[o]',
                        '-map', '[o]', '-an', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '22', seg],
                       check=True)
        parts.append(seg)
    photo, lab, head, body = spec['kapanis']
    xb, yb = story.CFG['kirpma'].get(photo, [0.5, 0.35])
    endp = os.path.join(tmp, 'kapanis.jpg')
    story.make(os.path.join(ROOT, 'fotograflar', photo), lab, head, body, endp, ybias=yb, xbias=xb, tema=tema,
               v=(spec['v'] + 5) if 'v' in spec else None, sablon=spec.get('sablon'), hareketli=True)
    seg = os.path.join(tmp, 'son.mp4')
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-loop', '1', '-i', endp, '-t', str(LAST),
                    '-vf', f'fps={FPS},format=yuv420p', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '22', seg],
                   check=True)
    parts.append(seg)
    lst = os.path.join(tmp, 'liste.txt')
    open(lst, 'w').write(''.join(f"file '{p}'\n" for p in parts))
    out = os.path.join(ROOT, 'reels', name + '.mp4')
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', lst,
                    '-c', 'copy', '-movflags', '+faststart', out], check=True)
    _etiket(out, spec.get('sablon'))
    add_music(out)
    import shutil
    shutil.rmtree(tmp)
    print(out, file=sys.stderr)


def build(name):
    spec = json.load(open(os.path.join(ROOT, 'reels', name + '.json'), encoding='utf-8'))
    if spec.get('video'):
        return build_video(name, spec)
    tema = spec.get('tema')
    story.set_tema(tema)
    crop = story.CFG['kirpma']
    seq = []
    for k, (photo, top, head) in enumerate(spec['slaytlar']):
        xb, yb = crop.get(photo, [0.5, 0.35])
        seq.append(list(slide_frames(os.path.join(ROOT, 'fotograflar', photo), xb, yb, top, head,
                                     int(SLIDE * FPS), zoom_in=(k % 2 == 0),
                                     v=(spec.get('v', 0) + k) if 'v' in spec else None, sablon=spec.get('sablon'))))
    photo, lab, head, body = spec['kapanis']
    xb, yb = crop.get(photo, [0.5, 0.35])
    endp = os.path.join(ROOT, 'reels', name + '_kapanis.jpg')
    story.make(os.path.join(ROOT, 'fotograflar', photo), lab, head, body, endp, ybias=yb, xbias=xb, tema=tema,
               v=(spec['v'] + 5) if 'v' in spec else None, sablon=spec.get('sablon'), hareketli=True)
    story.set_tema(tema)
    end = np.asarray(Image.open(endp).convert('RGB'))
    seq.append([end] * int(LAST * FPS))

    out = os.path.join(ROOT, 'reels', name + '.mp4')
    p = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24',
                          '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                          '-f', 'lavfi', '-i', 'anullsrc=r=44100:cl=stereo', '-shortest',
                          '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '20', '-pix_fmt', 'yuv420p',
                          '-c:a', 'aac', '-b:a', '128k', '-movflags', '+faststart', out],
                         stdin=subprocess.PIPE)
    nf = int(FADE * FPS)
    for k, frames in enumerate(seq):
        body_frames = frames if k == len(seq) - 1 else frames[:-nf]
        start = nf if k > 0 else 0
        if k > 0:
            prev = seq[k - 1][-nf:]
            for i in range(nf):
                a = (i + 1) / (nf + 1)
                p.stdin.write((prev[i] * (1 - a) + frames[i] * a).astype(np.uint8).tobytes())
        for fr in body_frames[start:]:
            p.stdin.write(fr.tobytes())
    p.stdin.close()
    p.wait()
    _etiket(out, spec.get('sablon'))
    add_music(out)
    print(out, file=sys.stderr)


# Instagram/Facebook'un sorunsuz işlemesi için tek tip çıkış: H.264 High, yuv420p, 30 fps CFR,
# BT.709 renk etiketi, sabit GOP, AAC 48 kHz. (Telefon videoları HLG/BT.2020 geliyor; kapanış
# kartıyla birleşince akış ortasında format değişiyor ve Meta 'Video Transcoding Fatal' veriyordu.)
VF_NORM = 'setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709:range=tv,format=yuv420p,fps=30'
ENC_NORM = ['-c:v', 'libx264', '-preset', 'veryfast', '-crf', '21', '-profile:v', 'high', '-level', '4.1',
            '-g', '60', '-keyint_min', '60', '-sc_threshold', '0',
            '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709',
            '-c:a', 'aac', '-b:a', '160k', '-ar', '48000', '-ac', '2', '-movflags', '+faststart']


def normalize(path):
    tmp = path[:-4] + '_norm.mp4'
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', path, '-vf', VF_NORM] + ENC_NORM + [tmp], check=True)
    os.replace(tmp, path)


def _etiket(path, sablon=None):
    import hareket
    import sablonlar
    if story.sade_aktif() and hareket.ayar():
        hareket.videoya_ekle(path, y=sablonlar.ETIKET_Y.get(sablon or 'sade'))


def _sure(path):
    return float(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration',
                                          '-of', 'csv=p=0', path]).decode().strip())


def seslendirme():
    """ayarlar.json "seslendirme" açıksa ve dosya varsa ayarları döndürür, yoksa None."""
    s = story.CFG.get('seslendirme') or {}
    if not s.get('aktif'):
        return None
    f = os.path.join(ROOT, s.get('dosya', ''))
    return dict(s, yol=f) if os.path.isfile(f) else None


def add_music(path):
    """Videoya telifsiz fon müziği (ve ayarlıysa seslendirme) gömer.
    Seslendirme varsa video, kapanış kartı uzatılarak seslendirme bitene kadar sürer; müzik kısılır."""
    import muzik
    dur = _sure(path)
    ses = seslendirme()
    bas = 0.0
    if ses:
        bas = float(ses.get('baslangic', 0.3))
        dur = max(dur, bas + _sure(ses['yol']) + float(ses.get('son_bosluk', 0.7)))
    wav = path[:-4] + '_muzik.wav'
    tmp = path[:-4] + '_tmp.mp4'
    muzik.make(wav, dur, varyant=os.path.basename(path))
    if ses:
        mv = float(ses.get('muzik_seviyesi', 0.25))
        ms = int(bas * 1000)
        fc = (f'[0:v]tpad=stop_mode=clone:stop_duration={dur:.2f},trim=duration={dur:.2f},{VF_NORM}[v];'
              f'[1:a]volume={mv}[m];[2:a]aresample=48000,aformat=channel_layouts=stereo,'
              f'adelay={ms}|{ms},volume=1.0[s];'
              f'[m][s]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.95[a]')
        subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', path, '-i', wav, '-i', ses['yol'],
                        '-filter_complex', fc, '-map', '[v]', '-map', '[a]'] + ENC_NORM +
                       ['-t', f'{dur:.2f}', tmp], check=True)
    else:
        subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', path, '-i', wav, '-map', '0:v', '-map', '1:a',
                        '-vf', VF_NORM] + ENC_NORM + ['-shortest', tmp], check=True)
    os.replace(tmp, path)
    os.remove(wav)


if __name__ == '__main__' and len(sys.argv) > 1 and sys.argv[1] == '--muzik':
    for f in sys.argv[2:]:
        add_music(f)
    sys.exit(0)


if __name__ == '__main__':
    for n in sys.argv[1:]:
        build(n)
