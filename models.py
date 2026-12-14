from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class MonHoc:
    """Thông tin chuẩn hóa của một môn học."""

    ma: str
    ten: str
    khong_gian: str
    so_giao_vien: int


@dataclass(frozen=True)
class KhongGian:
    """Thông tin phòng học hoặc sân tập."""

    ma: str
    loai: str
    suc_chua_hoc_sinh: int | None = None
    suc_chua_giao_vien: int | None = None
    lop: str | None = None
    so_lop_cung_luc: int = 1


@dataclass
class LopHoc:
    """Thông tin chuẩn hóa của một lớp học kèm khung tiết và môn phải học."""

    ma: str
    khoi: int
    so_tiet_ngay: int
    gvcn: str
    phong: str
    si_so: int
    mon_hoc: dict[str, int]
    o_hop_le: list[tuple[int, int]] = field(default_factory=list)
    cap_tiet_doi: list[tuple[int, int]] = field(default_factory=list)


@dataclass
class GiaoVien:
    """Thông tin chuẩn hóa của một giáo viên và các ô bận cố định."""

    ma: str
    ho_ten: str
    vai_tro: str
    mon: str
    lop_chu_nhiem: str | None
    giam_tai: bool
    o_ban: set[tuple[int, int]] = field(default_factory=set)


@dataclass
class MoHinhTruong:
    """Mô hình dữ liệu trường học đã chuẩn hóa để xếp thời khóa biểu."""

    ten_truong: str
    ngay_hoc: list[int]
    tiet_hoc: list[int]
    chao_co: tuple[int, int]
    sinh_hoat_thu: int
    cap_tiet_doi_chuan: list[tuple[int, int]]
    lop: dict[str, LopHoc]
    mon: dict[str, MonHoc]
    gv: dict[str, GiaoVien]
    phong: dict[str, KhongGian]
    o_hop_le_theo_lop: dict[str, list[tuple[int, int]]]
    cap_tiet_doi_theo_lop: dict[str, list[tuple[int, int]]]
    o_ban_gv: dict[str, set[tuple[int, int]]]

    def tong_tiet_day_mon(self) -> int:
        """Tính tổng số tiết dạy môn (không gồm chào cờ và sinh hoạt) toàn trường."""
        return sum(sum(l.mon_hoc.values()) for l in self.lop.values())

    def ban_do_phong_lop(self) -> dict[str, str]:
        """Trả về ánh xạ từ mã lớp sang mã phòng học cố định của lớp."""
        return {ma_lop: thong_tin.phong for ma_lop, thong_tin in self.lop.items()}


def _tao_o_hop_le_lop(
    ngay_hoc: list[int],
    so_tiet_ngay: int,
    chao_co: tuple[int, int],
    sinh_hoat_thu: int,
) -> list[tuple[int, int]]:
    """Tạo danh sách ô (thu, tiet) hợp lệ của một lớp sau khi trừ Chào cờ và Sinh hoạt."""
    sinh_hoat_o = (sinh_hoat_thu, so_tiet_ngay)
    ket_qua: list[tuple[int, int]] = []
    for thu in ngay_hoc:
        for tiet in range(1, so_tiet_ngay + 1):
            o = (thu, tiet)
            # Loại trừ tiết chào cờ toàn trường và tiết sinh hoạt cuối tuần của lớp
            if o != chao_co and o != sinh_hoat_o:
                ket_qua.append(o)
    return ket_qua


def _loc_cap_tiet_doi_lop(
    cap_tiet_doi_chuan: list[tuple[int, int]],
    so_tiet_ngay: int,
) -> list[tuple[int, int]]:
    """Lọc các cặp tiết đôi hợp lệ nằm trong khung tiết mỗi ngày của lớp."""
    return [
        (t1, t2)
        for t1, t2 in cap_tiet_doi_chuan
        if 1 <= t1 <= so_tiet_ngay and 1 <= t2 <= so_tiet_ngay
    ]


def doc_du_lieu(duong_dan: str | Path) -> MoHinhTruong:
    """Đọc file JSON dữ liệu trường học (UTF-8) và chuẩn hóa thành MoHinhTruong."""
    duong_dan_file = Path(duong_dan)
    with duong_dan_file.open("r", encoding="utf-8") as f:
        raw: dict[str, Any] = json.load(f)

    ngay_hoc = [int(item["thu"]) for item in raw["khung_gio"]["ngay"]]
    tiet_hoc = [int(item["tiet"]) for item in raw["khung_gio"]["tiet"]]

    chao_co_cfg = raw["tiet_dac_biet"]["chao_co"]
    chao_co = (int(chao_co_cfg["thu"]), int(chao_co_cfg["tiet"]))
    sinh_hoat_thu = int(raw["tiet_dac_biet"]["sinh_hoat_lop"]["thu"])

    cap_tiet_doi_chuan = [
        (int(pair[0]), int(pair[1]))
        for pair in raw["rang_buoc"]["mem"]["tiet_doi"]
    ]

    # Chuẩn hóa danh mục môn học và không gian
    mon_dict = {
        m["ma"]: MonHoc(
            ma=m["ma"],
            ten=m["ten"],
            khong_gian=m["khong_gian"],
            so_giao_vien=int(m["so_giao_vien"]),
        )
        for m in raw["mon_hoc"]
    }

    phong_dict = {
        p["ma"]: KhongGian(
            ma=p["ma"],
            loai=p["loai"],
            suc_chua_hoc_sinh=p.get("suc_chua_hoc_sinh"),
            suc_chua_giao_vien=p.get("suc_chua_giao_vien"),
            lop=p.get("lop"),
            so_lop_cung_luc=int(p.get("so_lop_cung_luc", 1)),
        )
        for p in raw["khong_gian"]
    }

    # Ánh xạ môn học theo từng khối để gán xuống từng lớp
    mon_theo_khoi: dict[int, dict[str, int]] = {
        int(k["khoi"]): {ma_mon: int(so_tiet) for ma_mon, so_tiet in k["mon_hoc"].items()}
        for k in raw["khoi"]
    }

    lop_dict: dict[str, LopHoc] = {}
    o_hop_le_theo_lop: dict[str, list[tuple[int, int]]] = {}
    cap_tiet_doi_theo_lop: dict[str, list[tuple[int, int]]] = {}

    for item in raw["lop"]:
        ma_lop = item["ma"]
        khoi = int(item["khoi"])
        so_tiet_ngay = int(item["so_tiet_ngay"])
        o_hop_le = _tao_o_hop_le_lop(ngay_hoc, so_tiet_ngay, chao_co, sinh_hoat_thu)
        cap_doi = _loc_cap_tiet_doi_lop(cap_tiet_doi_chuan, so_tiet_ngay)

        lop_obj = LopHoc(
            ma=ma_lop,
            khoi=khoi,
            so_tiet_ngay=so_tiet_ngay,
            gvcn=item["gvcn"],
            phong=item["phong"],
            si_so=int(item["si_so"]),
            mon_hoc=dict(mon_theo_khoi[khoi]),
            o_hop_le=o_hop_le,
            cap_tiet_doi=cap_doi,
        )
        lop_dict[ma_lop] = lop_obj
        o_hop_le_theo_lop[ma_lop] = o_hop_le
        cap_tiet_doi_theo_lop[ma_lop] = cap_doi

    # Chuẩn hóa giáo viên và đánh dấu các ô bận cố định (Chào cờ + Sinh hoạt lớp chủ nhiệm)
    gv_dict: dict[str, GiaoVien] = {}
    o_ban_gv: dict[str, set[tuple[int, int]]] = {}

    for item in raw["giao_vien"]:
        ma_gv = item["ma"]
        lop_cn = item.get("lop_chu_nhiem")
        o_ban: set[tuple[int, int]] = {chao_co}
        if lop_cn and lop_cn in lop_dict:
            o_ban.add((sinh_hoat_thu, lop_dict[lop_cn].so_tiet_ngay))

        gv_obj = GiaoVien(
            ma=ma_gv,
            ho_ten=item["ho_ten"],
            vai_tro=item["vai_tro"],
            mon=item["mon"],
            lop_chu_nhiem=lop_cn,
            giam_tai=bool(item["giam_tai"]),
            o_ban=o_ban,
        )
        gv_dict[ma_gv] = gv_obj
        o_ban_gv[ma_gv] = o_ban

    return MoHinhTruong(
        ten_truong=raw["truong"]["ten"],
        ngay_hoc=ngay_hoc,
        tiet_hoc=tiet_hoc,
        chao_co=chao_co,
        sinh_hoat_thu=sinh_hoat_thu,
        cap_tiet_doi_chuan=cap_tiet_doi_chuan,
        lop=lop_dict,
        mon=mon_dict,
        gv=gv_dict,
        phong=phong_dict,
        o_hop_le_theo_lop=o_hop_le_theo_lop,
        cap_tiet_doi_theo_lop=cap_tiet_doi_theo_lop,
        o_ban_gv=o_ban_gv,
    )


def xac_dinh_khong_gian(mon: str, lop: str, phong_lop: dict[str, str]) -> str:
    """Quy đổi mã môn học và lớp thành mã không gian theo quy ước xuất TKB."""
    if mon == "CHAO_CO":
        return "SAN_TRUONG"
    if mon == "TD":
        return "SAN_TD"
    if mon == "TIN":
        return "P_TIN"
    # SINH_HOAT và các môn học thông thường đều học tại phòng lớp
    return phong_lop[lop]


def luu_ket_qua_tkb(
    duong_dan: str | Path,
    hat_giong: int,
    so_the_he: int,
    fitness: float,
    vi_pham: dict[str, Any],
    tkb: list[dict[str, Any]],
    phong_lop: dict[str, str] | None = None,
) -> Path:
    """Lưu kết quả thời khóa biểu ra file JSON theo đúng cấu trúc chuẩn."""
    tkb_chuan: list[dict[str, Any]] = []
    for item in tkb:
        ma_lop = item["lop"]
        ma_mon = item["mon"]
        khong_gian = item.get("khong_gian")
        if not khong_gian:
            if phong_lop is None:
                raise ValueError(f"Thiếu thông tin không gian cho lớp {ma_lop}, môn {ma_mon}.")
            khong_gian = xac_dinh_khong_gian(ma_mon, ma_lop, phong_lop)

        tkb_chuan.append(
            {
                "lop": ma_lop,
                "thu": int(item["thu"]),
                "tiet": int(item["tiet"]),
                "mon": ma_mon,
                "gv": item["gv"],
                "khong_gian": khong_gian,
            }
        )

    du_lieu_xuat = {
        "hat_giong": hat_giong,
        "so_the_he": so_the_he,
        "fitness": fitness,
        "vi_pham": {
            "cung": vi_pham.get("cung", {}),
            "mem": vi_pham.get("mem", {}),
        },
        "tkb": tkb_chuan,
    }

    duong_dan_file = Path(duong_dan)
    with duong_dan_file.open("w", encoding="utf-8") as f:
        json.dump(du_lieu_xuat, f, ensure_ascii=False, indent=2)
    return duong_dan_file


if __name__ == "__main__":
    duong_dan_mac_dinh = Path(__file__).resolve().parent / "du_lieu_hiep_binh.json"
    mo_hinh = doc_du_lieu(duong_dan_mac_dinh)
    print(f"Trường: {mo_hinh.ten_truong}")
    print(f"Số lớp: {len(mo_hinh.lop)}")
    print(f"Số giáo viên: {len(mo_hinh.gv)}")
    print(f"Tổng tiết dạy môn toàn trường: {mo_hinh.tong_tiet_day_mon()}")
