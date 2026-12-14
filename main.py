from __future__ import annotations

import tkinter as tk

from gui_app import UngDungTKB


def main() -> None:
    """Điểm khởi chạy chính cho ứng dụng xếp thời khóa biểu."""
    root = tk.Tk()
    UngDungTKB(root)
    root.mainloop()


if __name__ == "__main__":
    main()
