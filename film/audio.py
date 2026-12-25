import numpy as np, json, wave, subprocess
from scipy.signal import butter, sosfilt, resample_poly
R=48000; END=101.5
def rd(n):
    w=wave.open(f'voices/{n}.wav');x=np.frombuffer(w.readframes(w.getnframes()),'<i2').astype(float)/32768;r=w.getframerate()
    k=np.flatnonzero(abs(x)>.004);x=x[max(0,k[0]-int(.03*r)):k[-1]+int(.06*r)]
    return resample_poly(x,R//r,1)
CUES=[(.7,'en-feel-0'),(3.2,'hi-flat-0'),(5.4,'hi-feel-0'),(7.5,'n1-feel-0'),(11.7,'n1-feel-1'),(20.8,'n1-feel-2'),(26.4,'en-feel-1'),(29.8,'n1-feel-3'),(34.8,'n1-feel-4'),(44.1,'n2-feel-0'),(53.6,'n2-feel-1'),(62.3,'hi-feel-1'),(65.1,'n2-feel-2'),(75.6,'ta-feel-0'),(78.3,'bn-feel-0'),(84.4,'n2-feel-3'),(93.6,'n2-feel-4')]
v=np.zeros(int(END*R)+R)
info=[]
for t,n in CUES:
    x=rd(n); whisper=n in('ta-feel-0','n2-feel-4')
    x*= (.075 if whisper else .1)/np.sqrt((x**2)[abs(x)>.01].mean())
    a=int(t*R);v[a:a+len(x)]+=x;info.append((n,t,round(t+len(x)/R,2)))
v=v[:int(END*R)]
hop=R//30;e=np.array([np.sqrt((v[i:i+hop*2]**2).mean()) for i in range(0,len(v),hop)]);
json.dump({'env':[round(float(min(q/.16,1)),3) for q in e],'cues':info},open('env.json','w'))
print(info)
# music: soft pads and plucks, original
n=len(v);t=np.arange(n)/R;m=np.zeros((2,n));f=lambda k:440*2**((k-69)/12)
chords=[[50,57,62,66,69],[47,54,62,66,69],[43,50,59,62,66],[45,52,61,64,69]];bar=60/92*4
rng=np.random.default_rng(4)
for i in range(int(END/bar)+1):
    c=chords[i%4];a=i*bar;s=int(a*R);L=min(int((bar+1.2)*R),n-s)
    if L<=0:break
    tt=np.arange(L)/R;env=np.clip(tt/1.,0,1)*np.clip((L/R-tt)/1.2,0,1)
    for j,k in enumerate(c):
        for d in(-.06,.06):
            w=np.sin(2*np.pi*f(k+d)*tt)+.35*np.sin(4*np.pi*f(k+d)*tt)*(.5+.5*np.sin(.7*tt+j))
            m[int(d>0),s:s+L]+=w*env*.035
    for b in range(8):
        if a<11 or 20<a<29 or 43<a<53 or a>92: continue
        q=int((a+b*bar/8)*R);l=min(int(.7*R),n-q)
        if l<=0:continue
        tp=np.arange(l)/R;k=c[[1,3,4,2,4,3,2,4][b]]+12
        p=np.sin(2*np.pi*f(k)*tp+1.2*np.exp(-tp*18)*np.sin(4*np.pi*f(k)*tp))*np.exp(-tp*7)*.055*(1 if b%2==0 else .6)
        pan=.35+.3*(b%2);m[0,q:q+l]+=p*(1-pan);m[1,q:q+l]+=p*pan
def add(at,x,g=1):
    s=int(at*R);x=x[:n-s];m[:,s:s+len(x)]+=x*g
def whoosh(d=.7):
    tt=np.arange(int(d*R))/R;x=sosfilt(butter(2,[400,3000],'band',fs=R,output='sos'),rng.normal(0,1,len(tt)));return x*np.sin(np.pi*tt/d)**2*.05
def tick(k=79):
    tt=np.arange(int(.25*R))/R;return np.sin(2*np.pi*f(k)*tt)*np.exp(-tt*28)*.09
for a in(11.0,20.3,29.2,43.6,53.1,64.7,75.0,83.9,92.9):add(a,whoosh())
for i,a in enumerate((30.6,31.0,31.4,31.8)):add(a,tick(74+[0,4,7,12][i]))
for i in range(5):add(65.9+i*.28,tick(74+[0,2,4,7,9][i]))
add(72.2,tick(86));add(57.6,whoosh(.9),1.2)
g=np.repeat(np.convolve(e>.02,np.ones(12)/12,'same'),hop)[:n];g=np.pad(g,(0,n-len(g)),'edge')
m*=1-.55*np.clip(g,0,1);m*=np.clip(t/1.2,0,1)*np.clip((END-t)/2.5,0,1)
x=m*.85+v
x=np.tanh(x*1.25)/1.25
wv=wave.open('mix.wav','wb');wv.setnchannels(2);wv.setsampwidth(2);wv.setframerate(R);wv.writeframes((np.clip(x.T,-1,1)*32767).astype('<i2').tobytes());wv.close()
print(subprocess.run('ffmpeg -hide_banner -i mix.wav -af ebur128=framelog=quiet -f null - 2>&1 | grep -E "I:|Peak"',shell=True,capture_output=True,text=True).stdout)
