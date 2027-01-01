import os, hmac, hashlib, json, sqlite3, time, urllib.parse
from flask import Flask, request, jsonify, render_template_string

BOT_TOKEN = os.environ.get('BOT_TOKEN', '').strip()
DB_PATH = os.environ.get('DB_PATH', 'winner_gift.db')
app = Flask(__name__, static_folder='raya_static', static_url_path='/static')

PAGE = r'''<!doctype html>
<html lang="fa" dir="rtl">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1,user-scalable=no">
<meta name="theme-color" content="#10051f"><title>Raya Gift</title>
<script src="https://telegram.org/js/telegram-web-app.js"></script>
<style>
:root{--bg:#090514;--purple:#8d28ff;--gold:#ffbf36;--muted:#c9b9e8;--glass:rgba(35,17,68,.82)}
*{box-sizing:border-box}html{background:var(--bg)}body{margin:0;color:#fff;font-family:Tahoma,Arial,sans-serif;min-height:100vh;background:radial-gradient(ellipse at 50% 0%,#4a1683 0,#1b0b36 30%,#090514 72%);padding-bottom:100px}
.wrap{width:min(100%,560px);margin:auto;padding:14px 16px 28px}.top{height:48px;display:flex;align-items:center;justify-content:space-between;margin-bottom:12px}.brand{display:flex;align-items:center;gap:9px;font-size:21px;font-weight:900}.brand-icon{width:39px;height:39px;display:grid;place-items:center;border-radius:13px;background:linear-gradient(145deg,#b45cff,#5d1bd3);box-shadow:0 0 24px #a13cff75;font-size:23px}.balance{border:1px solid #ffffff25;background:#ffffff12;border-radius:22px;padding:8px 13px;font-size:13px;color:#ffe8a6;box-shadow:0 4px 18px #0005}.hero{height:255px;border-radius:25px;overflow:hidden;background:#1a0735 url('/static/hero.jpg') center/cover no-repeat;position:relative;box-shadow:0 12px 32px #0008,0 0 25px #9a31ff45;border:1px solid #ffffff25;margin-bottom:25px}.hero:after{content:'';position:absolute;inset:0;background:linear-gradient(0deg,#09051455,transparent 55%);pointer-events:none}.bonus{position:absolute;z-index:1;right:13px;bottom:12px;padding:8px 12px;border-radius:18px;background:#1c0b38dd;border:1px solid #ffd36b75;color:#ffe5a0;font-size:11px;font-weight:bold;box-shadow:0 5px 18px #0007}.section-head{display:flex;align-items:center;gap:10px;margin:20px 2px 14px}.section-icon{width:36px;height:36px;border-radius:12px;display:grid;place-items:center;background:linear-gradient(140deg,#ffc94f,#e88a10);box-shadow:0 5px 16px #f2a51c45;font-size:20px}.section-head h2{font-size:17px;margin:0;font-weight:900}.section-head small{margin-right:auto;color:#b9a9d8;font-size:10px}.games{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:18px 15px;align-items:start}.game{position:relative;display:flex;flex-direction:column;min-width:0;align-self:start;border-radius:20px;overflow:hidden;border:1px solid #ffffff3b;background:#160b2b;box-shadow:0 9px 22px #0008,0 0 14px var(--glow);text-decoration:none}.game img{display:block;width:100%;height:auto;aspect-ratio:auto;object-fit:contain;padding:0;background:#160b2b;transition:transform .25s ease}.game:active img{transform:scale(.985)}.game .game-name{display:block;position:static;padding:10px 6px 12px;text-align:center;font-size:17px;font-weight:1000;color:#fff;text-shadow:0 2px 8px #000;background:linear-gradient(180deg,#1c0c36,#10071f)}.game .hint{display:none}.crash{--glow:#a33aff88}.coin{--glow:#ffae2488}.arena{--glow:#ff345c88}.plinko{--glow:#168dff88}.wheel{--glow:#8b35ff88}.wheel-promo{grid-column:2;align-self:stretch;min-height:100%;display:flex;flex-direction:column;justify-content:center;align-items:center;text-align:center;border-radius:23px;padding:14px;color:#ffe8a9;background:radial-gradient(circle at 50% 25%,#57218a,#160a2c 72%);border:1px solid #a34aff66;box-shadow:0 8px 25px #0006}.wheel-promo b{font-size:22px;color:#fff}.wheel-promo span{font-size:12px;line-height:2;color:#d9c6ff}.profile{margin-top:24px;padding:16px;border:1px solid #ffffff22;border-radius:22px;background:linear-gradient(145deg,#271344dd,#110a24dd);box-shadow:0 8px 24px #0005}.profile-head{display:flex;justify-content:space-between;align-items:center;margin-bottom:13px}.profile-head h2{font-size:16px;margin:0}.stats{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}.stat{padding:12px;border-radius:15px;background:#ffffff0b;border:1px solid #ffffff12}.stat small{font-size:11px;color:#c3b4df}.stat strong{display:block;margin-top:7px;font-size:19px;color:#ffe5a0}.bottom{position:fixed;z-index:10;bottom:12px;left:50%;transform:translateX(-50%);width:min(calc(100% - 34px),520px);display:grid;grid-template-columns:repeat(3,1fr);padding:7px;border-radius:32px;background:linear-gradient(110deg,#30105eeb,#21164aee,#41206c);border:1px solid #ffffff35;box-shadow:0 8px 30px #000a,0 0 22px #a33cff40;backdrop-filter:blur(16px)}.nav{border:0;background:transparent;color:#cdbfe8;border-radius:25px;padding:9px 4px 7px;font:inherit;display:flex;flex-direction:column;align-items:center;gap:4px;font-size:11px}.nav i{font-style:normal;font-size:23px}.nav.active{color:#fff;background:linear-gradient(135deg,#7b22ef,#4b0ba5);box-shadow:0 3px 15px #8e35ff70}.toast{position:fixed;z-index:20;bottom:90px;left:50%;transform:translateX(-50%);background:#271344;border:1px solid #9d5bff;color:white;padding:11px 15px;border-radius:14px;font-size:12px;display:none;white-space:nowrap}.loading-screen{position:fixed;z-index:30;inset:0;background:radial-gradient(ellipse at center,#f7f7f7 0,#e8e8e8 72%,#d8d8d8 100%);display:flex;align-items:center;justify-content:center;overflow:hidden;transition:opacity .35s}.loading-stage{width:min(94vw,460px);display:flex;align-items:center;justify-content:center}.loading-animation{display:block;width:100%;height:auto;object-fit:contain;max-height:88vh}@media(max-width:370px){.wrap{padding-left:12px;padding-right:12px}.hero{height:220px}.games{gap:14px 11px}.game{border-radius:17px}.game .game-name{font-size:15px}}
</style></head>
<body>
<div class="loading-screen" id="loader"><div class="loading-stage"><img class="loading-animation" src="/static/loading_bear.gif" alt="خرس کوچولو از جعبه هدیه بیرون می‌آید"></div></div>
<main class="wrap">
<header class="top"><div class="brand"><div class="brand-icon">🎁</div><span>Raya Gift</span></div><div class="balance">⭐ <b id="topBalance">—</b></div></header>
<section class="hero" aria-label="Raya Gift"><div class="bonus">🎁 ۱۵٪ پاداش از هزینه بازی زیرمجموعه‌ها</div></section>
<div class="section-head"><div class="section-icon">🎮</div><h2>بهترین بازی‌ها</h2><small>۵ بازی هیجان‌انگیز</small></div>
<section class="games">
<a class="game crash" href="#" data-game="CRASH"><img src="/static/crash.jpg" alt="Crash"><span class="hint">Bet · Cash Out · Win</span><span class="game-name">CRASH</span></a>
<a class="game coin" href="#" data-game="COIN"><img src="/static/coin.jpg" alt="Coin"><span class="hint">Flip · Win · Collect</span><span class="game-name">COIN</span></a>
<a class="game arena" href="#" data-game="ARENA"><img src="/static/arena.jpg" alt="Arena"><span class="hint">Compete · Win · Be the Best</span><span class="game-name">ARENA</span></a>
<a class="game plinko" href="#" data-game="PLINKO"><img src="/static/plinko.jpg" alt="Plinko"><span class="hint">Drop · Win · Enjoy</span><span class="game-name">PLINKO</span></a>
<a class="game wheel" href="#" data-game="WHEEL"><img src="/static/wheel.jpg" alt="Wheel"><span class="hint">Spin · Win · Get Rewards</span><span class="game-name">WHEEL</span></a>
<div class="wheel-promo"><b>🎁</b><strong>More Fun</strong><strong style="color:#ffd05c">More Rewards!</strong><span>بازی کن و جایزه بگیر 💜</span></div>
</section>
<section class="profile" id="profile"><div class="profile-head"><h2>👤 حساب کاربری</h2><span class="balance">Raya Wallet</span></div><div class="stats"><div class="stat"><small>موجودی ⭐</small><strong id="balance">—</strong></div><div class="stat"><small>تیکت 🎟</small><strong id="tickets">—</strong></div><div class="stat"><small>واریزی ⭐</small><strong id="deposits">—</strong></div><div class="stat"><small>گردش بازی ⭐</small><strong id="wagered">—</strong></div></div></section>
</main>
<nav class="bottom"><button class="nav active" data-tab="games"><i>🎮</i>بازی‌ها</button><button class="nav" data-tab="cases"><i>🎁</i>کیس‌ها</button><button class="nav" data-tab="profile"><i>👤</i>پروفایل</button></nav><div class="toast" id="toast"></div>
<script>
const tg=window.Telegram?.WebApp; if(tg){tg.ready();tg.expand();}
const $=id=>document.getElementById(id);let userData=null;
function toast(msg){$('toast').textContent=msg;$('toast').style.display='block';setTimeout(()=>$('toast').style.display='none',2300)}
document.querySelectorAll('.game').forEach(el=>el.addEventListener('click',e=>{e.preventDefault();toast('این بازی هنوز به موتور بازی متصل نشده است.');}));
document.querySelectorAll('.nav').forEach(el=>el.addEventListener('click',()=>{document.querySelectorAll('.nav').forEach(x=>x.classList.remove('active'));el.classList.add('active');const t=el.dataset.tab;if(t==='profile')$('profile').scrollIntoView({behavior:'smooth'});else if(t==='games')window.scrollTo({top:0,behavior:'smooth'});else toast('بخش کیس‌ها در نسخه بعدی فعال می‌شود.');}));
if(tg?.initData){fetch('/api/me',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({initData:tg.initData})}).then(r=>r.json()).then(d=>{if(!d.ok)return;userData=d;['balance','tickets','deposits','wagered'].forEach(k=>$(k).textContent=d[k]);$('topBalance').textContent=d.balance;}).catch(()=>{});}
setTimeout(()=>{const l=$('loader');if(l){l.style.opacity='0';setTimeout(()=>l.remove(),400)}},2300);
</script></body></html>'''


def verify(raw):
    if not BOT_TOKEN or not raw: return None
    data=dict(urllib.parse.parse_qsl(raw,keep_blank_values=True)); got=data.pop('hash',None)
    if not got: return None
    check='\n'.join(f'{k}={v}' for k,v in sorted(data.items()))
    secret=hmac.new(b'WebAppData',BOT_TOKEN.encode(),hashlib.sha256).digest()
    expected=hmac.new(secret,check.encode(),hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected,got): return None
    try:
        if int(time.time())-int(data.get('auth_date','0'))>86400: return None
        return json.loads(data['user'])
    except Exception: return None

@app.get('/')
def index(): return render_template_string(PAGE)

@app.post('/api/me')
def me():
    user=verify((request.get_json(silent=True) or {}).get('initData',''))
    if not user: return jsonify(ok=False,error='invalid_telegram_init_data'),401
    try:
        conn=sqlite3.connect(DB_PATH);conn.row_factory=sqlite3.Row
        row=conn.execute('SELECT balance,points FROM users WHERE user_id=?',(int(user['id']),)).fetchone()
        stats=conn.execute('SELECT deposits,withdrawals,wagered FROM user_stats WHERE user_id=?',(int(user['id']),)).fetchone()
        conn.close()
        if not row:return jsonify(ok=False,error='user_not_found'),404
        return jsonify(ok=True,balance=round(row['balance'] or 0,2),tickets=int(row['points'] or 0),deposits=round(stats['deposits'] or 0,2) if stats else 0,withdrawals=round(stats['withdrawals'] or 0,2) if stats else 0,wagered=round(stats['wagered'] or 0,2) if stats else 0)
    except Exception:return jsonify(ok=False,error='database_unavailable'),503

if __name__=='__main__': app.run(host='0.0.0.0',port=int(os.environ.get('PORT','8080')))

if __name__ == '__main__': app.run(host='0.0.0.0',port=int(os.environ.get('PORT','8080')))
