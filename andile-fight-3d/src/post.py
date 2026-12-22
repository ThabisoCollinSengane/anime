"""python post.py frames_dir out_dir W H a b [step]  -> grade, bloom, anime impact FX, subtitles, title, letterbox"""
import sys, os, math, numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from scipy.ndimage import gaussian_filter, map_coordinates
import ast, re
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'shots.py')).read()
SHOTS = ast.literal_eval(re.search(r'SHOTS = (\[.*?\])\n', src).group(1)); START = {}; t = 0
for n, d in SHOTS: START[n] = t; t += d
TOTAL = t; F = '/usr/share/fonts/opentype/inter/'
ss = lambda a, b, x: (lambda t: t*t*(3-2*t))(min(1, max(0, (x-a)/(b-a))))
# global frame, strength, impact point (fraction of frame), full impact frame?
HIT = [(276, .55, (.56, .52), 0), (288, .6, (.56, .52), 0), (301, .8, (.60, .32), 0), (324, 1.3, (.50, .33), 1), (360, 1.1, (.43, .33), 1), (470, 1.5, (.64, .30), 1), (520, 1.4, (.58, .62), 1)]
SUBS = [(97, 122, 'Awudluli lapha.', "You're not getting past."), (155, 176, 'Sizobona.', "We'll see.")]
def font(n, s): return ImageFont.truetype(F+n+'.otf', int(s))
def grade(a):
    a = a**.94; l = a@np.array([.3, .59, .11], np.float32); a = l[..., None]+(a-l[..., None])*1.24
    a = np.clip(a, 0, 1); a = a*(1-.30*.5)+.30*.5*(a*a*(3-2*a))*1.0; a = np.clip((a-.018)*1.09, 0, None)
    w = np.clip((l-.25)/.6, 0, 1)[..., None]; return a*(1+w*np.array([.075, .012, -.075], np.float32))*(1+(1-w)*np.array([-.035, .0, .045], np.float32))
def bloom(a, W):
    s = a[::4, ::4]; l = s.max(2, keepdims=True); b = s*np.clip((l-.74)/.26, 0, 1); k = W/1920
    b = sum(np.stack([gaussian_filter(b[..., c], g*k) for c in range(3)], 2)*w for g, w in ((5, .20), (18, .22), (55, .26)))
    b = np.asarray(Image.fromarray((np.clip(b, 0, 1)*255).astype(np.uint8)).resize((a.shape[1], a.shape[0]), Image.BICUBIC), np.float32)/255
    return 1-(1-np.clip(a, 0, 1))*(1-b*np.array([1.05, .92, .72], np.float32))
def radial(im, c, amt, n=7):
    """zoom blur towards the impact point"""
    W, H = im.size; acc = np.zeros((H, W, 3), np.float32)
    for k in range(n):
        s = 1+amt*k/(n-1); w, h = W/s, H/s; x, y = c[0]*(W-w), c[1]*(H-h); acc += np.asarray(im.resize((W, H), Image.BILINEAR, box=(x, y, x+w, y+h)), np.float32)
    return Image.fromarray((acc/n).astype(np.uint8))
def lines(W, H, c, seed, dens=70, r0=.30, col=255):
    """tapered ink speed lines converging on a point"""
    r = np.random.default_rng(seed); m = Image.new('L', (W, H), 0); d = ImageDraw.Draw(m); cx, cy = c[0]*W, c[1]*H; R = 1.3*W
    for _ in range(dens):
        a = r.random()*2*math.pi; w = .002+.012*r.random()**2; q = H*(r0+.45*r.random()); d.polygon([(cx+q*math.cos(a), cy+q*.8*math.sin(a)), (cx+R*math.cos(a-w), cy+R*math.sin(a-w)), (cx+R*math.cos(a+w), cy+R*math.sin(a+w))], fill=col)
    return np.asarray(m, np.float32)/255
def streaks(W, H, seed, y0, y1, n=40):
    r = np.random.default_rng(seed); m = Image.new('L', (W, H), 0); d = ImageDraw.Draw(m)
    for _ in range(n): y = H*(y0+(y1-y0)*r.random()); x = W*r.random(); L = W*(.15+.45*r.random()); h = H*(.0008+.003*r.random()**2); d.polygon([(x, y), (x+L, y-h), (x+L*1.1, y), (x+L, y+h)], fill=230)
    return np.asarray(m.filter(ImageFilter.GaussianBlur(W/2400)), np.float32)/255
def spaced(d, x, y, s, f, tr, fill, stroke=0, sf=None):
    for ch in s: d.text((x, y), ch, font=f, fill=fill, stroke_width=stroke, stroke_fill=sf); x += d.textlength(ch, font=f)+tr
    return x
def width(d, s, f, tr): return sum(d.textlength(c, font=f)+tr for c in s)-tr
def title(im, i, W, H):
    """i = frames since the title hits"""
    k = H/1080; L = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(L); f = font('Inter-BlackItalic', 235*k); tr = -4*k; w = width(d, 'ANDILE', f, tr); x, y = W*.955-w, H*.135
    spaced(d, x, y, 'ANDILE', f, tr, (255, 250, 240, 255)); f2 = font('Inter-SemiBold', 34*k); s = 'DURBAN, KWAZULU-NATAL'; tr2 = 7*k; a2 = int(255*ss(8, 18, i)); spaced(d, W*.955-width(d, s, f2, tr2), y+278*k, s, f2, tr2, (255, 250, 240, a2))
    al = L.getchannel('A'); sh = Image.new('RGBA', (W, H), (12, 26, 58, 0)); sh.putalpha(al.filter(ImageFilter.GaussianBlur(16*k)).point(lambda v: int(v*.55)))
    s = 1+.55*(1-min(1, i/4))**2; al2 = min(1, (i+1)/3)
    if s > 1.001: w_, h_ = W/s, H/s; bx = (.70*(W-w_), .27*(H-h_)); L = L.resize((W, H), Image.BICUBIC, box=(*bx, bx[0]+w_, bx[1]+h_))
    if al2 < 1: L.putalpha(L.getchannel('A').point(lambda v: int(v*al2)))
    im = im.convert('RGBA'); im.alpha_composite(sh); im.alpha_composite(L); return im.convert('RGB')
def process(fr, path, W, H):
    im = Image.open(path).convert('RGB').resize((W, H), Image.LANCZOS); shot = [n for n in START if START[n] <= fr][-1]; i = fr-START[shot]; k = H/1080
    im = im.filter(ImageFilter.UnsharpMask(2.0*k, 70, 2)); a = bloom(grade(np.asarray(im, np.float32)/255), W); im = Image.fromarray((np.clip(a, 0, 1)*255).astype(np.uint8))
    for (h, s, c, full) in HIT:
        j = fr-h; same = [n for n in START if START[n] <= h][-1] == shot
        if not same or j < -1 or j > 9: continue
        if j >= 0:
            e = 0 if full and j == 0 else s*math.exp(-j/2.6); im = radial(im, c, .10*e) if e else im
            if e > .25: q = np.asarray(im).copy(); o = max(1, int(7*e*k)); q[:, o:, 0] = q[:, :-o, 0].copy(); q[:, :-o, 2] = q[:, o:, 2].copy(); im = Image.fromarray(q)
        A = np.asarray(im, np.float32)/255
        if full and j == 0:      # two-tone impact frame
            l = A@np.array([.3, .59, .11], np.float32); m = np.clip((l-.36)*9, 0, 1)[..., None]; A = (1-m)*np.array([1., .97, .90])+m*np.array([.07, .10, .24]); z = lines(W, H, c, fr, 110, .22)[..., None]*m; A = A*(1-z)+z*np.array([1., .80, .38])
        elif full and j == 1: z = lines(W, H, c, fr, 110, .26)[..., None]; A = A*.35+.65*np.array([1., .95, .86])*(.5+.5*A.max(2, keepdims=True)); A = A*(1-z*.9)+z*.9*np.array([.07, .10, .24])
        elif 0 <= j < (7 if full else 3): z = lines(W, H, c, fr, 80, .34+.05*j)[..., None]*(.75*(1-j/8)); A = A*(1-z)+z
        im = Image.fromarray((np.clip(A, 0, 1)*255).astype(np.uint8))
    sp = {'S04': ss(20, 26, i)*.55, 'S08': ss(11, 14, i)*(1-ss(22, 32, i))*.7, 'S11': ss(0, 3, i)*(1-ss(18, 21, i))*.0}.get(shot, 0)
    if sp > .02: z = streaks(W, H, fr, .14, .86)[..., None]*sp; im = Image.fromarray(np.asarray(np.clip(np.asarray(im)*(1-z)+255*z, 0, 255), np.uint8))
    if shot == 'S11' and 0 <= i < 18: z = lines(W, H, (.52, .52), fr, 60, .42)[..., None]*.55; im = Image.fromarray(np.uint8(np.asarray(im)*(1-z)+255*z))
    a = np.asarray(im, np.float32); yy, xx = np.mgrid[-1:1:H*1j, -1:1:W*1j]; a = a*(1-.26*np.clip((xx**2*.8+yy**2*.7)-.35, 0, 1))[..., None]+np.random.default_rng(fr).normal(0, 2.0, (H, W, 1)); im = Image.fromarray(np.uint8(np.clip(a, 0, 255)))
    if shot == 'S12' and i >= 50: im = title(im, i-50, W, H)
    bar = int(H*.075); d = ImageDraw.Draw(im); d.rectangle((0, 0, W, bar), fill=0); d.rectangle((0, H-bar, W, H), fill=0)
    al = ss(16, 26, fr)*(1-ss(62, 72, fr))
    if al > 0:
        L = Image.new('RGBA', (W, H), (0, 0, 0, 0)); dd = ImageDraw.Draw(L); f = font('Inter-ExtraBold', 62*k); g = font('Inter-SemiBold', 30*k); dd.text((W*.055, H*.755), 'Durban', font=f, fill=(255, 250, 240, 255)); dd.text((W*.056, H*.830), 'North Beach, KwaZulu-Natal', font=g, fill=(255, 250, 240, 255))
        s = Image.new('RGBA', (W, H), (4, 12, 30, 0)); s.putalpha(L.getchannel('A').filter(ImageFilter.GaussianBlur(9*k)).point(lambda v: int(min(255, v*1.3)*al))); L.putalpha(L.getchannel('A').point(lambda v: int(v*al))); im = im.convert('RGBA'); im.alpha_composite(s); im.alpha_composite(L); im = im.convert('RGB')
    for (p, q, z, e) in SUBS:
        if p <= fr < q:
            d = ImageDraw.Draw(im); f = font('Inter-SemiBoldItalic', 46*k); g = font('Inter-SemiBold', 34*k)
            for s, ff, y, col in ((z, f, .800, (255, 236, 190)), (e, g, .856, (255, 255, 255))): d.text(((W-d.textlength(s, font=ff))/2, H*y), s, font=ff, fill=col, stroke_width=int(3*k)+1, stroke_fill=(8, 12, 24))
    fd = ss(-1, 8, fr)*(1-ss(TOTAL-14, TOTAL-2, fr))
    return im if fd >= 1 else Image.fromarray(np.uint8(np.asarray(im)*fd))
if __name__ == '__main__':
    src_, out, W, H, a, b = sys.argv[1], sys.argv[2], *map(int, sys.argv[3:7]); st = int(sys.argv[7]) if len(sys.argv) > 7 else 1; os.makedirs(out, exist_ok=True)
    for fr in range(a, b, st):
        p = f'{src_}/f{fr:04d}.png'
        if os.path.exists(p): process(fr, p, W, H).save(f'{out}/p{fr:04d}.png', compress_level=1)
