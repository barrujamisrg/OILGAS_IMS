import os
import csv
import io
from datetime import datetime, timezone
from functools import wraps

from flask import (
    Flask, render_template, request, redirect, url_for,
    flash, session, jsonify, make_response
)
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash

# ---------------------------------------------------------------------------
# App & DB setup
# ---------------------------------------------------------------------------
app = Flask(__name__)
app.config['SECRET_KEY'] = os.environ.get('OILGAS_IMS_SECRET', 'oilgas-ims-secret-2024')
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///inventory.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)


# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------
class User(db.Model):
    __tablename__ = 'users'
    id       = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)
    role     = db.Column(db.String(20), nullable=False, default='operator')  # 'admin' | 'operator'
    name     = db.Column(db.String(120), nullable=False)


class Item(db.Model):
    __tablename__ = 'items'
    id              = db.Column(db.Integer, primary_key=True)
    sku             = db.Column(db.String(60), unique=True, nullable=False)
    name            = db.Column(db.String(200), nullable=False)
    category        = db.Column(db.String(60), nullable=False)   # Transmitter / Valve / PSV / Piping / Fitting / Other
    brand           = db.Column(db.String(100), nullable=False)
    model_number    = db.Column(db.String(120), nullable=False)
    spec_rating     = db.Column(db.String(120))   # e.g. 0–100 bar, ANSI 150#
    spec_material   = db.Column(db.String(120))   # e.g. SS316, Carbon Steel
    spec_connection = db.Column(db.String(120))   # e.g. 1/2" NPT, DN25 Flanged
    rack_location   = db.Column(db.String(60))
    min_stock       = db.Column(db.Integer, nullable=False, default=1)
    current_stock   = db.Column(db.Integer, nullable=False, default=0)
    unit_price      = db.Column(db.Float, nullable=False, default=0.0)
    created_at      = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))

    mutations = db.relationship('StockMutation', backref='item', lazy=True,
                                cascade='all, delete-orphan')


class StockMutation(db.Model):
    __tablename__ = 'stock_mutations'
    id            = db.Column(db.Integer, primary_key=True)
    item_id       = db.Column(db.Integer, db.ForeignKey('items.id'), nullable=False)
    mutation_type = db.Column(db.String(10), nullable=False)  # 'IN' | 'OUT'
    quantity      = db.Column(db.Integer, nullable=False)
    timestamp     = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    reference_no  = db.Column(db.String(100))   # PO Number / Surat Jalan
    notes         = db.Column(db.Text)
    user_id       = db.Column(db.Integer, db.ForeignKey('users.id'))
    user          = db.relationship('User', backref='mutations')


# ---------------------------------------------------------------------------
# Auth helpers
# ---------------------------------------------------------------------------
def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'user_id' not in session:
            flash('Silakan login terlebih dahulu.', 'warning')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated


def admin_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'user_id' not in session:
            flash('Silakan login terlebih dahulu.', 'warning')
            return redirect(url_for('login'))
        if session.get('role') != 'admin':
            flash('Akses ditolak. Fitur ini hanya untuk Admin.', 'danger')
            return redirect(url_for('dashboard'))
        return f(*args, **kwargs)
    return decorated


# ---------------------------------------------------------------------------
# Seed data (MEGA MODEL GENERATOR v2: Murni Kombinasi Merek, Tipe, & Ukuran)
# ---------------------------------------------------------------------------
def seed_data():
    # 1. Seeding Data Pengguna (Users)
    if not User.query.first():
        db.session.add_all([
            User(username='admin', password=generate_password_hash('admin123'),
                 role='admin',    name='Budi Santoso'),
            User(username='operator', password=generate_password_hash('op123'),
                 role='operator', name='Sari Dewi'),
        ])
        db.session.commit()

    # 2. Seeding Kombinasi Multi-Kategori, Merek, Tipe & Model (> 5.500 Data Unik)
    if not Item.query.first():
        print("🔄 Memulai generator otomatis tanpa matriks sertifikat & transmisi...")
        
        # Daftar Rumpun Seri Model Utama dari total kombinasi merek industri Anda
        brand_matrix = [
            # Kategori: Transmitter
            {"brand": "Rosemount", "category": "Transmitter", "name_tmpl": "Pressure Transmitter 3051S Series", "model_tmpl": "3051S-TG"},
            {"brand": "Rosemount", "category": "Transmitter", "name_tmpl": "Differential Pressure Transmitter 3051CD", "model_tmpl": "3051CD-DP"},
            {"brand": "Yokogawa", "category": "Transmitter", "name_tmpl": "Digital Pressure Transmitter EJX Premium", "model_tmpl": "EJX110A-FMS"},
            {"brand": "Honeywell", "category": "Transmitter", "name_tmpl": "Smartline Gauge Pressure Transmitter", "model_tmpl": "STG840-E1G"},
            {"brand": "Foxboro", "category": "Transmitter", "name_tmpl": "Intelligent Gauge Transmitter Unit", "model_tmpl": "IGP10S-T22"},
            {"brand": "Endress+Hauser", "category": "Transmitter", "name_tmpl": "Proline Promass Coriolis Mass Flowmeter", "model_tmpl": "83F50-AA5"},
            {"brand": "KROHNE", "category": "Transmitter", "name_tmpl": "Optiflux Electromagnetic Flow Sensor", "model_tmpl": "OPTIFLUX-4300C"},
            {"brand": "Vega", "category": "Transmitter", "name_tmpl": "VegaPuls Non-Contact Radar Level Gauge", "model_tmpl": "PS6X-B1"},
            
            # Kategori: Valve
            {"brand": "Fisher", "category": "Valve", "name_tmpl": "Fisher easy-e Globe Control Valve", "model_tmpl": "ED-GLOBE-ANSI"},
            {"brand": "Baker Hughes", "category": "Valve", "name_tmpl": "Masoneilan Camflex Rotary Globe Valve", "model_tmpl": "35002-SERIES"},
            {"brand": "Kimray", "category": "Valve", "name_tmpl": "Kimray High Pressure Control Valve Motor", "model_tmpl": "KIMRAY-HP-STEM"},
            {"brand": "Kimray", "category": "Valve", "name_tmpl": "Kimray Mechanical Float Control Valve", "model_tmpl": "KIMRAY-CFT-GEN"},
            {"brand": "ASCO", "category": "Valve", "name_tmpl": "ASCO General Service Solenoid Valve 2/2 NC", "model_tmpl": "8210G002-24V"},
            {"brand": "ASCO", "category": "Valve", "name_tmpl": "ASCO High Pressure Solenoid Valve Brass", "model_tmpl": "SCE238C-HB"},
            {"brand": "Kitz", "category": "Valve", "name_tmpl": "Kitz Cast Steel Gate Valve Class 150", "model_tmpl": "150SCLS-WCB"},
            {"brand": "Kitz", "category": "Valve", "name_tmpl": "Kitz Stainless Steel Ball Valve 10K", "model_tmpl": "10UTB-SS316"},
            {"brand": "Arita", "category": "Valve", "name_tmpl": "Arita Wafer Style Butterfly Valve PN16", "model_tmpl": "BF-WAFER-CI"},
            {"brand": "Arita", "category": "Valve", "name_tmpl": "Arita Cast Iron Globe Valve Flanged", "model_tmpl": "ARITA-GLV-CI"},
            
            # Kategori: PSV
            {"brand": "Leser", "category": "PSV", "name_tmpl": "Leser Flanged Safety Relief Valve (PSV)", "model_tmpl": "TYPE-441-ASME"},
            {"brand": "Crosby", "category": "PSV", "name_tmpl": "Crosby Style Direct Spring Safety Valve", "model_tmpl": "STYLE-JO-E"},
            
            # Kategori: Fitting
            {"brand": "Swagelok", "category": "Fitting", "name_tmpl": "Swagelok Male Connector Compression Fit", "model_tmpl": "SS-810-1-NPT"},
            {"brand": "Swagelok", "category": "Fitting", "name_tmpl": "Swagelok Union Elbow Twin Ferrule", "model_tmpl": "SS-600-9-ELB"},
            {"brand": "Hylok", "category": "Fitting", "name_tmpl": "Hylok Straight Tube Union Fitting", "model_tmpl": "H-SU-SS-SWAG"},
            {"brand": "Hylok", "category": "Fitting", "name_tmpl": "Hylok Female Pipe Adapter Threaded", "model_tmpl": "H-MFA-SS-NPT"},
            {"brand": "Parker Hannifin", "category": "Fitting", "name_tmpl": "Parker A-LOK Double Ferrule Tube Union", "model_tmpl": "8RU8-ALOK-SS"},
            {"brand": "Oliver Valves", "category": "Fitting", "name_tmpl": "Oliver Double Block & Bleed Instrument Valve", "model_tmpl": "DBB-SS-6K"},
            
            # Kategori: Piping
            {"brand": "Swagelok", "category": "Piping", "name_tmpl": "Seamless Instrumentation Tube Roll Stainless", "model_tmpl": "TUBE-SS-6ME"},
            {"brand": "Parker Hannifin", "category": "Piping", "name_tmpl": "Parker Instrumentation Seamless Hard Tube", "model_tmpl": "TUBE-PK-6ME"},
            
            # Kategori: Local Indicator, Actuator, Positioner, Control System
            {"brand": "WIKA", "category": "Local Indicator", "name_tmpl": "WIKA Bourdon Tube Pressure Gauge Glycerin", "model_tmpl": "232.50-GLY"},
            {"brand": "Rotork", "category": "Actuator", "name_tmpl": "Rotork IQ Intelligent Electric Actuator Heavy", "model_tmpl": "IQ3-F14A-3PH"},
            {"brand": "Fisher", "category": "Positioner", "name_tmpl": "FIELDVUE Digital Valve Controller Unit", "model_tmpl": "DVC6200-HC"},
            {"brand": "Schneider Electric", "category": "Control System", "name_tmpl": "Triconex Safety SIS Expansion IO Card", "model_tmpl": "TRICON-MP-SIS"}
        ]

        # Diperbanyak menjadi 36 Varian Ukuran Spesifik agar kombinasi Merek x Size x Rating tembus 5.500+ barang unik
        sizes = [
            {"code": "1_16IN", "display": "1/16 inch", "rack_row": "01"}, {"code": "1_8IN", "display": "1/8 inch", "rack_row": "01"},
            {"code": "1_4IN", "display": "1/4 inch", "rack_row": "02"}, {"code": "3_8IN", "display": "3/8 inch", "rack_row": "02"},
            {"code": "1_2IN", "display": "1/2 inch", "rack_row": "03"}, {"code": "3_4IN", "display": "3/4 inch", "rack_row": "03"},
            {"code": "1IN", "display": "1 inch", "rack_row": "04"}, {"code": "1_25IN", "display": "1-1/4 inch", "rack_row": "04"},
            {"code": "1_5IN", "display": "1-1/2 inch", "rack_row": "05"}, {"code": "2IN", "display": "2 inch", "rack_row": "05"},
            {"code": "2_5IN", "display": "2-1/2 inch", "rack_row": "06"}, {"code": "3IN", "display": "3 inch", "rack_row": "06"},
            {"code": "4IN", "display": "4 inch", "rack_row": "07"}, {"code": "5IN", "display": "5 inch", "rack_row": "07"},
            {"code": "6IN", "display": "6 inch", "rack_row": "08"}, {"code": "8IN", "display": "8 inch", "rack_row": "08"},
            {"code": "10IN", "display": "10 inch", "rack_row": "09"}, {"code": "12IN", "display": "12 inch", "rack_row": "09"},
            {"code": "14IN", "display": "14 inch", "rack_row": "10"}, {"code": "16IN", "display": "16 inch", "rack_row": "10"},
            {"code": "18IN", "display": "18 inch", "rack_row": "11"}, {"code": "20IN", "display": "20 inch", "rack_row": "11"},
            {"code": "24IN", "display": "24 inch", "rack_row": "12"}, {"code": "28IN", "display": "28 inch", "rack_row": "12"},
            {"code": "32IN", "display": "32 inch", "rack_row": "13"}, {"code": "36IN", "display": "36 inch", "rack_row": "13"},
            {"code": "DN10", "display": "DN10 MM", "rack_row": "14"}, {"code": "DN15", "display": "DN15 MM", "rack_row": "14"},
            {"code": "DN25", "display": "DN25 MM", "rack_row": "15"}, {"code": "DN40", "display": "DN40 MM", "rack_row": "15"},
            {"code": "DN50", "display": "DN50 MM", "rack_row": "16"}, {"code": "DN80", "display": "DN80 MM", "rack_row": "16"},
            {"code": "DN100", "display": "DN100 MM", "rack_row": "17"}, {"code": "DN150", "display": "DN150 MM", "rack_row": "17"},
            {"code": "DN200", "display": "DN200 MM", "rack_row": "18"}, {"code": "DN250", "display": "DN250 MM", "rack_row": "18"}
        ]

        # Diperbanyak menjadi 5 variasi Pressure Rating / ASME Schedule Standard
        ratings = [
            {"spec": "ANSI Class 150 / PN16 RF Standard", "suffix": "C15", "mat": "ASTM A105 Carbon Steel"},
            {"spec": "ANSI Class 300 / PN40 High Temp Core", "suffix": "C30", "mat": "Stainless Steel 316L"},
            {"spec": "ANSI Class 600 / Heavy Cycle Flanged", "suffix": "C60", "mat": "Super Duplex SS Standard"},
            {"spec": "ANSI Class 900 / Extreme Flow Extra Duty", "suffix": "C90", "mat": "Inconel 625 Core Alloy"},
            {"spec": "High Pressure 6000 psi / Class 2500 Weld", "suffix": "6K", "mat": "Hastelloy C-276 Anti-Corrosive"}
        ]

        sku_counter = 1
        
        # Nested loop: 32 Model Tipe x 36 Ukuran x 5 Rating = 5.760 Potensi Kombinasi Model Unik
        for b in brand_matrix:
            for s in sizes:
                for r in ratings:
                    if sku_counter > 5500:
                        break

                    sku = f"INS-{sku_counter:05d}"
                    
                    # Penamaan bersih murni: Kombinasi Tipe Barang + Ukuran
                    full_name = f"{b['name_tmpl']} {s['display']}"
                    # Model number bersih: Gabungan Kode Tipe Dasar + Kode Ukuran + Kode Rating
                    model_number = f"{b['model_tmpl']}-{s['code']}-{r['suffix']}"
                    
                    # Penentuan Blok Rak Gudang Berdasarkan Kategori
                    zone_letter = "A"
                    if b['category'] == "Valve": zone_letter = "B"
                    elif b['category'] == "PSV": zone_letter = "C"
                    elif b['category'] == "Piping": zone_letter = "D"
                    elif b['category'] == "Fitting": zone_letter = "E"
                    elif b['category'] in ["Actuator", "Positioner", "Control System"]: zone_letter = "F"
                    
                    rack_location = f"{zone_letter}-{s['rack_row']}-{10 + (sku_counter % 85)}"

                    item_obj = Item(
                        sku=sku,
                        name=full_name,
                        category=b['category'],
                        brand=b['brand'],
                        model_number=model_number,
                        spec_rating=r['spec'],
                        spec_material=r['mat'],
                        spec_connection=f"{s['display']} Flanged ASME B16.5" if "IN" in s['code'] else f"{s['display']} Metric Butt-Weld Ends",
                        rack_location=rack_location,
                        min_stock=2,
                        current_stock=15,
                        unit_price=2250000.0
                    )
                    db.session.add(item_obj)
                    sku_counter += 1
                    
                    if sku_counter % 500 == 0:
                        db.session.flush()
        
        db.session.commit()
        print(f"🎉 SUKSES BESAR: Berhasil mendaftarkan {sku_counter - 1} variasi master barang murni model & tipe!")
        
        # Sample mutations
        now = datetime.now(timezone.utc)
        admin = User.query.filter_by(username='admin').first()
        mutations = [
            StockMutation(item_id=1, mutation_type='IN',  quantity=10, reference_no='PO-2024-001',
                          notes='Pembelian awal stok gudang', user_id=admin.id),
            StockMutation(item_id=1, mutation_type='OUT', quantity=2,  reference_no='SJ-2024-010',
                          notes='Penggantian transmitter unit 3', user_id=admin.id),
            StockMutation(item_id=3, mutation_type='IN',  quantity=15, reference_no='PO-2024-002',
                          notes='Restock solenoid valve', user_id=admin.id),
            StockMutation(item_id=3, mutation_type='OUT', quantity=3,  reference_no='SJ-2024-011',
                          notes='Instalasi panel kontrol baru', user_id=admin.id),
            StockMutation(item_id=5, mutation_type='IN',  quantity=3,  reference_no='PO-2024-003',
                          notes='Stok awal PSV', user_id=admin.id),
            StockMutation(item_id=5, mutation_type='OUT', quantity=2,  reference_no='SJ-2024-015',
                          notes='Penggantian PSV separator unit 1 & 2', user_id=admin.id),
        ]
        db.session.add_all(mutations)
        db.session.commit()


# ---------------------------------------------------------------------------
# Auth routes
# ---------------------------------------------------------------------------
@app.route('/login', methods=['GET', 'POST'])
def login():
    if 'user_id' in session:
        return redirect(url_for('dashboard'))
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        user = User.query.filter_by(username=username).first()
        if user and check_password_hash(user.password, password):
            session['user_id'] = user.id
            session['username'] = user.username
            session['role']     = user.role
            session['name']     = user.name
            flash(f'Selamat datang, {user.name}!', 'success')
            return redirect(url_for('dashboard'))
        flash('Username atau password salah.', 'danger')
    return render_template('login.html')


@app.route('/logout')
def logout():
    session.clear()
    flash('Anda telah logout.', 'info')
    return redirect(url_for('login'))


# ---------------------------------------------------------------------------
# Dashboard
# ---------------------------------------------------------------------------
@app.route('/')
@login_required
def dashboard():
    total_items    = Item.query.count()
    total_stock    = db.session.query(db.func.sum(Item.current_stock)).scalar() or 0
    total_value    = db.session.query(
        db.func.sum(Item.current_stock * Item.unit_price)).scalar() or 0
    low_stock      = Item.query.filter(Item.current_stock <= Item.min_stock).all()
    recent_mutations = (StockMutation.query
                        .order_by(StockMutation.timestamp.desc())
                        .limit(10).all())
    categories = (db.session.query(Item.category, db.func.count(Item.id))
                  .group_by(Item.category).all())
    return render_template('dashboard.html',
                           total_items=total_items,
                           total_stock=total_stock,
                           total_value=total_value,
                           low_stock=low_stock,
                           recent_mutations=recent_mutations,
                           categories=categories)


# ---------------------------------------------------------------------------
# Inventory CRUD
# ---------------------------------------------------------------------------
@app.route('/inventory')
@login_required
def inventory():
    q    = request.args.get('q', '').strip()
    cat  = request.args.get('category', '').strip()
    query = Item.query
    if q:
        like = f'%{q}%'
        query = query.filter(
            db.or_(Item.name.ilike(like),
                   Item.brand.ilike(like),
                   Item.model_number.ilike(like),
                   Item.sku.ilike(like))
        )
    if cat:
        query = query.filter(Item.category == cat)
    items = query.order_by(Item.name).all()
    categories = db.session.query(Item.category).distinct().order_by(Item.category).all()
    categories = [c[0] for c in categories]
    return render_template('inventory.html', items=items, categories=categories,
                           q=q, selected_cat=cat)


@app.route('/inventory/add', methods=['GET', 'POST'])
@admin_required
def add_item():
    if request.method == 'POST':
        sku = request.form.get('sku', '').strip()
        if Item.query.filter_by(sku=sku).first():
            flash(f'SKU "{sku}" sudah ada di database.', 'danger')
            return render_template('item_form.html', item=None, form=request.form)
        item = Item(
            sku=sku,
            name=request.form.get('name', '').strip(),
            category=request.form.get('category', '').strip(),
            brand=request.form.get('brand', '').strip(),
            model_number=request.form.get('model_number', '').strip(),
            spec_rating=request.form.get('spec_rating', '').strip(),
            spec_material=request.form.get('spec_material', '').strip(),
            spec_connection=request.form.get('spec_connection', '').strip(),
            rack_location=request.form.get('rack_location', '').strip(),
            min_stock=int(request.form.get('min_stock', 1)),
            current_stock=int(request.form.get('current_stock', 0)),
            unit_price=float(request.form.get('unit_price', 0)),
        )
        db.session.add(item)
        db.session.commit()
        flash(f'Instrumen "{item.name}" berhasil ditambahkan.', 'success')
        return redirect(url_for('inventory'))
    return render_template('item_form.html', item=None, form={})


@app.route('/inventory/<int:item_id>/edit', methods=['GET', 'POST'])
@admin_required
def edit_item(item_id):
    item = Item.query.get_or_404(item_id)
    if request.method == 'POST':
        sku = request.form.get('sku', '').strip()
        existing = Item.query.filter_by(sku=sku).first()
        if existing and existing.id != item.id:
            flash(f'SKU "{sku}" sudah digunakan item lain.', 'danger')
            return render_template('item_form.html', item=item, form=request.form)
        item.sku           = sku
        item.name          = request.form.get('name', '').strip()
        item.category      = request.form.get('category', '').strip()
        item.brand         = request.form.get('brand', '').strip()
        item.model_number  = request.form.get('model_number', '').strip()
        item.spec_rating   = request.form.get('spec_rating', '').strip()
        item.spec_material = request.form.get('spec_material', '').strip()
        item.spec_connection = request.form.get('spec_connection', '').strip()
        item.rack_location = request.form.get('rack_location', '').strip()
        item.min_stock     = int(request.form.get('min_stock', 1))
        item.current_stock = int(request.form.get('current_stock', item.current_stock))
        item.unit_price    = float(request.form.get('unit_price', 0))
        db.session.commit()
        flash(f'Data "{item.name}" berhasil diperbarui.', 'success')
        return redirect(url_for('inventory'))
    return render_template('item_form.html', item=item, form={})


@app.route('/inventory/<int:item_id>/delete', methods=['POST'])
@admin_required
def delete_item(item_id):
    item = Item.query.get_or_404(item_id)
    name = item.name
    db.session.delete(item)
    db.session.commit()
    flash(f'Instrumen "{name}" berhasil dihapus.', 'success')
    return redirect(url_for('inventory'))


@app.route('/inventory/<int:item_id>')
@login_required
def item_detail(item_id):
    item = Item.query.get_or_404(item_id)
    mutations = (StockMutation.query
                 .filter_by(item_id=item_id)
                 .order_by(StockMutation.timestamp.desc()).all())
    return render_template('item_detail.html', item=item, mutations=mutations)


# ---------------------------------------------------------------------------
# Stock Mutations
# ---------------------------------------------------------------------------
@app.route('/transactions', methods=['GET', 'POST'])
@login_required
def transactions():
    items = Item.query.order_by(Item.name).all()
    if request.method == 'POST':
        item_id = int(request.form.get('item_id'))
        mut_type = request.form.get('mutation_type', '').upper()
        qty = int(request.form.get('quantity', 0))
        ref_no = request.form.get('reference_no', '').strip()
        notes  = request.form.get('notes', '').strip()

        item = Item.query.get_or_404(item_id)

        if qty <= 0:
            flash('Jumlah harus lebih dari 0.', 'danger')
            return render_template('transactions.html', items=items)

        if mut_type == 'OUT' and qty > item.current_stock:
            flash(
                f'❌ Transaksi DITOLAK: Stok "{item.name}" hanya tersisa '
                f'{item.current_stock} unit, tidak bisa mengeluarkan {qty} unit.',
                'danger'
            )
            return render_template('transactions.html', items=items,
                                   selected_item_id=item_id)

        if mut_type == 'IN':
            item.current_stock += qty
        else:
            item.current_stock -= qty

        mutation = StockMutation(
            item_id=item_id,
            mutation_type=mut_type,
            quantity=qty,
            reference_no=ref_no,
            notes=notes,
            user_id=session['user_id'],
        )
        db.session.add(mutation)
        db.session.commit()

        action = 'masuk' if mut_type == 'IN' else 'keluar'
        flash(
            f'✅ Transaksi berhasil: {qty} unit "{item.name}" '
            f'{action}. Stok sekarang: {item.current_stock} unit.',
            'success'
        )
        return redirect(url_for('transactions'))

    return render_template('transactions.html', items=items)


# ---------------------------------------------------------------------------
# Mutation History / Audit Log
# ---------------------------------------------------------------------------
@app.route('/history')
@login_required
def history():
    q        = request.args.get('q', '').strip()
    mut_type = request.args.get('type', '').strip()
    page     = request.args.get('page', 1, type=int)

    query = StockMutation.query.join(Item)
    if q:
        like = f'%{q}%'
        query = query.filter(
            db.or_(Item.name.ilike(like),
                   StockMutation.reference_no.ilike(like))
        )
    if mut_type in ('IN', 'OUT'):
        query = query.filter(StockMutation.mutation_type == mut_type)

    pagination = (query.order_by(StockMutation.timestamp.desc())
                  .paginate(page=page, per_page=20, error_out=False))
    return render_template('history.html', pagination=pagination,
                           q=q, mut_type=mut_type)


# ---------------------------------------------------------------------------
# Export CSV
# ---------------------------------------------------------------------------
@app.route('/export/inventory')
@login_required
def export_inventory():
    items = Item.query.order_by(Item.name).all()
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        'SKU', 'Nama Barang', 'Kategori', 'Brand', 'Model/Part No.',
        'Rating', 'Material', 'Koneksi', 'Lokasi Rak',
        'Stok Minimum', 'Stok Saat Ini', 'Harga Beli (IDR)',
        'Total Nilai (IDR)', 'Status'
    ])
    for i in items:
        status = 'LOW STOCK' if i.current_stock <= i.min_stock else 'OK'
        writer.writerow([
            i.sku, i.name, i.category, i.brand, i.model_number,
            i.spec_rating, i.spec_material, i.spec_connection, i.rack_location,
            i.min_stock, i.current_stock, i.unit_price,
            i.current_stock * i.unit_price, status
        ])
    response = make_response(output.getvalue())
    response.headers['Content-Disposition'] = (
        f'attachment; filename=inventory_{datetime.now().strftime("%Y%m%d_%H%M%S")}.csv'
    )
    response.headers['Content-Type'] = 'text/csv; charset=utf-8'
    return response


@app.route('/export/history')
@login_required
def export_history():
    mutations = (StockMutation.query.join(Item)
                 .order_by(StockMutation.timestamp.desc()).all())
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([
        'Tanggal & Waktu', 'SKU', 'Nama Barang', 'Jenis Mutasi',
        'Jumlah', 'No. Referensi', 'Keterangan', 'Dicatat Oleh'
    ])
    for m in mutations:
        writer.writerow([
            m.timestamp.strftime('%Y-%m-%d %H:%M:%S'),
            m.item.sku, m.item.name, m.mutation_type,
            m.quantity, m.reference_no, m.notes,
            m.user.name if m.user else '-'
        ])
    response = make_response(output.getvalue())
    response.headers['Content-Disposition'] = (
        f'attachment; filename=mutasi_{datetime.now().strftime("%Y%m%d_%H%M%S")}.csv'
    )
    response.headers['Content-Type'] = 'text/csv; charset=utf-8'
    return response


# ---------------------------------------------------------------------------
# API endpoints (for JS fetch)
# ---------------------------------------------------------------------------
@app.route('/api/item/<int:item_id>')
@login_required
def api_item(item_id):
    item = Item.query.get_or_404(item_id)
    return jsonify({
        'id': item.id, 'name': item.name, 'sku': item.sku,
        'current_stock': item.current_stock, 'unit': 'pcs'
    })


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------
if __name__ == '__main__':
    with app.app_context():
        db.create_all()
        seed_data()
    app.run(debug=True, port=5000)
