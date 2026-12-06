import sys, json, base64, os, urllib.request, time, re, math
URL = "http://127.0.0.1:8787/command"
ROOT = r"C:\Users\wojas\Desktop\repos\snowsmp\models"
IMGDIR = os.path.join(ROOT, "_tmp")
def call(action, params=None, timeout=300):
    body = json.dumps({"id": "r%d" % int(time.time()*1000), "action": action, "params": params or {}}).encode()
    req = urllib.request.Request(URL, data=body, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))
def strip(o, tag, imgs):
    if isinstance(o, dict):
        if "base64" in o and "data_url" in o: o = {k:v for k,v in o.items() if k!="data_url"}
        return {k: strip(v, tag + "_" + str(k), imgs) for k, v in o.items()}
    if isinstance(o, list):
        return [strip(v, tag + "_" + str(i), imgs) for i, v in enumerate(o)]
    if isinstance(o, str) and len(o) > 1500:
        m = re.match(r"^data:image/[a-z+]+;base64,(.*)$", o, re.S)
        b64 = m.group(1) if m else (o if re.match(r"^[A-Za-z0-9+/=\s]+$", o[:200]) else None)
        if b64:
            os.makedirs(IMGDIR, exist_ok=True)
            fn = os.path.join(IMGDIR, "%s.png" % re.sub(r"_(result|base64|shots)", "", tag).strip("_"))
            with open(fn, "wb") as f: f.write(base64.b64decode(b64))
            imgs.append(fn); return "<img:%s>" % os.path.basename(fn)
        return o[:200] + "...(%d chars)" % len(o)
    return o
def run(cmds, maxlen=400, stop=True):
    out=[]
    for i, c in enumerate(cmds):
        a = c["action"]; p = c.get("params", {})
        tag = c.get("tag", "%s_%d" % (a, i)); imgs=[]
        try: r = call(a, p)
        except Exception as e:
            print("[%d] %s EXC %s" % (i, a, e)); 
            if stop: return out
            continue
        r = strip(r, tag, imgs)
        s = json.dumps(r.get("result", r) if r.get("ok") else r, ensure_ascii=False)
        ml = c.get("maxlen", maxlen)
        if len(s) > ml: s = s[:ml] + "...(%d)" % len(s)
        print("[%d] %s %s -> %s" % (i, a, "OK" if r.get("ok") else "FAIL", s))
        out.append(r)
        if not r.get("ok") and stop: return out
    return out
def sphere(name, cy, R, parent, n=7, squash=0.95, sides=12, k=0.3, cx=0, cz=0, rx=None):
    H = R*squash; out=[]
    bounds = [-H + 2*H*i/n for i in range(n+1)]
    for i in range(n):
        a,b = bounds[i], bounds[i+1]
        if a<0<b: yq=0
        else:
            lo,hi=min(abs(a),abs(b)),max(abs(a),abs(b)); yq=lo+k*(hi-lo)
        r = R*math.sqrt(max(0.0,1-(yq/H)**2))/math.cos(math.pi/sides)
        out.append({"action":"add_cylinder","params":{"name":"%s_%d"%(name,i+1),"center":[cx,round(cy+(a+b)/2,3),cz],"radius":round(r,3),"length":round(b-a,3),"axis":"y","sides":sides,"parent":parent},"maxlen":120})
    return out
def shot(tag, view="front_right", w=500, h=600):
    return {"action":"screenshot","params":{"view":view,"width":w,"height":h},"tag":tag,"maxlen":100}
def js(code, params=None, tag=None, maxlen=1500):
    d={"action":"execute_script","params":{"code":code,"params":params or {}},"maxlen":maxlen}
    if tag: d["tag"]=tag
    return d
def C(action, maxlen=400, **params):
    return {"action":action,"params":params,"maxlen":maxlen}
def montage(files, out, cols=3, scale=1.0):
    from PIL import Image
    ims=[Image.open(f).convert("RGB") for f in files]
    if scale!=1.0: ims=[i.resize((int(i.width*scale),int(i.height*scale))) for i in ims]
    w=max(i.width for i in ims); h=max(i.height for i in ims)
    rows=(len(ims)+cols-1)//cols
    M=Image.new("RGB",(w*min(cols,len(ims)),h*rows),(20,20,24))
    for n,i in enumerate(ims): M.paste(i,((n%cols)*w,(n//cols)*h))
    M.save(out); return out
def export_all(N):
    import os
    D=os.path.join(ROOT,N); os.makedirs(D,exist_ok=True)
    p=lambda ext: os.path.join(D,N+ext).replace("\\","/")
    return run([
      js('Modes.options.edit.select(); Timeline.setTime(0); Canvas.updateAll(); return 1'),
      C('save_project',300,path=p('.bbmodel')),
      C('export_project',300,path=p('.geo.json')),
      js("const tex=Texture.all[0]; Blockbench.writeFile(params.png,{content:tex.getDataURL(),savetype:'image'}); const built=Animator.buildFile(undefined,false); const content=typeof built==='string'?built:JSON.stringify(built,null,2); Blockbench.writeFile(params.anim,{content,savetype:'text'}); return {png:params.png, anim:params.anim, n:Animation.all.length};",{"png":p('.png'),"anim":p('.animation.json')})
    ])
GECKO_EXPORT_JS = """
const orig=Blockbench.export; let cap=[];
Blockbench.export=(opts,cb)=>{cap.push(opts); return true;};
try { BarItems.export_geckolib_model.onClick(); } finally { Blockbench.export=orig; }
if(!cap.length) return {err:'no capture'};
Blockbench.writeFile(params.geo,{content:cap[0].content,savetype:'text'});
return {geo:params.geo, len:cap[0].content.length};
"""
def export_all(N):
    import os
    D=os.path.join(ROOT,N); os.makedirs(D,exist_ok=True)
    p=lambda ext: os.path.join(D,N+ext).replace("\\","/")
    return run([
      js('Modes.options.edit.select(); Timeline.setTime(0); Canvas.updateAll(); return 1'),
      C('save_project',300,path=p('.bbmodel')),
      js(GECKO_EXPORT_JS,{"geo":p('.geo.json')}),
      js("const tex=Texture.all[0]; Blockbench.writeFile(params.png,{content:tex.getDataURL(),savetype:'image'}); const built=Animator.buildFile(undefined,false); const content=typeof built==='string'?built:JSON.stringify(built,null,2); Blockbench.writeFile(params.anim,{content,savetype:'text'}); return {png:params.png, anim:params.anim, n:Animation.all.length};",{"png":p('.png'),"anim":p('.animation.json')})
    ])