# 🎮 GameVault Pro v3

## Files
```
gv3/
├── app.py              ← Flask API (PostgreSQL + SQLite fallback)
├── requirements.txt
├── Procfile / railway.json / nixpacks.toml
├── static/
│   ├── index.html      ← Client storefront (NO admin link)
│   └── admin.html      ← Admin panel (only at /admin)
└── uploads/            ← Auto-created for images/videos
```

---

## 🚀 Railway Deploy (with PostgreSQL)

### Step 1: Push to GitHub
```bash
git init
git add .
git commit -m "GameVault Pro v3"
git remote add origin https://github.com/YOURNAME/gamevault.git
git push -u origin main
```

### Step 2: Create Railway Project
1. railway.app → New Project → Deploy from GitHub → select repo
2. Wait for deploy

### Step 3: Add PostgreSQL (FREE)
1. In Railway project → New → Database → PostgreSQL
2. Railway auto-sets `DATABASE_URL` environment variable
3. Redeploy (or it auto-redeploys)

### Step 4: Done! 🎉
- Client: `https://your-project.up.railway.app/`
- Admin: `https://your-project.up.railway.app/admin`

---

## 💻 Local Development
```bash
pip install -r requirements.txt
python app.py
# Uses SQLite locally (gamevault.db auto-created)
# Client: http://localhost:5000
# Admin: http://localhost:5000/admin
```

---

## 🔐 Admin Panel — /admin
Password: `admin123` (change in Settings tab)

### Features:
- ✏️ Create/Edit/Delete listings
- 📷 Upload multiple images per listing
- 🎥 Upload video proof or Telegram link
- 📋 Orders management — verify payments, mark delivered
- ⚙️ Settings — UPI ID, USDT wallet, Telegram, WhatsApp
- 🔑 Change admin password

---

## 🛒 Order Flow (Client)
1. Buyer clicks BUY NOW on any product
2. Enters name + mobile + payment method (UPI/USDT)
3. Sees UPI ID with 📋 COPY button — copies to clipboard
4. Makes payment in their UPI app
5. Enters UTR number (12-digit transaction reference)
6. Submits → Order saved to database

## 📋 Order Tracking (Client)
- Orders tab → enter mobile number → see all orders with status

## Admin Order Management
- See all orders with UTR numbers
- One-click "Verify Payment" and "Mark Delivered"
- Add notes visible to buyer
- Filter by status

---

## 🗄️ Database Tables
- `products` — all listings
- `orders` — all purchase orders with UTR
- `settings` — site config, UPI ID, passwords

---

## ⚠️ File Storage Note
Railway free tier = ephemeral storage (files reset on redeploy).
For permanent file storage: use Railway Volume (paid) or Cloudinary API.
