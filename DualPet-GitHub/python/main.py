"""DualPet. Only the App loop uses Bridge. Web requests queue actions."""
from arduino.app_utils import App, Bridge
from arduino.app_bricks.web_ui import WebUI
import time
from queue import SimpleQueue

ui = WebUI()
actions = SimpleQueue()
status = {}
previous = None
clock = time.monotonic
born = clock()
last_sample = next_tx = last_change = 0
cpu = ram = None
xp, joy, hunger = 0, 60, 35
effect, until = 0, 0
error = ""
labels = ["散步", "吃點心", "被摸摸", "睡覺", "CPU 忙碌", "記憶體吃緊", "開心跳跳"]

def sample():
    global previous, cpu, ram
    try:
        with open("/proc/stat") as f:
            v = list(map(int, f.readline().split()[1:9]))
        current = sum(v), v[3]+v[4]
        if previous and current[0] > previous[0]:
            cpu = max(0,min(100,round(100*(1-(current[1]-previous[1])/(current[0]-previous[0])))))
        previous = current
        with open("/proc/meminfo") as f:
            m = {a[0]:int(a[1]) for a in map(str.split,f) if len(a)>1}
        ram = round(100*(1-m["MemAvailable:"]/m["MemTotal:"]))
    except (OSError, KeyError, ValueError, IndexError, ZeroDivisionError):
        cpu = ram = None

import math
import json
from pathlib import Path

from datetime import datetime, timedelta, timezone

def today():
    return datetime.now(timezone(timedelta(hours=8))).date().isoformat()

root = Path(__file__).resolve().parent.parent
paths = [root/".local", root/"data", root/"python"]
paths = [p for p in paths if p.is_dir()]
store = next((p/"dualpet.json" for p in paths if (p/"dualpet.json").is_file()), None)
wallet = dict(xp=0,joy=60,hunger=35,coins=20,owned=[],hat="",room="",plant=False,lampdecor=False,plush=False,mat=False,
              records=[],day="",minutes=0,bonus=False)
warning = ""
locked = False
if store:
    try:
        loaded=json.loads(store.read_text())
        if isinstance(loaded,dict):
            for key in ("lampdecor","plush","mat"): loaded.setdefault(key,False)
        if not isinstance(loaded,dict) or not all(type(loaded.get(k)) is type(v) for k,v in wallet.items()):
            raise ValueError()
        wallet.update(loaded)
    except (OSError,ValueError):
        locked=True
        warning="存檔讀取失敗，已停用寫入以保留原檔"

def save():
    global store,warning
    if locked: return
    for f in ([store] if store else [p/"dualpet.json" for p in paths]):
        try:
            temp=f.with_suffix(".tmp")
            temp.write_text(json.dumps(wallet,ensure_ascii=False))
            temp.replace(f)
            store=f
            warning=""
            return
        except OSError:
            continue
    warning="存檔失敗，進度暫時只在記憶體中"

prices={"fish":5,"milk":8,"tuna":9,"chicken":12,"pudding":10,
        "bow":10,"berry":20,"bunny":15,"frog":18,"wizard":25,"sailor":15,
        "plant":15,"lampdecor":12,"plush":16,"mat":10,
        "sakura":25,"stars":30,"ocean":20,"forest":22,"snow":25}
names=dict(fish="小魚乾",milk="鮮奶",tuna="鮪魚罐頭",chicken="雞肉餐",pudding="貓咪布丁",
           bow="蝴蝶結",berry="草莓帽",bunny="兔耳朵",frog="青蛙帽",wizard="魔法帽",sailor="水手帽",
           plant="小盆栽",lampdecor="蘑菇燈",plush="小熊玩偶",mat="海鹽地毯",
           sakura="櫻花房",stars="星空房",ocean="海洋房",forest="森林房",snow="雪景房")
foods={"fish":(40,5),"milk":(20,20),"tuna":(45,10),"chicken":(60,15),"pudding":(10,35)}
hats={"bow","berry","bunny","frog","wizard","sailor"}
decor={"plant","lampdecor","plush","mat"}
starts={"focus"+str(n):n for n in [10]+[60*i for i in range(1,61)]}
breaks={"break"+str(n):n*60 for n in range(1,31)}
state="idle"
duration=1500
rest_seconds=300
rest=extra=False
deadline=remaining=event=earned=0
last_touch=last_change=born
prior=None
receipt=""
receipt_id=0

def shop(item,now):
    global effect,until,last_touch
    w=wallet
    food=item in foods
    if food or item not in w["owned"]:
        if w["coins"]<prices[item]:return "金幣不足，再完成一回吧！"
        w["coins"]-=prices[item]
        if not food:w["owned"].append(item)
    if food:
        effect,until,last_touch=1,now+3,now
        w["hunger"]=max(0,w["hunger"]-foods[item][0])
        w["joy"]=min(100,w["joy"]+foods[item][1])
        msg="吃掉了"+names[item]
    elif item in decor:
        w[item]=not w[item]
        msg=("擺上" if w[item] else "收起")+names[item]
    else:
        slot="hat" if item in hats else "room"
        w[slot]="" if w[slot]==item else item
        msg=("使用" if w[slot] else "收起")+names[item]
    save()
    return msg

def loop():
    global state,duration,rest_seconds,rest,extra,deadline,remaining,last_touch,last_change,prior,event
    global last_sample,next_tx,effect,until,error,status,earned,receipt,receipt_id
    now=clock()
    w=wallet
    if now-last_sample>=1 or not w["day"]:
        sample()
        last_sample=now
        if w["day"]!=today():
            w.update(day=today(),minutes=0,bonus=False)
            save()
    if state=="running" and now>=deadline:
        state="done"
        event=time.time_ns()//1000000
        last_touch=now
        until=earned=0
        if not rest and duration>10:
            minutes=duration//60
            w["minutes"]+=minutes
            earned=minutes+(5 if minutes>=25 else 0)+(5 if extra else 0)
            if w["minutes"]>=60 and not w["bonus"]:
                earned+=50
                w["bonus"]=True
            w["coins"]+=earned
            w["records"].append(dict(t=event,m=minutes,gold=earned))
            w["xp"]+=5
            w["joy"]=min(100,w["joy"]+10)
            save()
    while not actions.empty():
        a=actions.get()
        if a=="clearhat":
            w["hat"]=""
            save()
        elif a in prices:
            receipt=shop(a,now)
            receipt_id+=1
        elif a in breaks and state in ("idle","done"):
            rest_seconds=breaks[a]
        elif a in starts or a=="extend":
            if state not in ("idle","done"):continue
            if a=="extend" and (state!="done" or rest or duration!=300):continue
            extra=a=="extend"
            duration=600 if extra else starts[a]
            rest=False
            state="running"
            deadline=now+duration
            until=0
        elif a=="rest" and state=="done" and not rest:
            rest=True
            until=0
            state="running"
            deadline=now+(5 if duration==10 else rest_seconds)
        elif a=="pause" and state=="running":
            remaining=deadline-now
            state="paused"
        elif a=="resume" and state=="paused":
            deadline=now+remaining
            state="running"
        elif a=="reset":
            state="idle"
            rest=False
            last_touch=now
        elif a in ("feed","pet","sleep"):
            last_touch=now
            effect={"feed":1,"pet":2,"sleep":3}[a]
            until=now+(10 if a=="sleep" else 3)
            if a=="feed": w["hunger"]=max(0,w["hunger"]-20)
            if a=="pet": w["joy"]=min(100,w["joy"]+10)
            w["xp"]+=1
            save()
    if now-last_change>=60:
        w["hunger"]=min(100,w["hunger"]+1)
        w["joy"]=max(0,w["joy"]-1)
        last_change=now
        save()
    mood=0
    if now<until: mood=effect
    elif state=="done": mood=6
    elif state=="running": mood=3 if rest else 0
    elif (cpu or 0)>=80: mood=4
    elif (ram or 0)>=85: mood=5
    elif now-last_touch>60: mood=3
    lamp={"running":2 if rest else 1,"done":4,"paused":3,"idle":5 if w["hunger"]>=80 else 0}[state]
    code=10*lamp+mood
    if now>=next_tx or prior!=code:
        try:
            if int(Bridge.call("pet_plus",code))!=code:raise ValueError("MCU 回覆不符")
            error=""
        except Exception as exc:
            error=str(exc)[:140] or "Bridge error"
        prior=code
        next_tx=now+1
    left=deadline-now if state=="running" else remaining if state=="paused" else 0
    status=dict(w,version=6,cpu=cpu,ram=ram,owned=w["owned"][:],lamp=lamp,prices=prices,
                receipt=receipt,receipt_id=receipt_id,earned=earned,rest_seconds=rest_seconds,
                mood=labels[mood],error=error,warning=warning,state=state,rest=rest,
                duration=duration,left=max(0,math.ceil(left)),event=event,records=w["records"][-500:])
    time.sleep(.04)

def read_state():
    return status

def handler(action):
    def submit():
        actions.put(action)
        return {"ok":True}
    return submit

ui.expose_api("GET","/api/state",read_state)
for action in [*starts,*breaks,*prices,"clearhat","feed","pet","sleep","pause","resume","rest","reset","extend"]:
    ui.expose_api("POST","/api/"+action,handler(action))
App.run(user_loop=loop)
