"""Private performance cards. Render only the fields selected in the sharing preview."""
import ctypes as ct
import io
import os
import math
from pathlib import Path

def metrics(holdings, rows, percent):
    def total(i):
        values = [r[i] for r in rows]
        if not values or any(v is None or not math.isfinite(v) for v in values):
            return None
        return sum(values)
    day, gain, value = total(5), total(3), total(2)
    if percent:
        cost = sum(h.amount for h in holdings)
        day = 100*day/(value-day) if day is not None and value is not None and value>day else None
        gain = 100*gain/cost if gain is not None and cost>0 else None
    return tuple(round(v,2) if v is not None else None for v in (day,gain))

def number(v, percent):
    if v is None:
        return "—"
    return f"{v or 0:+.2f}" + ("%" if percent else "")

def tone(v):
    return "#425062" if v is None or round(v,2)==0 else "#ba3942" if v>0 else "#087353"

def card(values, percent, stamp, cached):
    from PIL import Image,ImageDraw,ImageFont
    img=Image.new("RGB",(1080,720),"#eef1f6")
    d=ImageDraw.Draw(img)
    fonts=Path(os.environ["WINDIR"])/"Fonts"
    def text(x,y,t,size,color="#192537",bold=False,limit=865):
        while True:
            font=ImageFont.truetype(str(fonts/("msyhbd.ttc" if bold else "msyh.ttc")),size)
            if d.textlength(t,font=font)<=limit or size<22: break
            size-=4
        d.text((x,y),t,font=font,fill=color,anchor="lm")
    d.rounded_rectangle((34,34,1046,686),radius=42,fill="white")
    d.rounded_rectangle((98,94,110,135),radius=6,fill="#526eaa")
    text(132,113,"收益记录",38,bold=True)
    text(646,114,stamp,31,"#56657d")
    text(98,214,"今日收益率（估算）" if percent else "今日盈亏（估算 · 元）",34,"#56657d")
    text(90,326,number(values[0],percent),126,tone(values[0]),True)
    d.line((98,432,982,432),fill="#e1e6ef",width=3)
    text(98,508,"持仓收益率" if percent else "持仓盈亏（元）",34,"#56657d")
    text(95,595,number(values[1],percent),70,tone(values[1]),True,550)
    text(710,606,"含缓存行情" if cached else "按当前持仓估算",30,"#627089")
    return img

def clipboard(image, hwnd):
    import time
    k,u=ct.WinDLL("kernel32"),ct.WinDLL("user32")
    ptr=ct.c_void_p
    k.GlobalAlloc.restype=k.GlobalLock.restype=u.SetClipboardData.restype=ptr
    u.GetClipboardData.restype=ptr
    png=u.RegisterClipboardFormatW("PNG")
    pending={}
    try:
        for fmt,kind in [(8,"BMP"),(png,"PNG")]:
            if not fmt: continue
            buf=io.BytesIO()
            image.convert("RGB").save(buf,kind)
            raw=buf.getvalue()[14 if fmt==8 else 0:]
            mem=k.GlobalAlloc(0x42,len(raw))
            if not mem: raise OSError()
            pending[fmt]=mem
            addr=k.GlobalLock(ptr(mem))
            if not addr: raise OSError()
            ct.memmove(addr,raw,len(raw))
            k.GlobalUnlock(ptr(mem))
        for attempt in range(15):
            if u.OpenClipboard(ptr(hwnd)): break
            time.sleep(.04)
        else: raise OSError()
        try:
            if not u.EmptyClipboard(): raise OSError()
            for fmt in list(pending):
                if u.SetClipboardData(fmt,ptr(pending[fmt])):
                    del pending[fmt]
            if not u.GetClipboardData(8) and not (png and u.GetClipboardData(png)):
                raise OSError()
        finally:
            u.CloseClipboard()
    finally:
        for mem in pending.values(): k.GlobalFree(ptr(mem))

def table(hs, rows, stamp, cached, names=False, amounts=False, assets=False):
    from PIL import Image, ImageDraw, ImageFont
    im=Image.new("RGB",(1260,402+180*len(rows)),"white")
    d=ImageDraw.Draw(im)
    navy,grey="#233458","#71809c"
    def put(x,y,t,size=39,col=navy,right=True,width=252,bold=False):
        while True:
            font=ImageFont.truetype(str(Path(os.environ["WINDIR"])/"Fonts"/("msyhbd.ttc" if bold else "msyh.ttc")),size)
            if d.textlength(t,font=font)<=width or size<=20: break
            size-=2
        d.text((x,y),t,font=font,anchor="rm" if right else "lm",fill=col)
    def value(x,y,n,pct=False,size=42):
        put(x,y,number(n,pct),size,"#ed4149" if n and n>0 else "#008958" if n and n<0 else grey)
    d.rectangle((0,0,1260,15),fill="#edf4fa")
    d.rounded_rectangle((590,0,670,10),5,fill="#4269ed")
    sums=metrics(hs,rows,not amounts)
    for x,t in [(36,"持仓市值"),(814,"今日盈亏" if amounts else "今日收益率"),(1224,"持仓盈亏" if amounts else "持仓收益率")]:
        put(x,77,t,37,grey,x!=36)
    total=sum(r[2] for r in rows) if rows and all(r[2]!=None for r in rows) else None
    put(36,160,f"{total:,.2f}" if assets and total is not None else "******",54,navy,False,428,True)
    for x,v in zip((814,1224),sums):
        put(x,160,number(v,not amounts),55,tone(v),True,360,True)
    d.rectangle((0,232,1260,320),fill="#f5f8fc")
    for x,t in [(36,"名称 / 市值"),(660,"当日收益"),(930,"涨跌幅"),(1224,"持有收益" if amounts else "持有收益率")]:
        put(x,275,t,36,grey,x!=36)
    for i,(h,r) in enumerate(zip(hs,rows)):
        y=320+i*180
        d.line((36,y,1224,y),fill="#e6ebf3",width=2)
        name=h.name if names else "******"
        if len(name)>9: name=name[:8]+"…"
        put(36,y+62,name,42,navy,False,362)
        put(36,y+125,f"{r[2]:,.2f}" if assets and r[2]!=None else "******",35,grey,False,365)
        rate=100*r[3]/h.amount if r[3]!=None and h.amount else None
        if amounts: value(660,y+62,r[5])
        else: put(660,y+62,"******",35,grey)
        value(930,y+62,r[4],True)
        value(1224,y+62,r[3] if amounts else rate,not amounts)
        if amounts: value(1224,y+125,rate,True,34)
    y=im.height-82
    d.rectangle((0,y,1260,y+82),fill="#f5f8fc")
    put(36,y+40,stamp,31,grey,False,480)
    put(1224,y+40,"今日估算 · 含缓存行情" if cached else "今日按当前持仓估算",31,grey,True,640)
    return im
