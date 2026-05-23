# 📌 Loyiha bilan ishlash qo‘llanmasi

Ushbu loyiha **Django REST Framework (DRF)** asosida ishlab chiqilgan bo‘lib,
**toza kod**, **bir xil format**, va **to‘g‘ri Git workflow** tamoyillariga qat’iy amal qiladi.

---

## 🧱 Kod sifati va standartlar

Loyihada kod sifati quyidagi vositalar orqali nazorat qilinadi:

- **Ruff** – lint, import sort, unused kodlarni aniqlash
- **Ruff Format** – kodni avtomatik formatlash
- **Pre-commit** – commitdan oldin majburiy tekshiruv

### Majburiy o‘rnatiladigan paketlar
```bash
pip install pre-commit ruff
```

### Pre-commit’ni yoqish
```bash
pre-commit install
```

### Tekshiruvni qo‘lda ishga tushirish
```bash
pre-commit run -a
```

---

## ✅ Avtomatik nazorat qilinadigan qoidalar

- ❌ `print()` ishlatish **taqiqlangan**
- ❌ ishlatilmagan import va o‘zgaruvchilar avtomatik o‘chiriladi
- ✅ importlar avtomatik tartiblanadi
- ✅ kod formati barcha joyda bir xil bo‘ladi
- ✅ migrations lintdan chiqarilgan
- ✅ Django system fayllari tekshiruvdan chiqarilgan:
  - `manage.py`
  - `apps.py`
  - `asgi.py`
  - `wsgi.py`
  - `settings.py`

Agar **pre-commit xato qaytarsa**, u tuzatilmaguncha commit qilish mumkin emas.

---

## 🌱 Git branch yuritish qoidalari

### Asosiy branchlar
| Branch | Tavsifi |
|------|--------|
| `main` | Production (stabil va tayyor kod) |
| `dev` | Faol ishlab chiqish |

---

### 🆕 Yangi funksiya qo‘shish
```bash
git checkout dev
git pull origin dev
git checkout -b feature/qisqa-nomi
```

---

## ✍️ Commit yozish qoidalari

Commit formati:
```
<type>: qisqa tavsif
```

Ruxsat etilgan turlar:

<b>feat</b> – yangi funksiya

<b>fix</b> – xato tuzatish

<b>refactor</b> – refaktor (logika o‘zgarmaydi)

<b>chore</b> – config / tooling

<b>docs</b> – dokumentatsiya

<b>test</b> – testlar

---

## Misollar:

```bash
git commit -m "feat: avtomatik to'lov jadvali qo'shildi"
git commit -m "fix: qisman to'lov xatosi tuzatildi"
git commit -m "refactor: contract serializer soddalashtirildi"
```


---

## 🚀 To‘g‘ri push qilish tartibi

```bash
git add -A
git commit -m "feat: qisqa tavsif"
git push origin feature/qisqa-nomi
```

---

## ⛔ Taqiqlangan holatlar

❌ `main` ga to‘g‘ridan-to‘g‘ri push qilish
❌ pre-commit ishlamasdan commit qilish
❌ format buzilgan kod push qilish

---

## ✅ Xulosa

✔ Toza kod
✔ Bir xil format
✔ Tushunarli Git tarix
✔ Production’ga tayyor loyiha
