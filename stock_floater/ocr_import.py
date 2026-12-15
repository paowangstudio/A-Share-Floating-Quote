"""Local Windows OCR for a two-line brokerage holdings table."""
import re, unicodedata, queue, threading
from decimal import Decimal
from tkinter import ttk, filedialog, messagebox
import tkinter as tk
from .config import HoldingItem, normalize_stock_code

def recognize(image):
    from winrt.runtime import init_apartment, uninit_apartment
    from winrt.runtime import ApartmentType
    init_apartment(ApartmentType.MULTI_THREADED)
    try:
        from winrt.windows.media.ocr import OcrEngine
        from winrt.windows.globalization import Language
        from winrt.windows.graphics.imaging import SoftwareBitmap, BitmapPixelFormat
        from winrt.windows.storage.streams import DataWriter
        import winrt.windows.foundation.collections
        engine=OcrEngine.try_create_from_language(Language("zh-Hans-CN"))
        if not engine:
            raise ValueError("请在 Windows 语言选项中安装简体中文的光学字符识别组件。")
        limit=min(OcrEngine.max_image_dimension,3600)
        image.thumbnail((limit,limit))
        writer=DataWriter()
        writer.write_bytes(image.convert("RGBA").tobytes("raw","BGRA"))
        bitmap=SoftwareBitmap.create_copy_from_buffer(writer.detach_buffer(),BitmapPixelFormat.BGRA8,*image.size)
        lines=engine.recognize_async(bitmap).get().lines
        words=[]
        for line in lines:
            for word in line.words:
                r=word.bounding_rect
                t=unicodedata.normalize("NFKC",word.text).replace(" ","").replace("·",".")
                words.append((r.x+r.width/2,r.y+r.height/2,t,r.height))
        numeric=[]
        try:
            en=OcrEngine.try_create_from_language(Language("en-US"))
            if en:
                for line in en.recognize_async(bitmap).get().lines:
                    for word in line.words:
                        r=word.bounding_rect
                        numeric.append((r.x+r.width/2,r.y+r.height/2,word.text,r.height))
        except (OSError,RuntimeError):
            numeric=[]
        return parse(words,image.width,numeric)
    finally:
        uninit_apartment()

def _number(raw, price=False):
    raw=unicodedata.normalize("NFKC",raw).strip().replace("−","-").replace("·",".")
    if raw.startswith("一"):raw="-"+raw[1:]
    if price and re.fullmatch(r"-?\d{1,3},\d{2,4}",raw):
        raw=raw.replace(",",".")
    if not re.fullmatch(r"[+-]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?",raw):
        return ""
    return raw.replace(",","")

def parse(words,width,numeric=()):
    groups=[]
    for item in sorted(words,key=lambda t:t[1]):
        if not groups or item[1]-groups[-1][0][1]>max(width*.019,item[3]*.55):
            groups.append([])
        groups[-1].append(item)
    groups=[sorted(g) for g in groups if any(re.search(r"[\w一-龥]",w[2]) for w in g)]
    def text(g,left=0,right=width):
        return "".join(t for x,y,t,h in g if left<=x<right)
    for idx,g in enumerate(groups):
        head=text(g)
        qmatch=re.search(r"持仓[ /]*(?:可用|可卖|数量)|数量|持股",head)
        pmatch=re.search("成本|现价|最新|当前价",head)
        if qmatch and pmatch and "成本" in head and re.search("现价|最新|当前价|成本/市值",head):
            break
    else:
        cards=_cards(groups,width,numeric)
        if cards:return cards
        raise ValueError("未识别到持仓与成本表头，请保留完整表头和双行明细。")
    xs=[x for x,y,t,h in g for _ in t]
    q,p=xs[qmatch.start()],xs[pmatch.start()]
    if not 0<q<p<width or head.startswith("盈亏"):
        raise ValueError("缺少名称列或列序不支持，请手动录入。")
    cost_first=pmatch[0]=="成本"
    value_under_cost="成本/市值" in head
    gap=p-q
    left=q-.18*gap
    mid=p-.14*gap
    end=min(width,p+gap*.94)
    early=q<width*.43
    name_end=left if early else min(left,width*.312)
    if value_under_cost:name_end=width*.27
    result=[]
    def near(row):
        heights=sorted(w[1] for w in row)
        y=heights[len(heights)//2]
        return sorted(w for w in numeric if abs(w[1]-y)<width*.022)
    def pair(row,lo,hi,price=False):
        return [_number(text(r,lo,hi),price) for r in (near(row),row)]
    for i in range(idx+1,len(groups)-1):
        top,below=groups[i:i+2]
        if below[0][1]-top[0][1]>.112*width:continue
        name=text(top,0,name_end).strip("-.+ ")
        if any(token in name for token in ("%","/","市值","盈亏","比例")) or len(name)>18:continue
        if name and (not re.search(r"[一-龥]{2}|[A-Za-z]{2}",name) or re.match(r"^[0-9,.]+[万亿丿]",name)):continue
        for a,b,t,h in top:
            if a>width*.23 and a<name_end and (t=="一" or t.isdecimal()) and not early:
                name=text(top,0,a).strip("-.+ ")
                break
        name=re.sub(r"[IO0-9]+(?=ETF)",lambda m:m[0].replace("I","1").replace("O","0"),name)
        name=re.sub(r"[,。…]+$","…",name)
        bottom=text(below,0,name_end)
        code=bottom if "代码" in head and re.fullmatch("[0-9]{6}",bottom) else ""
        cr,pr=(top,below) if cost_first else (below,top)
        hk=any(re.search(r"HK|港币|\$",text(r,mid,end),re.I) for r in (cr,pr,near(cr),near(pr)))
        quantities=pair(top,left,mid)
        costs=pair(cr,mid,end,True)
        prices=pair(pr,mid,end,True) if not value_under_cost else ["",""]
        def choose(options):
            return next((v for v in options if v),"")
        qty=choose(quantities)
        price=choose(prices)
        cost=choose([v for v in costs if "." in v] or costs)
        if not qty and not cost:continue
        value=choose(pair(below,mid,end) if value_under_cost else pair(below,0,name_end))
        rounded=bool(re.search("[万亿]",bottom))
        if rounded:
            # Do not treat an abbreviated market value as an exact cost basis.
            value=""
            short=re.fullmatch(r"([0-9]+(?:[.][0-9]+)?)(万|亿)",bottom)
            if short and price and qty and not hk:
                v=Decimal(short[1])
                unit=Decimal(10000 if short[2]=="万" else 100000000)
                tolerance=unit*Decimal(1).scaleb(v.as_tuple().exponent)
                if abs(v*unit-Decimal(price)*Decimal(qty))>tolerance:
                    qty=""
        if value and Decimal(value)>0:
            valid={(Decimal(n),Decimal(v)) for n in quantities for v in prices if n and v and
                   abs(Decimal(n)*Decimal(v)-Decimal(value))<=Decimal(".02")}
            if len(valid)==1:
                n,v=valid.pop()
                qty,price=str(n),str(v)
        if not name and not (qty and value and price and cost and abs(Decimal(qty)*Decimal(price)-Decimal(value))<=Decimal(".02")):continue
        if qty and Decimal(qty)==0:continue
        if not cost_first and "盈亏" in head and early:
            gain=choose(pair(top,end,width))
        elif not early and not value_under_cost:
            gain=choose(pair(top,name_end,left))
        else:gain=""
        if gain and not gain.startswith(("+","-")):gain=""
        if gain and ("万" in text(top) or "亿" in text(top)):gain=""
        conflict=any(a and b and Decimal(a)!=Decimal(b) for a,b in (quantities,costs,prices))
        issue=""
        if hk:issue="港币持仓暂不支持"
        elif cost.startswith("-"):issue="负成本暂不支持"
        elif cost and "." not in cost:cost=""
        if not issue and cost and (len(cost.split(".")[-1])>5 or Decimal(cost)>10000):cost=""
        review=bool(conflict or rounded or not(value and price) or not cost or not qty)
        result.append(((name,code,qty,cost),Evidence(price,value,gain,review,issue)))
    if not result:raise ValueError("没有读到有效持仓，请保留表头及完整明细。")
    return result


def _cards(groups,width,numeric):
    # Labeled rows on mobile apps. Never substitute available shares for held shares.
    out=[]
    texts=["".join(w[2] for w in row) for row in groups]
    def nums(i):
        row=groups[i]
        y=sorted(w[1] for w in row)[len(row)//2]
        return [(x/width,_number(t)) for x,b,t,h in sorted(numeric)
                if abs(b-y)<width*.019 and _number(t)]
    def field(i,right=False):
        found=[t for x,t in nums(i) if (x>.5)==right]
        return found[0] if len(found)==1 else ""
    for i,line in enumerate(texts[:-1]):
        if "现价" not in line or not i:continue
        price=field(i)
        if "成本" in line and "持仓" in texts[i+1]:
            first=next((j for j in range(i-1,max(-1,i-6),-1) if "市值" in texts[j]),None)
            if first is None:continue
            qty,cost,value=field(i+1),field(i,True),field(first,True)
            code=field(first) or field(first+1)
            name=texts[first].split("市值")[0].split(code)[0] if code else ""
            if "仓位" in name and first:name=texts[first-1]
        elif "可用" in line and "成本" in texts[i+1] and i+2<len(groups) and "市值" in texts[i+2]:
            first=i-1
            qty,cost,value=field(i+1,True),field(i+1),field(i+2)
            code=field(first)
            name=re.split("[0-9]",texts[first])[0]
        else:continue
        if not (price and value and qty and cost and "." in cost and re.fullmatch("[0-9]{6}",code)):continue
        if not re.fullmatch("[一-龥A-Za-z]{2,12}",name):continue
        if abs(Decimal(price)*Decimal(qty)-Decimal(value))>Decimal(".02"):continue
        out.append(((name,code,qty,cost),Evidence(price,value,"",True)))
    return out
def match(name):
    from . import market_data as md
    import json
    if not re.fullmatch(r"[一-龥a-zA-Z0-9*]{2,18}",name):return ""
    req=md.Request(md.EASTMONEY_STOCK_SUGGEST_URL.format(keyword=md.quote(name)),
                   headers={"User-Agent":"Mozilla/5.0","Referer":"https://quote.eastmoney.com/"})
    with md.urlopen(req,timeout=3) as response:
        items=json.load(response).get("QuotationCodeTable",{}).get("Data") or []
    codes={x.get("Code") for x in items if x.get("Name")==name and md._is_supported_security(x)}
    return next(iter(codes)) if len(codes)==1 else ""




from dataclasses import dataclass,replace

@dataclass(frozen=True)
class Evidence:
    price:str=""
    value:str=""
    gain:str=""
    mismatch:bool=False
    issue:str=''

    def evaluate(self,qty,cost):
        if self.price and self.value:
            if abs(qty*Decimal(self.price)-Decimal(self.value))>Decimal("0.02"):
                raise ValueError("现价 × 数量与市值不符")
            if self.gain.startswith(("+","-")):
                invested=Decimal(self.value)-Decimal(self.gain)
                if invested<=0 or abs(invested-qty*cost)>qty*Decimal("0.000501")+Decimal("0.01"):
                    raise ValueError("市值、盈亏与成本不符")
                return invested,"反算"
        return qty*cost,"估算"

def plan(old,fields,proof):
    name,raw,n,p=fields
    if proof.issue:raise ValueError(proof.issue)
    if not name:raise ValueError("未识别名称，请补填")
    code=normalize_stock_code(raw)
    if not re.fullmatch(r"(?:sh|sz|bj)?[0-9]{6}",raw.lower()) or not re.fullmatch(r"(?:sh|sz|bj)[0-9]{6}",code):
        raise ValueError("请填六位代码")
    matches=[(i,h) for i,h in enumerate(old) if normalize_stock_code(h.code)==code]
    if len(matches)>1:raise ValueError("同代码多笔，请单独处理")
    if not name or "…" in name:
        raise ValueError("候选代码，补全名称" if matches else "请补全名称")
    if not p:raise ValueError("请核对并填写成本")
    if not all(re.fullmatch(r"[0-9]{1,10}(?:[.][0-9]{1,8})?",x) and Decimal(x)>0 for x in (n,p)):
        raise ValueError("数量和成本应大于零")
    qty,cost=Decimal(n),Decimal(p)
    amount,kind=proof.evaluate(qty,cost)
    idx,prior=matches[0] if matches else (None,HoldingItem(code,name,group="持仓"))
    if prior.name and prior.name.strip().upper()!=name.upper():
        raise ValueError("与原名称不符")
    change="新增"
    oldqty=0
    if idx is not None:
        if prior.buy_price<=0:raise ValueError("原成本异常")
        oldqty=round(prior.amount/prior.buy_price,6)
        if abs(oldqty-float(qty))<1e-6:
            if (abs(prior.amount-float(amount))<.005 or
                (kind=="估算" and abs(prior.buy_price-float(cost))<=.000501)):
                return idx,prior,"未变",oldqty,kind
            change="调成本"
        else:change="加仓" if float(qty)>oldqty else "减仓"
    new=replace(prior,name=name,code=code,amount=float(amount),buy_price=float(amount/qty))
    return idx,new,change,oldqty,kind

def open_import(app):
    from PIL import Image,ImageGrab,ImageOps
    win=app._open_panel("ocr_import")
    if not win:return
    win.title("截图同步持仓")
    win.attributes("-topmost",True)
    win.configure(bg="#f2f5fa")
    win.resizable(False,False)
    body=tk.Frame(win,bg="white",padx=18,pady=16)
    body.pack(padx=10,pady=10)
    def caption(t,size=10):
        tk.Label(body,text=t,font=("Microsoft YaHei UI",size),fg="#28405d",bg="white").pack(anchor="w",pady=3)
    caption("持仓对比与同步",14)
    caption("请保留完整表头。支持现价与成本上下两种顺序。图片在本机识别，黄色项需核对。")
    tools=ttk.Frame(body)
    tools.pack(fill="x",pady=9)
    area=ttk.Frame(body)
    area.pack(fill="x")
    canvas=tk.Canvas(area,height=40,width=830,bg="white",highlightthickness=0)
    scroll=ttk.Scrollbar(area,orient="vertical",command=canvas.yview)
    canvas.configure(yscrollcommand=scroll.set)
    scroll.pack(side="right",fill="y")
    canvas.pack(fill="x",expand=True)
    panel=tk.Frame(canvas,bg="white")
    canvas.create_window(0,0,anchor="nw",window=panel)
    def resize(event):
        canvas.configure(scrollregion=canvas.bbox("all"),width=panel.winfo_reqwidth(),
                         height=min(panel.winfo_reqheight(),max(150,win.winfo_screenheight()-390),420))
    panel.bind("<Configure>",resize)
    win.bind("<MouseWheel>",lambda e:canvas.yview_scroll(-int(e.delta/120),"units"))
    batch=[]
    hints=[]
    status=tk.StringVar(value="仅更新勾选项。未拍到的持仓保留，清仓请在持仓页手动确认。")
    tk.Label(body,textvariable=status,bg="white",fg="#87520f",wraplength=610,justify="left").pack(anchor="w",pady=10)
    footer=ttk.Frame(body)
    footer.pack(fill="x")
    entries=[]
    busy=False
    def reset():
        if busy:return
        batch.clear()
        hints.clear()
        entries.clear()
        for widget in panel.winfo_children():widget.destroy()
        canvas.configure(height=40)
        status.set("预览已清空，原持仓不变。")
    def display(items):
        if not entries:
            for col,title in enumerate(["同步","证券名称","代码","股数 / 份额","单位成本","原数量","投入金额","对比结果"]):
                tk.Label(panel,text=title,bg="#eaf0f9",fg="#384e68",pady=6).grid(row=0,column=col,sticky="ew")
        for row,proof in items:
            if (row,proof) in batch:continue
            batch.append((row,proof))
            i=len(batch)
            name,code,n,c=row
            same=[h for h in app.settings.holdings if name and h.name==name]
            if name.endswith("…") and len(name)>3 and not code:
                nearby=[h for h in app.settings.holdings if h.name.startswith(name[:-1])]
                if len(nearby)==1:
                    code=nearby[0].code
            if not code and len(same)==1: code=same[0].code
            selected=tk.BooleanVar(win,False)
            tick=ttk.Checkbutton(panel,variable=selected)
            tick.grid(row=i,column=0)
            if proof.issue:tick.state(["disabled"])
            fields=[]
            for j,(v,width) in enumerate(zip((name,code,n,c),[17,10,10,12]),1):
                e=ttk.Entry(panel,width=width)
                e.insert(0,v)
                e.grid(row=i,column=j,padx=3,pady=4)
                e.bind("<KeyRelease>",lambda event:mark())
                fields.append(e)
            tags=[]
            for j,size in enumerate((10,13,21),5):
                label=tk.Label(panel,width=size,bg="white")
                label.grid(row=i,column=j,sticky="ew")
                tags.append(label)
            hints.append(tags)
            entries.append((selected,fields,tags[-1]))
        mark()
        win.update_idletasks()
        x=max(0,min(win.winfo_x(),win.winfo_screenwidth()-win.winfo_width()-20))
        y=max(40,min(win.winfo_y(),win.winfo_screenheight()-win.winfo_height()-80))
        win.geometry(f"+{x}+{y}")
    def mark():
        for i,(sel,fields,note) in enumerate(entries):
            orig,proof=batch[i]
            values=[e.get().strip() for e in fields]
            hints[i][0].configure(text="—")
            hints[i][1].configure(text="—")
            try:
                idx,h,change,was,kind=plan(app.settings.holdings,values,proof)
                hints[i][0].configure(text=f"{was:,.4f}".rstrip("0").rstrip("."))
                hints[i][1].configure(text=f"{h.amount:,.2f}")
                note.configure(text=change+" · "+kind+(" · 复核" if proof.mismatch else ""),
                               fg="#15674f" if not proof.mismatch else "#994e00",bg="#edf6f2" if not proof.mismatch else "#fff0d7")
            except ValueError as ex:
                note.configure(text=str(ex),fg="#964f00",bg="#fff1d9")
    def run(job,done):
        nonlocal busy
        if busy:return
        busy=True
        out=queue.Queue()
        def work():
            try:out.put(job())
            except Exception as ex:out.put(ex)
        def check():
            nonlocal busy
            if out.empty():
                win.after(100,check)
                return
            busy=False
            value=out.get()
            if isinstance(value,Exception):
                status.set(str(value) if isinstance(value,ValueError) else "识别失败，请检查图片及 Windows 简体中文 OCR 组件。")
            else:done(value)
        threading.Thread(target=work,daemon=True).start()
        win.after(100,check)
    def load(source):
        if busy or not source:return

        status.set("正在本机识别…")
        def read():
            if isinstance(source,Image.Image):return recognize(source.copy())
            with Image.open(source) as img:return recognize(ImageOps.exif_transpose(img))
        def finish(rows):

            before=len(entries)
            display(rows)
            status.set(f"新增预览 {len(entries)-before} 行，共 {len(entries)} 行。可继续追加截图。反算按市值减盈亏，估算按数量乘成本。")
        run(read,finish)
    def paste(event=None):
        try:img=ImageGrab.grabclipboard()
        except OSError:img=None
        if isinstance(img,list) and img:img=img[0]
        if isinstance(img,(str,Image.Image)):load(img)
        elif event and isinstance(event.widget,ttk.Entry):return
        else:status.set("未找到剪贴板图片，请截图后重试。")
        return "break"
    def lookup():
        if busy or not entries:return
        if not messagebox.askokcancel("联网查代码","仅将待查询的证券名称发送至东方财富。不会发送图片、数量或成本。继续吗？",parent=win):return
        names=[e[0].get().strip() if not e[1].get() else "" for _,e,_ in entries]
        def search():
            found=[]
            for name in names:
                try:found.append(match(name) if name else "")
                except Exception:found.append("")
            return found
        def finish(found):
            for name,code,(_,fields,_) in zip(names,found,entries):
                if code and name==fields[0].get().strip() and not fields[1].get():fields[1].insert(0,code)
            mark()
            status.set("仅填入名称完全相符的唯一结果，未匹配项请手填六位代码。")
        status.set("正在匹配证券代码…")
        run(search,finish)
    def commit():
        if busy:return
        mark()
        old=app.settings.holdings
        updated=list(old)
        seen=set()
        changes=[]
        for i,(sel,fields,_) in enumerate(entries):
            if not sel.get():continue
            values=[e.get().strip() for e in fields]
            proof=batch[i][1]
            try:
                idx,h,change,was,kind=plan(old,values,proof)
                if h.code in seen:raise ValueError("多张截图代码重复，请只选一笔")
            except ValueError as ex:
                status.set(f"第 {i+1} 行：{ex}")
                return
            seen.add(h.code)
            if change=="未变":continue
            if idx is None:updated.append(h)
            else:updated[idx]=h
            label="需复核" if proof.mismatch else kind
            changes.append(f"{change}  {h.name} {h.code}  {was:.10g} → {values[2]}  投入 {old[idx].amount if idx is not None else 0:,.2f} → {h.amount:,.2f}（{label}）")
        if not changes:
            status.set("没有勾选变动项，未写入任何数据。")
            return
        review=tk.Toplevel(win)
        review.title("确认持仓变化")
        review.transient(win)
        review.attributes("-topmost",True)
        review.grab_set()
        box=tk.Text(review,width=78,height=min(17,len(changes)*2+2),wrap="char",padx=12,pady=10)
        box.pack()
        box.insert("1.0",chr(10).join(changes))
        box.configure(state="disabled")
        ttk.Label(review,text=f"共 {len(changes)} 笔变化。未勾选和未拍到的持仓、可用资金均保留。").pack(pady=6)
        snapshot=[replace(h) for h in old]
        def confirm():
            if any(proof.mismatch and sel.get() for (sel,_,_),(_,proof) in zip(entries,batch)) and not messagebox.askyesno("需人工复核","有数字无法交叉验证。已逐行核对数量、成本和币种吗？",default="no",parent=review):return
            if snapshot!=app.settings.holdings:
                review.destroy()
                mark()
                status.set("原持仓已变化，请重新核对。")
                return
            app.settings.holdings=updated
            try:app._refresh_rows()
            except OSError:
                app.settings.holdings=old
                review.destroy()
                status.set("配置写入失败，请检查存储权限。")
                return
            review.destroy()
            win.destroy()
            app.request_refresh()
        ttk.Button(review,text="返回核对",command=review.destroy).pack(side="left",padx=16,pady=10)
        ttk.Button(review,text="确认同步",command=confirm).pack(side="right",padx=16,pady=10)
        review.bind("<Escape>",lambda e:review.destroy())
    def button(parent,label,fn):
        ttk.Button(parent,text=label,command=fn).pack(side="left",padx=4,pady=3)
    button(tools,"选择图片",lambda:load(filedialog.askopenfilename(parent=win,filetypes=[("截图","*.png *.jpg *.jpeg *.bmp *.webp")])) )
    button(tools,"粘贴图片  Ctrl+V",paste)
    button(tools,"联网匹配代码",lookup)
    button(footer,"查看勾选变化",commit)
    button(footer,"清空预览",reset)
    button(footer,"取消",win.destroy)
    win.bind("<Control-v>",paste)
    try:
        from tkinterdnd2 import TkinterDnD,DND_FILES
        TkinterDnD._require(app.root)
        body.drop_target_register(DND_FILES)
        body.dnd_bind("<<Drop>>",lambda e:load(win.tk.splitlist(e.data)[0]))
        caption("也可将一张截图拖到此窗口。",9)
    except Exception:pass
    win.deiconify()
    win.lift()
    win.focus_set()
