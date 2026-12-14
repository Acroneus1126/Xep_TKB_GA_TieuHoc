from __future__ import annotations

import json
import queue
import threading
import time
import tkinter as tk
from collections import Counter, defaultdict
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from typing import Any

from ga_engine import GAEngine
from models import luu_ket_qua_tkb
from validator import kiem_tra

# Bảng nhãn tiếng Việt cho 12 lỗi cứng và 2 lỗi mềm
NHAN_LOI_CUNG = [
    ("thieu_thua_tiet_mon", "Thiếu / thừa tiết môn"),
    ("lop_trung_o", "Lớp trùng ô tiết"),
    ("gv_trung_tiet", "Giáo viên trùng tiết"),
    ("gv_sai_mon", "Giáo viên dạy sai môn"),
    ("cap_lop_mon_nhieu_gv", "Cặp lớp-môn nhiều GV"),
    ("o_ngoai_khung_tiet", "Ô ngoài khung tiết"),
    ("chao_co_sai", "Chào cờ sai quy định"),
    ("sinh_hoat_sai", "Sinh hoạt lớp sai quy định"),
    ("tin_hoc_vuot_phong", "Tin học vượt số phòng"),
    ("the_duc_vuot_san", "Thể dục vượt số sân"),
    ("tai_hieu_truong_pho_hieu_truong", "Tải HT / PHT chưa giảm"),
    ("gv_khong_day", "Giáo viên không có tiết"),
]

NHAN_LOI_MEM = [
    ("tiet_doi_hut", "Tiết đôi bị hụt"),
    ("mon_lap_trong_ngay", "Môn lặp quá 2 tiết/ngày"),
]

CAP_TIET_DOI_CHUAN = {(1, 2), (3, 4), (5, 6), (7, 8)}

MAU_NEN = {
    "trong": "#F3F4F6",
    "thuong": "#FFFFFF",
    "tiet_doi": "#DBEAFE",
    "chao_co": "#FEF3C7",
    "sinh_hoat": "#DCFCE7",
    "ra_choi": "#E0F2FE",
    "nghi_trua": "#FCE7F3",
}


class UngDungTKB:
    """Giao diện Tkinter điều khiển chạy GA và hiển thị Thời khóa biểu 3 góc nhìn."""

    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("Xếp Thời Khóa Biểu Tiểu Học - GA")
        self.root.geometry("1360x840")
        self.root.minsize(1100, 700)

        self.thu_muc_goc = Path(__file__).resolve().parent
        self.du_lieu: dict[str, Any] | None = None
        self.ket_qua_hien_tai: dict[str, Any] | None = None
        self.duong_dan_du_lieu_var = tk.StringVar(value="Chưa chọn file dữ liệu")

        # Biến giao diện cho các tham số GA
        self.var_hat_giong = tk.StringVar(value="2026")
        self.var_quan_the = tk.StringVar(value="60")
        self.var_so_the_he = tk.StringVar(value="250")
        self.var_lai_ghep = tk.StringVar(value="0.85")
        self.var_dot_bien = tk.StringVar(value="0.40")
        self.var_uu_tu = tk.StringVar(value="4")

        # Biến tiến trình chạy GA
        self.var_the_he = tk.StringVar(value="Thế hệ: 0 / 0")
        self.var_best_fit = tk.StringVar(value="Best Fitness: -")
        self.var_avg_fit = tk.StringVar(value="Avg Fitness: -")
        self.var_thoi_gian = tk.StringVar(value="Thời gian: 0.0s")
        self.var_tom_tat_loi = tk.StringVar(value="Chưa có dữ liệu kiểm định")

        # Quản lý luồng nền & hàng đợi
        self.hang_doi: queue.Queue[tuple[str, Any]] = queue.Queue()
        self.su_kien_dung: threading.Event | None = None
        self.dang_chay = False
        self.thoi_diem_bat_dau = 0.0
        self.lich_su_fitness: list[tuple[int, float]] = []

        # Từ điển tra cứu nhanh phục vụ hiển thị
        self.ten_mon: dict[str, str] = {}
        self.ten_gv: dict[str, str] = {}
        self.mon_gv: dict[str, str] = {}
        self.so_tiet_ngay_lop: dict[str, int] = {}

        self._tao_giao_dien()
        self._tu_dong_nap_du_lieu_mac_dinh()
        self.root.after(100, self._xu_ly_hang_doi)

    def _tao_giao_dien(self) -> None:
        """Dựng toàn bộ bố cục 2 cột: bảng điều khiển trái và khu vực tiến trình/TKB phải."""
        style = ttk.Style()
        if "clam" in style.theme_names():
            style.theme_use("clam")

        khung_chinh = ttk.PanedWindow(self.root, orient=tk.HORIZONTAL)
        khung_chinh.pack(fill=tk.BOTH, expand=True, padx=8, pady=8)

        cot_trai = ttk.Frame(khung_chinh, width=360)
        cot_phai = ttk.Frame(khung_chinh)
        khung_chinh.add(cot_trai, weight=0)
        khung_chinh.add(cot_phai, weight=1)

        self._tao_cot_trai(cot_trai)
        self._tao_cot_phai(cot_phai)

    def _tao_cot_trai(self, parent: ttk.Frame) -> None:
        """Tạo cột trái gồm chọn file, tham số GA, nút điều khiển và báo cáo kiểm định."""
        # 1. File dữ liệu đầu vào
        khung_file = ttk.LabelFrame(parent, text="Dữ liệu đầu vào", padding=8)
        khung_file.pack(fill=tk.X, pady=(0, 8))

        ttk.Label(
            khung_file,
            textvariable=self.duong_dan_du_lieu_var,
            wraplength=310,
            foreground="#1F2937",
        ).pack(fill=tk.X, pady=(0, 6))
        ttk.Button(khung_file, text="Chọn file dữ liệu...", command=self._chon_file_du_lieu).pack(
            fill=tk.X
        )

        # 2. Tham số GA
        khung_ts = ttk.LabelFrame(parent, text="Tham số Giải thuật Di truyền", padding=8)
        khung_ts.pack(fill=tk.X, pady=(0, 8))

        danh_sach_ts = [
            ("Hạt giống (seed):", self.var_hat_giong),
            ("Kích thước quần thể:", self.var_quan_the),
            ("Số thế hệ tối đa:", self.var_so_the_he),
            ("Tỉ lệ lai ghép (0-1):", self.var_lai_ghep),
            ("Tỉ lệ đột biến (0-1):", self.var_dot_bien),
            ("Số cá thể ưu tú:", self.var_uu_tu),
        ]
        for idx, (nhan, var) in enumerate(danh_sach_ts):
            ttk.Label(khung_ts, text=nhan).grid(row=idx, column=0, sticky=tk.W, pady=2)
            ttk.Entry(khung_ts, textvariable=var, width=14).grid(
                row=idx, column=1, sticky=tk.E, pady=2, padx=(8, 0)
            )
        khung_ts.columnconfigure(0, weight=1)

        # 3. Các nút điều khiển
        khung_nut = ttk.LabelFrame(parent, text="Điều khiển", padding=8)
        khung_nut.pack(fill=tk.X, pady=(0, 8))

        self.btn_chay = ttk.Button(khung_nut, text="Chạy GA", command=self._bat_dau_chay_ga)
        self.btn_chay.grid(row=0, column=0, sticky=tk.EW, padx=(0, 4), pady=(0, 4))

        self.btn_dung = ttk.Button(
            khung_nut, text="Dừng sớm", command=self._dung_ga_som, state=tk.DISABLED
        )
        self.btn_dung.grid(row=0, column=1, sticky=tk.EW, padx=(4, 0), pady=(0, 4))

        self.btn_mo = ttk.Button(
            khung_nut, text="Mở ket_qua_tkb.json", command=self._mo_file_ket_qua
        )
        self.btn_mo.grid(row=1, column=0, sticky=tk.EW, padx=(0, 4))

        self.btn_luu = ttk.Button(
            khung_nut, text="Lưu kết quả...", command=self._luu_file_ket_qua
        )
        self.btn_luu.grid(row=1, column=1, sticky=tk.EW, padx=(4, 0))

        khung_nut.columnconfigure(0, weight=1)
        khung_nut.columnconfigure(1, weight=1)

        # 4. Báo cáo kiểm định độc lập
        khung_kd = ttk.LabelFrame(parent, text="Kiểm định độc lập (validator.py)", padding=8)
        khung_kd.pack(fill=tk.BOTH, expand=True)

        self.lbl_tom_tat_loi = ttk.Label(
            khung_kd,
            textvariable=self.var_tom_tat_loi,
            font=("Segoe UI", 9, "bold"),
            foreground="#1D4ED8",
        )
        self.lbl_tom_tat_loi.pack(fill=tk.X, pady=(0, 6))

        khung_text = ttk.Frame(khung_kd)
        khung_text.pack(fill=tk.BOTH, expand=True)

        self.txt_kiem_dinh = tk.Text(
            khung_text,
            wrap=tk.WORD,
            font=("Consolas", 9),
            bg="#F9FAFB",
            relief=tk.SOLID,
            borderwidth=1,
            state=tk.DISABLED,
        )
        cuon_kd = ttk.Scrollbar(khung_text, orient=tk.VERTICAL, command=self.txt_kiem_dinh.yview)
        self.txt_kiem_dinh.configure(yscrollcommand=cuon_kd.set)
        self.txt_kiem_dinh.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        cuon_kd.pack(side=tk.RIGHT, fill=tk.Y)

    def _tao_cot_phai(self, parent: ttk.Frame) -> None:
        """Tạo khu vực phải gồm tiến trình/biểu đồ phía trên và 3 tab TKB phía dưới."""
        # Phía trên: tiến trình + biểu đồ fitness
        khung_tien_trinh = ttk.LabelFrame(parent, text="Tiến trình tiến hóa", padding=8)
        khung_tien_trinh.pack(fill=tk.X, pady=(0, 8))

        hang_nhan = ttk.Frame(khung_tien_trinh)
        hang_nhan.pack(fill=tk.X, pady=(0, 4))
        for var in (
            self.var_the_he,
            self.var_best_fit,
            self.var_avg_fit,
            self.var_thoi_gian,
        ):
            ttk.Label(hang_nhan, textvariable=var, font=("Segoe UI", 9, "bold")).pack(
                side=tk.LEFT, padx=(0, 18)
            )

        self.thanh_tien_trinh = ttk.Progressbar(
            khung_tien_trinh, orient=tk.HORIZONTAL, mode="determinate"
        )
        self.thanh_tien_trinh.pack(fill=tk.X, pady=(0, 6))

        self.canvas_bieu_do = tk.Canvas(
            khung_tien_trinh, height=130, bg="#FFFFFF", highlightthickness=1, highlightbackground="#D1D5DB"
        )
        self.canvas_bieu_do.pack(fill=tk.X)
        self.canvas_bieu_do.bind("<Configure>", lambda _e: self._ve_bieu_do())

        # Phía dưới: Notebook 3 tab thời khóa biểu
        self.notebook = ttk.Notebook(parent)
        self.notebook.pack(fill=tk.BOTH, expand=True)

        tab_lop = ttk.Frame(self.notebook, padding=6)
        tab_gv = ttk.Frame(self.notebook, padding=6)
        tab_phong = ttk.Frame(self.notebook, padding=6)

        self.notebook.add(tab_lop, text="Theo Lớp")
        self.notebook.add(tab_gv, text="Theo Giáo viên")
        self.notebook.add(tab_phong, text="Theo Phòng / Không gian")

        # Tab 1: Theo Lớp
        thanh_chon_lop = ttk.Frame(tab_lop)
        thanh_chon_lop.pack(fill=tk.X, pady=(0, 6))
        ttk.Label(thanh_chon_lop, text="Chọn lớp:").pack(side=tk.LEFT)
        self.cbo_lop = ttk.Combobox(thanh_chon_lop, state="readonly", width=20)
        self.cbo_lop.pack(side=tk.LEFT, padx=(8, 16))
        self.cbo_lop.bind("<<ComboboxSelected>>", lambda _e: self._cap_nhat_tab_lop())
        self._tao_chu_thich_mau(thanh_chon_lop)
        self.o_tab_lop = self._tao_luoi_tkb(tab_lop)

        # Tab 2: Theo Giáo viên
        thanh_chon_gv = ttk.Frame(tab_gv)
        thanh_chon_gv.pack(fill=tk.X, pady=(0, 6))
        ttk.Label(thanh_chon_gv, text="Chọn giáo viên:").pack(side=tk.LEFT)
        self.cbo_gv = ttk.Combobox(thanh_chon_gv, state="readonly", width=48)
        self.cbo_gv.pack(side=tk.LEFT, padx=(8, 0))
        self.cbo_gv.bind("<<ComboboxSelected>>", lambda _e: self._cap_nhat_tab_gv())
        self.o_tab_gv = self._tao_luoi_tkb(tab_gv)

        # Tab 3: Theo Phòng / Không gian
        thanh_chon_phong = ttk.Frame(tab_phong)
        thanh_chon_phong.pack(fill=tk.X, pady=(0, 6))
        ttk.Label(thanh_chon_phong, text="Chọn phòng / không gian:").pack(side=tk.LEFT)
        self.cbo_phong = ttk.Combobox(thanh_chon_phong, state="readonly", width=28)
        self.cbo_phong.pack(side=tk.LEFT, padx=(8, 0))
        self.cbo_phong.bind("<<ComboboxSelected>>", lambda _e: self._cap_nhat_tab_phong())
        self.o_tab_phong = self._tao_luoi_tkb(tab_phong)

    @staticmethod
    def _tao_chu_thich_mau(parent: ttk.Frame) -> None:
        """Hiển thị chú thích màu sắc phân biệt các loại tiết trên Tab Lớp."""
        chu_thich = [
            ("Chào cờ", MAU_NEN["chao_co"]),
            ("Sinh hoạt", MAU_NEN["sinh_hoat"]),
            ("Tiết đôi", MAU_NEN["tiet_doi"]),
            ("Tiết thường", MAU_NEN["thuong"]),
        ]
        for ten, mau in chu_thich:
            tk.Label(
                parent,
                text=f" {ten} ",
                bg=mau,
                relief=tk.SOLID,
                borderwidth=1,
                font=("Segoe UI", 8),
            ).pack(side=tk.LEFT, padx=3)

    @staticmethod
    def _tao_luoi_tkb(parent: ttk.Frame) -> dict[tuple[int, int], tk.Label]:
        """Dựng lưới chuẩn Thứ 2-6 x Tiết 1-8 kèm các dòng ngăn Ra chơi và Nghỉ trưa."""
        khung_luoi = ttk.Frame(parent)
        khung_luoi.pack(fill=tk.BOTH, expand=True)

        tieu_de_cot = ["Tiết", "Thứ Hai", "Thứ Ba", "Thứ Tư", "Thứ Năm", "Thứ Sáu"]
        for c, ten in enumerate(tieu_de_cot):
            lbl = tk.Label(
                khung_luoi,
                text=ten,
                bg="#1E3A8A",
                fg="#FFFFFF",
                font=("Segoe UI", 9, "bold"),
                relief=tk.SOLID,
                borderwidth=1,
                pady=4,
            )
            lbl.grid(row=0, column=c, sticky=tk.NSEW)

        cac_hang = [
            ("tiet", 1, "Tiết 1"),
            ("tiet", 2, "Tiết 2"),
            ("ngan", "ra_choi", "Ra chơi sáng (08:40 - 09:10)"),
            ("tiet", 3, "Tiết 3"),
            ("tiet", 4, "Tiết 4"),
            ("ngan", "nghi_trua", "Nghỉ trưa (11:00 - 13:00)"),
            ("tiet", 5, "Tiết 5"),
            ("tiet", 6, "Tiết 6"),
            ("ngan", "ra_choi", "Ra chơi chiều (14:40 - 15:10)"),
            ("tiet", 7, "Tiết 7"),
            ("tiet", 8, "Tiết 8"),
        ]

        o_hien_thi: dict[tuple[int, int], tk.Label] = {}
        for row_idx, hang in enumerate(cac_hang, start=1):
            loai = hang[0]
            if loai == "ngan":
                _, mau_key, noi_dung = hang
                lbl_ngan = tk.Label(
                    khung_luoi,
                    text=noi_dung,
                    bg=MAU_NEN[mau_key],
                    fg="#374151",
                    font=("Segoe UI", 8, "italic"),
                    relief=tk.SOLID,
                    borderwidth=1,
                    pady=2,
                )
                lbl_ngan.grid(row=row_idx, column=0, columnspan=6, sticky=tk.NSEW)
            else:
                _, tiet_so, nhan_tiet = hang
                lbl_tiet = tk.Label(
                    khung_luoi,
                    text=nhan_tiet,
                    bg="#E5E7EB",
                    fg="#111827",
                    font=("Segoe UI", 9, "bold"),
                    relief=tk.SOLID,
                    borderwidth=1,
                    width=8,
                )
                lbl_tiet.grid(row=row_idx, column=0, sticky=tk.NSEW)
                khung_luoi.rowconfigure(row_idx, weight=1)

                for thu in range(2, 7):
                    o_lbl = tk.Label(
                        khung_luoi,
                        text="",
                        bg=MAU_NEN["trong"],
                        fg="#111827",
                        font=("Segoe UI", 8),
                        relief=tk.SOLID,
                        borderwidth=1,
                        justify=tk.CENTER,
                        wraplength=170,
                    )
                    o_lbl.grid(row=row_idx, column=thu - 1, sticky=tk.NSEW)
                    o_hien_thi[(thu, tiet_so)] = o_lbl

        khung_luoi.columnconfigure(0, weight=0)
        for col in range(1, 6):
            khung_luoi.columnconfigure(col, weight=1)

        return o_hien_thi

    def _tu_dong_nap_du_lieu_mac_dinh(self) -> None:
        """Tự động nạp du_lieu_hiep_binh.json nếu tồn tại trong thư mục hiện tại."""
        mac_dinh = self.thu_muc_goc / "du_lieu_hiep_binh.json"
        if mac_dinh.exists():
            self._nap_du_lieu(mac_dinh)

    def _chon_file_du_lieu(self) -> None:
        """Mở hộp thoại chọn file JSON dữ liệu trường học."""
        duong_dan = filedialog.askopenfilename(
            title="Chọn file dữ liệu trường học",
            initialdir=str(self.thu_muc_goc),
            filetypes=[("JSON files", "*.json"), ("All files", "*.*")],
        )
        if duong_dan:
            self._nap_du_lieu(Path(duong_dan))

    def _nap_du_lieu(self, duong_dan: Path) -> None:
        """Đọc dữ liệu trường học và cập nhật danh sách lựa chọn ở 3 tab."""
        try:
            with duong_dan.open("r", encoding="utf-8") as f:
                data = json.load(f)
            # Kiểm tra các khóa cơ bản
            for khoa in ("truong", "khung_gio", "mon_hoc", "khoi", "lop", "giao_vien"):
                if khoa not in data:
                    raise ValueError(f"Thiếu khóa bắt buộc '{khoa}' trong file dữ liệu.")
        except Exception as exc:
            messagebox.showerror("Lỗi đọc dữ liệu", f"Không thể đọc file:\n{exc}")
            return

        self.du_lieu = data
        self.duong_dan_du_lieu_var.set(str(duong_dan))
        self.ten_mon = {m["ma"]: m["ten"] for m in data["mon_hoc"]}
        self.ten_mon["CHAO_CO"] = "Chào cờ"
        self.ten_mon["SINH_HOAT"] = "Sinh hoạt lớp"
        self.ten_gv = {g["ma"]: g["ho_ten"] for g in data["giao_vien"]}
        self.mon_gv = {g["ma"]: g["mon"] for g in data["giao_vien"]}
        self.so_tiet_ngay_lop = {l["ma"]: int(l["so_tiet_ngay"]) for l in data["lop"]}

        ds_lop = [l["ma"] for l in data["lop"]]
        self.cbo_lop["values"] = ds_lop
        if ds_lop:
            self.cbo_lop.current(0)

        ds_phong = [p["ma"] for p in data.get("khong_gian", [])]
        if "SAN_TRUONG" not in ds_phong:
            ds_phong.append("SAN_TRUONG")
        self.cbo_phong["values"] = ds_phong
        if ds_phong:
            self.cbo_phong.current(0)

        self._cap_nhat_danh_sach_gv_combobox()
        self._lam_moi_tat_ca_tab()

    def _cap_nhat_danh_sach_gv_combobox(self) -> None:
        """Cập nhật danh sách GV kèm môn và tổng số tiết dạy thực tế."""
        if not self.du_lieu:
            return
        tai_gv: Counter[str] = Counter()
        if self.ket_qua_hien_tai:
            for item in self.ket_qua_hien_tai.get("tkb", []):
                if item.get("mon") not in {"CHAO_CO", "SINH_HOAT"} and item.get("gv"):
                    tai_gv[item["gv"]] += 1

        idx_cu = max(0, self.cbo_gv.current())
        ds_gv_hien_thi = [
            f"{g['ma']} - {g['ho_ten']} ({g['mon']}, {tai_gv.get(g['ma'], 0)} tiết)"
            for g in self.du_lieu["giao_vien"]
        ]
        self.cbo_gv["values"] = ds_gv_hien_thi
        if ds_gv_hien_thi:
            self.cbo_gv.current(min(idx_cu, len(ds_gv_hien_thi) - 1))

    def _doc_tham_so_tu_ui(self) -> dict[str, Any]:
        """Đọc và kiểm tra tính hợp lệ của tham số GA từ các ô nhập."""
        hat_giong = int(self.var_hat_giong.get().strip())
        quan_the = int(self.var_quan_the.get().strip())
        so_the_he = int(self.var_so_the_he.get().strip())
        lai_ghep = float(self.var_lai_ghep.get().strip())
        dot_bien = float(self.var_dot_bien.get().strip())
        uu_tu = int(self.var_uu_tu.get().strip())

        if quan_the < 4 or so_the_he < 1 or uu_tu < 0 or uu_tu > quan_the:
            raise ValueError("Tham số quần thể / thế hệ / ưu tú không hợp lệ.")
        if not (0.0 <= lai_ghep <= 1.0 and 0.0 <= dot_bien <= 1.0):
            raise ValueError("Tỉ lệ lai ghép và đột biến phải nằm trong [0, 1].")

        return {
            "hat_giong": hat_giong,
            "tham_so": {
                "kich_thuoc_quan_the": quan_the,
                "so_the_he": so_the_he,
                "ti_le_lai_ghep": lai_ghep,
                "ti_le_dot_bien": dot_bien,
                "so_ca_the_uu_tu": uu_tu,
            },
        }

    def _bat_dau_chay_ga(self) -> None:
        """Khởi chạy GA trong luồng phụ để giao diện luôn mượt."""
        if self.dang_chay:
            return
        if self.du_lieu is None:
            messagebox.showwarning("Thiếu dữ liệu", "Vui lòng chọn file dữ liệu đầu vào trước.")
            return

        try:
            cau_hinh = self._doc_tham_so_tu_ui()
        except ValueError as exc:
            messagebox.showerror("Tham số không hợp lệ", str(exc))
            return

        self.dang_chay = True
        self.su_kien_dung = threading.Event()
        self.lich_su_fitness.clear()
        self.thoi_diem_bat_dau = time.perf_counter()

        so_the_he_max = cau_hinh["tham_so"]["so_the_he"]
        self.thanh_tien_trinh.configure(maximum=so_the_he_max, value=0)
        self.var_the_he.set(f"Thế hệ: 0 / {so_the_he_max}")
        self.var_best_fit.set("Best Fitness: -")
        self.var_avg_fit.set("Avg Fitness: -")
        self.var_thoi_gian.set("Thời gian: 0.0s")
        self._ve_bieu_do()

        self.btn_chay.configure(state=tk.DISABLED)
        self.btn_mo.configure(state=tk.DISABLED)
        self.btn_luu.configure(state=tk.DISABLED)
        self.btn_dung.configure(state=tk.NORMAL)

        du_lieu_copy = self.du_lieu
        tham_so = cau_hinh["tham_so"]
        hat_giong = cau_hinh["hat_giong"]
        dung_event = self.su_kien_dung

        def tac_vu_ga() -> None:
            try:
                engine = GAEngine(du_lieu_copy, tham_so=tham_so, hat_giong=hat_giong)
                ket_qua = engine.chay(
                    bao_cao=lambda info: self.hang_doi.put(("progress", info)),
                    dung=dung_event,
                )
                self.hang_doi.put(("done", ket_qua))
            except Exception as exc:
                self.hang_doi.put(("error", str(exc)))

        threading.Thread(target=tac_vu_ga, daemon=True).start()

    def _dung_ga_som(self) -> None:
        """Kích hoạt cờ dừng sớm cho GAEngine."""
        if self.su_kien_dung is not None:
            self.su_kien_dung.set()
            self.btn_dung.configure(state=tk.DISABLED)

    def _xu_ly_hang_doi(self) -> None:
        """Đọc thông điệp từ luồng GA định kỳ mỗi 100ms để cập nhật UI an toàn."""
        try:
            while True:
                loai, du_lieu_msg = self.hang_doi.get_nowait()
                if loai == "progress":
                    self._cap_nhat_tien_trinh(du_lieu_msg)
                elif loai == "done":
                    self._hoan_tat_chay_ga(du_lieu_msg)
                elif loai == "error":
                    self._ket_thuc_trang_thai_chay()
                    messagebox.showerror("Lỗi khi chạy GA", str(du_lieu_msg))
        except queue.Empty:
            pass

        if self.dang_chay:
            thoi_gian = time.perf_counter() - self.thoi_diem_bat_dau
            self.var_thoi_gian.set(f"Thời gian: {thoi_gian:.1f}s")

        self.root.after(100, self._xu_ly_hang_doi)

    def _cap_nhat_tien_trinh(self, info: dict[str, Any]) -> None:
        """Cập nhật thanh tiến trình, các nhãn số liệu và dữ liệu biểu đồ."""
        the_he = int(info["the_he"])
        so_the_he_max = int(self.thanh_tien_trinh["maximum"])
        best = float(info["fitness_tot_nhat"])
        avg = float(info["fitness_trung_binh"])

        self.thanh_tien_trinh["value"] = the_he
        self.var_the_he.set(f"Thế hệ: {the_he} / {so_the_he_max}")
        self.var_best_fit.set(f"Best Fitness: {best:.1f}")
        self.var_avg_fit.set(f"Avg Fitness: {avg:.2f}")

        self.lich_su_fitness.append((the_he, best))
        self._ve_bieu_do()

    def _ket_thuc_trang_thai_chay(self) -> None:
        """Khôi phục trạng thái nút sau khi GA kết thúc hoặc bị dừng."""
        self.dang_chay = False
        self.btn_chay.configure(state=tk.NORMAL)
        self.btn_mo.configure(state=tk.NORMAL)
        self.btn_luu.configure(state=tk.NORMAL)
        self.btn_dung.configure(state=tk.DISABLED)

    def _hoan_tat_chay_ga(self, ket_qua: dict[str, Any]) -> None:
        """Hiển thị kết quả GA mới nhất lên báo cáo kiểm định và 3 tab TKB."""
        self._ket_thuc_trang_thai_chay()
        thoi_gian = time.perf_counter() - self.thoi_diem_bat_dau
        self.var_thoi_gian.set(f"Thời gian: {thoi_gian:.1f}s")
        self._nap_ket_qua_tkb(ket_qua)

    def _ve_bieu_do(self) -> None:
        """Vẽ biểu đồ đường theo dõi Best Fitness qua các thế hệ bằng tk.Canvas."""
        cv = self.canvas_bieu_do
        cv.delete("all")
        w = max(cv.winfo_width(), 300)
        h = max(cv.winfo_height(), 120)

        pad_l, pad_r, pad_t, pad_b = 58, 18, 14, 22
        plot_w = max(w - pad_l - pad_r, 10)
        plot_h = max(h - pad_t - pad_b, 10)

        # Vẽ khung trục tọa độ
        cv.create_line(pad_l, pad_t, pad_l, h - pad_b, fill="#9CA3AF")
        cv.create_line(pad_l, h - pad_b, w - pad_r, h - pad_b, fill="#9CA3AF")

        if not self.lich_su_fitness:
            cv.create_text(
                w // 2, h // 2, text="Chưa có dữ liệu biểu đồ fitness", fill="#6B7280", font=("Segoe UI", 9)
            )
            return

        vals = [v for _, v in self.lich_su_fitness]
        v_min, v_max = min(vals), max(vals)
        if v_max == v_min:
            v_max = v_min + 1.0

        the_he_max = max(self.lich_su_fitness[-1][0], 1)

        cv.create_text(pad_l - 6, pad_t + 4, text=f"{v_max:.0f}", anchor=tk.E, font=("Segoe UI", 8), fill="#4B5563")
        cv.create_text(pad_l - 6, h - pad_b - 4, text=f"{v_min:.0f}", anchor=tk.E, font=("Segoe UI", 8), fill="#4B5563")
        cv.create_text(w - pad_r, h - 8, text=f"Thế hệ {the_he_max}", anchor=tk.E, font=("Segoe UI", 8), fill="#4B5563")

        diem: list[float] = []
        for gen, val in self.lich_su_fitness:
            x = pad_l + (gen / the_he_max) * plot_w if the_he_max > 0 else pad_l
            y = pad_t + (1.0 - (val - v_min) / (v_max - v_min)) * plot_h
            diem.extend([x, y])

        if len(diem) >= 4:
            cv.create_line(*diem, fill="#2563EB", width=2)
        elif len(diem) == 2:
            x, y = diem
            cv.create_oval(x - 3, y - 3, x + 3, y + 3, fill="#2563EB", outline="#2563EB")

    def _nap_ket_qua_tkb(self, ket_qua: dict[str, Any]) -> None:
        """Nạp kết quả TKB, chạy validator.kiem_tra() và cập nhật giao diện."""
        if self.du_lieu is None:
            return
        self.ket_qua_hien_tai = ket_qua
        bao_cao = kiem_tra(self.du_lieu, ket_qua)
        self._hien_thi_kiem_dinh(bao_cao)
        self._cap_nhat_danh_sach_gv_combobox()
        self._lam_moi_tat_ca_tab()

    def _hien_thi_kiem_dinh(self, bao_cao: dict[str, Any]) -> None:
        """Hiển thị tổng lỗi cứng, 12 mục cứng, 2 mục mềm và fitness ở cột trái."""
        cung = bao_cao["cung"]
        mem = bao_cao["mem"]
        tong_cung = sum(cung.values())
        fitness = bao_cao["fitness"]

        mau_chu = "#047857" if tong_cung == 0 else "#B91C1C"
        self.lbl_tom_tat_loi.configure(foreground=mau_chu)
        self.var_tom_tat_loi.set(f"Tổng lỗi cứng: {tong_cung} | Fitness: {fitness:.1f}")

        dong = ["=== RÀNG BUỘC CỨNG (12 mục) ==="]
        for khoa, nhan in NHAN_LOI_CUNG:
            dong.append(f"- {nhan}: {cung.get(khoa, 0)}")
        dong.append("")
        dong.append("=== RÀNG BUỘC MỀM (2 mục) ===")
        for khoa, nhan in NHAN_LOI_MEM:
            dong.append(f"- {nhan}: {mem.get(khoa, 0)}")

        self.txt_kiem_dinh.configure(state=tk.NORMAL)
        self.txt_kiem_dinh.delete("1.0", tk.END)
        self.txt_kiem_dinh.insert("1.0", "\n".join(dong))
        self.txt_kiem_dinh.configure(state=tk.DISABLED)

    def _mo_file_ket_qua(self) -> None:
        """Mở file ket_qua_tkb.json (hoặc file JSON khác) và kiểm định độc lập."""
        if self.du_lieu is None:
            messagebox.showwarning("Thiếu dữ liệu", "Cần nạp dữ liệu trường học trước.")
            return

        mac_dinh = self.thu_muc_goc / "ket_qua_tkb.json"
        if mac_dinh.exists():
            duong_dan = str(mac_dinh)
        else:
            duong_dan = filedialog.askopenfilename(
                title="Mở file kết quả TKB",
                initialdir=str(self.thu_muc_goc),
                filetypes=[("JSON files", "*.json"), ("All files", "*.*")],
            )
        if not duong_dan:
            return

        try:
            with Path(duong_dan).open("r", encoding="utf-8") as f:
                ket_qua = json.load(f)
            if "tkb" not in ket_qua:
                raise ValueError("File JSON không chứa danh sách 'tkb'.")
            self._nap_ket_qua_tkb(ket_qua)
        except Exception as exc:
            messagebox.showerror("Lỗi mở kết quả", f"Không thể mở file kết quả:\n{exc}")

    def _luu_file_ket_qua(self) -> None:
        """Lưu kết quả thời khóa biểu hiện tại ra file JSON qua models.luu_ket_qua_tkb."""
        if self.ket_qua_hien_tai is None or self.du_lieu is None:
            messagebox.showinfo("Chưa có kết quả", "Hãy chạy GA hoặc mở một kết quả trước khi lưu.")
            return

        duong_dan = filedialog.asksaveasfilename(
            title="Lưu kết quả TKB",
            initialdir=str(self.thu_muc_goc),
            initialfile="ket_qua_tkb.json",
            defaultextension=".json",
            filetypes=[("JSON files", "*.json")],
        )
        if not duong_dan:
            return

        bao_cao = kiem_tra(self.du_lieu, self.ket_qua_hien_tai)
        luu_ket_qua_tkb(
            duong_dan,
            hat_giong=int(self.ket_qua_hien_tai.get("hat_giong", 2026)),
            so_the_he=int(self.ket_qua_hien_tai.get("so_the_he", 0)),
            fitness=bao_cao["fitness"],
            vi_pham={"cung": bao_cao["cung"], "mem": bao_cao["mem"]},
            tkb=self.ket_qua_hien_tai["tkb"],
        )
        messagebox.showinfo("Đã lưu", f"Đã lưu kết quả TKB tại:\n{duong_dan}")

    def _lam_moi_tat_ca_tab(self) -> None:
        """Cập nhật dữ liệu hiển thị cho cả 3 tab."""
        self._cap_nhat_tab_lop()
        self._cap_nhat_tab_gv()
        self._cap_nhat_tab_phong()

    @staticmethod
    def _dat_o_trong(o_map: dict[tuple[int, int], tk.Label]) -> None:
        """Đưa toàn bộ các ô trên lưới về trạng thái trống."""
        for lbl in o_map.values():
            lbl.configure(text="", bg=MAU_NEN["trong"], fg="#6B7280")

    def _cap_nhat_tab_lop(self) -> None:
        """Hiển thị TKB theo lớp và tô màu Chào cờ, Sinh hoạt, Tiết đôi."""
        self._dat_o_trong(self.o_tab_lop)
        ma_lop = self.cbo_lop.get()
        if not ma_lop or not self.ket_qua_hien_tai:
            return

        ban_ghi = [x for x in self.ket_qua_hien_tai.get("tkb", []) if x.get("lop") == ma_lop]
        theo_o = {(int(x["thu"]), int(x["tiet"])): x for x in ban_ghi}

        # Xác định các ô thuộc tiết đôi hợp lệ (1-2), (3-4), (5-6), (7-8)
        o_tiet_doi: set[tuple[int, int]] = set()
        for thu in range(2, 7):
            for t1, t2 in CAP_TIET_DOI_CHUAN:
                x1, x2 = theo_o.get((thu, t1)), theo_o.get((thu, t2))
                if x1 and x2 and x1["mon"] == x2["mon"] and x1["mon"] not in {"CHAO_CO", "SINH_HOAT"}:
                    o_tiet_doi.add((thu, t1))
                    o_tiet_doi.add((thu, t2))

        for (thu, tiet), lbl in self.o_tab_lop.items():
            x = theo_o.get((thu, tiet))
            if not x:
                continue
            mon = x["mon"]
            gv = x.get("gv") or ""
            ten_mon = self.ten_mon.get(mon, mon)
            ten_gv = self.ten_gv.get(gv, gv)
            gv_str = f"{gv} ({ten_gv})" if gv else "Toàn trường"
            noi_dung = f"{mon} - {ten_mon}\n{gv_str}\n{x.get('khong_gian', '')}"

            if mon == "CHAO_CO":
                mau = MAU_NEN["chao_co"]
            elif mon == "SINH_HOAT":
                mau = MAU_NEN["sinh_hoat"]
            elif (thu, tiet) in o_tiet_doi:
                mau = MAU_NEN["tiet_doi"]
            else:
                mau = MAU_NEN["thuong"]

            lbl.configure(text=noi_dung, bg=mau, fg="#111827")

    def _cap_nhat_tab_gv(self) -> None:
        """Hiển thị TKB theo giáo viên được chọn."""
        self._dat_o_trong(self.o_tab_gv)
        chon = self.cbo_gv.get()
        if not chon or not self.ket_qua_hien_tai:
            return

        ma_gv = chon.split(" - ")[0].strip()
        for x in self.ket_qua_hien_tai.get("tkb", []):
            if x.get("gv") != ma_gv:
                continue
            o = (int(x["thu"]), int(x["tiet"]))
            lbl = self.o_tab_gv.get(o)
            if not lbl:
                continue
            mon = x["mon"]
            ten_mon = self.ten_mon.get(mon, mon)
            mau = MAU_NEN["sinh_hoat"] if mon == "SINH_HOAT" else MAU_NEN["thuong"]
            lbl.configure(
                text=f"Lớp {x['lop']}\n{mon} - {ten_mon}\n{x.get('khong_gian', '')}",
                bg=mau,
                fg="#111827",
            )

    def _cap_nhat_tab_phong(self) -> None:
        """Hiển thị TKB theo phòng/không gian (liệt kê nhiều lớp nếu dùng chung sân)."""
        self._dat_o_trong(self.o_tab_phong)
        ma_phong = self.cbo_phong.get()
        if not ma_phong or not self.ket_qua_hien_tai:
            return

        gom_o: defaultdict[tuple[int, int], list[str]] = defaultdict(list)
        for x in self.ket_qua_hien_tai.get("tkb", []):
            if x.get("khong_gian") == ma_phong:
                o = (int(x["thu"]), int(x["tiet"]))
                gv = x.get("gv") or "Toàn trường"
                gom_o[o].append(f"Lớp {x['lop']} ({x['mon']} - {gv})")

        for o, ds_dong in gom_o.items():
            lbl = self.o_tab_phong.get(o)
            if lbl:
                mau = MAU_NEN["chao_co"] if ma_phong == "SAN_TRUONG" else MAU_NEN["thuong"]
                lbl.configure(text="\n".join(ds_dong), bg=mau, fg="#111827")
