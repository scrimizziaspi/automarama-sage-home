"""Sage Home, a local desk assistant for Raspberry Pi OS and Linux. Python 3.9+."""
import argparse
from datetime import datetime
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import ipaddress
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from urllib.parse import urlencode, urlsplit
from urllib.request import build_opener, HTTPRedirectHandler, Request
import webbrowser


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def request_json(url, data=None, token=None):
    headers = {"User-Agent": "Automarama-Sage/0.1 (+https://automarama.com/builds/sage/)"}
    if token:
        headers["Authorization"] = "Bearer " + token
    if data is not None:
        headers["Content-Type"] = "application/json"
    body = json.dumps(data).encode() if data is not None else None
    with build_opener(NoRedirect()).open(Request(url, body, headers), timeout=180) as res:
        return json.load(res)


def ask(question, history=()):
    response = request_json("http://127.0.0.1:11434/api/chat", {
        "model": os.getenv("SAGE_MODEL", "smollm2:360m"), "stream": False,
        "messages": [{"role": "system", "content": "You are Sage, a local desk assistant. Reply briefly. Never claim to have taken an action."},
                     *history, {"role": "user", "content": question}]})
    return response["message"]["content"]


def library_root():
    value = os.getenv("SAGE_LIBRARY")
    if not value or not Path(value).is_dir():
        raise ValueError("Set SAGE_LIBRARY to your document library folder.")
    return Path(value).resolve()


def documents(query):
    root = library_root()
    rows = []
    for directory, dirs, files in os.walk(root, followlinks=False):
        dirs[:] = sorted(d for d in dirs if not d.startswith(".") and not (Path(directory)/d).is_symlink())
        for name in sorted(files):
            path = Path(directory)/name
            if name.startswith(".") or path.is_symlink() or path.suffix.lower() not in {".md", ".txt", ".pdf", ".epub"}:
                continue
            relative = str(path.relative_to(root))
            if query.casefold() in relative.casefold():
                rows.append(relative)
            elif path.suffix.lower() in {".txt", ".md"}:
                with path.open("r", encoding="utf-8", errors="replace") as stream:
                    if query.casefold() in stream.read(128000).casefold():
                        rows.append(relative)
            if len(rows) >= 50:
                return rows
    return rows


def approve(message):
    if not sys.stdin.isatty():
        raise ValueError(message + ". Run interactively to approve.")
    return input(message + " [yes/no] ").strip().lower() == "yes"


def print_document(relative, printer):
    root = library_root()
    path = (root/relative).resolve(strict=True)
    if not path.is_relative_to(root) or not path.is_file() or path.suffix.lower() not in {".pdf", ".txt"}:
        raise ValueError("Choose a PDF or text file inside SAGE_LIBRARY.")
    if not re.fullmatch(r"[\w.-]{1,100}", printer):
        raise ValueError("Enter the CUPS queue name.")
    if approve("Print one copy of " + str(path.relative_to(root)) + " on " + printer):
        subprocess.run(["lp", "-d", printer, "-n", "1", "--", str(path)], check=True)


def light(entity, action):
    allowed = {v.strip() for v in os.getenv("SAGE_LIGHTS", "").split(",")}
    if entity not in allowed or not re.fullmatch(r"light\.[a-z0-9_]+", entity):
        raise ValueError("Choose a light listed in SAGE_LIGHTS.")
    base = os.getenv("SAGE_HA_URL", "").rstrip("/")
    target = urlsplit(base)
    if target.scheme != "https" and not (target.scheme == "http" and target.hostname in {"127.0.0.1","localhost","::1"}):
        raise ValueError("Set SAGE_HA_URL to your HTTPS Home Assistant address or HTTP localhost.")
    token = os.getenv("SAGE_HA_TOKEN")
    if not token:
        raise ValueError("Set SAGE_HA_TOKEN locally.")
    if action == "state":
        return request_json(base+"/api/states/"+entity, token=token)["state"]
    if approve("Turn " + entity + " " + action):
        request_json(base+"/api/services/light/turn_"+action, {"entity_id":entity},token)
        return request_json(base+"/api/states/"+entity,token=token)["state"]
    return "Canceled."


def search(text, shopping=False):
    url = ("https://www.google.com/search?"+urlencode({"tbm":"shop","q":text}) if shopping
           else "https://duckduckgo.com/?"+urlencode({"q":text}))
    webbrowser.open(url)
    return url


def wiki(text):
    data=request_json("https://en.wikipedia.org/w/api.php?"+urlencode({
        "action":"opensearch","format":"json","search":text,"limit":5,"namespace":0}))
    return "\n".join(a+" — "+u for a,u in zip(data[1],data[3])) or "No matching articles."


def research(text):
    base=os.getenv("SAGE_SEARCH_URL","").rstrip("/")
    if not base:
        return search(text)
    target=urlsplit(base)
    if target.scheme!="https" and not (target.scheme=="http" and target.hostname in {"127.0.0.1","localhost","::1"}):
        raise ValueError("Use HTTPS or a local loopback SearXNG address.")
    results=request_json(base+"/search?"+urlencode({"q":text,"format":"json"}))
    links=[str(item["title"])+" — "+item["url"] for item in results.get("results",[])[:5]
           if urlsplit(item.get("url","")).scheme in {"http","https"}]
    return "\n".join(links) or "No results."


def reply(text,history):
    query=re.fullmatch(r"(?:find|look for) (.+) in my library",text,re.I)
    device=re.fullmatch(r"turn (on|off) (?:the )?(.+?) light",text,re.I)
    browse=re.fullmatch(r"(search the web for|shop for|look up) (.+)",text,re.I)
    doc=re.fullmatch(r"print (.+) on ([\w.-]+)",text,re.I)
    if query:return ", ".join(documents(query[1])[:5]) or "No matches in your library."
    if device:return light("light."+device[2].lower().replace(" ","_"),device[1].lower())
    if doc:
        print_document(doc[1],doc[2])
        return "Print request reviewed."
    if browse:
        action=browse[1].lower()
        if action=="shop for":return search(browse[2],True)
        if action=="look up":return wiki(browse[2])
        return research(browse[2])
    answer=ask(text,history[-10:])
    history.extend([{"role":"user","content":text},{"role":"assistant","content":answer}])
    del history[:-10]
    return answer


def chat():
    print("Sage Home · /exit to leave. Try 'find filters in my library' or 'search the web for a round LCD'.")
    history=[]
    while True:
        try:text=input("You > ").strip()
        except EOFError:return
        if text in {"/exit","/quit"}:return
        if text:
            try:print("Sage >",reply(text,history))
            except (OSError,ValueError,RuntimeError,subprocess.SubprocessError) as exc:print(str(exc))


def capture(directory):
    # Concurrent exposures are appropriate for a static calibration board. No sync claim.
    dest = Path(directory)
    if dest.exists():
        raise ValueError("Choose a new capture folder.")
    binary = shutil.which("rpicam-still")
    if not binary:
        raise ValueError("Install rpicam-apps on Raspberry Pi OS and connect both cameras.")
    dest.mkdir(parents=True)
    jobs = []
    try:
        for i, name in enumerate(("left","right")):
            jobs.append(subprocess.Popen([binary,"--camera",str(i),"--nopreview","--timeout","1600",
                       "--width","640","--height","480","-o",str(dest/(name+".jpg"))]))
        if any(rc != 0 for rc in [p.wait(timeout=30) for p in jobs]):
            raise RuntimeError("Camera capture failed.")
        if any(not (dest/(n+".jpg")).stat().st_size for n in ("left","right")):
            raise RuntimeError("A frame was empty.")
    except BaseException:
        for p in jobs:
            if p.poll() is None:
                p.kill()
            p.wait()
        for name in ("left.jpg","right.jpg"):
            (dest/name).unlink(missing_ok=True)
        if not any(dest.iterdir()):
            dest.rmdir()
        raise
    return "Saved left.jpg and right.jpg. Check camera numbering against the physical eyes."


def status_html():
    sensor = Path("/sys/class/thermal/thermal_zone0/temp")
    temp = ""
    if sensor.is_file():
        try:
            temp = " · %.0f °C" % (int(sensor.read_text().strip())/1000)
        except (ValueError,OSError):
            pass
    now = datetime.now().strftime("%H:%M")
    return ('<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
        '<meta http-equiv="refresh" content="30"><title>Sage status</title><style>body{margin:0;background:#081a27;color:#d7ebf2;'
        'font:1rem system-ui;min-height:100vh;display:grid;place-content:center;text-align:center}b{font-size:3rem;color:#94ccf2}'
        'small{display:block}</style><main><b aria-label="Sage gear">&#9881;</b><div>Sage online</div><small>'+escape(now+temp)+'</small></main>')


def serve(bind, port):
    address = ipaddress.IPv4Address(bind)
    if not address.is_private or address.is_unspecified or address.is_multicast:
        raise ValueError("Use 127.0.0.1 or the Pi's specific private Wi-Fi IPv4 address.")
    class Status(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path not in ("/", "/status"):
                self.send_error(404);return
            body = status_html().encode()
            self.send_response(200);self.send_header("Content-Type","text/html; charset=utf-8")
            self.send_header("Cache-Control","no-store");self.send_header("Content-Length",str(len(body)))
            self.end_headers();self.wfile.write(body)
        def log_message(self,*args):
            pass
    with ThreadingHTTPServer((bind,port),Status) as server:
        print("Read-only status display at http://%s:%d/" % server.server_address,flush=True)
        server.serve_forever()


def voice():
    # One deliberate push-to-talk turn; only a local model produces the spoken answer.
    import tempfile
    import wave
    try:
        from vosk import Model, KaldiRecognizer
    except ImportError as exc:
        raise ValueError("Install the optional vosk module and set SAGE_VOSK_MODEL.") from exc
    folder=os.getenv("SAGE_VOSK_MODEL")
    if not folder or not Path(folder).is_dir():
        raise ValueError("Set SAGE_VOSK_MODEL to an extracted local Vosk speech model.")
    recog=KaldiRecognizer(Model(folder),16000)
    print("Speak after recording starts. Listening for six seconds.",flush=True)
    with tempfile.TemporaryDirectory() as temp:
        wav=Path(temp)/"turn.wav"
        subprocess.run(["arecord","-q","-d","6","-r","16000","-c","1","-f","S16_LE","-t","wav",str(wav)],check=True)
        phrases=[]
        with wave.open(str(wav),"rb") as stream:
            for chunk in iter(lambda:stream.readframes(4000),b""):
                if recog.AcceptWaveform(chunk):
                    phrases.append(json.loads(recog.Result()).get("text",""))
        phrases.append(json.loads(recog.FinalResult()).get("text",""))
    utterance=" ".join(phrases).strip()
    if not utterance:
        return "No speech recognized."
    print("Heard: "+utterance,flush=True)
    answer=reply(utterance,[])
    subprocess.run(["espeak-ng","--stdin"],input=answer,text=True,check=True)
    return answer


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);cmd=p.add_subparsers(dest="action",required=True)
    for name in ("ask","find","web","wiki","shop"):
        cmd.add_parser(name).add_argument("query",nargs="+")
    cmd.add_parser("voice")
    cmd.add_parser("chat")
    pr=cmd.add_parser("print");pr.add_argument("document");pr.add_argument("--printer",required=True)
    ha=cmd.add_parser("light");ha.add_argument("entity");ha.add_argument("state",choices=["state","on","off"])
    cp=cmd.add_parser("capture");cp.add_argument("folder")
    st=cmd.add_parser("status");st.add_argument("--bind",default="127.0.0.1");st.add_argument("--port",type=int,default=8765)
    a=p.parse_args(argv);q=" ".join(getattr(a,"query",[]))
    if a.action=="ask":return ask(q)
    if a.action=="voice":return voice()
    if a.action=="chat":return chat()
    if a.action=="find":return "\n".join(documents(q)) or "No matches."
    if a.action=="web":return research(q)
    if a.action=="shop":return search(q,True)
    if a.action=="wiki":return wiki(q)
    if a.action=="print":return print_document(a.document,a.printer)
    if a.action=="light":return light(a.entity,a.state)
    if a.action=="capture":return capture(a.folder)
    return serve(a.bind,a.port)


def cli():
    try:
        result=main()
        if result:print(result)
    except KeyboardInterrupt:
        pass
    except (OSError,RuntimeError,ValueError,KeyError,subprocess.SubprocessError) as exc:
        sys.exit(str(exc))


if __name__=="__main__":
    cli()
