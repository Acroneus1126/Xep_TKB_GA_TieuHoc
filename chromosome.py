from __future__ import annotations

import random
from collections import Counter, defaultdict
from dataclasses import dataclass
from typing import Any

from models import MoHinhTruong, xac_dinh_khong_gian


@dataclass
class CaThe:
    """Biểu diễn một cá thể thời khóa biểu gồm phân công GV và lịch tiết theo lớp."""

    phan_cong: dict[tuple[str, str], str]
    lich: dict[str, list[str]]

    def sao_chep(self) -> CaThe:
        """Tạo bản sao độc lập của cá thể để phục vụ lai ghép và đột biến."""
        return CaThe(
            phan_cong=dict(self.phan_cong),
            lich={ma_lop: list(ds_mon) for ma_lop, ds_mon in self.lich.items()},
        )


def _tinh_suc_chua_gv(mo_hinh: MoHinhTruong) -> dict[str, tuple[int, int, int]]:
    """Tính sức chứa tối đa (khối 1-2, khối 1-4, cả tuần) cho từng giáo viên."""
    suc_chua: dict[str, tuple[int, int, int]] = {}
    tong_o_12 = sum(1 for _thu in mo_hinh.ngay_hoc for tiet in range(1, 5) if (_thu, tiet) != mo_hinh.chao_co)
    tong_o_14 = sum(1 for _thu in mo_hinh.ngay_hoc for tiet in range(1, 7) if (_thu, tiet) != mo_hinh.chao_co)
    tong_o_all = sum(1 for _thu in mo_hinh.ngay_hoc for tiet in mo_hinh.tiet_hoc if (_thu, tiet) != mo_hinh.chao_co)

    for ma_gv, gv in mo_hinh.gv.items():
        # Trừ các ô bận cố định (ngoài giờ chào cờ đã trừ sẵn) thuộc từng khung tiết
        ban_12 = sum(1 for o in gv.o_ban if o != mo_hinh.chao_co and o[1] <= 4)
        ban_14 = sum(1 for o in gv.o_ban if o != mo_hinh.chao_co and o[1] <= 6)
        ban_all = sum(1 for o in gv.o_ban if o != mo_hinh.chao_co)
        suc_chua[ma_gv] = (tong_o_12 - ban_12, tong_o_14 - ban_14, tong_o_all - ban_all)
    return suc_chua


def kiem_tra_phan_cong_mon_hop_le(
    ma_mon: str,
    phan_cong_mon: dict[tuple[str, str], str],
    mo_hinh: MoHinhTruong,
    suc_chua_gv: dict[str, tuple[int, int, int]] | None = None,
) -> bool:
    """Kiểm tra phân công của một môn có thỏa tải > 0, giảm tải HT/PHT và sức chứa buổi."""
    if suc_chua_gv is None:
        suc_chua_gv = _tinh_suc_chua_gv(mo_hinh)

    ds_gv_mon = [ma_gv for ma_gv, gv in mo_hinh.gv.items() if gv.mon == ma_mon]
    tai_12: Counter[str] = Counter()
    tai_14: Counter[str] = Counter()
    tai_all: Counter[str] = Counter()

    for (ma_lop, m), ma_gv in phan_cong_mon.items():
        if m != ma_mon:
            continue
        gv_obj = mo_hinh.gv.get(ma_gv)
        if gv_obj is None or gv_obj.mon != ma_mon:
            return False

        lop_obj = mo_hinh.lop[ma_lop]
        so_tiet = lop_obj.mon_hoc.get(ma_mon, 0)
        tai_all[ma_gv] += so_tiet
        if lop_obj.khoi <= 2:
            tai_12[ma_gv] += so_tiet
        if lop_obj.khoi <= 4:
            tai_14[ma_gv] += so_tiet

    # Mọi GV dạy môn này phải có ít nhất 1 tiết và không vượt sức chứa theo khối
    for ma_gv in ds_gv_mon:
        if tai_all[ma_gv] <= 0:
            return False
        cap_12, cap_14, cap_all = suc_chua_gv[ma_gv]
        if tai_12[ma_gv] > cap_12 or tai_14[ma_gv] > cap_14 or tai_all[ma_gv] > cap_all:
            return False

    # Kiểm tra Hiệu trưởng / Phó hiệu trưởng ít hơn từng GV cùng môn ít nhất 2 tiết
    gv_giam = [
        ma_gv
        for ma_gv in ds_gv_mon
        if mo_hinh.gv[ma_gv].giam_tai
        or mo_hinh.gv[ma_gv].vai_tro in {"HIEU_TRUONG", "PHO_HIEU_TRUONG"}
    ]
    gv_thuong = [ma_gv for ma_gv in ds_gv_mon if ma_gv not in gv_giam]
    for g_giam in gv_giam:
        for g_thuong in gv_thuong:
            if tai_all[g_thuong] - tai_all[g_giam] < 2:
                return False

    return True


def _khoi_tao_phan_cong_mon(
    ma_mon: str,
    mo_hinh: MoHinhTruong,
    suc_chua_gv: dict[str, tuple[int, int, int]],
    rng: random.Random,
) -> dict[tuple[str, str], str]:
    """Khởi tạo ngẫu nhiên phân công hợp lệ cho một môn học."""
    ds_gv = [ma_gv for ma_gv, gv in mo_hinh.gv.items() if gv.mon == ma_mon]
    ds_lop = [
        ma_lop for ma_lop, lop in mo_hinh.lop.items() if ma_mon in lop.mon_hoc
    ]

    if len(ds_gv) == 1:
        return {(ma_lop, ma_mon): ds_gv[0] for ma_lop in ds_lop}

    trong_so = [
        0.35
        if (
            mo_hinh.gv[g].giam_tai
            or mo_hinh.gv[g].vai_tro in {"HIEU_TRUONG", "PHO_HIEU_TRUONG"}
        )
        else 1.0
        for g in ds_gv
    ]

    # Thử phân công ngẫu nhiên có trọng số để giữ sự đa dạng cho quần thể
    for _ in range(250):
        thu_nghiem = {
            (ma_lop, ma_mon): rng.choices(ds_gv, weights=trong_so, k=1)[0]
            for ma_lop in ds_lop
        }
        if kiem_tra_phan_cong_mon_hop_le(ma_mon, thu_nghiem, mo_hinh, suc_chua_gv):
            return thu_nghiem

    # Phương án dự phòng tất định: ưu tiên gán 1 lớp nhỏ cho GV giảm tải, phần còn lại chia đều
    gv_giam = [
        g
        for g in ds_gv
        if mo_hinh.gv[g].giam_tai
        or mo_hinh.gv[g].vai_tro in {"HIEU_TRUONG", "PHO_HIEU_TRUONG"}
    ]
    gv_thuong = [g for g in ds_gv if g not in gv_giam]
    ds_lop_sx = sorted(ds_lop, key=lambda l: (mo_hinh.lop[l].khoi, l))
    ket_qua: dict[tuple[str, str], str] = {}
    tai: Counter[str] = Counter()

    idx = 0
    for g in gv_giam:
        if idx < len(ds_lop_sx):
            ket_qua[(ds_lop_sx[idx], ma_mon)] = g
            tai[g] += mo_hinh.lop[ds_lop_sx[idx]].mon_hoc[ma_mon]
            idx += 1

    while idx < len(ds_lop_sx):
        ma_lop = ds_lop_sx[idx]
        gv_chon = min(gv_thuong, key=lambda g: tai[g])
        ket_qua[(ma_lop, ma_mon)] = gv_chon
        tai[gv_chon] += mo_hinh.lop[ma_lop].mon_hoc[ma_mon]
        idx += 1

    if not kiem_tra_phan_cong_mon_hop_le(ma_mon, ket_qua, mo_hinh, suc_chua_gv):
        raise ValueError(f"Không thể tìm được phân công hợp lệ cho môn {ma_mon}.")
    return ket_qua


def lay_chi_so_cap_doi_lop(mo_hinh: MoHinhTruong, ma_lop: str) -> list[tuple[int, int]]:
    """Trả về danh sách cặp chỉ số (idx1, idx2) trong o_hop_le tạo thành tiết đôi hợp lệ."""
    o_hop_le = mo_hinh.o_hop_le_theo_lop[ma_lop]
    vi_tri = {o: idx for idx, o in enumerate(o_hop_le)}
    ket_qua: list[tuple[int, int]] = []
    for thu in mo_hinh.ngay_hoc:
        for t1, t2 in mo_hinh.cap_tiet_doi_theo_lop[ma_lop]:
            if (thu, t1) in vi_tri and (thu, t2) in vi_tri:
                ket_qua.append((vi_tri[(thu, t1)], vi_tri[(thu, t2)]))
    return ket_qua


def khoi_tao_ca_the(mo_hinh: MoHinhTruong, rng: random.Random) -> CaThe:
    """Khởi tạo một cá thể có cấu trúc: phân công hợp lệ và ưu tiên ghép cặp tiết đôi."""
    suc_chua_gv = _tinh_suc_chua_gv(mo_hinh)
    phan_cong: dict[tuple[str, str], str] = {}
    for ma_mon in mo_hinh.mon:
        phan_cong.update(_khoi_tao_phan_cong_mon(ma_mon, mo_hinh, suc_chua_gv, rng))

    # Theo dõi các ô đã có người dạy để hạn chế trùng GV ngay từ bước khởi tạo
    gv_ban: dict[str, set[tuple[int, int]]] = {
        ma_gv: set(o_ban) for ma_gv, o_ban in mo_hinh.o_ban_gv.items()
    }
    lich: dict[str, list[str]] = {}

    ds_lop = list(mo_hinh.lop.keys())
    rng.shuffle(ds_lop)

    for ma_lop in ds_lop:
        lop_obj = mo_hinh.lop[ma_lop]
        o_hop_le = lop_obj.o_hop_le
        so_o = len(o_hop_le)
        lich_lop: list[str | None] = [None] * so_o

        cap_doi_idx = lay_chi_so_cap_doi_lop(mo_hinh, ma_lop)
        da_dung_trong_cap = {idx for pair in cap_doi_idx for idx in pair}
        o_don_idx = [idx for idx in range(so_o) if idx not in da_dung_trong_cap]

        # Tách nhu cầu môn thành các cặp đôi và các tiết lẻ
        ds_cap_mon: list[str] = []
        ds_le_mon: list[str] = []
        for ma_mon, so_tiet in lop_obj.mon_hoc.items():
            ds_cap_mon.extend([ma_mon] * (so_tiet // 2))
            if so_tiet % 2 == 1:
                ds_le_mon.append(ma_mon)

        rng.shuffle(ds_cap_mon)
        rng.shuffle(cap_doi_idx)

        cap_con_lai = list(cap_doi_idx)
        for ma_mon in ds_cap_mon:
            gv = phan_cong[(ma_lop, ma_mon)]
            # Ưu tiên cặp ô mà GV rảnh cả 2 tiết; nếu hết thì chọn cặp ít trùng nhất
            tot_nhat_pos = 0
            diem_tot_nhat = 3
            for pos, (i1, i2) in enumerate(cap_con_lai):
                dung_do = (o_hop_le[i1] in gv_ban[gv]) + (o_hop_le[i2] in gv_ban[gv])
                if dung_do < diem_tot_nhat:
                    diem_tot_nhat = dung_do
                    tot_nhat_pos = pos
                    if diem_tot_nhat == 0:
                        break

            i1, i2 = cap_con_lai.pop(tot_nhat_pos)
            lich_lop[i1] = ma_mon
            lich_lop[i2] = ma_mon
            gv_ban[gv].add(o_hop_le[i1])
            gv_ban[gv].add(o_hop_le[i2])

        # Các cặp đôi chưa dùng đến được tách thành ô đơn để chứa tiết lẻ
        for i1, i2 in cap_con_lai:
            o_don_idx.extend([i1, i2])

        rng.shuffle(ds_le_mon)
        rng.shuffle(o_don_idx)
        for ma_mon in ds_le_mon:
            gv = phan_cong[(ma_lop, ma_mon)]
            pos_chon = 0
            for pos, idx in enumerate(o_don_idx):
                if o_hop_le[idx] not in gv_ban[gv]:
                    pos_chon = pos
                    break
            idx_chon = o_don_idx.pop(pos_chon)
            lich_lop[idx_chon] = ma_mon
            gv_ban[gv].add(o_hop_le[idx_chon])

        lich[ma_lop] = [mon for mon in lich_lop if mon is not None]

    return CaThe(phan_cong=phan_cong, lich=lich)


def giai_ma_tkb(ca_the: CaThe, mo_hinh: MoHinhTruong) -> list[dict[str, Any]]:
    """Giải mã cá thể thành danh sách đầy đủ các tiết (gồm Chào cờ và Sinh hoạt lớp)."""
    phong_lop = mo_hinh.ban_do_phong_lop()
    tkb: list[dict[str, Any]] = []
    cc_thu, cc_tiet = mo_hinh.chao_co

    for ma_lop, lop_obj in mo_hinh.lop.items():
        # 1. Tiết Chào cờ toàn trường
        tkb.append(
            {
                "lop": ma_lop,
                "thu": cc_thu,
                "tiet": cc_tiet,
                "mon": "CHAO_CO",
                "gv": "",
                "khong_gian": xac_dinh_khong_gian("CHAO_CO", ma_lop, phong_lop),
            }
        )

        # 2. Các tiết học môn từ nhiễm sắc thể
        ds_mon = ca_the.lich[ma_lop]
        for (thu, tiet), ma_mon in zip(lop_obj.o_hop_le, ds_mon):
            ma_gv = ca_the.phan_cong[(ma_lop, ma_mon)]
            tkb.append(
                {
                    "lop": ma_lop,
                    "thu": thu,
                    "tiet": tiet,
                    "mon": ma_mon,
                    "gv": ma_gv,
                    "khong_gian": xac_dinh_khong_gian(ma_mon, ma_lop, phong_lop),
                }
            )

        # 3. Tiết Sinh hoạt lớp cuối tuần cùng GVCN tại phòng lớp
        tkb.append(
            {
                "lop": ma_lop,
                "thu": mo_hinh.sinh_hoat_thu,
                "tiet": lop_obj.so_tiet_ngay,
                "mon": "SINH_HOAT",
                "gv": lop_obj.gvcn,
                "khong_gian": xac_dinh_khong_gian("SINH_HOAT", ma_lop, phong_lop),
            }
        )

    return tkb
