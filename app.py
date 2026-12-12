import os, sqlite3, secrets, hmac, datetime, smtplib, ssl
from email.message import EmailMessage
from flask import Flask, request, session, redirect, render_template_string, abort
from werkzeug.security import check_password_hash
from reportlab.pdfgen import canvas
from io import BytesIO
from PIL import Image, ImageOps
from reportlab.lib.utils import ImageReader
from flask import send_file
import time, re
from collections import defaultdict
attempts=defaultdict(list)
app=Flask(__name__); app.secret_key=os.environ['SECRET_KEY']; app.config.update(SESSION_COOKIE_HTTPONLY=True,SESSION_COOKIE_SAMESITE='Lax',SESSION_COOKIE_SECURE=os.getenv('HTTPS','1')=='1',MAX_CONTENT_LENGTH=3*1024*1024)
DB=os.getenv('DB_PATH','santa.db')
def db():
 c=sqlite3.connect(DB); c.row_factory=sqlite3.Row; return c
with db() as c:
 c.executescript('CREATE TABLE IF NOT EXISTS letters(id TEXT PRIMARY KEY, name TEXT, email TEXT, lang TEXT, body TEXT, reply TEXT DEFAULT "", status TEXT DEFAULT "received", created TEXT); CREATE TABLE IF NOT EXISTS settings(k TEXT PRIMARY KEY,v TEXT);')
 for k,v in {'name':'SantaMail','slogan':'Écris ta lettre, la magie s’occupe du reste.','open':'1','maintenance':'0','delivery':'2026-12-25T07:00','contact':'','letters_enabled':'1','reply_template':'Bonjour {prenom},\n\nMerci pour ta magnifique lettre ! Les lutins et moi sommes très heureux de recevoir de tes nouvelles. Continue à partager ta gentillesse et à croire en la magie de Noël.\n\nJoyeux Noël !\nLe Père Noël','languages':'fr,en,es,de,it,pt,nl,pl,sv,ar,ja,zh'}.items(): c.execute('INSERT OR IGNORE INTO settings VALUES(?,?)',(k,v))
with db() as c:
 if 'photo' not in [r[1] for r in c.execute('PRAGMA table_info(letters)')]: c.execute('ALTER TABLE letters ADD COLUMN photo BLOB')
with db() as c:
 c.execute('CREATE TABLE IF NOT EXISTS tree(id INTEGER PRIMARY KEY CHECK(id=1), stars INTEGER NOT NULL DEFAULT 0)')
 c.execute('INSERT OR IGNORE INTO tree(id,stars) VALUES(1,0)')
def settings():
 with db() as c:result=dict(c.execute('SELECT k,v FROM settings').fetchall())
 result['open']=result.get('letters_enabled','0')
 return result
T={'fr':['Écrire au Père Noël','Prénom','E-mail du parent ou adulte','Ta lettre','Envoyer','Suivre ma lettre','Code de suivi','J’ai l’autorisation du parent si nécessaire.'],'en':['Write to Santa','First name','Parent or adult email','Your letter','Send','Track my letter','Tracking code','I have parental permission if needed.'],'es':['Escribe a Papá Noel','Nombre','Correo del adulto','Tu carta','Enviar','Seguir mi carta','Código','Tengo permiso parental si es necesario.'],'de':['Schreib dem Weihnachtsmann','Vorname','E-Mail eines Erwachsenen','Dein Brief','Senden','Brief verfolgen','Code','Ich habe die nötige Erlaubnis.'],'it':['Scrivi a Babbo Natale','Nome','Email di un adulto','La tua lettera','Invia','Segui la lettera','Codice','Ho il permesso necessario.'],'pt':['Escreve ao Pai Natal','Nome','Email de um adulto','A tua carta','Enviar','Seguir carta','Código','Tenho autorização parental se necessária.'],'nl':['Schrijf de kerstman','Voornaam','E-mail van volwassene','Je brief','Verstuur','Volg je brief','Code','Ik heb toestemming indien nodig.'],'pl':['Napisz do Mikołaja','Imię','Email dorosłego','Twój list','Wyślij','Śledź list','Kod','Mam wymaganą zgodę rodzica.'],'sv':['Skriv till tomten','Förnamn','Vuxens e-post','Ditt brev','Skicka','Följ brevet','Kod','Jag har tillstånd vid behov.'],'ar':['اكتب إلى سانتا','الاسم الأول','بريد ولي الأمر','رسالتك','إرسال','تتبع الرسالة','الرمز','لدي إذن ولي الأمر عند الحاجة.'],'ja':['サンタに手紙を書く','名前','保護者のメール','手紙','送信','手紙を追跡','追跡コード','必要な保護者の許可を得ています。'],'zh':['给圣诞老人写信','名字','家长电子邮箱','你的信','发送','追踪信件','追踪码','如有需要，我已获得家长许可。']}
BASE='''<!doctype html><html lang="{{lang}}" dir="{{'rtl' if lang=='ar' else 'ltr'}}"><meta charset=utf-8><link rel="manifest" href="/static/manifest.json"><meta name="theme-color" content="#102b28"><link rel="apple-touch-icon" href="/static/icon.svg"><meta name=viewport content="width=device-width,initial-scale=1"><title>{{s.name}}</title><style>body{margin:0;background:radial-gradient(ellipse at top,#234b48,#101d30 70%);color:#fff5e1;font:17px system-ui;min-height:100vh}main{max-width:1180px;margin:auto;padding:28px}header{display:flex;justify-content:space-between;align-items:center}h1{font: bold 48px Georgia;color:#f5d99a}section{background:#fff5e1;color:#30251e;padding:24px;border-radius:20px;margin:20px 0;box-shadow:0 12px 40px #0004}input,textarea,select,button{box-sizing:border-box;font:inherit;padding:12px;border:1px solid #b9a78d;border-radius:8px;max-width:100%}input:not([type=checkbox]),textarea{width:100%;margin:8px 0}textarea{min-height:120px}button{background:#781c29;color:white;cursor:pointer}a{color:inherit}small{opacity:.8}label{display:block;margin-top:8px}pre{white-space:pre-wrap} .snow{position:fixed;inset:0;pointer-events:none;background-image:radial-gradient(white 1px,transparent 2px);background-size:67px 89px;opacity:.2;animation:snow 12s linear infinite}@keyframes snow{to{background-position:0 178px}}@media(prefers-reduced-motion:reduce){.snow{animation:none}}nav{display:flex;flex-wrap:wrap;gap:14px}nav a{background:#781c29;color:#fff5e1;padding:10px 14px;border-radius:20px;text-decoration:none}h1{text-shadow:0 4px 20px #0008}section{border:2px solid #d6b36a}button{border:1px solid #d6b36a}header{border-bottom:1px solid #d6b36a;padding-bottom:15px}  .hero{display:grid;grid-template-columns:1fr 1fr;align-items:center;gap:32px;min-height:530px;padding:35px 0}.hero h1{font-size:clamp(38px,6vw,78px);line-height:1.04;margin:20px 0;letter-spacing:-.04em}.hero p{line-height:1.7;max-width:500px}.eyebrow{font-size:11px;letter-spacing:.24em;color:#e5c785}.cta{display:inline-block;background:#e6c27b;color:#30251e;padding:15px 24px;border-radius:6px;text-decoration:none;font-weight:bold}.tree-stage{text-align:center;background:radial-gradient(ellipse,#31564c66,transparent 70%)}#grand-tree{width:100%;height:460px;touch-action:pan-y}.tree-stage p{font-size:12px;opacity:.7;margin:auto}.counter strong{font:36px Georgia;color:#e6c27b}header b{font: bold 28px Georgia;color:#e6c27b}section{border-radius:12px;padding:clamp(18px,4vw,36px)}nav a{border-radius:6px} @media(max-width:700px){.hero{grid-template-columns:1fr;gap:8px;padding:24px 0}.hero h1{font-size:44px}#grand-tree{height:340px}main{padding:18px}}  body{background:radial-gradient(ellipse at 75% 15%,#244b42 0%,transparent 42%),linear-gradient(160deg,#091c28,#102c29 65%,#0b1724);background-attachment:fixed}header{gap:16px;flex-wrap:wrap}header a{font-size:13px;text-decoration:none}#music{font-size:12px;background:transparent;margin-top:12px}.hero{position:relative;animation:arrive .9s ease-out}.hero:after{content:"";position:absolute;bottom:0;left:0;right:0;height:1px;background:linear-gradient(90deg,transparent,#e6c27b,transparent)}@keyframes arrive{from{opacity:0;transform:translateY(18px)}to{opacity:1;transform:translateY(0)}}.journey{text-align:center;padding:65px 0}.journey h2,.story h1{font:clamp(30px,5vw,52px) Georgia;color:#f5d99a}.steps{display:grid;grid-template-columns:repeat(3,1fr);gap:18px;margin:32px 0}.steps article{background:#ffffff08;border:1px solid #e6c27b44;border-radius:14px;padding:24px;text-align:left}.steps i{font:32px Georgia;color:#e6c27b}.steps p{font-size:15px;line-height:1.6;color:#e0e3db}.cta:hover,button:hover{filter:brightness(1.12)}footer{border-top:1px solid #e6c27b44;padding:36px 0;margin-top:45px;font-size:13px;color:#d4cbb7;text-align:center}.story{max-width:780px;margin:60px auto}.story p{line-height:1.85}.story h2{color:#f5d99a}html{scroll-behavior:smooth}@media(max-width:700px){.steps{grid-template-columns:1fr}.journey{padding:35px 0}}@media(prefers-reduced-motion:reduce){.hero{animation:none}html{scroll-behavior:auto}} .welcome{padding:65px 0;text-align:center}.welcome>p{max-width:680px;margin:18px auto 30px;line-height:1.8}.welcome h2,.gift-preview h2{font:clamp(30px,5vw,48px) Georgia;color:#f5d99a;margin:15px 0}.discover-grid{display:grid;grid-template-columns:repeat(3,1fr);gap:18px}.discover-grid a{display:block;text-align:left;background:linear-gradient(145deg,#24483e,#142b35);border:1px solid #d6b36a55;border-radius:18px;padding:26px;text-decoration:none;transition:transform .25s,border-color .25s}.discover-grid a:hover{transform:translateY(-5px);border-color:#e6c27b}.discover-grid span{font-size:44px}.discover-grid h3{font:25px Georgia;color:#f5d99a}.discover-grid b{color:#e6c27b;font-size:14px}.gift-preview{display:grid;grid-template-columns:1fr 1fr;gap:30px;align-items:center;padding:35px;border:1px solid #d6b36a55;border-radius:24px;background:radial-gradient(ellipse at right,#365a46,#142b35)}.gift-preview p{line-height:1.7}.gift-mock{position:relative;min-height:290px;display:grid;place-items:center}.certificate,.elfcard{font-family:Georgia;text-align:center;border:4px double #b58b42;border-radius:8px;padding:22px;box-shadow:0 12px 30px #0006}.certificate{background:#f6e8c8;color:#782b35;width:80%;transform:rotate(-6deg)}.certificate span{font-size:45px;color:#b58b42}.elfcard{background:#782b35;color:#f6e8c8;position:absolute;right:0;bottom:0;transform:rotate(7deg);width:53%}.elfcard h3{font-size:20px}.hero h1{font-family:Georgia,serif}.hero .cta{box-shadow:0 8px 28px #d6b36a33}.hero .counter{font-size:14px;letter-spacing:.03em}@media(max-width:700px){.discover-grid,.gift-preview{grid-template-columns:1fr}.welcome{padding:35px 0}.gift-preview{padding:20px}.gift-mock{min-height:260px}}.cover{position:relative;margin:20px 0;border-radius:20px;overflow:hidden;border:1px solid #e6c27b}.cover img{display:block;width:100%;height:auto}.cover-actions{display:flex;flex-wrap:wrap;justify-content:center;gap:12px;padding:15px;background:#102b28}.cover-actions .cta{background:#a32230;color:#fff4d8;border:1px solid #e6c27b} @media(prefers-reduced-motion:reduce){*{animation-duration:.01ms!important;transition-duration:.01ms!important}}</style><div class=snow></div><main><header><b>✉ {{s.name}}</b><a href="/">Accueil</a><a href="/presentation">Notre histoire</a><a href="/village">Explorer</a><a href="/livre">Livre magique</a></header><button type=button id=music onclick='toggleMusic()'>♫ Musique</button><script>let ac,melodyTimer;function toggleMusic(){if(melodyTimer){clearInterval(melodyTimer);melodyTimer=null;ac.close();document.getElementById("music").textContent="♫ Musique";return}ac=new (window.AudioContext||window.webkitAudioContext)();let notes=[261.63,329.63,392,523.25,392,329.63,293.66,349.23,440,587.33,440,349.23],i=0;function note(){let o=ac.createOscillator(),g=ac.createGain();o.type="sine";o.frequency.value=notes[i++%notes.length];g.gain.setValueAtTime(.035,ac.currentTime);g.gain.exponentialRampToValueAtTime(.001,ac.currentTime+.35);o.connect(g);g.connect(ac.destination);o.start();o.stop(ac.currentTime+.36)}note();melodyTimer=setInterval(note,500);document.getElementById("music").textContent="Arrêter la musique"}</script>'''
def page(content,**kw):return render_template_string(BASE+content+'''<script src="/static/visits.js" defer></script><script src="/static/experience.js" defer></script></main></html>''',s=settings(),lang=kw.pop('lang','fr'),csrf=token(),**kw)
def token():
 if 'csrf' not in session:session['csrf']=secrets.token_urlsafe(24)
 return session['csrf']
@app.before_request
def protect():
 if request.method=='POST' and not hmac.compare_digest(request.form.get('csrf',''),token()):abort(403)
def admin():
 if not session.get('admin'):abort(403)
@app.route('/',methods=['GET','POST'])
def home():
 s=settings(); s['open']=s.get('letters_enabled','0'); allowed=[x for x in s['languages'].split(',') if x in T] or ['fr']; lang=request.values.get('lang') or request.accept_languages.best_match(allowed) or allowed[0];lang=lang if lang in allowed else allowed[0]; t=T[lang]
 if request.method=='POST':
  if s['open']!='1' or s['maintenance']=='1':abort(403)
  name=request.form.get('name','').strip(); email=request.form.get('email','').strip(); body=request.form.get('body','').strip()
  if not (0<len(name)<=80 and re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',email) and len(email)<=254 and 0<len(body)<=5000 and request.form.get('consent') and request.form.get('parent_confirm')):abort(400)
  photo=None
  f=request.files.get('photo')
  if f and f.filename:
   if not request.form.get('photo_consent'):abort(400)
   try:
    Image.MAX_IMAGE_PIXELS=12000000
    im=Image.open(f.stream)
    if im.format not in ('JPEG','PNG','WEBP') or im.width*im.height>12000000:abort(400)
    im=ImageOps.exif_transpose(im).convert('RGB');im.thumbnail((600,600));out=BytesIO();im.save(out,format='JPEG',quality=85);photo=out.getvalue()
   except Exception:abort(400)
  if request.form.get('website'):abort(400)
  last=session.get('last_letter',0)
  if time.time()-last<20:abort(429)
  code=secrets.token_urlsafe(24)
  with db() as c:
   c.execute('INSERT INTO letters(id,name,email,lang,body,created,photo) VALUES(?,?,?,?,?,?,?)',(code,name,email,lang,body,datetime.datetime.now(datetime.timezone.utc).isoformat(),photo))
   c.execute('UPDATE tree SET stars=stars+1 WHERE id=1')
  session['last_letter']=time.time()
  return page('<section><h2>🎅 Lettre enregistrée !</h2><p>Une nouvelle boule rejoint le grand sapin. Conservez ce code privé pour suivre votre lettre.</p><h3>{{t[6]}}</h3><p style="overflow-wrap:anywhere;user-select:all">{{code}}</p><p>Les réponses par e-mail sont encore en préparation.</p><a href="/village">Explorer le village</a> · <a href="/">SantaMail</a></section>',lang=lang,t=t,code=code)
 return page('''{% if hero_exists %}<div class="cover"><img src="/illustration" alt="Bienvenue au Pôle Nord, Père Noël, lutins et village enneigé"><div class="cover-actions"><a class="cta" href="#letter">Écrire au Père Noël</a> <a class="cta" href="/village">Explorer le village</a></div></div>{% endif %}<div class="hero"><div><span class="eyebrow">✦ &nbsp; LA POSTE MAGIQUE DU PÔLE NORD &nbsp; ✦</span><h1>La magie commence<br>par une lettre.</h1><p>Un courrier, une boule de Noël. Ensemble, illuminons le grand sapin du Père Noël.</p><a class="cta" href="#letter">Écrire au Père Noël</a><p class="counter"><strong id="ornament-count">—</strong> boules offertes par les lettres</p></div><div class="tree-stage"><canvas id="grand-tree" aria-label="Grand sapin de Noël en trois dimensions"></canvas><p>Glisse pour faire tourner le sapin</p></div></div><script src="/static/tree.js" defer></script><section><h2>Bienvenue au pôle Nord</h2><p id='countdown'></p><nav><a href='/village'>🏠 Village</a> · <a href='/avent'>🎁 Avent</a> · <a href='/sapin'>🎄 Sapin</a> · <a href='/traineau'>🦌 Traîneau</a> · <a href='/jeux'>🎮 Jeux</a></nav></section><script>function tick(){let d=new Date();let n=new Date(d.getFullYear(),11,25);if(d>n)n.setFullYear(n.getFullYear()+1);document.getElementById('countdown').textContent=Math.ceil((n-d)/86400000)+' jours avant Noël';}tick();</script><form method=get><select name=lang onchange="this.form.submit()">{% for l in allowed %}<option {% if l==lang %}selected{% endif %}>{{l}}</option>{% endfor %}</select></form><div class="welcome"><div style="max-width:760px;margin:0 auto 30px"><figure style="margin:0"><img src="https://commons.wikimedia.org/wiki/Special:FilePath/Santa_Claus_for_Christmas.jpg" alt="Père Noël" referrerpolicy="no-referrer" loading="lazy" style="width:100%;max-height:420px;object-fit:contain;border-radius:20px"><figcaption><a href="https://commons.wikimedia.org/wiki/File:Santa_Claus_for_Christmas.jpg">Jon Sullivan — domaine public</a></figcaption></figure></div><span class="eyebrow">BIENVENUE DANS NOTRE UNIVERS</span><h2>Un Noël extraordinaire commence ici.</h2><p>SantaMail est une aventure gratuite pour toute la famille. Écris au Père Noël, participe au grand sapin collectif et découvre les secrets du village enchanté.</p><div class="discover-grid"><a href="/village"><span>🏘️</span><h3>Le village enchanté</h3><p>Explore les ateliers et les jeux.</p><b>Explorer →</b></a><a href="/livre"><span>📖</span><h3>Le Grand Livre</h3><p>Retrouve ta page avec ton code privé.</p><b>Ouvrir →</b></a><a href="/avent"><span>🎁</span><h3>Le calendrier de l’Avent</h3><p>Une petite surprise chaque jour.</p><b>Découvrir →</b></a></div></div><div class="welcome" style="padding:15px 0 35px"><figure style="margin:0"><img src="https://commons.wikimedia.org/wiki/Special:FilePath/Santa_Claus_and_Four_Reindeer.jpg" alt="Père Noël et ses rennes" referrerpolicy="no-referrer" loading="lazy" style="width:100%;max-height:420px;object-fit:contain;border-radius:20px"><figcaption><a href="https://commons.wikimedia.org/wiki/File:Santa_Claus_and_Four_Reindeer.jpg">Illustration de 1884 — domaine public</a></figcaption></figure><h2>Bienvenue chez le Père Noël</h2><p>Les lutins préparent les cadeaux et les rennes attendent leur grand voyage.</p><a class="cta" href="/rennes">Rencontrer les rennes</a> <a class="cta" href="/atelier">Visiter les lutins</a></div><div class="gift-preview"><div><span class="eyebrow">DES SOUVENIRS UNIQUES</span><h2>Deux cadeaux, rien que pour toi.</h2><p>Une carte de lutin honoraire et un certificat de sagesse personnalisés avec ton prénom et, si ton parent le souhaite, ta photo. L’expédition par e-mail est encore en préparation.</p><a class="cta" href="#letter">Préparer ma lettre</a></div><div class="gift-mock"><div class="certificate"><small>✦ PÔLE NORD ✦</small><h3>Certificat de sagesse</h3><span>★</span><p>Ton prénom</p><small>Noël 2026</small></div><div class="elfcard"><small>ATELIER DU PÔLE NORD</small><h3>Lutin honoraire</h3><span>✦</span><p>Ta carte personnelle</p></div></div></div><div class="journey"><span class="eyebrow">UNE TRADITION MAGIQUE</span><h2>De ton cœur jusqu’au Pôle Nord</h2><div class="steps"><article><i>01</i><h3>Écris ta lettre</h3><p>Confie tes rêves et tes souhaits au Père Noël.</p></article><article><i>02</i><h3>Illumine le sapin</h3><p>Chaque lettre ajoute une boule au grand sapin collectif.</p></article><article><i>03</i><h3>La surprise de Noël</h3><p>Une réponse et des cadeaux personnalisés sont prévus pour le 25 décembre.</p></article></div><a href="/presentation">Découvrir notre histoire →</a></div><div id=letter></div>{% if s.open=='1' and s.maintenance!='1' %}<section><p><strong>Information aux parents :</strong> les lettres sont ouvertes. L’envoi des réponses et cadeaux par e-mail est encore en préparation et ne peut pas être garanti. Une photo facultative peut être jointe avec votre autorisation pour les deux cadeaux privés. Utilisez un prénom ou un pseudonyme et une adresse e-mail parentale. Ne partagez pas d’adresse postale ni de données sensibles.</p><p><a href="/privacy">Confidentialité</a></p></section><section><h2>{{t[0]}}</h2><form method=post enctype=multipart/form-data><input type=hidden name=csrf value="{{csrf}}"><input type=hidden name=lang value="{{lang}}"><div hidden aria-hidden="true"><label>Website<input name=website tabindex="-1" autocomplete="off"></label></div><label>{{t[1]}}<input name=name maxlength=80 required></label><label>{{t[2]}}<input type=email name=email required></label><label>{{t[3]}}<textarea name=body maxlength=5000 required></textarea></label><label><input type=checkbox name=consent required> {{t[7]}}</label><label><input type=checkbox name=parent_confirm required> Je suis le parent ou responsable légal et j’accepte l’enregistrement de cette lettre.</label><label>Photo facultative pour les deux cadeaux<input type=file name=photo id="letter-photo" accept="image/jpeg,image/png,image/webp"><img id="photo-preview" alt="Aperçu privé de la photo" hidden style="max-width:180px;border-radius:12px"><script>document.getElementById("letter-photo").addEventListener("change",function(){let p=document.getElementById("photo-preview");if(p.dataset.url)URL.revokeObjectURL(p.dataset.url);let f=this.files[0];p.hidden=true;if(!f)return;if(f.size>2500000){this.value="";alert("Photo trop volumineuse (2,5 Mo maximum).");return}p.dataset.url=URL.createObjectURL(f);p.src=p.dataset.url;p.hidden=false;});</script></label><label><input type=checkbox name=photo_consent> J’autorise l’utilisation de cette photo uniquement pour la carte de lutin et le certificat personnalisés.</label><button>{{t[4]}}</button></form></section>{% else %}<section><h2>{{t[0]}}</h2><p>La poste du Père Noël se prépare. Les lettres ne sont pas encore ouvertes.</p></section>{% endif %}<section><h2>{{t[5]}}</h2><form action=/track method=post><input type=hidden name=csrf value="{{csrf}}"><input name=code placeholder="{{t[6]}}" required><button>{{t[5]}}</button></form></section><footer><strong>SantaMail · La poste magique</strong><p>Un projet indépendant pour faire vivre la magie de Noël.</p><a href=/presentation>À propos</a> · <a href=/faq>Questions fréquentes</a> · <a href=/privacy>Confidentialité</a> · <a href=/admin>Administration</a></footer>''',lang=lang,t=t,allowed=allowed,hero_exists=os.path.isfile(hero_path()))
def delivery_due():
 try:return datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)>=datetime.datetime.fromisoformat(settings()['delivery'])
 except (ValueError,TypeError):return False
@app.post('/track')
def track():
 code=request.form.get('code','')
 with db() as c:r=c.execute('SELECT status FROM letters WHERE id=?',(code,)).fetchone()
 available=bool(r and r['status'] in ('ready','sent') and delivery_due())
 if available:session['gift_code']=code
 else:session.pop('gift_code',None)
 return page('<section>{{status}}{% if available %}<p><a class="cta" href="/cadeaux">Ouvrir mes cadeaux privés</a></p>{% endif %}</section><a href="/">Retour</a>',available=available,status={'received':'📬 Reçue / Received','ready':'🎁 Préparée / Ready','sent':'✓ Envoyée / Sent'}.get(r['status'] if r else '', 'Code inconnu / Unknown code'))
@app.get('/cadeaux')
def gifts():
 if not delivery_due():abort(403)
 with db() as c:r=c.execute('SELECT name,reply,status FROM letters WHERE id=?',(session.get('gift_code',''),)).fetchone()
 if not r or r['status'] not in ('ready','sent'):abort(403)
 return page('<section><h2>Joyeux Noël, {{r.name}} !</h2><pre>{{r.reply}}</pre><p><a href="/cadeaux/elf">Carte de lutin</a> · <a href="/cadeaux/certificate">Certificat</a></p></section>',r=r)
@app.get('/cadeaux/<kind>')
def family_gift(kind):
 if kind not in ('elf','certificate') or not delivery_due():abort(403)
 with db() as c:r=c.execute('SELECT * FROM letters WHERE id=?',(session.get('gift_code',''),)).fetchone()
 if not r or r['status'] not in ('ready','sent'):abort(403)
 return send_file(BytesIO(pdf('Carte de lutin honoraire' if kind=='elf' else 'Certificat de sagesse',r['name'],r['photo'])),mimetype='application/pdf',as_attachment=True,download_name=kind+'.pdf',max_age=0)
@app.get('/privacy')
def privacy():return page('<section><h2>Confidentialité</h2><p>Le prénom, le courriel et la lettre servent à préparer et envoyer une réponse. La photo facultative sert uniquement à personnaliser la carte de lutin et le certificat. L’adresse e-mail du parent est utilisée pour la réponse. Les photos ne sont pas publiées. Le parent peut demander l’accès, la rectification ou la suppression des données via le contact indiqué. Elle est réservée à l’administration et au destinataire du cadeau. Ne communiquez aucune donnée sensible. Un parent doit autoriser la transmission. Contact pour suppression : {{s.contact or "mhsssan63@gmail.com"}}</p></section>')
@app.route('/admin',methods=['GET','POST'])
def dashboard():
 if request.method=='POST':
  now=time.monotonic(); key='admin'; attempts[key]=[t for t in attempts[key] if now-t<300]
  if len(attempts[key])>=8:abort(429)
  if not check_password_hash(os.environ['ADMIN_PASSWORD_HASH'],request.form.get('password','')):
   attempts[key].append(now);abort(403)
  attempts[key].clear()
  session.clear();session['admin']=True;return redirect('/admin')
 if not session.get('admin'):return page('<section><h2>Connexion admin</h2><form method=post><input type=hidden name=csrf value="{{csrf}}"><input type=password name=password required><button>Connexion</button></form></section>')
 p=max(1,request.args.get('p',1,type=int))
 with db() as c:
  total=c.execute('SELECT COUNT(*) FROM letters').fetchone()[0]
  pages=max(1,(total+19)//20);p=min(p,pages)
  rows=c.execute('SELECT * FROM letters ORDER BY created DESC LIMIT 20 OFFSET ? ',((p-1)*20,)).fetchall()
 return page('''<h1>Administration</h1><a href=/admin/settings>⚙ Paramètres</a> · <a href=/admin/livre>Grand Livre</a> · <a href=/admin/statistiques>Statistiques</a> · {{total}} lettres · <a href=/admin/illustration>Image d’accueil</a><form action=/logout method=post><input type=hidden name=csrf value="{{csrf}}"><button>Déconnexion</button></form>{% for r in rows %}<section><h2>{{r.name}} · {{r.lang}}</h2><p>{{r.email}} · {{r.status}}</p><pre>{{r.body}}</pre>{% if r.photo %}<img src='/admin/photo/{{r.id}}' width='120' alt='Photo privée'>{% endif %}<p><a href='/admin/gift/{{r.id}}/elf'>Carte de lutin PDF</a> · <a href='/admin/gift/{{r.id}}/certificate'>Certificat PDF</a></p><form method=post action="/admin/letter/{{r.id}}"><input type=hidden name=csrf value="{{csrf}}"><textarea name=reply>{{r.reply}}</textarea><button name=action value=draft>Proposer une réponse</button> <button name=action value=save>Enregistrer</button> <button name=action value=ready>Valider pour Noël</button> <button name=action value=delete>Supprimer</button></form></section>{% endfor %}<p>Page {{p}} / {{pages}} {% if p>1 %}<a href="?p={{p-1}}">← Précédente</a>{% endif %} {% if p<pages %}<a href="?p={{p+1}}">Suivante →</a>{% endif %}</p>''',rows=rows,total=total,p=p,pages=pages)
@app.post('/logout')
def logout():session.clear();return redirect('/')
DRAFTS={
'en':'Dear {prenom},\nThank you for your lovely letter! Keep sharing kindness and Christmas joy. Merry Christmas! Santa Claus',
'es':'Hola {prenom},\n¡Gracias por tu preciosa carta! Sigue compartiendo alegría y bondad. ¡Feliz Navidad! Papá Noel',
'de':'Hallo {prenom},\nVielen Dank für deinen schönen Brief! Teile weiterhin Freude und Freundlichkeit. Frohe Weihnachten! Der Weihnachtsmann',
'it':'Ciao {prenom},\nGrazie per la tua bellissima lettera! Continua a condividere gioia e gentilezza. Buon Natale! Babbo Natale',
'pt':'Olá {prenom},\nObrigado pela tua linda carta! Continua a partilhar alegria e bondade. Feliz Natal! Pai Natal',
'nl':'Hallo {prenom},\nBedankt voor je mooie brief! Blijf vreugde en vriendelijkheid delen. Vrolijk kerstfeest! De kerstman',
'pl':'Cześć {prenom},\nDziękuję za piękny list! Dziel się radością i dobrocią. Wesołych Świąt! Święty Mikołaj',
'sv':'Hej {prenom},\nTack för ditt fina brev! Fortsätt sprida glädje och vänlighet. God jul! Tomten',
'ar':'عزيزي {prenom}،\nشكرا على رسالتك الجميلة. استمر في نشر الفرح واللطف. عيد ميلاد مجيد! سانتا',
'ja':'{prenom}さんへ\nすてきなお手紙をありがとう。これからも優しさと喜びを分け合ってね。メリークリスマス！ サンタクロース',
'zh':'亲爱的{prenom}，\n谢谢你寄来的美好信件！继续分享快乐和善意。圣诞快乐！圣诞老人'}
@app.post('/admin/letter/<id>')
def letter(id):
 admin(); action=request.form.get('action'); reply=request.form.get('reply','').strip()[:10000]
 with db() as c:
  if action=='delete':c.execute('DELETE FROM letters WHERE id=?',(id,))
  elif action=='draft':
   row=c.execute('SELECT name,lang,reply FROM letters WHERE id=? AND status!="sent"',(id,)).fetchone()
   if row and not row['reply']:
    template=settings()['reply_template'] if row['lang']=='fr' else DRAFTS.get(row['lang'],DRAFTS['en'])
    draft=template.replace('{prenom}',row['name'])
    c.execute('UPDATE letters SET reply=?,status="received" WHERE id=?',(draft,id))
  elif action in ('save','ready'):c.execute('UPDATE letters SET reply=?,status=? WHERE id=? AND status != "sent"',(reply,'ready' if action=='ready' and reply else 'received',id))
 return redirect('/admin')
@app.route('/admin/settings',methods=['GET','POST'])
def config():
 admin();s=settings()
 if request.method=='POST':
  with db() as c:
   for k in s:
    if k in request.form:c.execute('UPDATE settings SET v=? WHERE k=?',(request.form[k],k))
  return redirect('/admin/settings')
 return page('''<section><h2>Paramètres</h2><form method=post><input type=hidden name=csrf value="{{csrf}}">{% for k,v in s.items() %}{% if k=='letters_enabled' or k=='maintenance' %}<label>{{'Réception des lettres' if k=='letters_enabled' else 'Mode maintenance'}}<select name="{{k}}"><option value="1" {% if v=='1' %}selected{% endif %}>Activé</option><option value="0" {% if v=='0' %}selected{% endif %}>Désactivé</option></select></label>{% elif k=='reply_template' %}<label>Modèle de réponse en français (utiliser le marqueur de prénom)<textarea name="{{k}}" rows="8">{{v}}</textarea></label>{% elif k!='open' %}<label>{{k}}<input name="{{k}}" value="{{v}}"></label>{% endif %}{% endfor %}<button>Enregistrer</button></form></section><a href=/admin>Retour</a>''')
def hero_path():
 return os.path.join(os.path.dirname(os.path.abspath(DB)),'santamail-hero.jpg')
@app.route('/admin/illustration',methods=['GET','POST'])
def hero_admin():
 admin()
 if request.method=='POST':
  f=request.files.get('hero')
  if not f or not f.filename:abort(400)
  try:
   Image.MAX_IMAGE_PIXELS=12000000
   im=Image.open(f.stream)
   if im.format not in ('JPEG','PNG','WEBP') or im.width*im.height>12000000:abort(400)
   im=ImageOps.exif_transpose(im).convert('RGB');im.thumbnail((1800,1200))
   tmp=hero_path()+'.tmp';im.save(tmp,format='JPEG',quality=89);os.replace(tmp,hero_path())
  except Exception:abort(400)
  return redirect('/admin/illustration')
 return page('<section><h2>Illustration de la page d’accueil</h2><p>Choisissez uniquement une illustration destinée à être publique, jamais une photo privée d’enfant.</p><form method=post enctype=multipart/form-data><input type=hidden name=csrf value="{{csrf}}"><input type=file name=hero accept="image/png,image/jpeg,image/webp" required><button>Publier l’illustration</button></form>{% if exists %}<img src="/illustration" style="width:100%" alt="Illustration actuelle">{% endif %}</section><a href="/admin">Retour</a>',exists=os.path.isfile(hero_path()))
@app.get('/illustration')
def hero_image():
 if not os.path.isfile(hero_path()):abort(404)
 return send_file(hero_path(),mimetype='image/jpeg',max_age=0)
def pdf(title,name,photo=None):
 b=BytesIO();p=canvas.Canvas(b,pagesize=(595,420))
 elf='lutin' in title.lower()
 p.setTitle(title)
 p.setFillColorRGB(.08,.25,.19) if elf else p.setFillColorRGB(.97,.93,.82)
 p.rect(0,0,595,420,fill=1,stroke=0)
 p.setStrokeColorRGB(.72,.53,.21);p.setLineWidth(3)
 p.roundRect(15,15,565,390,16,stroke=1,fill=0)
 p.setLineWidth(.9);p.roundRect(24,24,547,372,12,stroke=1,fill=0)
 p.setFillColorRGB(.83,.66,.29) if elf else p.setFillColorRGB(.45,.12,.17)
 p.setFont('Helvetica-Bold',11);p.drawCentredString(297,365,'SANTAMAIL  •  ATELIER DU PÔLE NORD')
 p.setFont('Times-Bold',30);p.drawCentredString(297,317,title)
 for x in (45,550):
  for y in (45,375):
   p.setFillColorRGB(.72,.53,.21);p.circle(x,y,5,fill=1,stroke=0)
 if photo:
  p.setStrokeColorRGB(.72,.53,.21);p.roundRect(245,174,105,110,8,stroke=1,fill=0)
  p.drawImage(ImageReader(BytesIO(photo)),250,179,95,100,preserveAspectRatio=True,anchor='c',mask='auto')
 p.setFillColorRGB(.98,.91,.72) if elf else p.setFillColorRGB(.36,.1,.13)
 p.setFont('Times-Bold',25)
 while p.stringWidth(name,'Times-Bold',25)>500 and len(name)>1:name=name[:-1]
 p.drawCentredString(297,145,name)
 p.setFont('Helvetica',12);p.drawCentredString(297,115,'Merci de faire grandir la magie de Noël !')
 p.setFont('Times-Italic',19);p.drawCentredString(297,76,'Le Père Noël')
 p.setFont('Helvetica',10);p.drawCentredString(297,48,'Souvenir personnel • Noël '+str(datetime.date.today().year))
 p.save();return b.getvalue()
@app.cli.command('deliver')
def deliver():
 s=settings(); now=datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)
 if not delivery_due():return
 if not all(os.getenv(k) for k in ('MAIL_FROM','SMTP_HOST','SMTP_USER','SMTP_PASSWORD')):
  print('Delivery disabled: SMTP configuration missing');return
 with db() as c:
  for r in c.execute('SELECT * FROM letters WHERE status="ready"').fetchall():
   m=EmailMessage();m['From']=os.environ['MAIL_FROM'];m['To']=r['email'];m['Subject']='SantaMail';m.set_content(r['reply']);
   for title,file in [('Certificat de sagesse','certificat.pdf'),('Carte de lutin','lutin.pdf')]:m.add_attachment(pdf(title,r['name'],r['photo']),maintype='application',subtype='pdf',filename=file)
   with smtplib.SMTP_SSL(os.environ['SMTP_HOST'],int(os.getenv('SMTP_PORT','465')),context=ssl.create_default_context(),timeout=20) as smtp:smtp.login(os.environ['SMTP_USER'],os.environ['SMTP_PASSWORD']);smtp.send_message(m)
   c.execute('UPDATE letters SET status="sent" WHERE id=?',(r['id'],));c.commit()

# SantaMail application

@app.get('/village-classique')
def village_legacy():return page('<h1>Village du Père Noël</h1><section><h2>🏠 Atelier des lutins</h2><p>Les lutins préparent les cadeaux de Noël.</p><h2>🦌 Étable des rennes</h2><p>Les rennes se reposent avant leur grand voyage.</p><a href="/avent">Calendrier de l’Avent</a> · <a href="/sapin">Sapin magique</a> · <a href="/">Accueil</a></section>')
@app.get('/avent')
def avent():return page('<h1>Calendrier de l’Avent</h1><section>{% for n in range(1,25) %}<details><summary>🎁 {{n}} décembre</summary>{% if n<=day %}Une mission de Noël : {{missions[(n-1) % (missions|length)]}}{% else %}Patience, la magie arrive !{% endif %}</details>{% endfor %}</section>',day=datetime.datetime.now(datetime.timezone.utc).day if datetime.datetime.now(datetime.timezone.utc).month==12 else 0,missions=['Dessine un renne','Partage un sourire','Fabrique une étoile','Chante une chanson de Noël','Remercie une personne'])
@app.get('/sapin')
def sapin():return page("""<h1>Sapin magique</h1><section><div id="tree" style="font-size:80px;text-align:center">🎄</div><div id="decor" style="font-size:30px;text-align:center"></div><button onclick="document.getElementById('decor').append('✨')">Étoile</button> <button onclick="document.getElementById('decor').append('🔴')">Boule</button> <button onclick="document.getElementById('decor').append('🎀')">Ruban</button> <button onclick="document.getElementById('decor').textContent=''">Recommencer</button><p>Décore ton sapin sans partager de données personnelles.</p><a href=/communautaire>Sapin communautaire</a></section>""")
@app.get('/traineau-classique')
def traineau_legacy():return page('<h1>Traîneau du Père Noël</h1><section><h2>🦌 Pôle Nord</h2><p>Les rennes se préparent pour Noël !</p><p>Cette animation est une histoire imaginaire, pas une localisation réelle.</p></section>')

@app.get('/admin/photo/<id>')
def private_photo(id):
 admin()
 with db() as c:r=c.execute('SELECT photo FROM letters WHERE id=?',(id,)).fetchone()
 if not r or not r['photo']:abort(404)
 return send_file(BytesIO(r['photo']),mimetype='image/jpeg',max_age=0)
@app.get('/admin/gift/<id>/<kind>')
def private_gift(id,kind):
 admin()
 if kind not in ('elf','certificate'):abort(404)
 with db() as c:r=c.execute('SELECT * FROM letters WHERE id=?',(id,)).fetchone()
 if not r:abort(404)
 return send_file(BytesIO(pdf('Carte de lutin honoraire' if kind=='elf' else 'Certificat de sagesse',r['name'],r['photo'])),mimetype='application/pdf',as_attachment=True,download_name=kind+'.pdf',max_age=0)
@app.after_request
def security_headers(response):
 response.headers['X-Content-Type-Options']='nosniff'
 response.headers['X-Frame-Options']='DENY'
 response.headers['Referrer-Policy']='no-referrer'
 if request.path.startswith('/admin') or request.path in ('/livre','/track') or request.path.startswith('/cadeaux') or request.method=='POST':response.headers['Cache-Control']='no-store'
 response.headers['Permissions-Policy']='camera=(), microphone=(), geolocation=()'
 return response

@app.get('/jeux')
def jeux():return page("""<h1>Jeux des lutins</h1><section><h2>Attrape les étoiles</h2><p>Score : <b id="score">0</b></p><div style="height:180px;position:relative;background:#173c38;border-radius:12px"><button id="star" style="position:absolute;left:40%;top:40%" onclick="this.style.left=Math.random()*70+'%';this.style.top=Math.random()*65+'%';document.getElementById('score').textContent=++score">⭐</button></div><script>let score=0;</script></section><a href="/">Accueil</a>""")

@app.route('/communautaire',methods=['GET','POST'])
def community():
 if request.method=='POST' and not session.get('tree_star'):
  with db() as c:c.execute('UPDATE tree SET stars=stars+1 WHERE id=1')
  session['tree_star']=True
  return redirect('/communautaire')
 with db() as c:stars=c.execute('SELECT stars FROM tree WHERE id=1').fetchone()[0]
 return page('<h1>Sapin communautaire</h1><section><div style="font-size:100px;text-align:center">🎄</div><p>{{stars}} étoiles offertes au sapin collectif.</p>{% if not added %}<form method=post><input type=hidden name=csrf value="{{csrf}}"><button>Offrir une étoile ⭐</button></form>{% endif %}<p>Aucun nom ni photo ne sont publiés.</p></section>',stars=stars,added=session.get('tree_star'))

@app.get('/api/tree')
def tree_count():
 with db() as c:n=c.execute('SELECT COUNT(*) FROM letters').fetchone()[0]
 return {'ornaments':n}

@app.get('/presentation')
def presentation():return page("""<div class="story"><span class="eyebrow">NOTRE HISTOIRE</span><h1>Un peu de magie, partout dans le monde.</h1><p>SantaMail est un projet indépendant imaginé pour retrouver le plaisir des lettres de Noël. Chaque courrier fait grandir notre sapin collectif, symbole des rêves partagés.</p><h2>Une aventure pour toute la famille</h2><p>Explore le village, ouvre les surprises du calendrier de l’Avent et joue avec les lutins. Les parents accompagnent les enfants dans la rédaction de leur lettre.</p><h2>Des souvenirs à garder</h2><p>Notre objectif est de préparer une réponse personnalisée et deux cadeaux numériques privés pour Noël.</p><a class="cta" href="/#letter">Écrire une lettre</a></div>""")
@app.get('/faq')
def faq():return page("""<h1>Questions fréquentes</h1><section><details><summary>Comment fonctionne le sapin ?</summary><p>Chaque lettre enregistrée ajoute une boule au compteur collectif, sans publier de prénom ni de photo.</p></details><details><summary>La photo est-elle obligatoire ?</summary><p>Non. Elle sert uniquement à personnaliser les deux cadeaux avec autorisation parentale.</p></details><details><summary>Quand arrive la réponse ?</summary><p>Le service prévoit un envoi le 25 décembre après validation. Le système d’envoi est encore en préparation.</p></details><details><summary>Comment suivre ma lettre ?</summary><p>Conserve le code privé remis après enregistrement et utilise le suivi sur l’accueil.</p></details></section>""")

BOOK_STYLE="""<style>.grimoire{max-width:900px;margin:32px auto;background:#671e29;border:3px solid #c9a45c;border-radius:12px 22px 22px 12px;padding:clamp(10px,3vw,25px);box-shadow:0 20px 60px #0008;perspective:1500px}.bookleaf{background:linear-gradient(90deg,#d8bb86,#fff2d5 8%,#f8e6bf 92%,#d8bb86);color:#4b3023;border:1px solid #b88e4e;min-height:320px;padding:clamp(20px,5vw,55px);border-radius:3px 12px 12px 3px;transform-origin:left center;animation:turn .65s ease-out}.bookleaf h2{font:36px Georgia;text-align:center;color:#742633}.bookleaf p{line-height:1.6}.bookleaf a{color:#742633}.bookleaf input{background:#fff8e9}.bookentry{border-bottom:1px solid #a68b5966;padding:12px 0}.booknav{display:flex;justify-content:space-between;align-items:center;margin-top:24px}@keyframes turn{from{transform:rotateY(-65deg);opacity:.3}to{transform:rotateY(0);opacity:1}}@media(prefers-reduced-motion:reduce){.bookleaf{animation:none}}</style>"""
@app.route('/livre',methods=['GET','POST'])
def public_book():
 result=None
 if request.method=='POST':
  with db() as c:result=c.execute('SELECT name,status FROM letters WHERE id=?',(request.form.get('code',''),)).fetchone()
 return page(BOOK_STYLE+"""<h1>Le Grand Livre des Enfants Sages</h1><div class="grimoire"><div class="bookleaf"><h2>✦ Le registre magique ✦</h2><p>Chaque enfant a sa place dans la magie de Noël. Retrouve ta page personnelle grâce à ton code secret.</p><form method="post"><input type="hidden" name="csrf" value="{{csrf}}"><label>Code privé de ta lettre<input name="code" required maxlength="100" autocomplete="off"></label><button>Ouvrir ma page</button></form>{% if result %}<h2>{{result.name}}</h2><p>Ton courrier est inscrit au Grand Livre du Père Noël !</p><p>Chaque jour est une nouvelle occasion de faire preuve de gentillesse.</p>{% elif searched %}<p>Ce code ne correspond à aucune lettre.</p>{% endif %}</div></div>""",result=result,searched=request.method=='POST')
@app.get('/admin/livre')
def admin_book():
 admin()
 q=request.args.get('q','').strip()[:80]
 n=max(1,request.args.get('p',1,type=int))
 with db() as c:
  total=c.execute('SELECT COUNT(*) FROM letters WHERE instr(lower(name),lower(?))>0',(q,)).fetchone()[0]
  pages=max(1,(total+7)//8)
  n=min(n,pages)
  rows=c.execute('SELECT name,lang,status FROM letters WHERE instr(lower(name),lower(?))>0 ORDER BY name COLLATE NOCASE,id LIMIT 8 OFFSET ?',(q,(n-1)*8)).fetchall()
 return page(BOOK_STYLE+"""<h1>Grand Livre · Administration</h1><div class="grimoire"><div class="bookleaf"><h2>Registre des enfants</h2><form method="get"><label>Rechercher un prénom<input name="q" value="{{q}}" placeholder="Prénom de l’enfant"></label><button>Rechercher</button></form><p>{{total}} inscription(s)</p>{% for r in rows %}<div class="bookentry"><strong>{{r.name}}</strong> · {{r.lang}} · {{r.status}}</div>{% else %}<p>Aucune inscription trouvée.</p>{% endfor %}<div class="booknav">{% if n>1 %}<a href="{{url_for('admin_book',q=q,p=n-1)}}">← Précédente</a>{% else %}<span></span>{% endif %}<span>{{n}} / {{pages}}</span>{% if n<pages %}<a href="{{url_for('admin_book',q=q,p=n+1)}}">Suivante →</a>{% endif %}</div></div></div><a href="/admin">Retour à l’administration</a>""",q=q,n=n,pages=pages,total=total,rows=rows)

@app.get('/village')
def village():
 return page("""<div class="story"><span class="eyebrow">EXPLORE LE PÔLE NORD</span><h1>Le village enchanté</h1><p>Choisis ta prochaine aventure et collectionne les tampons de ton passeport.</p></div><div class="village-grid">{% for path,emoji,title,desc in places %}<a class="village-card" href="{{path}}"><span>{{emoji}}</span><h2>{{title}}</h2><p>{{desc}}</p></a>{% endfor %}</div><style>.village-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:18px}.village-card{background:linear-gradient(145deg,#244c43,#102331);border:1px solid #d6b36a77;padding:24px;border-radius:16px;text-decoration:none;transition:transform .25s}.village-card:hover{transform:translateY(-5px)}.village-card span{font-size:52px}.village-card h2{font:25px Georgia;color:#f5d99a}.village-card p{font-size:14px}</style>""",places=[('/#letter','✉️','La poste','Écris au Père Noël'),('/sapin','🎄','Le grand sapin','Découvre les décorations'),('/atelier','🎁','Atelier des lutins','Prépare les cadeaux'),('/rennes','🦌','Écuries','Nourris les rennes'),('/livre','📖','Le bureau','Ouvre le grand livre'),('/avent','🗓️','Calendrier','Une surprise chaque jour'),('/boule','❄️','Boule à neige','Fais tomber la neige'),('/passeport','🛂','Passeport','Collectionne les tampons'),('/photomaton','📷','Photomaton','Crée un souvenir privé'),('/traineau','🌙','Traîneau','Suis le récit de Noël'),('/jeux','⭐','Jeux','Relève les défis')])
@app.get('/atelier')
def workshop():return page("""<h1>Atelier des lutins</h1><section><h2>Prépare les cadeaux</h2><p id="giftcount">0 cadeau préparé</p><div id="gifts" style="font-size:35px;overflow-wrap:anywhere"></div><button id="makegift">Emballer un cadeau</button></section><script>let n=0;document.getElementById('makegift').onclick=()=>{n++;document.getElementById('giftcount').textContent=n+' cadeaux préparés';if(n<=40)document.getElementById('gifts').append('🎁');if(n===10)localStorage.setItem('santa-badge','Lutin solidaire')}</script><a href="/village">Retour au village</a>""")
@app.get('/rennes')
def reindeer():return page("""<h1>Les écuries enchantées</h1><section><div style="font-size:80px;text-align:center" id="deer">🦌</div><p id="fed">Rudolph attend sa carotte !</p><button id="feed">Donner une carotte</button></section><script>let n=0;document.getElementById('feed').onclick=()=>{n++;document.getElementById('fed').textContent='Carottes offertes : '+n;document.getElementById('deer').animate([{transform:'scale(1)'},{transform:'scale(1.2)'},{transform:'scale(1)'}],400);if(n===5)localStorage.setItem('santa-reindeer','Ami des rennes')}</script><a href="/village">Retour au village</a>""")
@app.get('/boule')
def snowglobe():return page("""<h1>La boule à neige</h1><section><canvas id="globe" style="width:100%;height:330px;background:#102b42;border-radius:50%"></canvas><button id="shake">Secouer la boule</button></section><script src="/static/globe.js" defer></script><a href="/village">Retour au village</a>""")
@app.get('/passeport')
def passport():return page("""<h1>Passeport du Pôle Nord</h1><section><h2>Mes tampons de voyage</h2><div id="stamps"></div><p>Les tampons sont enregistrés uniquement sur cet appareil.</p></section><script>let visits=JSON.parse(localStorage.getItem('santa-visits')||'[]');let labels={'/atelier':'Atelier','/rennes':'Écuries','/boule':'Boule à neige','/livre':'Grand Livre','/avent':'Calendrier','/photomaton':'Photomaton','/jeux':'Jeux','/traineau':'Traîneau','/sapin':'Sapin'};for(let p of Object.keys(labels)){let e=document.createElement('p');e.textContent=(visits.includes(p)?'✓ ':'○ ')+labels[p];document.getElementById('stamps').append(e)}for(let k of ['santa-badge','santa-reindeer']){let v=localStorage.getItem(k);if(v){let e=document.createElement('p');e.textContent='★ '+v;document.getElementById('stamps').append(e)}}</script><a href="/village">Explorer le village</a>""")
@app.get('/photomaton')
def photobooth():return page("""<h1>Photomaton de Noël</h1><section><p>Ta photo reste sur ton appareil et ne nous est pas envoyée.</p><input id="pic" type="file" accept="image/*"><canvas id="portrait" width="600" height="600" style="width:100%;max-width:500px"></canvas><button id="savepic" disabled>Enregistrer mon souvenir</button></section><script>let c=document.getElementById('portrait'),g=c.getContext('2d');document.getElementById('pic').onchange=e=>{let f=e.target.files[0];if(!f)return;let u=URL.createObjectURL(f),im=new Image();im.onload=()=>{g.fillStyle='#742633';g.fillRect(0,0,600,600);let k=Math.min(500/im.width,470/im.height);g.drawImage(im,(600-im.width*k)/2,30+(470-im.height*k)/2,im.width*k,im.height*k);g.strokeStyle='#e6c27b';g.lineWidth=8;g.strokeRect(12,12,576,576);g.fillStyle='#ffe3a0';g.font='30px Georgia';g.textAlign='center';g.fillText('Joyeux Noël · SantaMail',300,550);URL.revokeObjectURL(u);document.getElementById('savepic').disabled=false};im.src=u};document.getElementById('savepic').onclick=()=>{let a=document.createElement('a');a.download='santamail.png';a.href=c.toDataURL();a.click()}</script><a href="/village">Retour au village</a>""")

@app.get('/traineau')
def traineau():
 return page("""<h1>Le voyage du Père Noël</h1><p>Une aventure imaginaire, pas une localisation réelle.</p><div style="background:#102e42;border:1px solid #d6b36a;border-radius:20px;padding:12px"><svg viewBox="0 0 800 400" style="width:100%" role="img" aria-label="Carte du monde stylisée"><g fill="#356c59" stroke="#78a88a" stroke-width="2"><path d="M60 75L150 40 245 65 270 120 220 165 175 155 150 220 110 175 75 140Z"/><path d="M190 210L260 190 300 245 265 340 230 370 205 290Z"/><path d="M350 90L420 55 470 85 450 130 390 150 355 120Z"/><path d="M380 165L465 145 510 210 465 310 420 290 390 230Z"/><path d="M470 75L600 45 735 95 710 160 640 175 610 230 560 180 500 145Z"/><path d="M630 280L715 260 750 310 690 345 635 325Z"/></g><path id="flight" d="M400 30 Q680 40 690 300 Q480 350 450 220 Q260 40 150 130 Q100 300 250 310 Q380 200 400 30" fill="none" stroke="#e6c27b" stroke-dasharray="6 8"/><text font-size="32" x="-16" y="10">🛷<animateMotion dur="24s" repeatCount="indefinite"><mpath href="#flight"/></animateMotion></text></svg></div><section><h2>Le récit du grand voyage</h2><p>Le traîneau se prépare au Pôle Nord. La carte illustre son voyage imaginaire.</p><a href="/village">Retour au village</a></section>""")
@app.get('/admin/statistiques')
def stats():
 admin()
 with db() as c:
  rows=c.execute('SELECT status,COUNT(*) AS n FROM letters GROUP BY status').fetchall()
  langs=c.execute('SELECT lang,COUNT(*) AS n FROM letters GROUP BY lang ORDER BY n DESC').fetchall()
 return page("""<h1>Tableau de bord</h1><section><h2>Courriers</h2>{% for r in rows %}<p>{{r.status}} : <strong>{{r.n}}</strong></p>{% else %}<p>Aucun courrier.</p>{% endfor %}<h2>Langues</h2>{% for r in langs %}<p>{{r.lang}} : {{r.n}}</p>{% endfor %}</section><a href="/admin">Retour aux lettres</a>""",rows=rows,langs=langs)
