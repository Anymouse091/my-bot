"""Python 3.10+ | BOT_TOKEN and ADMIN_ID in environment. Run python WaddyBotPlus.py.
First run without ADMIN_ID allows /id only. Set ADMIN_ID and restart.
Use private chats. Keep waddy.db on persistent storage. Run one polling process.
"""
import os, sqlite3, json, time, secrets, re
from urllib.request import urlopen, Request
from urllib.error import HTTPError
from html import escape

token=os.getenv("BOT_TOKEN","").strip()
admin=int(os.getenv("ADMIN_ID") or 0)
db=sqlite3.connect(os.getenv("DB_PATH","waddy.db"))
db.executescript("""
CREATE TABLE IF NOT EXISTS products(id INTEGER PRIMARY KEY,name TEXT,price INTEGER,active INTEGER DEFAULT 1);
CREATE TABLE IF NOT EXISTS settings(k TEXT PRIMARY KEY,v TEXT);
CREATE TABLE IF NOT EXISTS quotes(uid INTEGER PRIMARY KEY,nonce TEXT,pid INTEGER,price INTEGER);
CREATE TABLE IF NOT EXISTS orders(id INTEGER PRIMARY KEY,uid INTEGER,buyer TEXT,item TEXT,price INTEGER,status TEXT,created TEXT DEFAULT CURRENT_TIMESTAMP);
""")
if not db.execute("SELECT 1 FROM products").fetchone():
    db.executemany("INSERT INTO products(name,price) VALUES(?,?)",[
      ("CapCut Pro • Shared • 1 လ",6500),("CapCut Pro • Private • 1 လ",13000),
      ("ChatGPT Plus • Shared • 1 လ",0),("ChatGPT Plus • Private • 1 လ",0),
      ("Gemini Pro • 6 လ",0),("Canva Pro • 1 လ",0),("Canva Pro • 1 နှစ်",0),
      ("Alight Motion • 1 နှစ်",0),("Picsart Pro • 1 လ",0),("Picsart Pro • 6 လ",0),
      ("Outline VPN • 1 လ",0),("ExpressVPN • 1 လ",0),("Starlink Private VPN • 1 လ",5000)])
    db.commit()

def one(sql,*a):
    return db.execute(sql,a).fetchone()
def save(sql,*a):
    with db:
        return db.execute(sql,a).lastrowid
def get(k,default=""):
    row=one("SELECT v FROM settings WHERE k=?",k)
    return row[0] if row else default
def put(k,v):
    save("INSERT OR REPLACE INTO settings VALUES(?,?)",k,str(v))
def api(method,**params):
    req=Request(f"https://api.telegram.org/bot{token}/{method}",json.dumps(params).encode(),{"Content-Type":"application/json"})
    try:
        with urlopen(req,timeout=45) as res:
            return json.load(res)["result"]
    except HTTPError as err:
        if err.code==429:
            time.sleep(json.load(err).get("parameters",{}).get("retry_after",5))
        raise

def btn(label,data):
    return {"text":label,"callback_data":data}
home=[btn("🏠 ပင်မစာမျက်နှာ","home")]
slots={
 "welcome":("Welcome","💎"),"home":("Home","🏠"),"shop":("Products","🛍️"),
 "mine":("My Orders","📦"),"profile":("My Profile","👤"),"contact":("Customer Support","💬"),
 "confirm":("Confirm","🛒"),"cancel":("Cancel","❌"),"pay":("Payment","💳"),
 "kbz":("KBZPay","💵"),"wave":("WavePay","💵"),"aya":("AYA Pay","💵"),
 "new":("Pending","⏳"),"ok":("Accepted","👍"),"done":("Completed","✅"),"no":("Cancelled","❌"),
 "pending":("Admin Orders","📋"),"list":("Admin Products","📑"),"icons":("Emoji Manager","✨")}
def choices():
    return dict(slots,**{"p"+str(i):(n,"📱") for i,n in db.execute("SELECT id,name FROM products ORDER BY id")})
def icon(k):
    return get("icon."+k,get("emoji") if k in ("welcome","shop") else "")
def mark(k):
    fallback=slots.get(k,("", "📱"))[1]
    eid=icon(k)
    return f'<tg-emoji emoji-id="{eid}">{fallback}</tg-emoji>' if eid else fallback
def key(data):
    a,*parts=data.split(":")
    if a=="buy": return "p"+parts[0]
    if a=="set": return parts[-1]
    if a=="pick": return parts[0]
    return a if a in slots else ""
def send(uid,msg,rows=None,brand=False):
    if brand: msg=mark("welcome")+" "+msg
    def render(custom):
        body=msg if custom else re.sub(r'<tg-emoji emoji-id="[0-9]+">(.*?)</tg-emoji>',r'\1',msg)
        payload=dict(chat_id=uid,text=body,parse_mode="HTML")
        if rows:
            keys=[]
            for row in rows:
                line=[]
                for original in row:
                    b=original.copy()
                    k=key(b["callback_data"])
                    if k:
                        eid=icon(k) if custom else ""
                        b["text"]=re.sub(r"^(🏠|📦|💬) ","",b["text"])
                        if eid: b["icon_custom_emoji_id"]=eid
                        else: b["text"]=slots.get(k,("","📱"))[1]+" "+b["text"]
                    line.append(b)
                keys.append(line)
            payload["reply_markup"]={"inline_keyboard":keys}
        return api("sendMessage",**payload)
    try: return render(True)
    except HTTPError as e:
        if e.code!=400: raise
        return render(False)
def payments():
    lines=[escape(get("pay"))] if get("pay") else []
    for k in ("kbz","wave","aya"):
        if get(k): lines.append(mark(k)+" "+slots[k][0]+" • "+escape(get(k)))
    return mark("pay")+" <b>ငွေပေးချေရန်</b>\n"+"\n".join(lines) if lines else ""
def panel(say,mode,page):
    options=list(choices().items())
    rows=[[btn(name,"pick:"+k+":"+mode)] for k,(name,_) in options[page:page+8]]
    nav=[btn(label,f"page:{mode}:{p}") for label,p in [("⬅️",page-8),("➡️",page+8)] if 0<=p<len(options)]
    if nav: rows.append(nav)
    return say("ဖြုတ်မယ့်နေရာ ရွေးပါ။" if mode=="off" else "Emoji ထည့်မယ့်နေရာ ရွေးပါ။\nID • "+mode,rows+[[btn("Emoji Manager","icons")]])
def money(p):
    return f"{p:,} ကျပ်" if p else "ဈေးမေးရန်"
states={"new":"စောင့်ဆိုင်းဆဲ","ok":"လက်ခံပြီး","done":"ပြီးစီး","no":"ပယ်ဖျက်ပြီး"}
def details(i,staff=False):
    u,b,n,p,s,t=one("SELECT uid,buyer,item,price,status,created FROM orders WHERE id=?",i)
    product=one("SELECT id FROM products WHERE name=? ORDER BY id LIMIT 1",n)
    logo=mark("p"+str(product[0])) if product else "📱"
    msg=f"<b>Order #{i}</b> • {mark(s)} {states[s]}\n{logo} {escape(n)}\n{money(p)}\n{t} UTC"
    rows=[]
    if staff:
        msg+=f'\n<a href="tg://user?id={u}">{escape(b)}</a> • <code>{u}</code>'
        if s in ("new","ok"):
            rows=[[btn("လက်ခံမယ်" if s=="new" else "ပြီးစီးပြီ",f"set:{i}:"+("ok" if s=="new" else "done")),btn("ပယ်ဖျက်မယ်",f"set:{i}:no")]]
    return msg,rows
helptext="""<b>Waddy Admin</b>
/pending — လုပ်ဆောင်ရန် အော်ဒါများ
/list — ပစ္စည်း ID နှင့် ဈေးနှုန်း
/price 3 15000 — ဈေးပြင်ရန် (0 ဆို ဈေးမေးရန်)
/add 9000 Product Name — အသစ်ထည့်ရန်
/hide 3 — ဖျောက်ရန်
/show 3 — ပြန်ပြရန်
/contact @username — ဆက်သွယ်ရန်
/pay ငွေပေးချေရန်အချက်အလက် — အော်ဒါလက်ခံပြီးမှ ပြမည်
/reply 1 စာသား — Order #1 ဝယ်သူထံ စာပို့ရန်
Premium Emoji တစ်ခု ပို့ပြီး ရွေးပါ။
/resetemoji — ပုံမှန် Emoji ပြန်သုံးရန်"""
def handle(update):
    q=update.get("callback_query")
    m=q.get("message",{}) if q else update.get("message",{})
    if m.get("chat",{}).get("type")!="private": return
    user=(q or m)["from"]
    u=user["id"]
    if u!=m["chat"]["id"]: return
    staff=u==admin
    if q:
        try: api("answerCallbackQuery",callback_query_id=q["id"])
        except HTTPError: pass
    d=q.get("data","") if q else ""
    text="" if q else m.get("text","").strip()
    cmd,_,arg=text.partition(" ")
    arg=arg.strip()
    def say(msg,rows=None,brand=False): return send(u,msg,rows,brand)
    if cmd=="/id": return say(f"Telegram ID • <code>{u}</code>")
    if not admin: return say("ဆိုင်ဖွင့်ရန် ပြင်ဆင်နေပါတယ်။")
    if staff:
        if cmd=="/admin": return say(helptext,[[btn("Emoji Manager","icons")],[btn("အော်ဒါများ","pending:0"),btn("ဈေးစာရင်း","list:0")],home])
        if cmd=="/emoji" or d=="icons":
            return say("✨ <b>Emoji Manager</b>\nအသစ်ထည့်ဖို့၊ ပြောင်းဖို့ Premium Emoji တစ်ခု ဒီ Chat ထဲ ပို့ပြီး နေရာရွေးပါ။\n/kbz 09… အမည်\n/wave 09… အမည်\n/aya 09… အမည်\nငွေလက်ခံအကောင့် ဖြုတ်ရန် /kbz off စသဖြင့် သုံးပါ။",[[btn("Emoji ဖြုတ်ရန်","page:off:0")],home])
        if cmd=="/resetemoji": return panel(say,"off",0)
        if cmd in ("/kbz","/wave","/aya"):
            if not 1<=len(arg)<=200: return say("အကောင့်အချက်အလက် ထည့်ပါ။")
            put(cmd[1:],"" if arg=="off" else arg)
            return say("သိမ်းပြီးပါပြီ။\n"+payments())
        if not q and not cmd.startswith("/"):
            for e in m.get("entities",[]):
                if e["type"]=="custom_emoji":
                    return panel(say,e["custom_emoji_id"],0)
        if re.fullmatch(r"page:(off|[0-9]{1,20}):[0-9]{1,8}",d):
            _,mode,page=d.split(":")
            return panel(say,mode,int(page))
        if re.fullmatch(r"pick:[a-z0-9]+:(off|[0-9]{1,20})",d):
            _,k,mode=d.split(":")
            if k not in choices(): return
            put("icon."+k,"" if mode=="off" else mode)
            return say(mark(k)+" "+escape(choices()[k][0])+" • ပြင်ပြီးပါပြီ။",[[btn("နောက်တစ်နေရာ ရွေးရန်","page:"+mode+":0")],home])
        if cmd in ("/contact","/pay"):
            if not 1<=len(arg)<=500: return say("အချက်အလက် ထည့်ပေးပါ။")
            put(cmd[1:],arg); return say("သိမ်းပြီးပါပြီ။")
        if cmd in ("/add","/price","/hide","/show","/reply"):
            a,_,b=arg.partition(" ")
            if not a.isdecimal() or len(a)>10: return say(helptext)
            i=int(a)
            if cmd=="/reply":
                r=one("SELECT uid FROM orders WHERE id=?",i)
                if not r or not 1<=len(b)<=2000: return say(helptext)
                try: send(r[0],f"💬 Waddy Little Store • #{i}\n"+escape(b))
                except HTTPError: return say("စာပို့မရပါ။")
                return say("ပို့ပြီးပါပြီ။")
            if cmd=="/add":
                if not 1<=len(b)<=38: return say("အမည်ကို စာလုံး ၁ မှ ၃၈ အတွင်း ထည့်ပါ။")
                save("INSERT INTO products(name,price) VALUES(?,?)",b,i)
            elif not one("SELECT id FROM products WHERE id=?",i): return say("ID မတွေ့ပါ။")
            elif cmd=="/price":
                if not b.isdecimal() or len(b)>10: return say(helptext)
                save("UPDATE products SET price=? WHERE id=?",int(b),i)
            else: save("UPDATE products SET active=? WHERE id=?",int(cmd=="/show"),i)
            return say("ပြင်ပြီးပါပြီ။ /list")
        if re.fullmatch(r"set:[0-9]{1,15}:(ok|done|no)",d):
            _,i,s=d.split(":")
            r=one("SELECT uid,status FROM orders WHERE id=?",i)
            if not r or s not in {"new":["ok","no"],"ok":["done","no"]}.get(r[1],[]): return say("အခြေအနေ ပြောင်းထားပြီးပါပြီ။")
            save("UPDATE orders SET status=? WHERE id=?",s,i)
            msg,rows=details(i,True)
            say(msg,rows)
            extra=payments() if s=="ok" else ""
            try: send(r[0],details(i)[0]+"\n"+extra,[home])
            except HTTPError: say("ဝယ်သူထံ အကြောင်းကြားမရပါ။")
            return
    if cmd=="/orders": d="mine:0"
    if staff and cmd in ("/pending","/list"): d=cmd[1:]+":0"
    if re.fullmatch(r"(shop|mine|pending|list):[0-9]{1,8}",d):
        mode,offset=d.split(":"); off=int(offset)
        if mode in ("pending","list") and not staff: return
        rows=[]; lines=[]
        if mode in ("shop","list"):
            items=db.execute("SELECT * FROM products "+("WHERE active=1 " if mode=="shop" else "")+"ORDER BY id LIMIT 9 OFFSET ?",(off,)).fetchall()
            for i,n,p,on in items[:8]:
                if mode=="shop": rows.append([btn(f"{n} • {money(p)}",f"buy:{i}")])
                else: lines.append(f"{i} {'✅' if on else '⛔'} {escape(n)} • {money(p)}")
        else:
            items=db.execute("SELECT id FROM orders WHERE "+("status IN ('new','ok')" if mode=="pending" else "uid=?")+" ORDER BY id DESC LIMIT 9 OFFSET ?",(off,) if mode=="pending" else (u,off)).fetchall()
            for i, in items[:8]:
                msg,actions=details(i,mode=="pending")
                if actions: say(msg,actions)
                else: lines.append(msg)
        nav=[]
        if off: nav.append(btn("⬅️ ရှေ့",f"{mode}:{max(0,off-8)}"))
        if len(items)>8: nav.append(btn("နောက် ➡️",f"{mode}:{off+8}"))
        if nav: rows.append(nav)
        title={"shop":"ဝယ်ယူမယ့် ပစ္စည်းကို ရွေးပါ။","list":"ပစ္စည်းစာရင်း","mine":"ကျွန်ုပ်၏ အော်ဒါများ","pending":"လုပ်ဆောင်ရန် အော်ဒါများ"}[mode]
        return say(mark(mode)+" <b>"+title+"</b>\n"+("\n\n".join(lines) if items else "စာရင်းမရှိသေးပါ။"),rows+[home])
    if re.fullmatch(r"buy:[0-9]{1,15}",d):
        i=int(d[4:])
        r=one("SELECT name,price FROM products WHERE id=? AND active=1",i)
        if not r: return say("လောလောဆယ် မရနိုင်ပါ။",[home])
        n,p=r; key=secrets.token_hex(10)
        save("INSERT OR REPLACE INTO quotes VALUES(?,?,?,?)",u,key,i,p)
        return say(f"{mark('p'+str(i))} <b>{escape(n)}</b>\n{money(p)}\nဆိုင်က အတည်ပြုပြီးမှ ငွေလွှဲပါ။",[[btn("အော်ဒါတင်မယ်" if p else "ဈေးမေးမယ်","confirm:"+key)],[btn("မယူတော့ပါ","cancel:"+key)]])
    if d.startswith("cancel:"):
        save("DELETE FROM quotes WHERE uid=? AND nonce=?",u,d[7:])
        d="home"
    if d.startswith("confirm:"):
        with db:
            db.execute("BEGIN IMMEDIATE")
            row=one("SELECT p.name,p.price FROM quotes q JOIN products p ON q.pid=p.id WHERE q.uid=? AND q.nonce=? AND p.active=1 AND p.price=q.price",u,d[8:])
            if row:
                db.execute("DELETE FROM quotes WHERE uid=?",(u,))
                buyer="@"+user["username"] if user.get("username") else user.get("first_name","Customer")
                i=db.execute("INSERT INTO orders(uid,buyer,item,price,status) VALUES(?,?,?,?,'new')",(u,buyer,*row)).lastrowid
        if not row: return say("ထပ်တင်လို့မရပါ။ /orders မှာ စစ်ပါ။ ဈေးပြောင်းထားရင် ပြန်ရွေးပါ။",[home])
        try: send(admin,*details(i,True))
        except HTTPError: print("Admin notification failed",i)
        return say(details(i)[0]+"\nဆိုင်က အကြောင်းပြန်မယ့်အချိန်အထိ စောင့်ပေးပါ။",[home])
    if d=="profile":
        count=one("SELECT count(*) FROM orders WHERE uid=?",u)[0]
        return say(mark("profile")+" "+escape(user.get("first_name","Customer"))+f"\nID • <code>{u}</code>\nအော်ဒါ • {count}",[home])
    if d=="contact": return say(mark("contact")+" "+escape(get("contact","အော်ဒါတင်ပြီး ဆိုင်ရဲ့အကြောင်းပြန်စာကို စောင့်ပေးပါ။")),[home])
    say("<b>Waddy Little Store</b>\nမင်္ဂလာပါရှင့်။ ကြိုဆိုပါတယ် 💕\nPassword နဲ့ OTP မပို့ပါနဲ့။"+("\n/admin • ဆိုင်စီမံရန်" if staff else ""),[[btn("ပစ္စည်းနှင့် ဈေးနှုန်းများ","shop:0")],[btn("My Profile","profile")],[btn("📦 အော်ဒါများ","mine:0"),btn("💬 ဆက်သွယ်ရန်","contact")]],True)

if __name__=="__main__":
    if not token: raise SystemExit("Set BOT_TOKEN first")
    print("Polling started",flush=True)
    while True:
        try:
            for update in api("getUpdates",offset=int(get("offset","0")),timeout=30,allowed_updates=["message","callback_query"]):
                try: handle(update)
                except Exception as ex: print("Update failed",type(ex).__name__,getattr(ex,"code",""),flush=True)
                put("offset",update["update_id"]+1)
        except Exception as ex:
            print("Polling error",type(ex).__name__,getattr(ex,"code",""),flush=True)
            time.sleep(5)
