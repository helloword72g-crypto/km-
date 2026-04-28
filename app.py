import os, uuid, json, urllib.parse
from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
from werkzeug.utils import secure_filename
from datetime import datetime
import psycopg2
from psycopg2.extras import RealDictCursor

app = Flask(__name__)
CORS(app)

BASE       = os.path.dirname(os.path.abspath(__file__))
UPLOAD_DIR = os.path.join(BASE, 'uploads')
STATIC_DIR = os.path.join(BASE, 'static')
os.makedirs(os.path.join(UPLOAD_DIR,'images'), exist_ok=True)
os.makedirs(os.path.join(UPLOAD_DIR,'videos'), exist_ok=True)
app.config['MAX_CONTENT_LENGTH'] = 150 * 1024 * 1024
DATABASE_URL = os.environ.get('DATABASE_URL','')

# ── SIMPLE ADMIN AUTH ─────────────────────────────────────────────────────────
import time as _time
_login_attempts = {}  # ip -> [timestamp, count]

def check_admin_token():
    """Returns True if request has valid admin token header."""
    token = request.headers.get('X-Admin-Token','') or request.args.get('admin_token','')
    expected = get_setting('admin_password') or 'admin123'
    return token == expected

def require_admin(fn):
    """Decorator: block unless X-Admin-Token header matches admin password."""
    from functools import wraps
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not check_admin_token():
            return jsonify({'success':False,'error':'Unauthorized'}), 401
        return fn(*args, **kwargs)
    return wrapper

def get_db():
    if DATABASE_URL:
        url = urllib.parse.urlparse(DATABASE_URL)
        return psycopg2.connect(
            host=url.hostname, port=url.port or 5432,
            database=url.path[1:], user=url.username, password=url.password,
            sslmode='require')
    import sqlite3
    conn = sqlite3.connect(os.path.join(BASE,'gamevault.db'), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn

def is_pg():
    return bool(DATABASE_URL)

def fetchone(conn, sql, params=()):
    if is_pg():
        cur = conn.cursor(cursor_factory=RealDictCursor)
    else:
        cur = conn.cursor()
    cur.execute(sql, params)
    row = cur.fetchone()
    cur.close()
    return dict(row) if row else None

def fetchall(conn, sql, params=()):
    if is_pg():
        cur = conn.cursor(cursor_factory=RealDictCursor)
    else:
        cur = conn.cursor()
    cur.execute(sql, params)
    rows = cur.fetchall()
    cur.close()
    return [dict(r) for r in rows]


def init_db():
    conn = get_db()
    cur = conn.cursor()
    pg = is_pg()
    ph = '%s' if pg else '?'

    if pg:
        cur.execute("""CREATE TABLE IF NOT EXISTS products (
            id SERIAL PRIMARY KEY, game TEXT NOT NULL DEFAULT 'freefire',
            type TEXT NOT NULL DEFAULT 'id', title TEXT NOT NULL,
            price INTEGER DEFAULT 0, original_price INTEGER DEFAULT 0,
            level TEXT DEFAULT '', rank TEXT DEFAULT '', skins TEXT DEFAULT '',
            elite_pass BOOLEAN DEFAULT FALSE, seller TEXT DEFAULT '',
            seller_rating TEXT DEFAULT '4.5', views INTEGER DEFAULT 0,
            badge TEXT DEFAULT '', images TEXT DEFAULT '[]',
            video_url TEXT DEFAULT '', telegram_video TEXT DEFAULT '', youtube_url TEXT DEFAULT '',
            tags TEXT DEFAULT '', description TEXT DEFAULT '',
            status TEXT DEFAULT 'active', featured BOOLEAN DEFAULT FALSE,
            server TEXT DEFAULT '', uid TEXT DEFAULT '',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP)""")
    else:
        cur.execute("""CREATE TABLE IF NOT EXISTS products (
            id INTEGER PRIMARY KEY AUTOINCREMENT, game TEXT NOT NULL DEFAULT 'freefire',
            type TEXT NOT NULL DEFAULT 'id', title TEXT NOT NULL,
            price INTEGER DEFAULT 0, original_price INTEGER DEFAULT 0,
            level TEXT DEFAULT '', rank TEXT DEFAULT '', skins TEXT DEFAULT '',
            elite_pass INTEGER DEFAULT 0, seller TEXT DEFAULT '',
            seller_rating TEXT DEFAULT '4.5', views INTEGER DEFAULT 0,
            badge TEXT DEFAULT '', images TEXT DEFAULT '[]',
            video_url TEXT DEFAULT '', telegram_video TEXT DEFAULT '', youtube_url TEXT DEFAULT '',
            tags TEXT DEFAULT '', description TEXT DEFAULT '',
            status TEXT DEFAULT 'active', featured INTEGER DEFAULT 0,
            server TEXT DEFAULT '', uid TEXT DEFAULT '',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP)""")

    if pg:
        cur.execute("""CREATE TABLE IF NOT EXISTS orders (
            id SERIAL PRIMARY KEY, order_number TEXT UNIQUE NOT NULL,
            product_id INTEGER DEFAULT 0, product_title TEXT DEFAULT '',
            product_price INTEGER DEFAULT 0, buyer_name TEXT DEFAULT '',
            buyer_mobile TEXT DEFAULT '', buyer_email TEXT DEFAULT '',
            buyer_uid TEXT DEFAULT '', payment_method TEXT DEFAULT 'upi',
            utr_number TEXT DEFAULT '', payment_status TEXT DEFAULT 'pending',
            order_status TEXT DEFAULT 'pending', admin_note TEXT DEFAULT '',
            id_proof_url TEXT DEFAULT '', video_proof_url TEXT DEFAULT '',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT DEFAULT CURRENT_TIMESTAMP)""")
    else:
        cur.execute("""CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT, order_number TEXT UNIQUE NOT NULL,
            product_id INTEGER DEFAULT 0, product_title TEXT DEFAULT '',
            product_price INTEGER DEFAULT 0, buyer_name TEXT DEFAULT '',
            buyer_mobile TEXT DEFAULT '', buyer_email TEXT DEFAULT '',
            buyer_uid TEXT DEFAULT '', payment_method TEXT DEFAULT 'upi',
            utr_number TEXT DEFAULT '', payment_status TEXT DEFAULT 'pending',
            order_status TEXT DEFAULT 'pending', admin_note TEXT DEFAULT '',
            id_proof_url TEXT DEFAULT '', video_proof_url TEXT DEFAULT '',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT DEFAULT CURRENT_TIMESTAMP)""")

    cur.execute("""CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT DEFAULT '')""")

    conn.commit()

    # Migration: add youtube_url in separate connection so it never aborts main init
    try:
        mconn = get_db(); mcur = mconn.cursor()
        mcur.execute("ALTER TABLE products ADD COLUMN youtube_url TEXT DEFAULT ''")
        mconn.commit(); mcur.close(); mconn.close()
    except: pass

    conn = get_db(); cur = conn.cursor()
    pg = is_pg(); ph = '%s' if pg else '?'
    defaults = {'site_name':'GameVault Pro','ticker':'New accounts daily | Escrow Protected | Fast Delivery',
        'hero_subtitle':"India's #1 marketplace for FF MAX & BGMI",'footer_tagline':'Trusted by 12,000+ gamers',
        'telegram_support':'','whatsapp':'','upi_id':'','upi_name':'','usdt_wallet':'','admin_password':'admin123'}
    for k,v in defaults.items():
        if pg: cur.execute('INSERT INTO settings(key,value) VALUES(%s,%s) ON CONFLICT(key) DO NOTHING',(k,v))
        else:  cur.execute('INSERT OR IGNORE INTO settings(key,value) VALUES(?,?)',(k,v))

    cur.execute('SELECT COUNT(*) FROM products')
    if cur.fetchone()[0] == 0:
        seeds = [
            ('freefire','id','Elite FF MAX - Diamond III + 84 Skins',1499,2200,'72','Diamond III','84',True,'xRaider99','4.8',312,'HOT','[]','','','Elite Pass,Diamond,84 Skins','Full account with 84 rare skins, Diamond III rank.','active',True,'India','123456789'),
            ('freefire','id','Heroic FF MAX - Skyler + Chrono Max',2999,4500,'80','Heroic','130',True,'NeonBlazer','4.9',541,'FEATURED','[]','','','Heroic,Chrono,Skyler','Max level with Chrono & Skyler fully upgraded.','active',True,'India','987654321'),
            ('bgmi','id','BGMI Conqueror - M416 Glacier Permanent',3499,5000,'65','Conqueror','60',False,'ProSniperIN','4.7',290,'RARE','[]','','','Conqueror,M416 Glacier,RP','Season conqueror, M416 Glacier permanent.','active',True,'India','456789123'),
            ('bgmi','id','BGMI Ace Master - Dual Pan Permanent',1899,2800,'58','Ace','42',True,'ShadowGrip','4.5',178,'','[]','','','Ace,Dual Pan,BGS','Ace rank, Dual Pan permanent, 42 gun skins.','active',False,'India',''),
            ('freefire','file','FF MAX OB47 High FPS Config',199,399,'','','',False,'ConfigKing','4.6',820,'NEW','[]','','','Config,OB47,High FPS','Latest OB47 config for 90Hz on low-end phones.','active',False,'',''),
            ('bgmi','file','BGMI No Recoil Sensitivity Pack',149,299,'','','',False,'SenseiPro','4.4',1240,'TRENDING','[]','','','Sensitivity,No Recoil,Gyro','Best sensitivity config for zero recoil.','active',False,'',''),
        ]
        sql = ('INSERT INTO products(game,type,title,price,original_price,level,rank,skins,elite_pass,seller,seller_rating,views,badge,images,video_url,telegram_video,tags,description,status,featured,server,uid) VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)' if pg else
               'INSERT INTO products(game,type,title,price,original_price,level,rank,skins,elite_pass,seller,seller_rating,views,badge,images,video_url,telegram_video,tags,description,status,featured,server,uid) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)')
        for s in seeds: cur.execute(sql, s)
    conn.commit(); cur.close(); conn.close()

def row_to_product(row):
    d = dict(row)
    try:    d['images'] = json.loads(d.get('images','[]') or '[]')
    except: d['images'] = []
    d['price']         = int(d.get('price',0) or 0)
    d['originalPrice'] = int(d.pop('original_price',0) or 0)
    d['elitePass']     = bool(d.pop('elite_pass',False))
    d['featured']      = bool(d.get('featured',False))
    d['views']         = int(d.get('views',0) or 0)
    d['sellerRating']  = d.pop('seller_rating','4.5')
    d['videoUrl']      = d.pop('video_url','')
    d['telegramVideo'] = d.pop('telegram_video','')
    d['youtubeUrl']    = d.pop('youtube_url','')
    d.pop('created_at',None)
    return d

def row_to_order(row):
    d = dict(row)
    d['orderNumber']   = d.pop('order_number','')
    d['productId']     = d.pop('product_id',0)
    d['productTitle']  = d.pop('product_title','')
    d['productPrice']  = d.pop('product_price',0)
    d['buyerName']     = d.pop('buyer_name','')
    d['buyerMobile']   = d.pop('buyer_mobile','')
    d['buyerEmail']    = d.pop('buyer_email','')
    d['buyerUid']      = d.pop('buyer_uid','')
    d['paymentMethod'] = d.pop('payment_method','upi')
    d['utrNumber']     = d.pop('utr_number','')
    d['paymentStatus'] = d.pop('payment_status','pending')
    d['orderStatus']   = d.pop('order_status','pending')
    d['adminNote']     = d.pop('admin_note','')
    d['idProofUrl']    = d.pop('id_proof_url','')
    d['videoProofUrl'] = d.pop('video_proof_url','')
    d['createdAt']     = d.pop('created_at','')
    d['updatedAt']     = d.pop('updated_at','')
    return d

def get_all_settings():
    conn = get_db()
    rows = fetchall(conn, 'SELECT key,value FROM settings')
    conn.close()
    return {r['key']:r['value'] for r in rows}

def get_setting(key):
    conn = get_db()
    ph = '%s' if is_pg() else '?'
    row = fetchone(conn, f'SELECT value FROM settings WHERE key={ph}', (key,))
    conn.close()
    return row['value'] if row else ''

# ── PRODUCTS API ──────────────────────────────────────────────────────────────
@app.route('/api/products', methods=['GET'])
def get_products():
    conn = get_db()
    ph = '%s' if is_pg() else '?'
    status = request.args.get('status','active')
    game   = request.args.get('game')
    ptype  = request.args.get('type')
    q      = request.args.get('q','').lower()
    sql = 'SELECT * FROM products WHERE 1=1'; params = []
    if status != 'all': sql += f' AND status={ph}'; params.append(status)
    if game:   sql += f' AND game={ph}';   params.append(game)
    if ptype:  sql += f' AND type={ph}';   params.append(ptype)
    if q:      sql += f' AND LOWER(title) LIKE {ph}'; params.append(f'%{q}%')
    sql += ' ORDER BY featured DESC, id DESC'
    rows = fetchall(conn, sql, params); conn.close()
    return jsonify({'success':True,'products':[row_to_product(r) for r in rows],'total':len(rows)})

@app.route('/api/products/<int:pid>', methods=['GET'])
def get_product(pid):
    conn = get_db()
    ph = '%s' if is_pg() else '?'
    row = fetchone(conn, f'SELECT * FROM products WHERE id={ph}', (pid,))
    conn.close()
    if not row: return jsonify({'success':False,'error':'Not found'}), 404
    conn2 = get_db(); cur2 = conn2.cursor()
    cur2.execute(f'UPDATE products SET views=views+1 WHERE id={ph}', (pid,))
    conn2.commit(); cur2.close(); conn2.close()
    return jsonify({'success':True,'product':row_to_product(row)})

@app.route('/api/products', methods=['POST'])
@require_admin
def create_product():
    d = request.get_json()
    if not d: return jsonify({'success':False,'error':'No data'}), 400
    conn = get_db(); cur = conn.cursor()
    ph = '%s' if is_pg() else '?'
    imgs = json.dumps(d.get('images',[]))
    cols = 'game,type,title,price,original_price,level,rank,skins,elite_pass,seller,seller_rating,views,badge,images,video_url,telegram_video,youtube_url,tags,description,status,featured,server,uid'
    vals = ','.join([ph]*23)
    cur.execute(f'INSERT INTO products({cols}) VALUES({vals})',
        (d.get('game','freefire'),d.get('type','id'),d.get('title',''),
         int(d.get('price',0)),int(d.get('originalPrice',0) or d.get('price',0)),
         d.get('level',''),d.get('rank',''),d.get('skins',''),
         bool(d.get('elitePass',False)),d.get('seller',''),d.get('sellerRating','4.5'),
         int(d.get('views',0)),d.get('badge',''),imgs,
         d.get('videoUrl',''),d.get('telegramVideo',''),d.get('youtubeUrl',''),
         d.get('tags',''),d.get('description',''),
         d.get('status','active'),bool(d.get('featured',False)),
         d.get('server',''),d.get('uid','')))
    conn.commit(); cur.close()
    row = fetchone(conn, 'SELECT * FROM products ORDER BY id DESC LIMIT 1')
    conn.close()
    return jsonify({'success':True,'product':row_to_product(row)}), 201

@app.route('/api/products/<int:pid>', methods=['PUT'])
@require_admin
def update_product(pid):
    d = request.get_json()
    if not d: return jsonify({'success':False,'error':'No data'}), 400
    conn = get_db(); cur = conn.cursor()
    ph = '%s' if is_pg() else '?'
    imgs = json.dumps(d.get('images',[]))
    cur.execute(f"""UPDATE products SET game={ph},type={ph},title={ph},price={ph},original_price={ph},
        level={ph},rank={ph},skins={ph},elite_pass={ph},seller={ph},seller_rating={ph},
        views={ph},badge={ph},images={ph},video_url={ph},telegram_video={ph},youtube_url={ph},
        tags={ph},description={ph},status={ph},featured={ph},server={ph},uid={ph}
        WHERE id={ph}""",
        (d.get('game'),d.get('type'),d.get('title'),
         int(d.get('price',0)),int(d.get('originalPrice',0) or d.get('price',0)),
         d.get('level',''),d.get('rank',''),d.get('skins',''),
         bool(d.get('elitePass',False)),d.get('seller',''),d.get('sellerRating','4.5'),
         int(d.get('views',0)),d.get('badge',''),imgs,
         d.get('videoUrl',''),d.get('telegramVideo',''),d.get('youtubeUrl',''),
         d.get('tags',''),d.get('description',''),
         d.get('status','active'),bool(d.get('featured',False)),
         d.get('server',''),d.get('uid',''),pid))
    conn.commit(); cur.close()
    row = fetchone(conn, f'SELECT * FROM products WHERE id={ph}', (pid,))
    conn.close()
    if not row: return jsonify({'success':False,'error':'Not found'}), 404
    return jsonify({'success':True,'product':row_to_product(row)})

@app.route('/api/products/<int:pid>', methods=['DELETE'])
@require_admin
def delete_product(pid):
    conn = get_db(); cur = conn.cursor()
    ph = '%s' if is_pg() else '?'
    cur.execute(f'DELETE FROM products WHERE id={ph}', (pid,))
    conn.commit(); cur.close(); conn.close()
    return jsonify({'success':True})

# ── ORDERS API ────────────────────────────────────────────────────────────────
@app.route('/api/orders', methods=['POST'])
def create_order():
    d = request.get_json()
    if not d: return jsonify({'success':False,'error':'No data sent'}), 400
    conn = get_db(); cur = conn.cursor()
    ph = '%s' if is_pg() else '?'
    order_number = 'GV' + datetime.now().strftime('%Y%m%d%H%M%S') + uuid.uuid4().hex[:4].upper()
    now = datetime.now().isoformat()
    try:
        cur.execute(f"""INSERT INTO orders(order_number,product_id,product_title,product_price,
            buyer_name,buyer_mobile,buyer_email,buyer_uid,payment_method,
            id_proof_url,video_proof_url,payment_status,order_status,created_at,updated_at)
            VALUES({ph},{ph},{ph},{ph},{ph},{ph},{ph},{ph},{ph},{ph},{ph},'pending','pending',{ph},{ph})""",
            (order_number,
             d.get('productId',0),d.get('productTitle',''),int(d.get('productPrice',0)),
             d.get('buyerName',''),d.get('buyerMobile',''),d.get('buyerEmail',''),
             d.get('buyerUid',''),d.get('paymentMethod','upi'),
             d.get('idProofUrl',''),d.get('videoProofUrl',''),
             now, now))
        conn.commit()
    except Exception as e:
        try: conn.rollback()
        except: pass
        cur.close(); conn.close()
        return jsonify({'success':False,'error':str(e)}), 500
    cur.close()
    row = fetchone(conn, f'SELECT * FROM orders WHERE order_number={ph}', (order_number,))
    conn.close()
    if not row: return jsonify({'success':False,'error':'Order not saved'}), 500
    return jsonify({'success':True,'order':row_to_order(row),'orderNumber':order_number}), 201

@app.route('/api/orders/<order_number>/utr', methods=['PUT'])
def submit_utr(order_number):
    d = request.get_json()
    if not d: return jsonify({'success':False,'error':'No data'}), 400
    conn = get_db(); cur = conn.cursor()
    ph = '%s' if is_pg() else '?'
    now = datetime.now().isoformat()
    cur.execute(f"""UPDATE orders SET utr_number={ph},payment_status='submitted',
        order_status='pending',updated_at={ph} WHERE order_number={ph}""",
        (d.get('utrNumber',''), now, order_number))
    conn.commit(); cur.close()
    row = fetchone(conn, f'SELECT * FROM orders WHERE order_number={ph}', (order_number,))
    conn.close()
    if not row: return jsonify({'success':False,'error':'Order not found'}), 404
    return jsonify({'success':True,'order':row_to_order(row)})

@app.route('/api/orders/user/<buyer_uid>', methods=['GET'])
def get_orders_by_uid(buyer_uid):
    conn = get_db()
    ph = '%s' if is_pg() else '?'
    rows = fetchall(conn, f'SELECT * FROM orders WHERE buyer_uid={ph} ORDER BY id DESC', (buyer_uid,))
    conn.close()
    return jsonify({'success':True,'orders':[row_to_order(r) for r in rows]})

@app.route('/api/orders/user-email/<buyer_email>', methods=['GET'])
def get_orders_by_email(buyer_email):
    conn = get_db()
    ph = '%s' if is_pg() else '?'
    rows = fetchall(conn, f'SELECT * FROM orders WHERE buyer_email={ph} ORDER BY id DESC', (buyer_email,))
    conn.close()
    return jsonify({'success':True,'orders':[row_to_order(r) for r in rows]})

@app.route('/api/orders/<order_number>', methods=['GET'])
def get_order(order_number):
    conn = get_db()
    ph = '%s' if is_pg() else '?'
    row = fetchone(conn, f'SELECT * FROM orders WHERE order_number={ph}', (order_number,))
    conn.close()
    if not row: return jsonify({'success':False,'error':'Order not found'}), 404
    return jsonify({'success':True,'order':row_to_order(row)})

@app.route('/api/orders/mobile/<buyer_mobile>', methods=['GET'])
def get_orders_by_mobile(buyer_mobile):
    conn = get_db()
    ph = '%s' if is_pg() else '?'
    rows = fetchall(conn, f'SELECT * FROM orders WHERE buyer_mobile={ph} ORDER BY id DESC', (buyer_mobile,))
    conn.close()
    return jsonify({'success':True,'orders':[row_to_order(r) for r in rows]})

@app.route('/api/admin/orders', methods=['GET'])
@require_admin
def admin_orders():
    conn = get_db()
    ph = '%s' if is_pg() else '?'
    status = request.args.get('status','all')
    search = request.args.get('q','')
    sql = 'SELECT * FROM orders WHERE 1=1'; params = []
    if status == 'utr_submitted':
        sql += f" AND payment_status='submitted' AND order_status='pending'"
    elif status != 'all':
        sql += f' AND order_status={ph}'; params.append(status)
    if search:
        sql += f' AND (order_number LIKE {ph} OR buyer_name LIKE {ph} OR product_title LIKE {ph} OR buyer_mobile LIKE {ph})'
        params += [f'%{search}%']*4
    sql += ' ORDER BY id DESC'
    rows = fetchall(conn, sql, params); conn.close()
    return jsonify({'success':True,'orders':[row_to_order(r) for r in rows]})

@app.route('/api/admin/orders/<int:oid>', methods=['PUT'])
@require_admin
def update_order(oid):
    d = request.get_json()
    if not d: return jsonify({'success':False,'error':'No data'}), 400
    conn = get_db(); cur = conn.cursor()
    ph = '%s' if is_pg() else '?'
    now = datetime.now().isoformat()
    cur.execute(f"""UPDATE orders SET order_status={ph},payment_status={ph},
        admin_note={ph},updated_at={ph} WHERE id={ph}""",
        (d.get('orderStatus','pending'),d.get('paymentStatus','pending'),
         d.get('adminNote',''),now,oid))
    conn.commit(); cur.close()
    row = fetchone(conn, f'SELECT * FROM orders WHERE id={ph}', (oid,))
    conn.close()
    if not row: return jsonify({'success':False,'error':'Not found'}), 404
    return jsonify({'success':True,'order':row_to_order(row)})

# ── STATS ─────────────────────────────────────────────────────────────────────
@app.route('/api/stats')
def get_stats():
    conn = get_db(); cur = conn.cursor()
    ph = '%s' if is_pg() else '?'
    def cnt(sql, p=()):
        cur.execute(sql,p); return cur.fetchone()[0]
    t  = cnt('SELECT COUNT(*) FROM products')
    a  = cnt(f'SELECT COUNT(*) FROM products WHERE status={ph}',('active',))
    ft = cnt(f'SELECT COUNT(*) FROM products WHERE featured={ph}',(True if is_pg() else 1,))
    ff = cnt(f'SELECT COUNT(*) FROM products WHERE game={ph}',('freefire',))
    bg = cnt(f'SELECT COUNT(*) FROM products WHERE game={ph}',('bgmi',))
    ot = cnt('SELECT COUNT(*) FROM orders')
    od = cnt(f'SELECT COUNT(*) FROM orders WHERE order_status={ph}',('delivered',))
    op = cnt(f"SELECT COUNT(*) FROM orders WHERE payment_status='submitted' AND order_status='pending'")
    cur.close(); conn.close()
    return jsonify({'success':True,'stats':{'total':t,'active':a,'featured':ft,'freefire':ff,'bgmi':bg,'totalOrders':ot,'delivered':od,'pendingPayment':op}})

# ── UPLOADS ───────────────────────────────────────────────────────────────────
@app.route('/api/upload/image', methods=['POST'])
def upload_image():
    if 'file' not in request.files: return jsonify({'success':False,'error':'No file'}), 400
    f = request.files['file']
    if not f.filename or '.' not in f.filename: return jsonify({'success':False,'error':'No filename'}), 400
    ext = f.filename.rsplit('.',1)[1].lower()
    if ext not in {'png','jpg','jpeg','gif','webp'}: return jsonify({'success':False,'error':'Invalid type'}), 400
    fn = f'{uuid.uuid4().hex}.{ext}'
    f.save(os.path.join(UPLOAD_DIR,'images',fn))
    return jsonify({'success':True,'url':f'{request.host_url.rstrip("/")}/uploads/images/{fn}'})

@app.route('/api/upload/video', methods=['POST'])
def upload_video():
    if 'file' not in request.files: return jsonify({'success':False,'error':'No file'}), 400
    f = request.files['file']
    if not f.filename or '.' not in f.filename: return jsonify({'success':False,'error':'No filename'}), 400
    ext = f.filename.rsplit('.',1)[1].lower()
    if ext not in {'mp4','mov','avi','mkv','webm'}: return jsonify({'success':False,'error':'Invalid type'}), 400
    fn = f'{uuid.uuid4().hex}.{ext}'
    f.save(os.path.join(UPLOAD_DIR,'videos',fn))
    return jsonify({'success':True,'url':f'{request.host_url.rstrip("/")}/uploads/videos/{fn}'})

@app.route('/api/upload/delete', methods=['POST'])
@require_admin
def delete_upload():
    d = request.get_json()
    if d:
        fn = secure_filename(d.get('filename',''))
        folder = d.get('folder','images')
        if fn:
            fp = os.path.join(UPLOAD_DIR,folder,fn)
            if os.path.exists(fp): os.remove(fp)
    return jsonify({'success':True})

@app.route('/uploads/<path:filename>')
def serve_upload(filename):
    return send_from_directory(UPLOAD_DIR, filename)

# ── SETTINGS ──────────────────────────────────────────────────────────────────
@app.route('/api/settings', methods=['GET'])
def api_get_settings():
    s = get_all_settings(); s.pop('admin_password',None)
    return jsonify({'success':True,'settings':s})

@app.route('/api/settings', methods=['PUT'])
@require_admin
def api_update_settings():
    d = request.get_json()
    if not d: return jsonify({'success':False,'error':'No data'}), 400
    conn = get_db(); cur = conn.cursor()
    for k,v in d.items():
        if is_pg(): cur.execute('INSERT INTO settings(key,value) VALUES(%s,%s) ON CONFLICT(key) DO UPDATE SET value=%s',(k,v,v))
        else:       cur.execute('INSERT OR REPLACE INTO settings(key,value) VALUES(?,?)',(k,v))
    conn.commit(); cur.close(); conn.close()
    return jsonify({'success':True})

@app.route('/api/admin/login', methods=['POST'])
def admin_login():
    d = request.get_json()
    if not d: return jsonify({'success':False,'error':'No data'}), 400
    ip = request.remote_addr or 'unknown'
    now = _time.time()
    attempts = _login_attempts.get(ip, [])
    # Clear old attempts (older than 15 minutes)
    attempts = [t for t in attempts if now - t < 900]
    if len(attempts) >= 10:
        return jsonify({'success':False,'error':'Too many attempts. 15 min baad try karo.'}), 429
    pw = get_setting('admin_password') or 'admin123'
    is_default = (pw == 'admin123')
    if d.get('password') == pw:
        _login_attempts[ip] = []  # reset on success
        return jsonify({'success':True,'defaultPassword':is_default})
    attempts.append(now)
    _login_attempts[ip] = attempts
    remaining = 10 - len(attempts)
    return jsonify({'success':False,'error':f'Wrong password. {remaining} attempts bache hain.'}), 401

@app.route('/health')
def health():
    return jsonify({'status':'ok','db':'postgres' if is_pg() else 'sqlite'})

@app.route('/admin')
@app.route('/admin/')
def serve_admin(): return send_from_directory(STATIC_DIR,'admin.html')

@app.route('/', defaults={'path':''})
@app.route('/<path:path>')
def serve_client(path):
    if path.startswith(('api/','uploads/','health')): return jsonify({'error':'not found'}),404
    fp = os.path.join(STATIC_DIR, path)
    if path and os.path.isfile(fp): return send_from_directory(STATIC_DIR, path)
    return send_from_directory(STATIC_DIR,'index.html')

try: init_db(); print('DB OK')
except Exception as e: print('DB init error:',e)

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=int(os.environ.get('PORT',5000)), debug=False)
