
from flask import Flask, request, redirect, session, render_template_string, url_for
import random, secrets
from collections import Counter
import os

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "change-me-main-hacker-secret")
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "1234")

ROLE_INFO = {
    "Хакер": "Түнде шабуылға қатысады. Backdoor, Log Cloak, DDoS сияқты хакерлік құралдарды қолдана алады.",
    "QA": "Түнде 1 ₿ төлеп бір ойыншыны тексереді.",
    "Сисадмин": "Түнде 1 ₿ төлеп бір ойыншыны Firewall-пен қорғайды.",
    "AI": "Түнде 3 ₿ төлеп екі ойыншының командасын тексереді және күдік индикаторына әсер етеді.",
    "DevOps": "Түнде 2 ₿ төлеп бұғатталған бір ойыншыны қайта іске қоса алады.",
    "Программист": "Арнайы түнгі қабілеті жоқ. Әр Күн фазасында 1 рет майнинг жасап +2 ₿ ала алады."
}

game = {
    "players": [],
    "phase": "Тіркеу",
    "round": 1,
    "started": False,
    "logs": [],
    "day_discussion_notes": []
}

def add_log(text):
    game["logs"].append(text)
    game["logs"] = game["logs"][-500:]

def public_base_url():
    env_url = os.environ.get("PUBLIC_BASE_URL", "").strip()
    if env_url:
        return env_url.rstrip("/")
    return request.url_root.rstrip("/")

def qr_url():
    return f"https://api.qrserver.com/v1/create-qr-code/?size=260x260&data={public_base_url()}/join"

def find_player(token=None, name=None):
    for p in game["players"]:
        if token and p["token"] == token:
            return p
        if name and p["name"].strip().lower() == name.strip().lower():
            return p
    return None

def alive_players():
    return [p for p in game["players"] if p["status"] == "Жүйеде"]

def blocked_players():
    return [p for p in game["players"] if p["status"] == "Бұғатталды"]

def isolated_players():
    return [p for p in game["players"] if p["status"] == "Оқшауланды"]

def team_of(player):
    return "Хакер" if player["role"] == "Хакер" else "IT"

def hacker_count_for(n):
    if n <= 6:
        return 1
    if n <= 9:
        return 2
    return 3

def ensure_defaults(player):
    defaults = {
        "bitcoin": 3,
        "spent_total": 0,
        "earned_total": 0,
        "vote": None,
        "target": None,
        "target2": None,
        "qa_result": "",
        "night_note": "",
        "protected": False,
        "self_protected": False,
        "used_backdoor": False,
        "used_log_cloak": False,
        "used_ddos": False,
        "saved_someone": False,
        "revive_target": None,
        "spent_this_round": 0,
        "history": [],
        "chat_messages": [],
        "suspicion": 0,
        "attacks_sent": 0,
        "successful_defenses": 0,
        "correct_votes": 0,
        "wrong_votes": 0,
        "mine_count": 0,
        "last_mine_round": -999,
        "shop_note": "",
        "stealth_level": 0,
    }
    for k, v in defaults.items():
        if k not in player:
            player[k] = v

def reset_round_flags():
    for p in game["players"]:
        ensure_defaults(p)
        p["vote"] = None
        p["target"] = None
        p["target2"] = None
        p["qa_result"] = ""
        p["night_note"] = ""
        p["protected"] = False
        p["self_protected"] = False
        p["used_backdoor"] = False
        p["used_log_cloak"] = False
        p["used_ddos"] = False
        p["saved_someone"] = False
        p["revive_target"] = None
        p["spent_this_round"] = 0
        p["shop_note"] = ""
    game["day_discussion_notes"] = []

def spend_btc(player, amount, reason):
    ensure_defaults(player)
    if player["bitcoin"] < amount:
        return False
    player["bitcoin"] -= amount
    player["spent_total"] += amount
    player["spent_this_round"] += amount
    player["history"].append(f"-{amount} ₿: {reason}")
    add_log(f"{player['name']} {amount} ₿ жұмсады: {reason}")
    return True

def gain_btc(player, amount, reason):
    ensure_defaults(player)
    player["bitcoin"] += amount
    player["earned_total"] += amount
    player["history"].append(f"+{amount} ₿: {reason}")
    add_log(f"{player['name']} {amount} ₿ алды: {reason}")

def can_mine(player):
    ensure_defaults(player)
    if player["status"] != "Жүйеде":
        return False, "Белсенді емес ойыншы майнинг жасай алмайды"
    if game["phase"] != "Күн":
        return False, "Майнинг тек Күн фазасында"
    current_round = game["round"]
    if player["role"] == "Программист":
        if player["last_mine_round"] == current_round:
            return False, "Осы Күн фазасында майнинг жасап қойдыңыз"
        return True, ""
    if current_round - player["last_mine_round"] < 2:
        return False, "Бұл рөл 2 раундта 1 рет қана майнинг жасай алады"
    return True, ""

def mining_reward(player):
    return 2 if player["role"] == "Программист" else 1

def assign_roles():
    n = len(game["players"])
    roles = ["Хакер"] * hacker_count_for(n) + ["QA", "Сисадмин"]
    if n >= 6:
        roles.append("AI")
    if n >= 7:
        roles.append("DevOps")
    while len(roles) < n:
        roles.append("Программист")
    random.shuffle(roles)

    for p, role in zip(game["players"], roles):
        p["role"] = role
        p["status"] = "Жүйеде"
        p["bitcoin"] = 3
        p["spent_total"] = 0
        p["earned_total"] = 0
        p["vote"] = None
        p["target"] = None
        p["target2"] = None
        p["qa_result"] = ""
        p["night_note"] = ""
        p["protected"] = False
        p["self_protected"] = False
        p["used_backdoor"] = False
        p["used_log_cloak"] = False
        p["used_ddos"] = False
        p["saved_someone"] = False
        p["revive_target"] = None
        p["spent_this_round"] = 0
        p["history"] = []
        p["chat_messages"] = []
        p["suspicion"] = 0
        p["attacks_sent"] = 0
        p["successful_defenses"] = 0
        p["correct_votes"] = 0
        p["wrong_votes"] = 0
        p["mine_count"] = 0
        p["last_mine_round"] = -999
        p["shop_note"] = ""
        p["stealth_level"] = 0

def check_winner():
    hackers = [p for p in alive_players() if p["role"] == "Хакер"]
    it_team = [p for p in alive_players() if p["role"] != "Хакер"]
    if game["started"] and not hackers:
        return "IT командасы жеңді"
    if hackers and len(hackers) >= len(it_team):
        return "Хакерлер жеңді"
    return ""

def suspicion_label(value):
    if value <= 0:
        return "Төмен"
    if value <= 2:
        return "Орташа"
    if value <= 4:
        return "Жоғары"
    return "Өте жоғары"

def recalc_suspicion():
    for p in game["players"]:
        base = 0
        if p["role"] == "Хакер":
            base += 2
        if p["used_backdoor"]:
            base += 2
        if p["used_ddos"]:
            base += 2
        if p["used_log_cloak"]:
            base += 1
        if p["saved_someone"]:
            base = max(0, base - 2)
        p["suspicion"] = max(0, p["suspicion"] + base)

def calculate_mvp():
    if not game["players"]:
        return ""
    def score(p):
        return (
            p.get("earned_total", 0)
            + p.get("correct_votes", 0) * 3
            + p.get("successful_defenses", 0) * 3
            + p.get("mine_count", 0)
            + p.get("attacks_sent", 0) * 2
        )
    best = max(game["players"], key=score)
    return f"MVP: {best['name']} (ұпай: {score(best)})"

BASE_HTML = """
<!doctype html>
<html>
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Main.Hacker Online</title>
<style>
body{font-family:Arial,sans-serif;background:#0f172a;color:#fff;margin:0}
.wrap{max-width:1220px;margin:auto;padding:16px}
.card{background:#111827;border-radius:12px;padding:16px;margin-bottom:14px}
button,input,select,textarea{width:100%;padding:12px;margin:6px 0;border-radius:8px;border:none;box-sizing:border-box}
button{background:#2563eb;color:#fff;font-weight:bold;cursor:pointer}
button:hover{background:#1d4ed8}
button[disabled]{background:#475569;cursor:not-allowed}
table{width:100%;border-collapse:collapse}
th,td{padding:8px;border-bottom:1px solid #334155;text-align:left;vertical-align:top}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:12px}
small{color:#cbd5e1}
.good{color:#86efac}
.warn{color:#fca5a5}
a{color:#93c5fd}
.badge{display:inline-block;background:#1e293b;padding:6px 10px;border-radius:999px;margin-right:8px;margin-bottom:8px}
.chatbox{max-height:220px;overflow:auto;background:#0b1220;border-radius:8px;padding:10px}
hr{border:0;border-top:1px solid #334155}
</style>
</head>
<body>
<div class="wrap">
{{content|safe}}
</div>
</body>
</html>
"""

def render_page(content):
    return render_template_string(BASE_HTML, content=content)

@app.route("/")
def home():
    hackers = hacker_count_for(max(len(game["players"]), 4))
    content = f"""
<div class='card'>
<h2>Main.Hacker Online</h2>
<p>Оқушылар мына сілтемемен немесе QR арқылы кіреді:</p>
<p><b>{public_base_url()}/join</b></p>
<img src='{qr_url()}' alt='QR'>
<p class='badge'>Авто-хакер жүйесі</p>
<p class='badge'>Bitcoin экономикасы</p>
<p class='badge'>Жабық хакер чаты</p>
<p class='badge'>Network Map</p>
<p class='badge'>AI күдік индикаторы</p>
<p class='badge'>Bitcoin құралдар дүкені</p>
<p class='badge'>Stealth жүйесі</p>
<p class='badge'>Ойын статистикасы</p>
<p><small>Қазіргі ойыншы санына сай үлгі хакер саны: {hackers}</small></p>
</div>
<div class='card'>
<a href='/join'>Ойынға кіру</a><br><br>
<a href='/admin_login'>Admin панель</a>
</div>
"""
    return render_page(content)

@app.route("/health")
def health():
    return {"status": "ok", "players": len(game["players"]), "phase": game["phase"]}

@app.route("/join", methods=["GET", "POST"])
def join():
    msg = ""
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        if not name:
            msg = "Атыңызды енгізіңіз"
        elif find_player(name=name):
            msg = "Бұл ат бар"
        elif game["started"]:
            msg = "Ойын басталып кетті"
        else:
            token = secrets.token_hex(8)
            game["players"].append({
                "name": name,
                "token": token,
                "role": "Белгісіз",
                "status": "Жүйеде",
                "bitcoin": 3,
                "spent_total": 0,
                "earned_total": 0,
                "vote": None,
                "target": None,
                "target2": None,
                "qa_result": "",
                "night_note": "",
                "protected": False,
                "self_protected": False,
                "used_backdoor": False,
                "used_log_cloak": False,
                "used_ddos": False,
                "saved_someone": False,
                "revive_target": None,
                "spent_this_round": 0,
                "history": [],
                "chat_messages": [],
                "suspicion": 0,
                "attacks_sent": 0,
                "successful_defenses": 0,
                "correct_votes": 0,
                "wrong_votes": 0,
                "mine_count": 0,
                "last_mine_round": -999,
                "shop_note": "",
                "stealth_level": 0,
            })
            session["token"] = token
            add_log(f"Жаңа ойыншы қосылды: {name}")
            return redirect("/player")

    return render_page(f"""
<div class='card'>
<h2>Ойынға кіру</h2>
<form method='post'>
<input name='name' placeholder='Атыңыз'>
<button>Кіру</button>
</form>
<p class='warn'>{msg}</p>
</div>
""")

@app.route("/player", methods=["GET", "POST"])
def player_page():
    token = session.get("token")
    player = find_player(token=token)
    if not player:
        return redirect("/join")

    ensure_defaults(player)
    msg = ""

    if request.method == "POST":
        action = request.form.get("action")

        if action == "night" and game["phase"] == "Түн" and player["status"] == "Жүйеде":
            target = request.form.get("target", "").strip()
            target2 = request.form.get("target2", "").strip()
            backdoor = request.form.get("backdoor") == "on"
            log_cloak = request.form.get("log_cloak") == "on"
            ddos = request.form.get("ddos") == "on"

            if player["role"] == "QA":
                if not target:
                    msg = "Ойыншы таңдаңыз"
                elif spend_btc(player, 1, f"QA тексерісі: {target}"):
                    player["target"] = target
                    player["night_note"] = f"Тексеріс жіберілді: {target}"
                    msg = "QA тексерісі жіберілді"
                else:
                    msg = "1 ₿ жетпейді"

            elif player["role"] == "Сисадмин":
                if not target:
                    msg = "Ойыншы таңдаңыз"
                elif spend_btc(player, 1, f"Firewall: {target}"):
                    player["target"] = target
                    player["night_note"] = f"Қорғау жіберілді: {target}"
                    msg = "Firewall қойылды"
                else:
                    msg = "1 ₿ жетпейді"

            elif player["role"] == "Хакер":
                if not target:
                    msg = "Ойыншы таңдаңыз"
                else:
                    player["target"] = target
                    notes = [f"Шабуыл: {target}"]
                    if backdoor and spend_btc(player, 2, f"Backdoor: {target}"):
                        player["used_backdoor"] = True
                        notes.append("Backdoor")
                    if log_cloak and spend_btc(player, 2, f"Log Cloak: {target}"):
                        player["used_log_cloak"] = True
                        player["stealth_level"] += 1
                        notes.append("Log Cloak")
                    if ddos and spend_btc(player, 3, f"DDoS: {target}"):
                        player["used_ddos"] = True
                        notes.append("DDoS")
                    player["night_note"] = " | ".join(notes)
                    player["attacks_sent"] += 1
                    msg = "Хакерлік әрекет жіберілді"

            elif player["role"] == "AI":
                if not target or not target2 or target == target2:
                    msg = "Екі түрлі ойыншы таңдаңыз"
                elif spend_btc(player, 3, f"AI анализ: {target} / {target2}"):
                    player["target"] = target
                    player["target2"] = target2
                    player["night_note"] = f"AI анализ жіберілді: {target} / {target2}"
                    msg = "AI анализ жіберілді"
                else:
                    msg = "3 ₿ жетпейді"

            elif player["role"] == "DevOps":
                blocked = [p["name"] for p in blocked_players()]
                if not target:
                    msg = "Қайта іске қосатын адамды таңдаңыз"
                elif target not in blocked:
                    msg = "Бұл ойыншы бұғатталмаған"
                elif spend_btc(player, 2, f"DevOps revive: {target}"):
                    player["revive_target"] = target
                    player["night_note"] = f"Қайта іске қосу жіберілді: {target}"
                    msg = "Қайта іске қосу жіберілді"
                else:
                    msg = "2 ₿ жетпейді"

        elif action == "vote" and game["phase"] == "Күн" and player["status"] == "Жүйеде":
            target = request.form.get("target", "").strip()
            if target:
                player["vote"] = target
                player["night_note"] = f"Дауыс: {target}"
                msg = "Дауыс берілді"

        elif action == "mine":
            ok, reason = can_mine(player)
            if not ok:
                msg = reason
            else:
                reward = mining_reward(player)
                gain_btc(player, reward, "Майнинг")
                player["last_mine_round"] = game["round"]
                player["mine_count"] += 1
                msg = f"Майнинг сәтті: +{reward} ₿"

        elif action == "self_firewall" and player["status"] == "Жүйеде":
            if spend_btc(player, 2, "Self Firewall"):
                player["self_protected"] = True
                msg = "Self Firewall қосылды"
            else:
                msg = "2 ₿ жетпейді"

        elif action == "shop" and player["status"] == "Жүйеде":
            item = request.form.get("item")
            if item == "scan_boost":
                if spend_btc(player, 2, "Scan Boost"):
                    player["qa_result"] = "Скан күшейткіші сатып алынды"
                    player["shop_note"] = "Scan Boost белсенді"
                    msg = "Scan Boost сатып алынды"
                else:
                    msg = "2 ₿ жетпейді"
            elif item == "trace_log":
                if spend_btc(player, 2, "Trace Log"):
                    player["shop_note"] = "Trace Log белсенді"
                    msg = "Trace Log сатып алынды"
                else:
                    msg = "2 ₿ жетпейді"
            elif item == "stealth_patch":
                if spend_btc(player, 2, "Stealth Patch"):
                    player["stealth_level"] += 1
                    player["shop_note"] = "Stealth Patch белсенді"
                    msg = "Stealth Patch сатып алынды"
                else:
                    msg = "2 ₿ жетпейді"

        elif action == "hacker_chat" and player["role"] == "Хакер" and player["status"] == "Жүйеде":
            chat_text = request.form.get("chat_text", "").strip()
            if chat_text:
                full_msg = f"{player['name']}: {chat_text}"
                for p in game["players"]:
                    if p["role"] == "Хакер":
                        p["chat_messages"].append(full_msg)
                        p["chat_messages"] = p["chat_messages"][-30:]
                add_log("Хакер чатында жаңа хабарлама бар")

    alive_options = "".join(
        [f"<option>{p['name']}</option>" for p in alive_players() if p["name"] != player["name"]]
    )
    blocked_options = "".join(
        [f"<option>{p['name']}</option>" for p in blocked_players()]
    )

    role_desc = ROLE_INFO.get(player["role"], "Рөл түсіндірмесі жоқ.")

    action_block = ""
    if game["phase"] == "Түн" and player["status"] == "Жүйеде":
        if player["role"] == "QA":
            action_block = f"""
<div class='card'><h3>Кімді тексересіз?</h3>
<form method='post'><input type='hidden' name='action' value='night'>
<select name='target'><option value=''>Таңдаңыз</option>{alive_options}</select>
<button>QA тексеру (1 ₿)</button></form></div>"""
        elif player["role"] == "Сисадмин":
            action_block = f"""
<div class='card'><h3>Кімді қорғайсыз?</h3>
<form method='post'><input type='hidden' name='action' value='night'>
<select name='target'><option value=''>Таңдаңыз</option>{alive_options}</select>
<button>Firewall қою (1 ₿)</button></form></div>"""
        elif player["role"] == "Хакер":
            action_block = f"""
<div class='card'><h3>Кімді бұғаттайсыз?</h3>
<form method='post'><input type='hidden' name='action' value='night'>
<select name='target'><option value=''>Таңдаңыз</option>{alive_options}</select>
<label><input type='checkbox' name='backdoor'> Backdoor (қорғанысты айналып өту) (2 ₿)</label>
<label><input type='checkbox' name='log_cloak'> Log Cloak (логтарды жасыру) (2 ₿)</label>
<label><input type='checkbox' name='ddos'> DDoS (күшті шабуыл) (3 ₿)</label>
<button>Шабуыл жіберу</button></form></div>"""
        elif player["role"] == "AI":
            action_block = f"""
<div class='card'><h3>Қай екі ойыншыны анализ жасайсыз?</h3>
<form method='post'><input type='hidden' name='action' value='night'>
<select name='target'><option value=''>Бірінші ойыншы</option>{alive_options}</select>
<select name='target2'><option value=''>Екінші ойыншы</option>{alive_options}</select>
<button>AI анализ (3 ₿)</button></form></div>"""
        elif player["role"] == "DevOps":
            action_block = f"""
<div class='card'><h3>Кімді қайта іске қосасыз?</h3>
<form method='post'><input type='hidden' name='action' value='night'>
<select name='target'><option value=''>Таңдаңыз</option>{blocked_options}</select>
<button>Қайта іске қосу (2 ₿)</button></form></div>"""

    vote_block = ""
    if game["phase"] == "Күн" and player["status"] == "Жүйеде":
        vote_block = f"""
<div class='card'><h3>Кімді оқшаулаймыз?</h3>
<form method='post'><input type='hidden' name='action' value='vote'>
<select name='target'><option value=''>Таңдаңыз</option>{alive_options}</select>
<button>Дауыс беру</button></form></div>"""

    can_mine_now, mine_reason = can_mine(player)
    if can_mine_now:
        reward = mining_reward(player)
        mine_button = f"""
<form method='post'><input type='hidden' name='action' value='mine'>
<button>Майнинг жасау (+{reward} ₿)</button></form>"""
    else:
        mine_button = f"<button disabled>Майнинг қолжетімсіз</button><small>{mine_reason}</small>"

    bitcoin_block = ""
    if player["status"] == "Жүйеде":
        bitcoin_block = f"""
<div class='card'><h3>Bitcoin</h3>
{mine_button}
<form method='post'><input type='hidden' name='action' value='self_firewall'>
<button>Self Firewall (2 ₿)</button></form>
<p><small>Last mine round: {player['last_mine_round']}</small></p></div>"""

    shop_block = ""
    if player["status"] == "Жүйеде":
        shop_block = """
<div class='card'><h3>Bitcoin құралдар дүкені</h3>
<form method='post'><input type='hidden' name='action' value='shop'>
<select name='item'>
<option value='scan_boost'>Scan Boost (тексеру күшін арттыру) (2 ₿)</option>
<option value='trace_log'>Trace Log (журналды талдау) (2 ₿)</option>
<option value='stealth_patch'>Stealth Patch (жасырыну патчы) (2 ₿)</option>
</select>
<button>Сатып алу</button></form></div>"""

    hacker_chat_block = ""
    if player["role"] == "Хакер" and player["status"] == "Жүйеде":
        chat_html = "<br>".join(player["chat_messages"]) if player["chat_messages"] else "Әзірге хабарлама жоқ"
        teammates = ", ".join([p["name"] for p in alive_players() if p["role"] == "Хакер"])
        hacker_chat_block = f"""
<div class='card'><h3>Жабық хакер чаты</h3>
<p><small>Хакерлер: {teammates}</small></p>
<div class='chatbox'>{chat_html}</div>
<form method='post'><input type='hidden' name='action' value='hacker_chat'>
<textarea name='chat_text' placeholder='Хакер командасына хабарлама'></textarea>
<button>Жіберу</button></form></div>"""

    return render_page(f"""
<div class='card'>
<h2>{player['name']}</h2>
<p><b>Рөлі:</b> {player['role']}</p>
<p><b>Рөл түсіндірмесі:</b> {role_desc}</p>
<p><b>Фаза:</b> {game['phase']}</p>
<p><b>Bitcoin қалды:</b> ₿ {player['bitcoin']}</p>
<p><b>Осы раундта жұмсады:</b> ₿ {player['spent_this_round']}</p>
<p><b>Stealth деңгейі:</b> {player['stealth_level']}</p>
<p class='good'>{msg}</p>
<p>{player['qa_result']}</p>
<p><small>{player['night_note']}</small></p>
<p><small>{player['shop_note']}</small></p>
</div>
{action_block}
{vote_block}
{bitcoin_block}
{shop_block}
{hacker_chat_block}
""")

@app.route("/admin_login", methods=["GET", "POST"])
def admin_login():
    msg = ""
    if request.method == "POST":
        if request.form.get("password") == ADMIN_PASSWORD:
            session["admin"] = True
            return redirect("/admin")
        msg = "Қате пароль"
    return render_page(f"""
<div class='card'><h2>Admin кіру</h2>
<form method='post'><input type='password' name='password' placeholder='Пароль'>
<button>Кіру</button></form>
<p class='warn'>{msg}</p></div>""")

def resolve_night():
    protected_names = set()
    firewall_map = {}

    for p in alive_players():
        if p["role"] == "Сисадмин" and p["target"]:
            protected_names.add(p["target"])
            firewall_map[p["target"]] = p["name"]
        if p["self_protected"]:
            protected_names.add(p["name"])

    hackers = [p for p in alive_players() if p["role"] == "Хакер" and p["target"]]
    if hackers:
        choice_counts = Counter([p["target"] for p in hackers if p["target"]])
        target_name, _ = max(choice_counts.items(), key=lambda x: (x[1], x[0]))
        backdoor_used = any(p["target"] == target_name and p["used_backdoor"] for p in hackers)
        ddos_used = any(p["target"] == target_name and p["used_ddos"] for p in hackers)
        victim = find_player(name=target_name)

        if victim and victim["status"] == "Жүйеде":
            if target_name in protected_names and not backdoor_used and not ddos_used:
                add_log(f"{victim['name']} қорғалды: сисадминның қорғауы іске асты")
                protector_name = firewall_map.get(target_name)
                if protector_name:
                    protector = find_player(name=protector_name)
                    if protector:
                        protector["saved_someone"] = True
                        protector["successful_defenses"] += 1
                        protector["night_note"] = f"{target_name} қорғады"
            else:
                victim["status"] = "Бұғатталды"
                if ddos_used:
                    add_log(f"{victim['name']} бұғатталды (DDoS арқылы)")
                elif backdoor_used:
                    add_log(f"{victim['name']} бұғатталды (Backdoor арқылы)")
                else:
                    add_log(f"{victim['name']} бұғатталды")
                victim["suspicion"] = max(0, victim["suspicion"] - 1)

    for p in alive_players():
        if p["role"] == "QA" and p["target"]:
            target = find_player(name=p["target"])
            if target:
                if target["used_log_cloak"] or target["stealth_level"] >= 2:
                    p["qa_result"] = f"{target['name']} — Қауіпсіз"
                else:
                    p["qa_result"] = f"{target['name']} — {'Хакер' if target['role'] == 'Хакер' else 'Қауіпсіз'}"
                    if target["role"] == "Хакер":
                        target["suspicion"] += 1

        if p["role"] == "AI" and p["target"] and p["target2"]:
            a = find_player(name=p["target"])
            b = find_player(name=p["target2"])
            if a and b:
                same = team_of(a) == team_of(b)
                p["qa_result"] = f"{a['name']} және {b['name']} — {'бір команда' if same else 'әртүрлі команда'}"
                if not same:
                    a["suspicion"] += 1
                    b["suspicion"] += 1

    for p in alive_players():
        if p["role"] == "DevOps" and p["revive_target"]:
            target = find_player(name=p["revive_target"])
            if target and target["status"] == "Бұғатталды":
                target["status"] = "Жүйеде"
                add_log(f"{target['name']} қайта іске қосылды (DevOps)")
                target["suspicion"] = max(0, target["suspicion"] - 1)

    recalc_suspicion()

def resolve_votes():
    votes = {}
    for p in alive_players():
        if p["vote"]:
            votes[p["vote"]] = votes.get(p["vote"], 0) + 1

    if not votes:
        return "Дауыс тіркелмеді"

    target_name = max(votes, key=votes.get)
    victim = find_player(name=target_name)
    if victim and victim["status"] == "Жүйеде":
        victim["status"] = "Оқшауланды"
        add_log(f"{target_name} оқшауланды")

        for voter in alive_players():
            if voter["vote"] == target_name:
                if victim["role"] == "Хакер":
                    voter["correct_votes"] += 1
                    gain_btc(voter, 2, "Хакерді тапқаны үшін бонус")
                else:
                    voter["wrong_votes"] += 1

        return f"{target_name} оқшауланды"
    return "Қате"

@app.route("/admin", methods=["GET", "POST"])
def admin():
    if not session.get("admin"):
        return redirect("/admin_login")

    msg = ""

    if request.method == "POST":
        action = request.form.get("action")

        if action == "roles":
            if len(game["players"]) < 4:
                msg = "Кемінде 4 ойыншы керек"
            else:
                assign_roles()
                game["started"] = True
                game["phase"] = "Дайын"
                msg = f"Рөлдер бөлінді. Хакер саны: {hacker_count_for(len(game['players']))}"
                add_log("Рөлдер бөлінді")

        elif action == "night":
            game["phase"] = "Түн"
            reset_round_flags()
            msg = "Түн фазасы басталды"
            add_log(f"{game['round']}-раунд: Түн фазасы")

        elif action == "resolve_night":
            resolve_night()
            msg = "Түн өңделді"

        elif action == "day":
            game["phase"] = "Күн"
            msg = "Күн фазасы басталды"
            add_log(f"{game['round']}-раунд: Күн фазасы")

        elif action == "votes":
            msg = resolve_votes()

        elif action == "next_round":
            game["round"] += 1
            game["phase"] = "Дайын"
            msg = "Келесі раунд"

        elif action == "remove_player":
            remove_name = request.form.get("remove_name", "").strip()
            player = find_player(name=remove_name)
            if player:
                game["players"].remove(player)
                msg = f"{remove_name} өшірілді"
                add_log(f"{remove_name} админ арқылы өшірілді")

        elif action == "btc_change":
            name = request.form.get("btc_name", "").strip()
            amount_raw = request.form.get("btc_amount", "0").strip()
            player = find_player(name=name)
            try:
                amount = int(amount_raw)
            except ValueError:
                amount = 0
            if player:
                if amount >= 0:
                    gain_btc(player, amount, "Админ өзгерісі")
                else:
                    loss = min(player["bitcoin"], abs(amount))
                    player["bitcoin"] -= loss
                    player["spent_total"] += loss
                    player["history"].append(f"-{loss} ₿: Админ өзгерісі")
                    add_log(f"{player['name']} {loss} ₿ жоғалтты: Админ өзгерісі")
                msg = f"{name} Bitcoin өзгертілді"

    rows = ""
    for p in game["players"]:
        ensure_defaults(p)
        last_actions = "<br>".join(p["history"][-4:]) if p["history"] else "-"
        defend_note = "қорғады" if p.get("saved_someone") else "-"
        rows += f"""
<tr>
<td>{p['name']}</td>
<td>{p['role']}</td>
<td>{p['status']}</td>
<td>{p.get('target') or '-'}</td>
<td>{p.get('target2') or '-'}</td>
<td>{p.get('vote') or '-'}</td>
<td>₿ {p['spent_this_round']}</td>
<td>₿ {p['spent_total']}</td>
<td>₿ {p['earned_total']}</td>
<td>₿ {p['bitcoin']}</td>
<td>{p['last_mine_round']}</td>
<td>{defend_note}</td>
<td>{p['suspicion']} ({suspicion_label(p['suspicion'])})</td>
<td>{p['stealth_level']}</td>
<td>{last_actions}</td>
</tr>
"""

    player_options = "".join([f"<option>{p['name']}</option>" for p in game["players"]])
    logs_html = "".join([f"<li>{x}</li>" for x in reversed(game["logs"][-25:])])
    winner = check_winner()

    alive_count = len(alive_players())
    blocked_count = len(blocked_players())
    isolated_count = len(isolated_players())
    hacker_alive = len([p for p in alive_players() if p["role"] == "Хакер"])
    safe_alive = len([p for p in alive_players() if p["role"] != "Хакер"])
    top_btc = max(game["players"], key=lambda p: p.get("bitcoin", 0))["name"] if game["players"] else "-"
    mvp = calculate_mvp()

    alive_list = ", ".join([p["name"] for p in alive_players()]) or "-"
    blocked_list = ", ".join([p["name"] for p in blocked_players()]) or "-"
    isolated_list = ", ".join([p["name"] for p in isolated_players()]) or "-"

    network_map = f"""
<div class='card'>
<h3>🗺 Network Map</h3>
<p class='badge'>Жанды ойыншы: {alive_count}</p>
<p class='badge'>Бұғатталған: {blocked_count}</p>
<p class='badge'>Оқшауланған: {isolated_count}</p>
<p class='badge'>Тірі хакер: {hacker_alive}</p>
<p class='badge'>Тірі IT: {safe_alive}</p>
<hr>
<p><b>Жанды:</b> {alive_list}</p>
<p><b>Бұғатталған:</b> {blocked_list}</p>
<p><b>Оқшауланған:</b> {isolated_list}</p>
<p><small>Хакер саны формуласы: 4–6 => 1, 7–9 => 2, 10+ => 3</small></p>
</div>
"""

    stats = f"""
<div class='card'>
<h3>📈 Ойын статистикасы</h3>
<p><b>{mvp}</b></p>
<p><b>Ең көп BTC:</b> {top_btc}</p>
</div>
"""

    return render_page(f"""
<div class='card'>
<h2>Admin панель</h2>
<p><b>Фаза:</b> {game['phase']}</p>
<p><b>Раунд:</b> {game['round']}</p>
<p><b>Онлайн сілтеме:</b> {public_base_url()}</p>
<p class='good'>{msg}</p>
<p class='warn'><b>{winner}</b></p>
</div>

{network_map}
{stats}

<div class='grid'>
<div class='card'>
<form method='post'><button name='action' value='roles'>Рөлдерді бөлу</button></form>
<form method='post'><button name='action' value='night'>Түн фазасы</button></form>
<form method='post'><button name='action' value='resolve_night'>Түнді өңдеу</button></form>
<form method='post'><button name='action' value='day'>Күн фазасы</button></form>
<form method='post'><button name='action' value='votes'>Дауысты есептеу</button></form>
<form method='post'><button name='action' value='next_round'>Келесі раунд</button></form>
<form method='post'><button name='action' value='reset' formaction='/admin_reset'>Ойынды тазалау</button></form>
</div>

<div class='card'>
<h3>Артық аккаунтты өшіру</h3>
<form method='post'>
<input type='hidden' name='action' value='remove_player'>
<select name='remove_name'>{player_options}</select>
<button>Таңдалған аккаунтты өшіру</button>
</form>
</div>

<div class='card'>
<h3>Bitcoin өзгерту</h3>
<form method='post'>
<input type='hidden' name='action' value='btc_change'>
<select name='btc_name'>{player_options}</select>
<input name='btc_amount' placeholder='Мысалы: 1 немесе -2'>
<button>Қолдану</button>
</form>
</div>
</div>

<div class='card'>
<h3>Қатысушылар кестесі</h3>
<table>
<tr>
<th>Аты</th>
<th>Рөлі</th>
<th>Статус</th>
<th>Түнгі таңдау</th>
<th>2-таңдау</th>
<th>Дауыс</th>
<th>Раундта жұмсады</th>
<th>Жалпы жұмсады</th>
<th>Жалпы жинады</th>
<th>Қалған ₿</th>
<th>Last mine round</th>
<th>Қорғады ма</th>
<th>Күдік</th>
<th>Stealth</th>
<th>Соңғы BTC тарихы</th>
</tr>
{rows}
</table>
</div>

<div class='card'>
<h3>Логтар</h3>
<ul>{logs_html}</ul>
</div>
""")

@app.route("/admin_reset", methods=["POST"])
def admin_reset():
    if not session.get("admin"):
        return redirect("/admin_login")
    game["players"].clear()
    game["phase"] = "Тіркеу"
    game["round"] = 1
    game["started"] = False
    game["logs"] = []
    game["day_discussion_notes"] = []
    return redirect("/admin")

if __name__ == "__main__":
    port = int(os.environ.get("PORT", "5000"))
    app.run(host="0.0.0.0", port=port)
