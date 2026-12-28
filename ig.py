# Posts Reels straight to Instagram @donteatcrumb (Instagram API with Instagram Login, no Buffer). Instagram fetches the public file itself.
# ig.json: [{"due": "2026-12-28T12:00:00+01:00", "text": "<caption>", "url": "<release mp4>", "file": "covers/x.jpg"}]
# python ig.py login = paste the key once on a local page: it goes into the GitHub secret IG_TOKEN and what is due is posted.   Test: python ig.py test
# shortcut: the key lasts 60 days, then log in again; refresh it in the workflow once GitHub may run it.
import html, http.server, json, os, secrets, subprocess, sys, time, urllib.error, urllib.parse, urllib.request, webbrowser
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__)); Q = os.path.join(HERE, 'ig.json'); REPO = 'golfpunk08/crumb-videos'; NAME = 'donteatcrumb'
RAW = f'https://raw.githubusercontent.com/{REPO}/main/'; API = 'https://graph.instagram.com/v27.0/'
key = lambda s: s.split('\n')[0].strip().lower()
when = lambda e: datetime.fromisoformat(e['due'])

def call(path, token, **data):
    r = urllib.request.Request(API + path, urllib.parse.urlencode(data).encode() if data else None, {'Authorization': 'Bearer ' + token})
    try: return json.load(urllib.request.urlopen(r, timeout=120))
    except urllib.error.HTTPError as x: raise RuntimeError(f'Instagram said {x.code}: {x.read().decode()[:400]}') from None

def me(token):
    u = call('me?fields=user_id,username', token)
    if u['username'] != NAME: raise RuntimeError(f"This key is for @{u['username']}, not @{NAME}.")
    return u['user_id']

def todo(queue, now, live):
    """Entries to post now; one that is already on the account only gets its id: never twice."""
    out = []
    for e in queue:
        if e.get('id') or when(e) > now: continue
        if key(e['text']) in live: e['id'] = live[key(e['text'])]
        else: out.append(e)
    return out

def post(e, uid, token, wait=20):
    box = call(f'{uid}/media', token, media_type='REELS', video_url=e['url'], cover_url=RAW + e['file'], caption=e['text'], share_to_feed='true')['id']
    for _ in range(int(900 / wait)):
        s = call(f'{box}?fields=status_code,status', token)
        if s['status_code'] == 'FINISHED': return call(f'{uid}/media_publish', token, creation_id=box)['id']
        if s['status_code'] != 'IN_PROGRESS': break
        time.sleep(wait)
    raise RuntimeError(f'Instagram could not prepare the film: {s}')

def main(token):
    if not token: return print('DRY, no key')
    uid = me(token); queue = json.load(open(Q, encoding='utf-8')); save = lambda: json.dump(queue, open(Q, 'w', encoding='utf-8', newline='\n'), ensure_ascii=False, indent=1)
    live = {key(m.get('caption', '')): m['id'] for m in call(f'{uid}/media?fields=caption&limit=50', token)['data']}
    open_ = todo(queue, datetime.now(timezone.utc), live); save()
    for e in open_:
        e['id'] = post(e, uid, token); save()
        print('posted', e['id'], call(f"{e['id']}?fields=permalink", token)['permalink'], flush=True)
    if not open_: print('nothing to do')

def login():
    path = '/' + secrets.token_urlsafe(16); got = []
    class H(http.server.BaseHTTPRequestHandler):
        def page(self, text, form=True):
            self.send_response(200); self.send_header('Content-Type', 'text/html; charset=utf-8'); self.end_headers()
            self.wfile.write(f'<!doctype html><title>Crumb Instagram key</title><body style="font:18px sans-serif;max-width:34em;margin:4em auto"><h1>Crumb: Instagram key</h1><p>{html.escape(text)}</p>{"<form method=post><label>Key <input type=password name=t autocomplete=off autofocus style=width:100%></label><p><button style=font-size:1em>Save and post Day 1</button></form>" if form else ""}'.encode())
        def do_GET(self): self.page('Paste the key from the Meta page here. It stays on this PC and in your private GitHub secrets.') if self.path == path else self.send_error(404)
        def do_POST(self):
            if self.path != path: return self.send_error(404)
            t = urllib.parse.parse_qs(self.rfile.read(int(self.headers['Content-Length'])).decode()).get('t', [''])[0].strip()
            try: me(t)
            except Exception as x: print('refused:', x, flush=True); return self.page(f'That did not work. {x}')
            got.append(t); self.page('Key is right. Day 1 is being posted now, you can close this tab.', False)
        def log_message(self, *a): pass
    s = http.server.HTTPServer(('127.0.0.1', 0), H); webbrowser.open(f'http://127.0.0.1:{s.server_port}{path}'); print('waiting for the key ...', flush=True)
    while not got: s.handle_request()
    subprocess.run(['gh', 'secret', 'set', 'IG_TOKEN', '-R', REPO], input=got[0].encode(), check=True); print('key saved', flush=True)
    main(got[0])

def test():
    global call
    q = json.load(open(Q, encoding='utf-8')); now = datetime.now(timezone.utc)
    for e in q: assert len(e['text']) <= 2200 and e['text'].count('#') <= 30 and when(e).tzinfo and os.path.getsize(os.path.join(HERE, e['file'])) < 8e6
    assert len({key(e['text']) for e in q}) == len(q)
    a = {'due': '2026-01-01T00:00:00+01:00', 'text': 'A 🌰\nx'}; b = {**a, 'text': 'B'}; c = {**a, 'text': 'C', 'due': '2099-01-01T00:00:00+01:00'}
    assert todo([a, b, c], now, {'a 🌰': '7'}) == [b] and a['id'] == '7' and 'id' not in c
    real, seen = call, []
    def fake(path, token, **d):
        seen.append(path)
        return {'id': '9'} if d else {'status_code': 'FINISHED' if seen.count(path) > 1 else 'IN_PROGRESS'}
    call = fake; assert post({**a, 'url': 'u', 'file': 'f'}, '1', 't', wait=.01) == '9' and seen[-1] == '1/media_publish' and len(seen) == 4
    call = lambda path, token, **d: {'id': '9'} if d else {'status_code': 'ERROR'}
    try: post({**a, 'url': 'u', 'file': 'f'}, '1', 't', wait=.01); assert False, 'posted a broken film'
    except RuntimeError: pass
    call = real; print('ok', len(q))

if __name__ == '__main__': {'test': test, 'login': login}.get(sys.argv[-1], lambda: main(os.environ.get('IG_TOKEN')))()
