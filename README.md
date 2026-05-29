# OilGas IMS — Instrument Inventory Management System

Sistem manajemen inventaris instrumen industri Oil & Gas / Manufaktur.

## Tech Stack
- **Backend**: Python Flask + SQLAlchemy ORM
- **Database**: SQLite (file: `inventory.db`)
- **Frontend**: HTML5 + Tailwind CSS (CDN)

## Cara Menjalankan

### 1. Install Dependencies
```bash
pip install -r requirements.txt
```

### 2. Jalankan Aplikasi
```bash
python app.py
```

### 3. Buka Browser
```
http://localhost:5000
```

## Akun Default

| Role     | Username   | Password  | Akses |
|----------|------------|-----------|-------|
| Admin    | `admin`    | `admin123`| CRUD penuh + finansial + export |
| Operator | `operator` | `op123`   | Input mutasi + lihat stok |

## Fitur

### Dashboard
- Ringkasan total jenis instrumen, total unit stok, total nilai aset
- Alert otomatis instrumen yang menyentuh buffer stock (reorder point)
- Riwayat 10 mutasi terakhir
- Breakdown kategori instrumen

### Manajemen Inventaris
- CRUD lengkap dengan spesifikasi teknis (Rating, Material, End Connection)
- Filter by kategori & pencarian by nama/brand/SKU/model
- Status stok visual (OK / LOW / HABIS)
- Halaman detail per instrumen dengan riwayat mutasi

### Transaksi Stok
- Form input Stok Masuk (IN) dan Stok Keluar (OUT)
- Real-time preview stok setelah transaksi
- Validasi client-side (JS) + server-side (Python)
- Sistem menolak transaksi OUT jika melebihi stok tersedia
- Referensi No. PO / Surat Jalan

### Audit Log / Riwayat Mutasi
- Histori kronologis terbaru di atas
- Filter by tipe mutasi dan pencarian
- Pagination 20 record per halaman
- Nama user yang mencatat transaksi

### Export CSV
- Export inventaris saat ini ke CSV (termasuk status LOW/OK)
- Export riwayat mutasi ke CSV

## Struktur Project
```
oilgas_ims/
├── app.py              # Flask app utama (routes, models, business logic)
├── requirements.txt    # Python dependencies
├── inventory.db        # SQLite database (auto-dibuat saat pertama run)
└── templates/
    ├── base.html       # Layout utama (sidebar, navbar, flash messages)
    ├── login.html      # Halaman login
    ├── dashboard.html  # Dashboard
    ├── inventory.html  # Daftar inventaris
    ├── item_form.html  # Form tambah/edit instrumen
    ├── item_detail.html# Detail instrumen
    ├── transactions.html # Form transaksi stok
    └── history.html    # Riwayat mutasi / audit log
```

## Data Dummy yang Disediakan
- 10 instrumen dari brand: Rosemount, ASCO, Kimray, Swagelok
- Kategori: Transmitter, Valve, PSV, Piping, Fitting
- Beberapa instrumen sengaja dalam kondisi LOW STOCK untuk demo alert
- Sample mutasi stok masuk/keluar

## Catatan
- Database SQLite otomatis dibuat saat pertama kali dijalankan
- Seed data otomatis di-load jika database kosong
- Untuk production, ganti `SECRET_KEY` di `app.py`
- Untuk deployment, pertimbangkan PostgreSQL sebagai pengganti SQLite
