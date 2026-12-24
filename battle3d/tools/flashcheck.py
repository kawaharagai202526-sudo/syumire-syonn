# 強い点滅の検査（光に敏感な人への配慮）。使い方: python flashcheck.py 動画
# 目安: 明るさ（0〜1）の0.1以上の上下が、画面の1/4をこえる広さで、1秒に3回をこえないこと
import sys, subprocess, numpy as np
W,H,F=64,36,24
r=subprocess.run(['ffmpeg','-v','error','-i',sys.argv[1],'-an','-vf',f'scale={W}:{H}:flags=area,format=rgb24','-f','rawvideo','-'],capture_output=True).stdout
a=np.frombuffer(r,np.uint8).reshape(-1,H*W,3).astype(np.float32)/255; n=len(a)
lin=np.where(a<=.04045,a/12.92,((a+.055)/1.055)**2.4); L=lin@np.array([.2126,.7152,.0722],np.float32)
# 各マスで、0.1以上の上がり・下がりの始まりと終わりを拾う（折れ線の山と谷）
up=np.zeros((n,H*W),bool); dn=np.zeros((n,H*W),bool)
ext=L[0].copy(); sgn=np.zeros(H*W,np.int8); lo=L[0].copy(); hi=L[0].copy()
for i in range(1,n):
    x=L[i]; lo=np.minimum(lo,x); hi=np.maximum(hi,x)
    u=(x-lo>=.1)&(lo<.8)&(sgn<=0); d=(hi-x>=.1)&(x<.8)&(sgn>=0)
    up[i]=u; dn[i]=d; sgn=np.where(u,1,np.where(d,-1,sgn)).astype(np.int8)
    lo=np.where(sgn>0,x,lo); hi=np.where(sgn<0,x,hi)  # 上がったあとは次の山を、下がったあとは次の谷を探す
# 1秒の窓で、4回以上点滅した（上下が8回以上）マスの割合と、広い一斉の明滅の回数
t=(up|dn).astype(np.int16); c=np.concatenate([np.zeros((1,H*W),np.int32),np.cumsum(t,0,dtype=np.int32)]); win=c[F:]-c[:-F]; frac=(win>=7).mean(1)
k=int(np.argmax(frac)); print('コマ数',n,' 1秒に3回をこえて点滅した広さの最大 %.1f%%（%.2f秒から）'%(100*frac[k],k/F))
big=[(i,float(up[max(0,i-1):i+1].any(0).mean())) for i in range(n)]; ev=[]; last=-9
for i,f in big:
    if f>.25 and i-last>1: ev.append(i); last=i
    elif f>.25: last=i
m=max(((sum(1 for q in ev if e<=q<e+F),e) for e in ev),default=(0,0)); print('画面の1/4をこえる一斉の明るさの上がり',len(ev),'回: ',[round(e/F,2) for e in ev][:60]); print('1秒間の最多',m[0],'回（%.2f秒から）'%(m[1]/F))
