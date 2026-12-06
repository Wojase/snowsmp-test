import sys, json, base64, os, urllib.request, time, re

URL = "http://127.0.0.1:8787/command"
IMGDIR = None
counter = [0]

def call(action, params, timeout=300):
    body = json.dumps({"id": "req-%d" % int(time.time()*1000), "action": action, "params": params}).encode()
    req = urllib.request.Request(URL, data=body, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))

def strip(o, tag):
    if isinstance(o, dict):
        return {k: strip(v, tag + "_" + str(k)) for k, v in o.items()}
    if isinstance(o, list):
        return [strip(v, tag + "_" + str(i)) for i, v in enumerate(o)]
    if isinstance(o, str) and len(o) > 1500:
        m = re.match(r"^data:image/[a-z+]+;base64,(.*)$", o, re.S)
        b64 = m.group(1) if m else (o if re.match(r"^[A-Za-z0-9+/=\s]+$", o[:200]) else None)
        if b64 and IMGDIR:
            counter[0] += 1
            fn = os.path.join(IMGDIR, "%s.png" % tag.strip("_"))
            with open(fn, "wb") as f:
                f.write(base64.b64decode(b64))
            return "<img:%s>" % fn
        return o[:300] + "...(%d chars)" % len(o)
    return o

def main():
    global IMGDIR
    path = sys.argv[1]
    IMGDIR = sys.argv[2] if len(sys.argv) > 2 else os.path.dirname(path)
    maxlen = int(sys.argv[3]) if len(sys.argv) > 3 else 3000
    os.makedirs(IMGDIR, exist_ok=True)
    with open(path, "r", encoding="utf-8") as f:
        cmds = json.load(f)
    if isinstance(cmds, dict):
        cmds = [cmds]
    for i, c in enumerate(cmds):
        a = c["action"]; p = c.get("params", {})
        tag = c.get("tag", "%s_%d" % (a, i))
        try:
            r = call(a, p)
        except Exception as e:
            print("[%d] %s EXC %s" % (i, a, e)); 
            if c.get("stop_on_error", True): break
            continue
        r = strip(r, tag)
        s = json.dumps(r, ensure_ascii=False)
        if len(s) > maxlen and not c.get("full"):
            s = s[:maxlen] + "...(%d)" % len(s)
        print("[%d] %s -> %s" % (i, a, s))
        if not r.get("ok") and c.get("stop_on_error", True):
            break

main()