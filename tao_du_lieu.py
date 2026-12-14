# -*- coding: utf-8 -*-
"""
tao_du_lieu.py - Tao du lieu dau vao cho bai toan xep thoi khoa bieu
Truong Tieu hoc Hiep Binh (giai thuat di truyen).

Chay:   python tao_du_lieu.py [duong_dan_file_json]
Ket qua: du_lieu_hiep_binh.json (UTF-8). Chi dung thu vien chuan.
Doi SEED de sinh lai danh sach hoc sinh khac.
"""
import json
import random
import sys
from pathlib import Path

SEED = 2026

# ----------------------------------------------------------------------------
# 1. Khung thoi gian
# ----------------------------------------------------------------------------
NGAY = [(2, "Thứ Hai"), (3, "Thứ Ba"), (4, "Thứ Tư"), (5, "Thứ Năm"), (6, "Thứ Sáu")]

# (tiet, buoi, bat_dau, ket_thuc). Moi tiet 45 phut; 30 phut con lai moi buoi
# la thoi gian di chuyen (chia 3 khoang x 10 phut).
TIET = [
    (1, "Sáng", "07:00", "07:45"),
    (2, "Sáng", "07:55", "08:40"),
    (3, "Sáng", "09:20", "10:05"),
    (4, "Sáng", "10:15", "11:00"),
    (5, "Chiều", "13:00", "13:45"),
    (6, "Chiều", "13:55", "14:40"),
    (7, "Chiều", "15:20", "16:05"),
    (8, "Chiều", "16:15", "17:00"),
]
RA_CHOI = [
    {"buoi": "Sáng", "sau_tiet": 2, "bat_dau": "08:40", "ket_thuc": "09:10"},
    {"buoi": "Chiều", "sau_tiet": 6, "bat_dau": "14:40", "ket_thuc": "15:10"},
]

# ----------------------------------------------------------------------------
# 2. Mon hoc, khoi, so tiet/tuan
# ----------------------------------------------------------------------------
# (ma, ten, ghi_chu, khong_gian)
MON_HOC = [
    ("TOAN", "Toán", "", "phong_lop"),
    ("TV", "Tiếng Việt", "", "phong_lop"),
    ("TA", "Tiếng Anh", "", "phong_lop"),
    ("TIN", "Tin học", "Chỉ có 1 phòng Tin học, 1 lớp mỗi tiết", "phong_tin"),
    ("KHTN", "Khoa học tự nhiên", "Vật lý, hóa học cơ bản", "phong_lop"),
    ("KHXH", "Khoa học xã hội", "Lịch sử, địa lý cơ bản", "phong_lop"),
    ("DD", "Đạo đức", "", "phong_lop"),
    ("TD", "Thể dục", "Sân có mái che, tối đa 3 lớp cùng lúc", "san_the_duc"),
    ("AN", "Âm nhạc", "", "phong_lop"),
    ("MT", "Mỹ thuật", "", "phong_lop"),
]

# So giao vien moi mon (tong, gom ca hieu truong va pho hieu truong)
SO_GV_MON = {"TOAN": 3, "TV": 3, "TA": 2, "TD": 2, "AN": 2, "MT": 2,
             "KHXH": 1, "KHTN": 1, "DD": 1, "TIN": 1}

SO_LOP_MOI_KHOI = 3
SO_TIET_NGAY = {1: 4, 2: 4, 3: 6, 4: 6, 5: 8}   # so tiet moi ngay theo khoi

_K12 = {"TOAN": 5, "TV": 6, "DD": 1, "TD": 2, "AN": 2, "MT": 2}
TIET_TUAN = {
    1: dict(_K12),
    2: dict(_K12),
    3: {"TOAN": 6, "TV": 7, "TA": 5, "TIN": 2, "DD": 1, "TD": 3, "AN": 2, "MT": 2},
    4: {"TOAN": 6, "TV": 6, "TA": 4, "TIN": 2, "KHXH": 3, "DD": 1, "TD": 2,
        "AN": 2, "MT": 2},
    5: {"TOAN": 7, "TV": 7, "TA": 5, "TIN": 2, "KHXH": 3, "KHTN": 3, "DD": 2,
        "TD": 3, "AN": 3, "MT": 3},
}

# ----------------------------------------------------------------------------
# 3. Giao vien
# ----------------------------------------------------------------------------
# Giao vien khong chu nhiem: (ma, ho_ten, vai_tro, mon)
GV_KHONG_CHU_NHIEM = [
    ("GV01", "Trần Minh Hiển", "HIEU_TRUONG", "TOAN"),
    ("GV02", "Lê Thị Thanh Tâm", "PHO_HIEU_TRUONG", "MT"),
    ("GV03", "Phạm Quốc Bảo", "GV_TIN_HOC", "TIN"),
]
# Giao vien chu nhiem theo lop: (ma_lop, ho_ten, mon)
GV_CHU_NHIEM = [
    ("1A", "Nguyễn Thị Hồng Nhung", "TV"),
    ("1B", "Võ Văn Tâm", "TOAN"),
    ("1C", "Huỳnh Thị Mỹ Linh", "DD"),
    ("2A", "Trần Văn Khải", "TOAN"),
    ("2B", "Phan Thị Kim Ngân", "TV"),
    ("2C", "Lê Hoàng Nam", "AN"),
    ("3A", "Đặng Thị Thanh Hương", "TA"),
    ("3B", "Dương Văn Lộc", "TD"),
    ("3C", "Lâm Thị Bích Tuyền", "TV"),
    ("4A", "Châu Minh Tuấn", "KHXH"),
    ("4B", "Lý Thị Cẩm Tú", "MT"),
    ("4C", "Phạm Thị Ngọc Hân", "TA"),
    ("5A", "Trương Văn Hiếu", "KHTN"),
    ("5B", "Bùi Thị Thu Hà", "AN"),
    ("5C", "Ngô Quang Vinh", "TD"),
]

# ----------------------------------------------------------------------------
# 4. Ten hoc sinh
# ----------------------------------------------------------------------------
HO = ["Nguyễn", "Trần", "Lê", "Phạm", "Huỳnh", "Võ", "Phan", "Trương",
      "Lâm", "Đặng", "Dương", "Lý", "Châu", "Bùi", "Ngô", "Đỗ"]
HO_TRONG_SO = [28, 14, 10, 8, 8, 6, 5, 4, 3, 3, 3, 2, 2, 2, 1, 1]
DEM_NAM = ["Văn", "Minh", "Quốc", "Hoàng", "Gia", "Thanh", "Đức", "Hữu", "Trọng", "Anh"]
TEN_NAM = ["Khang", "Phúc", "Huy", "Bảo", "Nam", "Long", "Tài", "Khôi", "Nghĩa",
           "Thịnh", "Đạt", "Hiếu", "Kiệt", "Lộc", "Phát", "Tâm", "Trung", "Vinh",
           "Duy", "An", "Quân", "Hưng", "Thuận", "Toàn"]
DEM_NU = ["Thị", "Ngọc", "Thùy", "Kim", "Bảo", "Mỹ", "Hoàng", "Thanh", "Diễm", "Yến"]
TEN_NU = ["Anh", "Châu", "Dung", "Hân", "Huyền", "Linh", "My", "Ngân", "Nhi",
          "Như", "Phương", "Quyên", "Thảo", "Trâm", "Trang", "Vy", "Xuân", "Yến",
          "Lan", "Ngọc", "Thư", "Uyên", "Hạnh", "Mai"]


def tao_ten():
    ho = random.choices(HO, weights=HO_TRONG_SO)[0]
    if random.random() < 0.5:
        return f"{ho} {random.choice(DEM_NAM)} {random.choice(TEN_NAM)}"
    return f"{ho} {random.choice(DEM_NU)} {random.choice(TEN_NU)}"


# ----------------------------------------------------------------------------
# 5. Dung du lieu
# ----------------------------------------------------------------------------
def tao_du_lieu():
    random.seed(SEED)

    # --- giao vien ---
    giao_vien = []
    for ma, ten, vai_tro, mon in GV_KHONG_CHU_NHIEM:
        giao_vien.append({
            "ma": ma, "ho_ten": ten, "vai_tro": vai_tro, "mon": mon,
            "lop_chu_nhiem": None,
            "giam_tai": vai_tro in ("HIEU_TRUONG", "PHO_HIEU_TRUONG"),
        })
    gvcn_cua_lop = {}
    for i, (lop, ten, mon) in enumerate(GV_CHU_NHIEM, start=len(GV_KHONG_CHU_NHIEM) + 1):
        ma = f"GV{i:02d}"
        gvcn_cua_lop[lop] = ma
        giao_vien.append({
            "ma": ma, "ho_ten": ten, "vai_tro": "GVCN", "mon": mon,
            "lop_chu_nhiem": lop, "giam_tai": False,
        })

    # --- lop, phong, hoc sinh ---
    lop_ds, phong_ds, hoc_sinh = [], [], []
    stt = 0
    for khoi in range(1, 6):
        for j in range(SO_LOP_MOI_KHOI):
            ma_lop = f"{khoi}{chr(65 + j)}"
            ma_phong = f"P_{ma_lop}"
            si_so = random.randint(25, 30)
            lop_ds.append({
                "ma": ma_lop, "khoi": khoi, "so_tiet_ngay": SO_TIET_NGAY[khoi],
                "gvcn": gvcn_cua_lop[ma_lop], "phong": ma_phong, "si_so": si_so,
            })
            phong_ds.append({
                "ma": ma_phong, "loai": "phong_lop", "suc_chua_hoc_sinh": 30,
                "suc_chua_giao_vien": 1, "lop": ma_lop,
            })
            da_dung = set()
            for _ in range(si_so):
                ten = tao_ten()
                while ten in da_dung:
                    ten = tao_ten()
                da_dung.add(ten)
                stt += 1
                hoc_sinh.append({"ma": f"HS{stt:04d}", "ho_ten": ten, "lop": ma_lop})
    phong_ds.append({"ma": "P_TIN", "loai": "phong_tin", "suc_chua_hoc_sinh": 30,
                     "suc_chua_giao_vien": 1, "so_lop_cung_luc": 1})
    phong_ds.append({"ma": "SAN_TD", "loai": "san_the_duc", "co_mai_che": True,
                     "so_lop_cung_luc": 3})

    return {
        "truong": {
            "ten": "Trường Tiểu học Hiệp Bình",
            "khu_vuc": "Nông thôn",
            "so_khoi": 5,
            "so_lop_moi_khoi": SO_LOP_MOI_KHOI,
            "si_so_toi_da_moi_lop": 30,
        },
        "khung_gio": {
            "ngay": [{"thu": t, "ten": ten} for t, ten in NGAY],
            "tiet": [{"tiet": t, "buoi": b, "bat_dau": s, "ket_thuc": e}
                     for t, b, s, e in TIET],
            "ra_choi": RA_CHOI,
            "ghi_chu": "Mỗi tiết 45 phút; 30 phút còn lại mỗi buổi để di chuyển "
                       "(giờ từng tiết là cách chia gợi ý, không dùng làm ràng buộc).",
        },
        "mon_hoc": [
            {"ma": ma, "ten": ten, "ghi_chu": gc, "khong_gian": kg,
             "so_giao_vien": SO_GV_MON[ma]}
            for ma, ten, gc, kg in MON_HOC
        ],
        "khoi": [
            {
                "khoi": k,
                "so_lop": SO_LOP_MOI_KHOI,
                "so_tiet_ngay": SO_TIET_NGAY[k],
                "tong_tiet_tuan": SO_TIET_NGAY[k] * 5,
                "tiet_chao_co": 1,
                "tiet_sinh_hoat_lop": 1,
                "so_tiet_day_mon": sum(TIET_TUAN[k].values()),
                "mon_hoc": TIET_TUAN[k],
            }
            for k in range(1, 6)
        ],
        "tiet_dac_biet": {
            "chao_co": {"thu": 2, "tiet": 1, "pham_vi": "toan_truong"},
            "sinh_hoat_lop": {"thu": 6, "vi_tri": "tiet_cuoi_cua_lop", "so_tiet": 1,
                              "giao_vien": "gvcn_tai_phong_lop"},
        },
        "rang_buoc": {
            "cung": {
                "tin_hoc_toi_da_lop_cung_luc": 1,
                "the_duc_toi_da_lop_cung_luc": 3,
                "suc_chua_phong_hoc_sinh": 30,
                "so_giao_vien_toi_da_moi_mon": 3,
                "moi_cap_lop_mon_do_mot_giao_vien": True,
                "chenh_lech_tai_hieu_truong_pho_hieu_truong_toi_thieu": 2,
                "ghi_chu_tai": "Tải = số tiết dạy môn, không tính chào cờ và sinh hoạt "
                               "lớp; so với các giáo viên cùng môn.",
            },
            "mem": {
                "tiet_doi": [[1, 2], [3, 4], [5, 6], [7, 8]],
            },
        },
        "khong_gian": phong_ds,
        "lop": lop_ds,
        "giao_vien": giao_vien,
        "hoc_sinh": hoc_sinh,
    }


# ----------------------------------------------------------------------------
# 6. Kiem tra tinh nhat quan va kha thi so bo
# ----------------------------------------------------------------------------
def kiem_tra(d):
    loi = []
    lop = {x["ma"]: x for x in d["lop"]}
    gv = {x["ma"]: x for x in d["giao_vien"]}
    khoi = {x["khoi"]: x for x in d["khoi"]}

    # khoi: tong o = tiet day mon + chao co + sinh hoat
    for k, x in khoi.items():
        if sum(x["mon_hoc"].values()) + 2 != x["tong_tiet_tuan"]:
            loi.append(f"Khối {k}: tổng tiết không khớp")
        if x["so_tiet_ngay"] % 2 or x["so_tiet_ngay"] > 8:
            loi.append(f"Khối {k}: số tiết/ngày phải chẵn và ≤ 8")

    # lop
    if len(lop) != 15:
        loi.append("Số lớp khác 15")
    so_hs = {}
    for h in d["hoc_sinh"]:
        so_hs[h["lop"]] = so_hs.get(h["lop"], 0) + 1
    for ma, x in lop.items():
        if not 1 <= x["si_so"] <= 30 or so_hs.get(ma) != x["si_so"]:
            loi.append(f"Lớp {ma}: sĩ số sai")
        if gv[x["gvcn"]]["lop_chu_nhiem"] != ma:
            loi.append(f"Lớp {ma}: GVCN không khớp")
    if len({x["gvcn"] for x in lop.values()}) != len(lop):
        loi.append("Có giáo viên chủ nhiệm nhiều lớp")

    # giao vien: so luong theo mon
    dem = {}
    for g in gv.values():
        dem[g["mon"]] = dem.get(g["mon"], 0) + 1
    for mon, n in SO_GV_MON.items():
        if dem.get(mon, 0) != n or not 1 <= n <= 3:
            loi.append(f"Môn {mon}: số giáo viên {dem.get(mon, 0)} ≠ {n}")
    if len(gv) != 18:
        loi.append("Tổng giáo viên khác 18")

    # kha thi: nang luc theo mon
    tiet_mon = {}
    for x in lop.values():
        for mon, n in khoi[x["khoi"]]["mon_hoc"].items():
            tiet_mon[mon] = tiet_mon.get(mon, 0) + n
    bang = []
    for mon, can in sorted(tiet_mon.items()):
        ds = [g for g in gv.values() if g["mon"] == mon]
        cap = lambda g: 39 - (1 if g["vai_tro"] == "GVCN" else 0)
        thuong = [g for g in ds if not g["giam_tai"]]
        dac_biet = [g for g in ds if g["giam_tai"]]
        cap_min = min(cap(g) for g in thuong)
        toi_da = sum(cap(g) for g in thuong) + sum(
            min(cap(g), cap_min - 2) for g in dac_biet)
        bang.append((mon, can, len(ds), toi_da))
        if toi_da < can:
            loi.append(f"Môn {mon}: cần {can} tiết > sức chứa {toi_da}")
    if tiet_mon.get("TIN", 0) > 40:
        loi.append("Tin học vượt số ô của phòng Tin")

    # nhu cau moi o thoi gian
    max_nhu_cau = 0
    for thu in range(2, 7):
        for tiet in range(1, 9):
            n = 0
            for x in lop.values():
                if tiet > x["so_tiet_ngay"]:
                    continue
                if thu == 2 and tiet == 1:
                    continue                      # chao co
                if thu == 6 and tiet == x["so_tiet_ngay"]:
                    continue                      # sinh hoat lop
                n += 1
            max_nhu_cau = max(max_nhu_cau, n)
    if max_nhu_cau > len(gv):
        loi.append("Có ô thời gian cần nhiều giáo viên hơn số giáo viên")

    return loi, bang, max_nhu_cau, sum(tiet_mon.values())


def ghi_json(d, duong_dan):
    """Ghi JSON de doc: moi hoc sinh tren 1 dong."""
    phan = []
    for k, v in d.items():
        if k == "hoc_sinh":
            dong = ",\n".join("    " + json.dumps(h, ensure_ascii=False) for h in v)
            phan.append(f'  "hoc_sinh": [\n{dong}\n  ]')
        else:
            noi = json.dumps(v, ensure_ascii=False, indent=2).replace("\n", "\n  ")
            phan.append(f"  {json.dumps(k)}: {noi}")
    Path(duong_dan).write_text("{\n" + ",\n".join(phan) + "\n}\n", encoding="utf-8")


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    duong_dan = sys.argv[1] if len(sys.argv) > 1 else "du_lieu_hiep_binh.json"
    d = tao_du_lieu()
    loi, bang, max_nhu_cau, tong = kiem_tra(d)
    ghi_json(d, duong_dan)
    json.loads(Path(duong_dan).read_text(encoding="utf-8"))   # kiem tra doc lai duoc

    print(f"Đã ghi {duong_dan}")
    print(f"- {len(d['lop'])} lớp, {len(d['hoc_sinh'])} học sinh, "
          f"{len(d['giao_vien'])} giáo viên, {len(d['khong_gian'])} phòng/sân")
    print(f"- Tổng tiết dạy mỗi tuần: {tong}")
    print(f"- Số lớp cần giáo viên cùng lúc (tối đa): {max_nhu_cau}/{len(d['giao_vien'])}")
    print("- Môn | tiết cần | số GV | sức chứa tối đa")
    for mon, can, so_gv, toi_da in bang:
        print(f"  {mon:5s} {can:4d} {so_gv:3d} {toi_da:5d}")
    if loi:
        print("LỖI:")
        for x in loi:
            print("  -", x)
        sys.exit(1)
    print("Kiểm tra: OK")


if __name__ == "__main__":
    main()
