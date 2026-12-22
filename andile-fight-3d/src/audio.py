"""python audio.py out.wav  -> score + sound effects synthesised in numpy, locked to the cut (120 bpm = 12 frames a beat)"""
import sys, numpy as np
from scipy.signal import butter, sosfilt, fftconvolve
from scipy.io import wavfile
SR = 44100; DUR = 651/24; N = int(DUR*SR); rng = np.random.default_rng(3); fr = lambda f: f/24
music = np.zeros((N, 2)); fx = np.zeros((N, 2)); amb = np.zeros((N, 2))
tt = lambda d: np.arange(int(d*SR))/SR
def add(bus, s, t, g=1., pan=0.):
    a = int(t*SR); s = s[max(0, -a):]; a = max(a, 0); s = s[:max(0, N-a)]; bus[a:a+len(s), 0] += s*g*np.sqrt((1-pan)/2)*1.41; bus[a:a+len(s), 1] += s*g*np.sqrt((1+pan)/2)*1.41
def flt(x, lo=None, hi=None, o=2):
    if lo: x = sosfilt(butter(o, lo, 'high', fs=SR, output='sos'), x)
    if hi: x = sosfilt(butter(o, hi, 'low', fs=SR, output='sos'), x)
    return x
nz = lambda d: rng.normal(size=int(d*SR))
def kick(d=.42, f=50): t = tt(d); return np.tanh(2.2*np.sin(2*np.pi*(f*t+30*(1-np.exp(-t*34))/8))*np.exp(-t*8.5))+.25*flt(nz(d), 2000)*np.exp(-t*260)
def tom(f=92, d=.5): t = tt(d); return np.tanh(1.8*np.sin(2*np.pi*(f*t+f*.35*(1-np.exp(-t*22))/22))*np.exp(-t*7))+.12*flt(nz(d), 300, 1800)*np.exp(-t*40)
def clap(): t = tt(.25); return flt(nz(.25), 900, 6500)*(np.exp(-t*24)+.6*np.exp(-((t-.012)/.004)**2)+.6*np.exp(-((t-.024)/.004)**2))*.5
def hat(d=.05): t = tt(d); return flt(nz(d), 7000)*np.exp(-t*90)*.3
def whoosh(d=.4, lo=300, hi=3000, pk=.6):
    x = nz(d); t = np.linspace(0, 1, len(x)); e = np.exp(-((t-pk)/.2)**2); a = flt(x, lo, hi*.5); b = flt(x, hi*.5, hi); return (a+b*t)*e*.55
def punch(s=1.):
    t = tt(.6); return np.tanh((1.5*np.sin(2*np.pi*(58*t+4.2*(1-np.exp(-t*28))))*np.exp(-t*9)+1.1*flt(nz(.6), 200, 2600)*np.exp(-t*46)+.8*flt(nz(.6), 2500, 8000)*np.exp(-t*120))*(1+s))*.8
def boom(d=2.6, f=36): t = tt(d); return np.tanh(2.*np.sin(2*np.pi*(f*t+6*(1-np.exp(-t*7))))*np.exp(-t*1.7))+.5*flt(nz(d), 40, 500)*np.exp(-t*4)
def splash(d=2.2, a=.06): t = tt(d); return flt(nz(d), 500, 7000)*np.minimum(1, t/a)*np.exp(-np.maximum(0, t-a)*2.1)*.5
def saw(f, d, det=.006):
    t = tt(d); return sum(2*((f*(1+k*det)*t+rng.random()) % 1)-1 for k in (-1.5, -.5, .5, 1.5))/4
def pad(notes, d, hi=900, att=.4, rel=.8):
    x = flt(sum(saw(f, d) for f in notes), 60, hi); t = tt(d); return x*np.minimum(1, t/att)*np.minimum(1, (d-t)/rel)*.5
def stab(notes, d=.5, hi=2600): t = tt(d); return flt(sum(saw(f, d) for f in notes), 70, hi)*np.exp(-t*5)*.6
m = lambda k: 440*2**((k-69)/12)
# ---- ambience: swell + wind, all the way through
t = np.arange(N)/SR; sw = .5+.5*np.sin(2*np.pi*t/5.3-1.2); w = flt(rng.normal(size=N), 90, 900)*(.35+.65*sw**2)*.11+flt(rng.normal(size=N), 1500, 5000)*sw**3*.022; q = flt(rng.normal(size=N), 250, 700)*.04*(.6+.4*np.sin(t*1.1))
v = np.interp(t, [0, .3, 3, 4, 7.5, 24, 26, DUR], [0, 1.7, 1.2, .8, .55, .7, 1.2, 0]); amb[:, 0] += (w+q)*v; amb[:, 1] += (np.roll(w, 700)+np.roll(q, 9000))*v
# ---- intro: low drone in D minor, footsteps as drums
add(music, pad([m(38), m(45), m(50)], 7.7, 480, 2., .3), 0, .42); add(music, pad([m(57), m(62), m(65)], 4.5, 1300, 2.4, .4), 3.2, .20)
for k, f in enumerate((77, 87, 97, 107, 117, 127)): add(fx, tom(56, .5), fr(f), .55); add(fx, flt(nz(.09), 300, 1800)*np.exp(-tt(.09)*50), fr(f), .22)
add(fx, boom(2., 40), fr(77), .5); add(fx, whoosh(.6, 200, 2200), fr(77)-.38, .4); add(fx, boom(1.6, 44), fr(130), .30)
for f in (166, 172, 178): add(music, tom(80), fr(f), .5)
x = flt(nz(1.4), 300, 5000)*np.linspace(0, 1, int(1.4*SR))**2.5*.3; add(music, x, 7.625-1.4, .8)
# ---- gqom-style drive. sections in seconds, bass root per bar
def groove(a, b, full=1.):
    s = a
    while s < b-.01:
        for k in (0, .375, .75, 1.25, 1.625):
            if s+k < b: add(music, kick(), s+k, .80 if k in (0, .75, 1.25) else .55)
        for k in (.5, 1.5):
            if s+k < b: add(music, clap(), s+k, .55*full, .1)
        for k in range(16):
            if s+k*.125 < b: add(music, hat(), s+k*.125, (.55 if k % 4 == 2 else .28)*full, .35*(-1)**k)
        for k, f in ((.25, 110), (.625, 92), (1., 123), (1.875, 82)):
            if s+k < b: add(music, tom(f, .35), s+k, .38, .3 if f > 100 else -.3)
        r = 38 if int(round((s-7.5)/2)) % 2 == 0 else 36
        for k, n in ((0, r), (.75, r), (1.25, r+3), (1.625, r-2)):
            if s+k < b: L = min(.36, b-s-k); T = tt(L); add(music, np.tanh(2.6*np.sin(2*np.pi*m(n)*T))*np.minimum(1, (L-T)/.03)*np.minimum(1, T/.004), s+k, .30)
        if full > .9:
            for k, n in ((0, 62), (.375, 62), (.75, 65), (1.125, 61), (1.5, 57)):
                if s+k < b: add(music, stab([m(n), m(n-12), m(n+7)], .4), s+k, .17, .2)
        s += 2
groove(7.5, 13.5); groove(15., 16.5); add(music, boom(1.5, 41), 7.5, .5)
# ---- slow motion under the jaw shot: heartbeat + ringing
add(music, pad([m(38), m(41), m(45), m(62)], 1.5, 700, .02, .3), 13.5, .42)
for s in (13.95, 14.2): add(music, kick(.4, 42), s, .55)
T = tt(1.4); add(fx, np.sin(2*np.pi*3150*T)*np.exp(-T*2.6)*.05, 13.5)
# ---- breakdown and riser into the kick
add(music, pad([m(34), m(46), m(53), m(62)], 1.75, 1500, .15, .1), 16.54, .42)
for k in range(8): add(music, tom(80+6*k, .3), 17.55+k*.0835, .25+.06*k)
groove(18.2, 19.58, .8); d = 1.5; T = tt(d); add(music, np.sin(2*np.pi*(180*T+260*T**3/d))*np.linspace(0, 1, len(T))**2*.13, 19.58-d); add(music, flt(nz(d), 800, 9000)*np.linspace(0, 1, len(T))**3*.3, 19.58-d)
add(music, pad([m(38), m(50), m(57), m(65)], 1.25, 1800, .01, .2), 19.6, .40); add(music, flt(nz(.95), 300, 7000)*np.linspace(0, 1, int(.95*SR))**3*.35, 21.667-.95)
# ---- resolve: D major-ish lift, title
add(music, pad([m(34), m(46), m(53), m(58), m(62)], 1.7, 1200, .35, .3), 23.2, .38)
for n in (0, .5, .75): add(music, tom(74), 24.125+n*.9, .45)
add(music, pad([m(38), m(50), m(57), m(62), m(66), m(69)], DUR-24.875, 2400, .01, 1.6), 24.875, .62); add(music, stab([m(62), m(66), m(69), m(74)], 1.6, 5000), 24.875, .45); add(music, boom(2.2, 36.7), 24.875, .9); add(music, clap(), 24.875, .5); add(music, splash(1.8, .004), 24.875, .22)
# ---- fight effects
W = lambda f, *a, g=.7, p=0.: add(fx, whoosh(*a), fr(f)-(a[0] if a else .4)*.6, g, p)
W(192, .3, g=.3); W(207, .7, 150, 1500, g=.7, p=.3); W(243, .42, 250, 3200, g=1.1, p=-.2); W(248, .3, g=.4)
for f, s, p in ((276, .7, .1), (288, .8, .1), (301, 1., .2)): W(f, .22, 500, 3600, g=.6); add(fx, punch(s), fr(f), .62+.12*s, p)
W(324, .34, 300, 4200, g=.9); add(fx, punch(1.6), fr(324), 1.05); add(fx, boom(1.5, 40), fr(324), .8)
T = tt(.5); add(fx, sum(np.sin(2*np.pi*f*T)*np.exp(-T*r) for f, r in ((2700, 16), (4100, 22), (6300, 30)))*.10, fr(330), 1., .3)
W(360, .3, g=.8); add(fx, punch(1.4), fr(360), 1.0, -.1); x = splash(1.2, .05)*.9; add(fx, x, fr(364), .75, -.3); add(fx, flt(nz(1.), 120, 700)*np.exp(-tt(1.)*3.2), fr(362), .35, -.3)
for f, g, p in ((394, .9, .5), (402, .8, -.5), (408, .6, .3)): add(fx, splash(2.4, .22), fr(f), g, p)
add(fx, boom(2., 34), fr(398), .5); W(418, .2, 1200, 6000, g=.25)
W(457, .5, 200, 2400, g=.7, p=-.4); add(fx, splash(.6, .01), fr(456), .30, -.3); W(470, .4, 300, 4600, g=1.2); add(fx, punch(2.), fr(470), 1.15); add(fx, boom(1.8, 38), fr(470), .9)
W(512, .9, 150, 1800, g=.8); add(fx, punch(2.), fr(520), 1.1); add(fx, boom(2.6, 31), fr(520), 1.15); add(fx, splash(2.4, .02), fr(520), 1.0); add(fx, tom(60), fr(526), .5)
for f in (567, 575): add(fx, flt(nz(.16), 900, 4200)*np.sin(np.linspace(0, np.pi, int(.16*SR)))**2, fr(f), .20)
# ---- mix: room reverb, duck the music under the big hits, soft limit
ir = nz(1.6)*np.exp(-tt(1.6)*4.2); ir2 = nz(1.6)*np.exp(-tt(1.6)*4.2); wet = music*.35+fx*.55; rv = np.stack([fftconvolve(flt(wet[:, c], 180, 6000), h)[:N] for c, h in ((0, ir), (1, ir2))], 1); rv *= .11/np.sqrt((ir**2).sum())*3
duck = np.ones(N)
for f, a in ((324, .55), (360, .4), (470, .6), (520, .5)): s = t-fr(f); duck *= 1-a*np.where((s > -.01), np.exp(-np.maximum(s, 0)*3.2), 0)
mix = amb+music*duck[:, None]*.62+fx*.78+rv; mix = np.stack([flt(mix[:, c], 28) for c in (0, 1)], 1); mix = np.tanh(mix/np.percentile(np.abs(mix), 99.6)*.95)*.93; mix *= np.minimum(1, (DUR-t)/.5)[:, None]
wavfile.write(sys.argv[1], SR, (mix*32767).astype(np.int16)); print('rms by second', np.round([np.sqrt((mix[k*SR:(k+1)*SR]**2).mean()) for k in range(27)], 2), 'peak', np.abs(mix).max().round(2))
