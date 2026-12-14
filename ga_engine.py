from __future__ import annotations

import json
import random
import threading
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Callable

from chromosome import (
    CaThe,
    _tinh_suc_chua_gv,
    giai_ma_tkb,
    khoi_tao_ca_the,
    kiem_tra_phan_cong_mon_hop_le,
    lay_chi_so_cap_doi_lop,
)
from models import MoHinhTruong, doc_du_lieu, luu_ket_qua_tkb
from validator import kiem_tra


class GAEngine:
    """Bộ máy giải thuật di truyền (GA) tối ưu thời khóa biểu trường tiểu học."""

    def __init__(
        self,
        du_lieu: dict,
        tham_so: dict | None = None,
        hat_giong: int = 2026,
    ) -> None:
        self.du_lieu = du_lieu
        self.hat_giong = int(hat_giong)
        self.rng = random.Random(self.hat_giong)

        mac_dinh = {
            "kich_thuoc_quan_the": 60,
            "so_the_he": 250,
            "ti_le_lai_ghep": 0.85,
            "ti_le_dot_bien": 0.4,
            "so_ca_the_uu_tu": 4,
            "w_cung": 1000.0,
            "w_mem": 1.0,
        }
        if tham_so:
            mac_dinh.update(tham_so)
        self.tham_so = mac_dinh

        self.mo_hinh = self._xay_dung_mo_hinh_tu_dict(du_lieu)
        self.suc_chua_gv = _tinh_suc_chua_gv(self.mo_hinh)
        self.cap_doi_idx_theo_lop = {
            ma_lop: lay_chi_so_cap_doi_lop(self.mo_hinh, ma_lop)
            for ma_lop in self.mo_hinh.lop
        }
        self.gv_theo_mon: dict[str, list[str]] = defaultdict(list)
        for ma_gv, gv in self.mo_hinh.gv.items():
            self.gv_theo_mon[gv.mon].append(ma_gv)

        self.max_tin = int(du_lieu["rang_buoc"]["cung"]["tin_hoc_toi_da_lop_cung_luc"])
        self.max_td = int(du_lieu["rang_buoc"]["cung"]["the_duc_toi_da_lop_cung_luc"])

    @staticmethod
    def _xay_dung_mo_hinh_tu_dict(du_lieu: dict) -> MoHinhTruong:
        """Chuẩn hóa dict đầu vào thành MoHinhTruong thông qua file tạm hoặc dựng trực tiếp."""
        # Tận dụng doc_du_lieu nếu chạy từ file chuẩn, hoặc ghi/đọc nhanh trong bộ nhớ
        import tempfile

        with tempfile.NamedTemporaryFile("w", suffix=".json", encoding="utf-8", delete=False) as tmp:
            json.dump(du_lieu, tmp, ensure_ascii=False)
            tmp_path = Path(tmp.name)
        try:
            return doc_du_lieu(tmp_path)
        finally:
            tmp_path.unlink(missing_ok=True)

    def _danh_gia(self, ca_the: CaThe) -> dict[str, Any]:
        """Giải mã và đánh giá cá thể bằng hàm kiểm định độc lập validator.kiem_tra."""
        tkb = giai_ma_tkb(ca_the, self.mo_hinh)
        return kiem_tra(
            self.du_lieu,
            {"tkb": tkb},
            w_cung=float(self.tham_so["w_cung"]),
            w_mem=float(self.tham_so["w_mem"]),
        )

    def _chon_tournament(self, quan_the: list[tuple[CaThe, dict[str, Any]]], k: int = 3) -> CaThe:
        """Chọn cá thể cha/mẹ theo giải đấu k cá thể ngẫu nhiên."""
        ung_vien = self.rng.sample(quan_the, k=min(k, len(quan_the)))
        tot_nhat = min(ung_vien, key=lambda x: x[1]["fitness"])
        return tot_nhat[0]

    def _lai_ghep(self, cha: CaThe, me: CaThe) -> tuple[CaThe, CaThe]:
        """Lai ghép bảo toàn cấu trúc: lai phan_cong theo môn và lai lich theo lớp."""
        con1 = cha.sao_chep()
        con2 = me.sao_chep()

        # Lai phân công theo từng môn để giữ nguyên tính hợp lệ về tải GV
        for ma_mon in self.mo_hinh.mon:
            if self.rng.random() < 0.5:
                for (ma_lop, m), gv_cha in cha.phan_cong.items():
                    if m == ma_mon:
                        con2.phan_cong[(ma_lop, m)] = gv_cha
                        con1.phan_cong[(ma_lop, m)] = me.phan_cong[(ma_lop, m)]

        # Lai lịch theo từng lớp (giữ nguyên tập tiết hợp lệ của từng lớp)
        for ma_lop in self.mo_hinh.lop:
            if self.rng.random() < 0.5:
                con1.lich[ma_lop], con2.lich[ma_lop] = con2.lich[ma_lop], con1.lich[ma_lop]

        return con1, con2

    def _dem_xung_dot_toan_truong(
        self, ca_the: CaThe
    ) -> tuple[Counter[tuple[str, int, int]], Counter[tuple[int, int]], Counter[tuple[int, int]]]:
        """Đếm số lần chiếm dụng theo (gv, thu, tiet) và phòng Tin/sân Thể dục."""
        dem_gv: Counter[tuple[str, int, int]] = Counter()
        dem_tin: Counter[tuple[int, int]] = Counter()
        dem_td: Counter[tuple[int, int]] = Counter()

        # Đưa tiết sinh hoạt lớp của GVCN vào lịch bận cố định
        for ma_gv, o_ban in self.mo_hinh.o_ban_gv.items():
            for o in o_ban:
                if o != self.mo_hinh.chao_co:
                    dem_gv[(ma_gv, o[0], o[1])] += 1

        for ma_lop, ds_mon in ca_the.lich.items():
            o_hop_le = self.mo_hinh.o_hop_le_theo_lop[ma_lop]
            for (thu, tiet), ma_mon in zip(o_hop_le, ds_mon):
                gv = ca_the.phan_cong[(ma_lop, ma_mon)]
                dem_gv[(gv, thu, tiet)] += 1
                if ma_mon == "TIN":
                    dem_tin[(thu, tiet)] += 1
                elif ma_mon == "TD":
                    dem_td[(thu, tiet)] += 1

        return dem_gv, dem_tin, dem_td

    def _dot_bien_doi_cap_tiet_doi(self, ca_the: CaThe) -> None:
        """Hoán đổi 2 cặp tiết đôi trong cùng một lớp."""
        ma_lop = self.rng.choice(list(self.mo_hinh.lop.keys()))
        ds_cap = self.cap_doi_idx_theo_lop[ma_lop]
        if len(ds_cap) < 2:
            return
        (a1, a2), (b1, b2) = self.rng.sample(ds_cap, 2)
        lich_lop = ca_the.lich[ma_lop]
        lich_lop[a1], lich_lop[b1] = lich_lop[b1], lich_lop[a1]
        lich_lop[a2], lich_lop[b2] = lich_lop[b2], lich_lop[a2]

    def _dot_bien_doi_hai_o(self, ca_the: CaThe) -> None:
        """Hoán đổi 2 ô ngẫu nhiên trong cùng một lớp."""
        ma_lop = self.rng.choice(list(self.mo_hinh.lop.keys()))
        lich_lop = ca_the.lich[ma_lop]
        i1, i2 = self.rng.sample(range(len(lich_lop)), 2)
        lich_lop[i1], lich_lop[i2] = lich_lop[i2], lich_lop[i1]

    def _dot_bien_dinh_huong_trung_gv(self, ca_the: CaThe) -> None:
        """Tìm một ô đang bị trùng GV/phòng dùng chung và hoán đổi có định hướng trong lớp."""
        dem_gv, dem_tin, dem_td = self._dem_xung_dot_toan_truong(ca_the)
        o_loi: list[tuple[str, int]] = []

        for ma_lop, ds_mon in ca_the.lich.items():
            o_hop_le = self.mo_hinh.o_hop_le_theo_lop[ma_lop]
            for idx, ((thu, tiet), ma_mon) in enumerate(zip(o_hop_le, ds_mon)):
                gv = ca_the.phan_cong[(ma_lop, ma_mon)]
                if (
                    dem_gv[(gv, thu, tiet)] > 1
                    or (ma_mon == "TIN" and dem_tin[(thu, tiet)] > self.max_tin)
                    or (ma_mon == "TD" and dem_td[(thu, tiet)] > self.max_td)
                ):
                    o_loi.append((ma_lop, idx))

        if not o_loi:
            self._dot_bien_toi_uu_tiet_doi(ca_the)
            return

        ma_lop, idx_a = self.rng.choice(o_loi)
        lich_lop = ca_the.lich[ma_lop]
        o_hop_le = self.mo_hinh.o_hop_le_theo_lop[ma_lop]
        mon_a = lich_lop[idx_a]
        gv_a = ca_the.phan_cong[(ma_lop, mon_a)]

        ung_vien = list(range(len(lich_lop)))
        self.rng.shuffle(ung_vien)
        for idx_b in ung_vien:
            if idx_b == idx_a or lich_lop[idx_b] == mon_a:
                continue
            thu_b, tiet_b = o_hop_le[idx_b]
            mon_b = lich_lop[idx_b]
            gv_b = ca_the.phan_cong[(ma_lop, mon_b)]
            thu_a, tiet_a = o_hop_le[idx_a]

            if dem_gv[(gv_a, thu_b, tiet_b)] == 0 and dem_gv[(gv_b, thu_a, tiet_a)] == 0:
                lich_lop[idx_a], lich_lop[idx_b] = lich_lop[idx_b], lich_lop[idx_a]
                return

        # Nếu không tìm được ô sạch hoàn toàn thì hoán đổi ngẫu nhiên để thoát cực trị địa phương
        idx_b = self.rng.randrange(len(lich_lop))
        lich_lop[idx_a], lich_lop[idx_b] = lich_lop[idx_b], lich_lop[idx_a]

    def _dot_bien_phan_cong_gv(self, ca_the: CaThe) -> None:
        """Đổi giáo viên dạy của một cặp (lớp, môn) sang GV khác cùng môn mà vẫn hợp lệ tải."""
        mon_nhieu_gv = [m for m, ds in self.gv_theo_mon.items() if len(ds) > 1]
        if not mon_nhieu_gv:
            return
        ma_mon = self.rng.choice(mon_nhieu_gv)
        ds_lop = [l for (l, m) in ca_the.phan_cong if m == ma_mon]
        if not ds_lop:
            return

        ma_lop = self.rng.choice(ds_lop)
        gv_cu = ca_the.phan_cong[(ma_lop, ma_mon)]
        ds_gv_moi = [g for g in self.gv_theo_mon[ma_mon] if g != gv_cu]
        self.rng.shuffle(ds_gv_moi)

        for gv_moi in ds_gv_moi:
            ca_the.phan_cong[(ma_lop, ma_mon)] = gv_moi
            if kiem_tra_phan_cong_mon_hop_le(
                ma_mon, ca_the.phan_cong, self.mo_hinh, self.suc_chua_gv
            ):
                return
        ca_the.phan_cong[(ma_lop, ma_mon)] = gv_cu

    def _dot_bien_toi_uu_tiet_doi(self, ca_the: CaThe) -> None:
        """Thử ghép lại một cặp tiết đôi bị tách rời trong lớp mà không gây trùng GV/phòng."""
        ma_lop = self.rng.choice(list(self.mo_hinh.lop.keys()))
        ds_cap = self.cap_doi_idx_theo_lop[ma_lop]
        if not ds_cap:
            return

        lich_lop = ca_the.lich[ma_lop]
        o_hop_le = self.mo_hinh.o_hop_le_theo_lop[ma_lop]
        dem_gv, dem_tin, dem_td = self._dem_xung_dot_toan_truong(ca_the)

        # Tìm các cặp (i1, i2) đang chứa 2 môn khác nhau (chưa thành tiết đôi)
        cap_lech = [(i1, i2) for i1, i2 in ds_cap if lich_lop[i1] != lich_lop[i2]]
        if not cap_lech:
            return

        i1, i2 = self.rng.choice(cap_lech)
        mon_muc_tieu = lich_lop[i1]
        mon_can_doi = lich_lop[i2]
        gv_muc_tieu = ca_the.phan_cong[(ma_lop, mon_muc_tieu)]
        gv_can_doi = ca_the.phan_cong[(ma_lop, mon_can_doi)]
        thu_2, tiet_2 = o_hop_le[i2]

        # Tìm một tiết lẻ cùng mon_muc_tieu ở vị trí khác để kéo về i2
        da_ghep = {idx for a, b in ds_cap if lich_lop[a] == lich_lop[b] for idx in (a, b)}
        ung_vien = [
            idx
            for idx, m in enumerate(lich_lop)
            if m == mon_muc_tieu and idx != i1 and idx not in da_ghep
        ]
        self.rng.shuffle(ung_vien)

        for idx_k in ung_vien:
            thu_k, tiet_k = o_hop_le[idx_k]
            hop_le_mt = dem_gv[(gv_muc_tieu, thu_2, tiet_2)] == 0
            if mon_muc_tieu == "TIN" and dem_tin[(thu_2, tiet_2)] >= self.max_tin:
                hop_le_mt = False
            if mon_muc_tieu == "TD" and dem_td[(thu_2, tiet_2)] >= self.max_td:
                hop_le_mt = False

            hop_le_cd = dem_gv[(gv_can_doi, thu_k, tiet_k)] == 0
            if mon_can_doi == "TIN" and dem_tin[(thu_k, tiet_k)] >= self.max_tin:
                hop_le_cd = False
            if mon_can_doi == "TD" and dem_td[(thu_k, tiet_k)] >= self.max_td:
                hop_le_cd = False

            if hop_le_mt and hop_le_cd:
                lich_lop[i2], lich_lop[idx_k] = lich_lop[idx_k], lich_lop[i2]
                return

    def _dot_bien(self, ca_the: CaThe) -> None:
        """Áp dụng đa dạng các phép đột biến theo xác suất."""
        chon = self.rng.random()
        if chon < 0.35:
            self._dot_bien_doi_cap_tiet_doi(ca_the)
        elif chon < 0.65:
            self._dot_bien_dinh_huong_trung_gv(ca_the)
        elif chon < 0.85:
            self._dot_bien_doi_hai_o(ca_the)
        else:
            self._dot_bien_phan_cong_gv(ca_the)

    def _sua_chua_cuc_bo(self, ca_the: CaThe, so_luot: int = 2) -> None:
        """Quét nhanh các ô vi phạm cứng và thử hoán đổi trong lớp để triệt tiêu xung đột."""
        for _ in range(so_luot):
            dem_gv, dem_tin, dem_td = self._dem_xung_dot_toan_truong(ca_the)
            co_sua = False

            for ma_lop, ds_mon in ca_the.lich.items():
                o_hop_le = self.mo_hinh.o_hop_le_theo_lop[ma_lop]
                for idx_a in range(len(ds_mon)):
                    mon_a = ds_mon[idx_a]
                    gv_a = ca_the.phan_cong[(ma_lop, mon_a)]
                    thu_a, tiet_a = o_hop_le[idx_a]

                    loi_a = (
                        (dem_gv[(gv_a, thu_a, tiet_a)] > 1)
                        or (mon_a == "TIN" and dem_tin[(thu_a, tiet_a)] > self.max_tin)
                        or (mon_a == "TD" and dem_td[(thu_a, tiet_a)] > self.max_td)
                    )
                    if not loi_a:
                        continue

                    for idx_b in range(len(ds_mon)):
                        if idx_b == idx_a or ds_mon[idx_b] == mon_a:
                            continue
                        mon_b = ds_mon[idx_b]
                        gv_b = ca_the.phan_cong[(ma_lop, mon_b)]
                        thu_b, tiet_b = o_hop_le[idx_b]

                        # Chỉ hoán đổi khi cả 2 vị trí mới không phát sinh trùng GV hay quá tải phòng
                        sach_a_tai_b = dem_gv[(gv_a, thu_b, tiet_b)] == 0
                        if mon_a == "TIN" and dem_tin[(thu_b, tiet_b)] >= self.max_tin:
                            sach_a_tai_b = False
                        if mon_a == "TD" and dem_td[(thu_b, tiet_b)] >= self.max_td:
                            sach_a_tai_b = False

                        sach_b_tai_a = dem_gv[(gv_b, thu_a, tiet_a)] == 0
                        if mon_b == "TIN" and dem_tin[(thu_a, tiet_a)] >= self.max_tin:
                            sach_b_tai_a = False
                        if mon_b == "TD" and dem_td[(thu_a, tiet_a)] >= self.max_td:
                            sach_b_tai_a = False

                        if sach_a_tai_b and sach_b_tai_a:
                            dem_gv[(gv_a, thu_a, tiet_a)] -= 1
                            dem_gv[(gv_b, thu_b, tiet_b)] -= 1
                            dem_gv[(gv_a, thu_b, tiet_b)] += 1
                            dem_gv[(gv_b, thu_a, tiet_a)] += 1

                            if mon_a == "TIN":
                                dem_tin[(thu_a, tiet_a)] -= 1
                                dem_tin[(thu_b, tiet_b)] += 1
                            elif mon_a == "TD":
                                dem_td[(thu_a, tiet_a)] -= 1
                                dem_td[(thu_b, tiet_b)] += 1

                            if mon_b == "TIN":
                                dem_tin[(thu_b, tiet_b)] -= 1
                                dem_tin[(thu_a, tiet_a)] += 1
                            elif mon_b == "TD":
                                dem_td[(thu_b, tiet_b)] -= 1
                                dem_td[(thu_a, tiet_a)] += 1

                            ds_mon[idx_a], ds_mon[idx_b] = ds_mon[idx_b], ds_mon[idx_a]
                            co_sua = True
                            break

            if not co_sua:
                break

    def chay(
        self,
        bao_cao: Callable[[dict[str, Any]], None] | None = None,
        dung: threading.Event | None = None,
    ) -> dict:
        """Chạy vòng lặp tiến hóa GA và trả về kết quả TKB tốt nhất đúng chuẩn JSON."""
        kich_thuoc = int(self.tham_so["kich_thuoc_quan_the"])
        so_the_he = int(self.tham_so["so_the_he"])
        ti_le_lai = float(self.tham_so["ti_le_lai_ghep"])
        ti_le_dot_bien = float(self.tham_so["ti_le_dot_bien"])
        so_uu_tu = min(int(self.tham_so["so_ca_the_uu_tu"]), kich_thuoc)

        quan_the: list[tuple[CaThe, dict[str, Any]]] = []
        for _ in range(kich_thuoc):
            ca_the = khoi_tao_ca_the(self.mo_hinh, self.rng)
            self._sua_chua_cuc_bo(ca_the, so_luot=2)
            quan_the.append((ca_the, self._danh_gia(ca_the)))

        the_he_da_chay = 0
        tot_nhat_ca_the, tot_nhat_kq = min(quan_the, key=lambda x: x[1]["fitness"])

        for the_he in range(1, so_the_he + 1):
            if dung is not None and dung.is_set():
                break

            quan_the.sort(key=lambda x: x[1]["fitness"])
            if quan_the[0][1]["fitness"] < tot_nhat_kq["fitness"]:
                tot_nhat_ca_the = quan_the[0][0].sao_chep()
                tot_nhat_kq = quan_the[0][1]

            the_he_da_chay = the_he
            if bao_cao is not None:
                fitness_tb = sum(x[1]["fitness"] for x in quan_the) / len(quan_the)
                bao_cao(
                    {
                        "the_he": the_he,
                        "fitness_tot_nhat": tot_nhat_kq["fitness"],
                        "fitness_trung_binh": round(fitness_tb, 2),
                        "vi_pham_cung": sum(tot_nhat_kq["cung"].values()),
                        "tiet_doi_hut": tot_nhat_kq["mem"]["tiet_doi_hut"],
                    }
                )

            # Dừng sớm nếu đã đạt lịch hoàn hảo (0 lỗi cứng và 0 lỗi mềm)
            if tot_nhat_kq["fitness"] == 0.0:
                break

            quan_the_moi: list[tuple[CaThe, dict[str, Any]]] = [
                (ca_the.sao_chep(), kq) for ca_the, kq in quan_the[:so_uu_tu]
            ]

            while len(quan_the_moi) < kich_thuoc:
                cha = self._chon_tournament(quan_the)
                me = self._chon_tournament(quan_the)

                if self.rng.random() < ti_le_lai:
                    con1, con2 = self._lai_ghep(cha, me)
                else:
                    con1, con2 = cha.sao_chep(), me.sao_chep()

                for con in (con1, con2):
                    if len(quan_the_moi) >= kich_thuoc:
                        break
                    if self.rng.random() < ti_le_dot_bien:
                        self._dot_bien(con)
                    self._sua_chua_cuc_bo(con, so_luot=1)
                    quan_the_moi.append((con, self._danh_gia(con)))

            quan_the = quan_the_moi

        tkb_cuoi = giai_ma_tkb(tot_nhat_ca_the, self.mo_hinh)
        kiem_dinh = kiem_tra(
            self.du_lieu,
            {"tkb": tkb_cuoi},
            w_cung=float(self.tham_so["w_cung"]),
            w_mem=float(self.tham_so["w_mem"]),
        )

        return {
            "hat_giong": self.hat_giong,
            "so_the_he": the_he_da_chay,
            "fitness": kiem_dinh["fitness"],
            "vi_pham": {
                "cung": kiem_dinh["cung"],
                "mem": kiem_dinh["mem"],
            },
            "tkb": tkb_cuoi,
        }


if __name__ == "__main__":
    thu_muc_goc = Path(__file__).resolve().parent
    duong_dan_du_lieu = thu_muc_goc / "du_lieu_hiep_binh.json"
    with duong_dan_du_lieu.open("r", encoding="utf-8") as f:
        du_lieu_truong = json.load(f)

    def in_tien_trinh(thong_tin: dict[str, Any]) -> None:
        if thong_tin["the_he"] == 1 or thong_tin["the_he"] % 25 == 0 or thong_tin["fitness_tot_nhat"] == 0:
            print(
                f"Thế hệ {thong_tin['the_he']:3d} | "
                f"Best: {thong_tin['fitness_tot_nhat']:8.1f} | "
                f"Avg: {thong_tin['fitness_trung_binh']:9.2f} | "
                f"Cứng: {thong_tin['vi_pham_cung']:2d} | "
                f"Tiết đôi hụt: {thong_tin['tiet_doi_hut']:2d}"
            )

    engine = GAEngine(du_lieu_truong, hat_giong=2026)
    ket_qua = engine.chay(bao_cao=in_tien_trinh)

    duong_dan_xuat = luu_ket_qua_tkb(
        thu_muc_goc / "ket_qua_tkb.json",
        hat_giong=ket_qua["hat_giong"],
        so_the_he=ket_qua["so_the_he"],
        fitness=ket_qua["fitness"],
        vi_pham=ket_qua["vi_pham"],
        tkb=ket_qua["tkb"],
    )

    bao_cao_doc_lap = kiem_tra(du_lieu_truong, ket_qua)
    print(f"\nĐã lưu kết quả tại: {duong_dan_xuat}")
    print("Báo cáo kiểm định độc lập (validator.kiem_tra):")
    print(json.dumps(bao_cao_doc_lap, ensure_ascii=False, indent=2))
