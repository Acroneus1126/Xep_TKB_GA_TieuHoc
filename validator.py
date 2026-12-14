from __future__ import annotations

import json
import math
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

MON_DAC_BIET = {"CHAO_CO", "SINH_HOAT"}


def _to_int(value: Any, default: int = -1) -> int:
    """Chuyển đổi an toàn giá trị sang int để tránh lỗi khi dữ liệu TKB thiếu hoặc sai kiểu."""
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _trich_xuat_thong_tin_truong(du_lieu: dict[str, Any]) -> dict[str, Any]:
    """Trích xuất các bảng tra cứu cần thiết từ dữ liệu đầu vào dạng dict."""
    ngay_hop_le = {int(n["thu"]) for n in du_lieu["khung_gio"]["ngay"]}
    mon_theo_khoi = {
        int(k["khoi"]): {m: int(t) for m, t in k["mon_hoc"].items()}
        for k in du_lieu["khoi"]
    }
    lop_info = {
        l["ma"]: {
            "khoi": int(l["khoi"]),
            "so_tiet_ngay": int(l["so_tiet_ngay"]),
            "gvcn": l["gvcn"],
            "mon_yeu_cau": mon_theo_khoi[int(l["khoi"])],
        }
        for l in du_lieu["lop"]
    }
    gv_info = {
        g["ma"]: {
            "mon": g["mon"],
            "vai_tro": g["vai_tro"],
            "giam_tai": bool(g.get("giam_tai", False)),
        }
        for g in du_lieu["giao_vien"]
    }

    tiet_db = du_lieu["tiet_dac_biet"]
    chao_co = (int(tiet_db["chao_co"]["thu"]), int(tiet_db["chao_co"]["tiet"]))
    sinh_hoat_thu = int(tiet_db["sinh_hoat_lop"]["thu"])

    rang_buoc_cung = du_lieu["rang_buoc"]["cung"]
    cap_tiet_doi = [
        (int(p[0]), int(p[1])) for p in du_lieu["rang_buoc"]["mem"]["tiet_doi"]
    ]

    return {
        "ngay_hop_le": ngay_hop_le,
        "lop_info": lop_info,
        "gv_info": gv_info,
        "chao_co": chao_co,
        "sinh_hoat_thu": sinh_hoat_thu,
        "max_tin": int(rang_buoc_cung["tin_hoc_toi_da_lop_cung_luc"]),
        "max_td": int(rang_buoc_cung["the_duc_toi_da_lop_cung_luc"]),
        "chenh_lech_giam_tai": int(
            rang_buoc_cung["chenh_lech_tai_hieu_truong_pho_hieu_truong_toi_thieu"]
        ),
        "cap_tiet_doi": cap_tiet_doi,
    }


def _kiem_tra_thieu_thua_tiet_mon(
    tkb: list[dict[str, Any]],
    lop_info: dict[str, dict[str, Any]],
) -> int:
    """Đếm tổng số tiết thiếu hoặc thừa theo từng cặp (lớp, môn học)."""
    dem_lop_mon: Counter[tuple[str, str]] = Counter()
    for item in tkb:
        mon = item.get("mon")
        lop = item.get("lop")
        if mon not in MON_DAC_BIET and lop in lop_info:
            dem_lop_mon[(lop, mon)] += 1

    vi_pham = 0
    for ma_lop, info in lop_info.items():
        mon_yeu_cau = info["mon_yeu_cau"]
        for ma_mon, so_tiet_chuan in mon_yeu_cau.items():
            vi_pham += abs(dem_lop_mon.get((ma_lop, ma_mon), 0) - so_tiet_chuan)

        # Cộng thêm các tiết thuộc môn không nằm trong chương trình của khối lớp
        for (l_key, m_key), so_tiet in dem_lop_mon.items():
            if l_key == ma_lop and m_key not in mon_yeu_cau:
                vi_pham += so_tiet
    return vi_pham


def _kiem_tra_trung_lap_va_khung(
    tkb: list[dict[str, Any]],
    ctx: dict[str, Any],
) -> dict[str, int]:
    """Kiểm tra trùng ô của lớp, trùng tiết GV, sai môn, nhiều GV/cặp và ngoài khung."""
    lop_info = ctx["lop_info"]
    gv_info = ctx["gv_info"]
    ngay_hop_le = ctx["ngay_hop_le"]

    dem_o_lop: Counter[tuple[str, int, int]] = Counter()
    dem_o_gv: Counter[tuple[str, int, int]] = Counter()
    gv_theo_lop_mon: defaultdict[tuple[str, str], set[str]] = defaultdict(set)

    o_ngoai_khung_tiet = 0
    gv_sai_mon = 0

    for item in tkb:
        lop = item.get("lop")
        thu = _to_int(item.get("thu"))
        tiet = _to_int(item.get("tiet"))
        mon = item.get("mon")
        gv = item.get("gv")

        if lop not in lop_info or thu not in ngay_hop_le or not (1 <= tiet <= lop_info[lop]["so_tiet_ngay"]):
            o_ngoai_khung_tiet += 1

        dem_o_lop[(lop, thu, tiet)] += 1

        if mon not in MON_DAC_BIET:
            if not gv or gv not in gv_info or gv_info[gv]["mon"] != mon:
                gv_sai_mon += 1
            if gv:
                gv_theo_lop_mon[(lop, mon)].add(gv)

        # Chỉ kiểm tra trùng giáo viên khi bản ghi có mã giáo viên cụ thể
        if gv and gv in gv_info:
            dem_o_gv[(gv, thu, tiet)] += 1

    lop_trung_o = sum(c - 1 for c in dem_o_lop.values() if c > 1)
    gv_trung_tiet = sum(c - 1 for c in dem_o_gv.values() if c > 1)
    cap_lop_mon_nhieu_gv = sum(
        len(ds_gv) - 1 for ds_gv in gv_theo_lop_mon.values() if len(ds_gv) > 1
    )

    return {
        "lop_trung_o": lop_trung_o,
        "gv_trung_tiet": gv_trung_tiet,
        "gv_sai_mon": gv_sai_mon,
        "cap_lop_mon_nhieu_gv": cap_lop_mon_nhieu_gv,
        "o_ngoai_khung_tiet": o_ngoai_khung_tiet,
    }


def _kiem_tra_tiet_dac_biet(
    tkb: list[dict[str, Any]],
    ctx: dict[str, Any],
) -> tuple[int, int]:
    """Kiểm tra tiết Chào cờ và Sinh hoạt lớp của từng lớp."""
    lop_info = ctx["lop_info"]
    chao_co_o = ctx["chao_co"]
    sinh_hoat_thu = ctx["sinh_hoat_thu"]

    chao_co_theo_lop: defaultdict[str, list[dict[str, Any]]] = defaultdict(list)
    sinh_hoat_theo_lop: defaultdict[str, list[dict[str, Any]]] = defaultdict(list)

    for item in tkb:
        mon = item.get("mon")
        lop = item.get("lop")
        if mon == "CHAO_CO":
            chao_co_theo_lop[lop].append(item)
        elif mon == "SINH_HOAT":
            sinh_hoat_theo_lop[lop].append(item)

    chao_co_sai = 0
    sinh_hoat_sai = 0

    for ma_lop, info in lop_info.items():
        # Chào cờ phải có đúng 1 tiết ở (thu=2, tiet=1)
        ds_cc = chao_co_theo_lop.get(ma_lop, [])
        hop_le_cc = sum(
            1 for x in ds_cc if (_to_int(x.get("thu")), _to_int(x.get("tiet"))) == chao_co_o
        )
        if hop_le_cc != 1 or len(ds_cc) != 1:
            chao_co_sai += max(1, abs(len(ds_cc) - 1) + (len(ds_cc) - hop_le_cc))

        # Sinh hoạt lớp phải có đúng 1 tiết ở (thu=6, tiet=so_tiet_ngay) và đúng GVCN
        ds_sh = sinh_hoat_theo_lop.get(ma_lop, [])
        o_sh_chuan = (sinh_hoat_thu, info["so_tiet_ngay"])
        hop_le_sh = sum(
            1
            for x in ds_sh
            if (_to_int(x.get("thu")), _to_int(x.get("tiet"))) == o_sh_chuan
            and x.get("gv") == info["gvcn"]
        )
        if hop_le_sh != 1 or len(ds_sh) != 1:
            sinh_hoat_sai += max(1, abs(len(ds_sh) - 1) + (len(ds_sh) - hop_le_sh))

    return chao_co_sai, sinh_hoat_sai


def _kiem_tra_khong_gian_dung_chung(
    tkb: list[dict[str, Any]],
    max_tin: int,
    max_td: int,
) -> tuple[int, int]:
    """Kiểm tra giới hạn số lớp học cùng lúc tại phòng Tin học và sân Thể dục."""
    dem_tin: Counter[tuple[int, int]] = Counter()
    dem_td: Counter[tuple[int, int]] = Counter()

    for item in tkb:
        o = (_to_int(item.get("thu")), _to_int(item.get("tiet")))
        if item.get("mon") == "TIN":
            dem_tin[o] += 1
        elif item.get("mon") == "TD":
            dem_td[o] += 1

    tin_vuot = sum(c - max_tin for c in dem_tin.values() if c > max_tin)
    td_vuot = sum(c - max_td for c in dem_td.values() if c > max_td)
    return tin_vuot, td_vuot


def _kiem_tra_tai_giao_vien(
    tkb: list[dict[str, Any]],
    gv_info: dict[str, dict[str, Any]],
    chenh_lech_toi_thieu: int,
) -> tuple[int, int]:
    """Kiểm tra chênh lệch tải của HT/PHT với GV cùng môn và số GV không dạy tiết nào."""
    tai_gv: Counter[str] = Counter()
    for item in tkb:
        if item.get("mon") not in MON_DAC_BIET:
            gv = item.get("gv")
            if gv in gv_info:
                tai_gv[gv] += 1

    gv_khong_day = sum(1 for ma_gv in gv_info if tai_gv.get(ma_gv, 0) == 0)

    # Nhóm GV không giảm tải theo từng môn để so sánh với HT/PHT cùng môn
    gv_thuong_theo_mon: defaultdict[str, list[str]] = defaultdict(list)
    for ma_gv, info in gv_info.items():
        if not info["giam_tai"] and info["vai_tro"] not in {"HIEU_TRUONG", "PHO_HIEU_TRUONG"}:
            gv_thuong_theo_mon[info["mon"]].append(ma_gv)

    vi_pham_tai_lanh_dao = 0
    for ma_gv, info in gv_info.items():
        if info["giam_tai"] or info["vai_tro"] in {"HIEU_TRUONG", "PHO_HIEU_TRUONG"}:
            tai_lanh_dao = tai_gv.get(ma_gv, 0)
            for gv_cung_mon in gv_thuong_theo_mon.get(info["mon"], []):
                if tai_gv.get(gv_cung_mon, 0) - tai_lanh_dao < chenh_lech_toi_thieu:
                    vi_pham_tai_lanh_dao += 1

    return vi_pham_tai_lanh_dao, gv_khong_day


def _kiem_tra_rang_buoc_mem(
    tkb: list[dict[str, Any]],
    ctx: dict[str, Any],
) -> dict[str, int]:
    """Tính 2 chỉ số vi phạm mềm: hụt tiết đôi và môn lặp quá 2 tiết trong ngày."""
    lop_info = ctx["lop_info"]
    cap_tiet_doi = ctx["cap_tiet_doi"]

    # Gom tập tiết học theo (lớp, môn, thứ) để đếm cặp đôi và số tiết trong ngày
    tiet_theo_lop_mon_ngay: defaultdict[tuple[str, str, int], set[int]] = defaultdict(set)
    dem_theo_lop_mon_ngay: Counter[tuple[str, str, int]] = Counter()

    for item in tkb:
        mon = item.get("mon")
        lop = item.get("lop")
        if mon in MON_DAC_BIET or lop not in lop_info:
            continue
        thu = _to_int(item.get("thu"))
        tiet = _to_int(item.get("tiet"))
        tiet_theo_lop_mon_ngay[(lop, mon, thu)].add(tiet)
        dem_theo_lop_mon_ngay[(lop, mon, thu)] += 1

    cap_doi_thuc_te: Counter[tuple[str, str]] = Counter()
    for (lop, mon, _thu), tap_tiet in tiet_theo_lop_mon_ngay.items():
        for t1, t2 in cap_tiet_doi:
            if t1 in tap_tiet and t2 in tap_tiet:
                cap_doi_thuc_te[(lop, mon)] += 1

    tiet_doi_hut = 0
    for ma_lop, info in lop_info.items():
        for ma_mon, so_tiet_n in info["mon_yeu_cau"].items():
            muc_tieu = math.floor(so_tiet_n / 2)
            thuc_te = cap_doi_thuc_te.get((ma_lop, ma_mon), 0)
            tiet_doi_hut += max(0, muc_tieu - thuc_te)

    mon_lap_trong_ngay = sum(
        max(0, so_tiet - 2) for so_tiet in dem_theo_lop_mon_ngay.values()
    )

    return {
        "tiet_doi_hut": tiet_doi_hut,
        "mon_lap_trong_ngay": mon_lap_trong_ngay,
    }


def kiem_tra(
    du_lieu: dict,
    ket_qua: dict,
    w_cung: float = 1000.0,
    w_mem: float = 1.0,
) -> dict:
    """Kiểm định độc lập TKB theo dữ liệu trường và trả về chi tiết vi phạm cùng fitness."""
    ctx = _trich_xuat_thong_tin_truong(du_lieu)
    tkb = ket_qua.get("tkb", [])

    trung_va_khung = _kiem_tra_trung_lap_va_khung(tkb, ctx)
    chao_co_sai, sinh_hoat_sai = _kiem_tra_tiet_dac_biet(tkb, ctx)
    tin_vuot, td_vuot = _kiem_tra_khong_gian_dung_chung(
        tkb, ctx["max_tin"], ctx["max_td"]
    )
    tai_ht_pht, gv_khong_day = _kiem_tra_tai_giao_vien(
        tkb, ctx["gv_info"], ctx["chenh_lech_giam_tai"]
    )

    cung = {
        "thieu_thua_tiet_mon": _kiem_tra_thieu_thua_tiet_mon(tkb, ctx["lop_info"]),
        "lop_trung_o": trung_va_khung["lop_trung_o"],
        "gv_trung_tiet": trung_va_khung["gv_trung_tiet"],
        "gv_sai_mon": trung_va_khung["gv_sai_mon"],
        "cap_lop_mon_nhieu_gv": trung_va_khung["cap_lop_mon_nhieu_gv"],
        "o_ngoai_khung_tiet": trung_va_khung["o_ngoai_khung_tiet"],
        "chao_co_sai": chao_co_sai,
        "sinh_hoat_sai": sinh_hoat_sai,
        "tin_hoc_vuot_phong": tin_vuot,
        "the_duc_vuot_san": td_vuot,
        "tai_hieu_truong_pho_hieu_truong": tai_ht_pht,
        "gv_khong_day": gv_khong_day,
    }

    mem = _kiem_tra_rang_buoc_mem(tkb, ctx)
    fitness = float(w_cung * sum(cung.values()) + w_mem * sum(mem.values()))

    return {
        "cung": cung,
        "mem": mem,
        "fitness": fitness,
    }


if __name__ == "__main__":
    duong_dan = Path(__file__).resolve().parent / "du_lieu_hiep_binh.json"
    with duong_dan.open("r", encoding="utf-8") as f:
        du_lieu_mau = json.load(f)

    # Tạo TKB giả cố tình cài nhiều loại lỗi cứng và mềm để kiểm tra validator
    tkb_gia = {
        "tkb": [
            # Cài lỗi: 1A học 3 tiết TOAN liên tiếp trong Thứ 2 (gây mon_lap_trong_ngay = 1),
            # trong đó tiết 1 trùng giờ Chào cờ và dùng GV04 dạy sai môn (GV04 là GV Tiếng Việt)
            {"lop": "1A", "thu": 2, "tiet": 1, "mon": "TOAN", "gv": "GV04", "khong_gian": "P_1A"},
            {"lop": "1A", "thu": 2, "tiet": 2, "mon": "TOAN", "gv": "GV05", "khong_gian": "P_1A"},
            {"lop": "1A", "thu": 2, "tiet": 3, "mon": "TOAN", "gv": "GV05", "khong_gian": "P_1A"},
            # Cài lỗi: lớp 1A trùng ô (2, 3) với môn TV
            {"lop": "1A", "thu": 2, "tiet": 3, "mon": "TV", "gv": "GV04", "khong_gian": "P_1A"},
            # Cài lỗi: lớp 1B học tiết 5 (ngoài khung 4 tiết/ngày của khối 1)
            {"lop": "1B", "thu": 3, "tiet": 5, "mon": "TOAN", "gv": "GV05", "khong_gian": "P_1B"},
            # Cài lỗi: 2 lớp cùng học TIN ở thứ 3 tiết 1 (vượt giới hạn 1 phòng Tin)
            {"lop": "3A", "thu": 3, "tiet": 1, "mon": "TIN", "gv": "GV03", "khong_gian": "P_TIN"},
            {"lop": "3B", "thu": 3, "tiet": 1, "mon": "TIN", "gv": "GV03", "khong_gian": "P_TIN"},
            # Sinh hoạt lớp đúng cho 1A để đối chiếu
            {"lop": "1A", "thu": 6, "tiet": 4, "mon": "SINH_HOAT", "gv": "GV04", "khong_gian": "P_1A"},
        ]
    }

    ket_qua_kiem_tra = kiem_tra(du_lieu_mau, tkb_gia)
    print("Kết quả kiểm định TKB giả:")
    print(json.dumps(ket_qua_kiem_tra, ensure_ascii=False, indent=2))
