"""Sade ve az yazılı story / Reels düzeni: küçük logo, alt tarafta tek koyu geçiş, üç kısa satır."""
import os
import subprocess

from PIL import Image, ImageDraw

import muzik
import reel
import story

W, H = 1080, 1920
ROOT = os.path.dirname(os.path.abspath(__file__))


def overlay(headline):
    ov = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    # alt tarafta yumuşak koyu geçiş (videonun üst yarısı tamamen açık)
    g = Image.new('L', (1, H))
    for y in range(H):
        t = max(0.0, (y - 1180) / (H - 1180))
        g.putpixel((0, y), int(min(1.0, t * 1.15) * 190))
    ov.paste(Image.new('RGBA', (W, H), (0, 0, 0, 255)), (0, 0), g.resize((W, H)))
    d = ImageDraw.Draw(ov)
    # küçük logo, sol üst
    L = 120
    lg = Image.open(story.LOGO).convert('RGB').resize((L, L), Image.LANCZOS)
    m = Image.new('L', (L * 4, L * 4), 0)
    ImageDraw.Draw(m).ellipse((0, 0, L * 4, L * 4), fill=255)
    m = m.resize((L, L), Image.LANCZOS)
    d.ellipse((58, 88, 58 + L + 8, 88 + L + 8), fill=(255, 255, 255, 255))
    ov.paste(lg, (62, 92), m)
    M = 70
    fh = story.font('Poppins-Bold.ttf', 74)
    hl = story.wrap(d, headline, fh, W - 2 * M)
    y = 1520 - (len(hl) - 1) * 84
    for line in hl:
        d.text((M, y), line, font=fh, fill=story.CREAM + (255,))
        y += 84
    y += 26
    d.text((M, y), "5.000 TL'den başlayan fiyatlarla", font=story.font('Poppins-Bold.ttf', 40),
           fill=story.GOLD + (255,))
    y += 58
    d.text((M, y), 'Kesim ve paketleme ücretsiz  •  0533 778 83 03', font=story.font('Poppins-Medium.ttf', 34),
           fill=story.CREAM + (255,))
    return ov


def story_video(video, headline, out, sure=10, v=0):
    png = out[:-4] + '_kat.png'
    wav = out[:-4] + '_muzik.wav'
    overlay(headline).save(png)
    muzik.make(wav, sure, varyant=os.path.basename(out))
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-stream_loop', '-1', '-i', video, '-i', png, '-i', wav,
                    '-filter_complex',
                    f'[0:v]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps=30,trim=duration={sure},'
                    f'setpts=PTS-STARTPTS[v];[v][1:v]overlay=0:0,format=yuv420p[o]',
                    '-map', '[o]', '-map', '2:a', '-t', str(sure), '-c:v', 'libx264', '-preset', 'veryfast',
                    '-crf', '23', '-c:a', 'aac', '-b:a', '128k', '-movflags', '+faststart', out], check=True)
    os.remove(png)
    os.remove(wav)


def reel_build(name, slides, photo, outro_head, tema=None):
    tmp = os.path.join(ROOT, 'reels', name + '_tmp')
    os.makedirs(tmp, exist_ok=True)
    parts = []
    SL = 3.2
    for k, (video, head) in enumerate(slides):
        png = os.path.join(tmp, f'k{k}.png')
        overlay(head).save(png)
        seg = os.path.join(tmp, f's{k}.mp4')
        vp = os.path.join(ROOT, 'videolar', video)
        dur = float(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration',
                                             '-of', 'csv=p=0', vp]).decode().strip())
        ss = min(1.0, max(0.0, dur - SL))
        subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-ss', str(ss), '-i', vp, '-i', png,
                        '-filter_complex',
                        f'[0:v]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps=30,'
                        f'trim=duration={SL},setpts=PTS-STARTPTS,tpad=stop_mode=clone:stop_duration={SL}[v];'
                        f'[v][1:v]overlay=0:0,trim=duration={SL},format=yuv420p[o]',
                        '-map', '[o]', '-an', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '22', seg],
                       check=True)
        parts.append(seg)
    # kapanış: fotoğraf + logo + iletişim
    endp = os.path.join(tmp, 'kapanis.jpg')
    ph = Image.open(os.path.join(ROOT, 'fotograflar', photo)).convert('RGB')
    r = max(W / ph.width, H / ph.height)
    ph = ph.resize((int(ph.width * r), int(ph.height * r)), Image.LANCZOS)
    ph = ph.crop(((ph.width - W) // 2, (ph.height - H) // 2, (ph.width - W) // 2 + W, (ph.height - H) // 2 + H))
    ov = overlay(outro_head)
    ph = ph.convert('RGBA')
    ph.alpha_composite(ov)
    ph.convert('RGB').save(endp, quality=92)
    seg = os.path.join(tmp, 'son.mp4')
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-loop', '1', '-i', endp, '-t', '3.0',
                    '-vf', 'fps=30,format=yuv420p', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '22', seg],
                   check=True)
    parts.append(seg)
    lst = os.path.join(tmp, 'liste.txt')
    open(lst, 'w').write(''.join(f"file '{p}'\n" for p in parts))
    out = os.path.join(ROOT, 'reels', name + '.mp4')
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'concat', '-safe', '0', '-i', lst,
                    '-c', 'copy', '-movflags', '+faststart', out], check=True)
    reel.add_music(out)
    import shutil
    shutil.rmtree(tmp)
    return out
