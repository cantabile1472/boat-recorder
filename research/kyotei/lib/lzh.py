# 純Pythonの -lh5- 展開（レベル0/1ヘッダ、1ファイル想定）
import struct
def _table(lens):
    T=[None]*65536; code=0; items=sorted((l,s) for s,l in enumerate(lens) if l)
    prev=0
    for l,s in items:
        code <<= (l-prev); prev=l
        base=code<<(16-l); span=1<<(16-l)
        for k in range(base,base+span): T[k]=(s,l)
        code+=1
    return T
def unlzh(b):
    hs=b[0]; method=b[2:7]; csize,osize=struct.unpack('<II',b[7:15]); level=b[20]
    p=hs+2
    if level==1:
        # 拡張ヘッダ：各ヘッダは2バイトの長さから始まる。csizeに拡張ヘッダ分が含まれる
        nx=struct.unpack('<H',b[p-2:p])[0]
        while nx:
            csize-=nx; q=p; p+=nx; nx=struct.unpack('<H',b[p-2:p])[0]
    data=b[p:p+csize]+b'\0'*8
    assert method==b'-lh5-', method
    bp=[0]
    def peek(n):
        i=bp[0]>>3; v=int.from_bytes(data[i:i+4],'big'); return (v>>(32-(bp[0]&7)-n))&((1<<n)-1)
    def get(n):
        v=peek(n); bp[0]+=n; return v
    def sym(T):
        if isinstance(T,int): return T
        s,l=T[peek(16)]; bp[0]+=l; return s
    def read_pt(nn,nbit,spec):
        n=get(nbit)
        if n==0: return get(nbit)
        L=[0]*nn; i=0
        while i<n:
            c=get(3)
            if c==7:
                while get(1): c+=1
            L[i]=c; i+=1
            if i==spec:
                z=get(2); i+=z
        return _table(L)
    def read_c(PT):
        n=get(9)
        if n==0: return get(9)
        L=[0]*510; i=0
        while i<n:
            c=sym(PT)
            if c<=2:
                c=1 if c==0 else (get(4)+3 if c==1 else get(9)+20)
                i+=c
            else:
                L[i]=c-2; i+=1
        return _table(L)
    out=bytearray(); blk=0
    while len(out)<osize:
        if blk==0:
            blk=get(16); PT=read_pt(19,5,3); C=read_c(PT); P=read_pt(14,4,-1)
        blk-=1; c=sym(C)
        if c<256: out.append(c)
        else:
            ln=c-253; j=sym(P)
            if j: j=(1<<(j-1))+get(j-1)
            pos=len(out)-j-1
            if j+1>=ln: out+=out[pos:pos+ln]
            else:
                for k in range(ln): out.append(out[pos+k])
    return bytes(out[:osize])
