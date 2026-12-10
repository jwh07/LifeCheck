"""
LifeCheck - 생활용품 사용 기간 관리 프로그램 (app.py)
담당: 전체 프로그램 구성 및 기본 GUI 화면 제작 (전원희) + 기능 1 (생활용품 등록 및 관리)

[디자인 컨셉]
- 화이트 배경(#FFFFFF, #F8FAFC)에 연한 하늘색(#E0F2FE, #0284C7)을 포인트로 한 모던 데스크톱 UI
- 왼쪽 사이드바 (대시보드, 전체 제품, 기간 임박, 기간 만료, 사용 완료 이력, 설정)
- 메인 화면 상단 헤더 및 요약 카드
- 기능 1: 생활용품 목록(Treeview) 조회, 신규 등록(Modal), 수정, 삭제(CSV 연동)
- 사용 기간 계산, 검색 및 맞춤 알림, 사용 완료 이력 및 재등록
"""

import calendar
import csv
import ctypes
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
from datetime import date, datetime, timedelta
import product_manager
import data_manager

# ================= 색상 및 스타일 상수 =================
COLOR_BG_WHITE = "#FFFFFF"
COLOR_BG_SUB = "#F8FAFC"
COLOR_BG_ALT = "#F1F5F9"
COLOR_BORDER = "#E2E8F0"

COLOR_POINT_SKY = "#0284C7"       # 주요 포인트 하늘색
COLOR_LIGHT_SKY = "#E0F2FE"       # 연한 하늘색 배경
COLOR_HOVER_SKY = "#BAE6FD"       # 버튼 호버 하늘색
COLOR_DEEP_NAVY = "#0F172A"       # 진한 텍스트 네이비
COLOR_MUTED_GRAY = "#64748B"      # 보조 텍스트 회색

COLOR_DANGER_RED = "#EF4444"      # 삭제/위험 색상
COLOR_WARNING_AMBER = "#F59E0B"   # 주의 색상

DEFAULT_CATEGORIES = ["화장품", "세정용품", "위생용품", "의약외품", "생활기타"]
CUSTOM_CATEGORY_OPTION = "직접 추가"


def enable_dpi_awareness() -> None:
    """Windows 고해상도(HiDPI) 디스플레이에서 UI가 흐릿하게 번지는 현상을 방지합니다."""
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


def get_dpi_scale(widget: tk.Misc) -> float:
    """현재 모니터의 DPI 배율(1.0 = 96 DPI)을 반환합니다."""
    try:
        return max(1.0, widget.winfo_fpixels("1i") / 96.0)
    except Exception:
        return 1.0


def center_toplevel(win: tk.Toplevel, parent: tk.Misc) -> None:
    """팝업 창을 부모 창 중앙에 배치합니다."""
    win.update_idletasks()
    parent_x = parent.winfo_rootx()
    parent_y = parent.winfo_rooty()
    parent_w = parent.winfo_width()
    parent_h = parent.winfo_height()
    w = win.winfo_reqwidth()
    h = win.winfo_reqheight()
    x = max(0, parent_x + (parent_w - w) // 2)
    y = max(0, parent_y + (parent_h - h) // 2)
    win.geometry(f"{w}x{h}+{x}+{y}")


class CalendarDialog(tk.Toplevel):
    """외부 패키지 없이 동작하는 모던 달력 날짜 선택 팝업"""
    def __init__(self, parent: tk.Misc, initial_date: str = "", title: str = "날짜 선택"):
        super().__init__(parent)
        self.title(title)
        self.resizable(False, False)
        self.configure(bg=COLOR_BG_WHITE)
        self.result = None
        self.scale = get_dpi_scale(self)

        today = date.today()
        self.selected_date = today
        if initial_date:
            try:
                self.selected_date = datetime.strptime(initial_date.strip(), "%Y-%m-%d").date()
            except ValueError:
                pass

        self.view_year = self.selected_date.year
        self.view_month = self.selected_date.month

        self.transient(parent)
        self.grab_set()
        self._build_ui()
        self._render_days()
        center_toplevel(self, parent)

    def s(self, px: int) -> int:
        return max(1, int(round(px * self.scale)))

    def _build_ui(self):
        pad = self.s(14)
        header = tk.Frame(self, bg=COLOR_LIGHT_SKY, padx=pad, pady=self.s(10))
        header.pack(fill=tk.X)

        tk.Button(
            header,
            text="◀",
            font=("Malgun Gothic", 9, "bold"),
            bg=COLOR_BG_WHITE,
            fg=COLOR_POINT_SKY,
            relief="flat",
            padx=self.s(8),
            pady=self.s(2),
            cursor="hand2",
            command=self._prev_month
        ).pack(side=tk.LEFT)

        self.lbl_ym = tk.Label(
            header,
            text="",
            font=("Malgun Gothic", 11, "bold"),
            bg=COLOR_LIGHT_SKY,
            fg=COLOR_DEEP_NAVY
        )
        self.lbl_ym.pack(side=tk.LEFT, expand=True)

        tk.Button(
            header,
            text="▶",
            font=("Malgun Gothic", 9, "bold"),
            bg=COLOR_BG_WHITE,
            fg=COLOR_POINT_SKY,
            relief="flat",
            padx=self.s(8),
            pady=self.s(2),
            cursor="hand2",
            command=self._next_month
        ).pack(side=tk.RIGHT)

        body = tk.Frame(self, bg=COLOR_BG_WHITE, padx=pad, pady=self.s(10))
        body.pack(fill=tk.BOTH, expand=True)

        weekdays = [
            ("일", COLOR_DANGER_RED), ("월", COLOR_MUTED_GRAY), ("화", COLOR_MUTED_GRAY),
            ("수", COLOR_MUTED_GRAY), ("목", COLOR_MUTED_GRAY), ("금", COLOR_MUTED_GRAY), ("토", COLOR_POINT_SKY),
        ]
        for col, (name, color) in enumerate(weekdays):
            tk.Label(
                body,
                text=name,
                font=("Malgun Gothic", 9, "bold"),
                bg=COLOR_BG_WHITE,
                fg=color,
                width=4
            ).grid(row=0, column=col, pady=(0, self.s(6)))

        self.days_frame = tk.Frame(body, bg=COLOR_BG_WHITE)
        self.days_frame.grid(row=1, column=0, columnspan=7)

        footer = tk.Frame(self, bg=COLOR_BG_SUB, padx=pad, pady=self.s(10))
        footer.pack(fill=tk.X)

        tk.Button(
            footer,
            text="오늘",
            font=("Malgun Gothic", 9, "bold"),
            bg=COLOR_LIGHT_SKY,
            fg=COLOR_POINT_SKY,
            relief="flat",
            padx=self.s(12),
            pady=self.s(4),
            cursor="hand2",
            command=self._pick_today
        ).pack(side=tk.LEFT)

        tk.Button(
            footer,
            text="취소",
            font=("Malgun Gothic", 9),
            bg=COLOR_BORDER,
            fg=COLOR_DEEP_NAVY,
            relief="flat",
            padx=self.s(12),
            pady=self.s(4),
            cursor="hand2",
            command=self.destroy
        ).pack(side=tk.RIGHT)

    def _render_days(self):
        for w in self.days_frame.winfo_children():
            w.destroy()

        self.lbl_ym.config(text=f"{self.view_year}년 {self.view_month}월")
        cal = calendar.Calendar(firstweekday=6)
        weeks = cal.monthdatescalendar(self.view_year, self.view_month)
        today = date.today()

        for r, week in enumerate(weeks):
            for c, d in enumerate(week):
                in_month = (d.month == self.view_month)
                is_selected = (d == self.selected_date)
                is_today = (d == today)

                if is_selected:
                    bg = COLOR_POINT_SKY
                    fg = "#FFFFFF"
                elif is_today:
                    bg = COLOR_LIGHT_SKY
                    fg = COLOR_POINT_SKY
                else:
                    bg = COLOR_BG_WHITE
                    if not in_month:
                        fg = "#CBD5E1"
                    elif c == 0:
                        fg = COLOR_DANGER_RED
                    elif c == 6:
                        fg = COLOR_POINT_SKY
                    else:
                        fg = COLOR_DEEP_NAVY

                btn = tk.Button(
                    self.days_frame,
                    text=str(d.day),
                    font=("Malgun Gothic", 9, "bold" if (is_selected or is_today) else "normal"),
                    width=4,
                    bg=bg,
                    fg=fg,
                    activebackground=COLOR_HOVER_SKY,
                    activeforeground=COLOR_DEEP_NAVY,
                    relief="flat",
                    pady=self.s(4),
                    cursor="hand2",
                    command=lambda picked=d: self._select_date(picked)
                )
                btn.grid(row=r, column=c, padx=1, pady=1)

    def _prev_month(self):
        if self.view_month == 1:
            self.view_year -= 1
            self.view_month = 12
        else:
            self.view_month -= 1
        self._render_days()

    def _next_month(self):
        if self.view_month == 12:
            self.view_year += 1
            self.view_month = 1
        else:
            self.view_month += 1
        self._render_days()

    def _pick_today(self):
        self._select_date(date.today())

    def _select_date(self, picked: date):
        self.result = picked.strftime("%Y-%m-%d")
        self.destroy()


class ProductDialog(tk.Toplevel):
    """제품 등록 및 수정을 위한 팝업 대화상자"""
    def __init__(self, parent, title="제품 등록", initial_data=None, available_categories=None):
        super().__init__(parent)
        self.title(title)
        self.resizable(False, False)
        self.configure(bg=COLOR_BG_WHITE)
        self.result = None
        self.initial_data = initial_data
        self.scale = get_dpi_scale(self)

        base_cats = list(available_categories or DEFAULT_CATEGORIES)
        if CUSTOM_CATEGORY_OPTION not in base_cats:
            base_cats.append(CUSTOM_CATEGORY_OPTION)
        self.category_options = base_cats

        # 부모 창 중앙에 위치 설정
        self.transient(parent)
        self.grab_set()

        self.create_widgets()
        self._populate_initial_data()
        self._update_end_date_preview()
        center_toplevel(self, parent)

    def s(self, px: int) -> int:
        return max(1, int(round(px * self.scale)))

    def _make_entry(self, parent) -> tk.Entry:
        return tk.Entry(
            parent,
            font=("Malgun Gothic", 10),
            bg=COLOR_BG_WHITE,
            fg=COLOR_DEEP_NAVY,
            relief="flat",
            highlightthickness=1,
            highlightbackground=COLOR_BORDER,
            highlightcolor=COLOR_POINT_SKY,
        )

    def create_widgets(self):
        # 헤더 프레임
        header = tk.Frame(self, bg=COLOR_LIGHT_SKY, padx=self.s(20), pady=self.s(14))
        header.pack(fill=tk.X)

        tk.Label(
            header,
            text="✨ " + self.title(),
            font=("Malgun Gothic", 12, "bold"),
            bg=COLOR_LIGHT_SKY,
            fg=COLOR_POINT_SKY
        ).pack(side=tk.LEFT)

        # 본문 입력 폼 프레임
        form = tk.Frame(self, bg=COLOR_BG_WHITE, padx=self.s(24), pady=self.s(18), width=self.s(460))
        form.pack(fill=tk.BOTH, expand=True)

        # 1. 제품명
        tk.Label(form, text="제품명 *", font=("Malgun Gothic", 9, "bold"), bg=COLOR_BG_WHITE, fg=COLOR_DEEP_NAVY).pack(anchor="w", pady=(0, self.s(4)))
        self.entry_name = self._make_entry(form)
        self.entry_name.pack(fill=tk.X, pady=(0, self.s(12)), ipady=self.s(5))

        # 2. 제품 분류 (맨 아래 '직접 추가')
        tk.Label(form, text="제품 분류 *", font=("Malgun Gothic", 9, "bold"), bg=COLOR_BG_WHITE, fg=COLOR_DEEP_NAVY).pack(anchor="w", pady=(0, self.s(4)))
        self.combo_category = ttk.Combobox(
            form,
            values=self.category_options,
            font=("Malgun Gothic", 10),
            state="readonly"
        )
        self.combo_category.pack(fill=tk.X, pady=(0, self.s(6)), ipady=self.s(3))
        self.combo_category.set(self.category_options[0])
        self.combo_category.bind("<<ComboboxSelected>>", self._on_category_change)

        # 직접 추가 입력 영역
        self.custom_cat_frame = tk.Frame(form, bg=COLOR_BG_WHITE)
        tk.Label(
            self.custom_cat_frame,
            text="추가할 분류명 *",
            font=("Malgun Gothic", 8, "bold"),
            bg=COLOR_BG_WHITE,
            fg=COLOR_POINT_SKY,
        ).pack(anchor="w", pady=(self.s(2), self.s(3)))
        self.entry_custom_category = self._make_entry(self.custom_cat_frame)
        self.entry_custom_category.pack(fill=tk.X, ipady=self.s(5))

        # 3. 구매일 또는 개봉일 (직접 입력 + 오늘 + 달력)
        date_header = tk.Frame(form, bg=COLOR_BG_WHITE)
        date_header.pack(fill=tk.X, pady=(self.s(8), self.s(4)))
        tk.Label(date_header, text="구매일 또는 개봉일 (YYYY-MM-DD) *", font=("Malgun Gothic", 9, "bold"), bg=COLOR_BG_WHITE, fg=COLOR_DEEP_NAVY).pack(side=tk.LEFT)

        tk.Button(
            date_header,
            text="📅 달력",
            font=("Malgun Gothic", 8, "bold"),
            bg=COLOR_LIGHT_SKY,
            fg=COLOR_POINT_SKY,
            relief="flat",
            padx=self.s(8),
            pady=self.s(2),
            cursor="hand2",
            command=self._pick_open_date_calendar
        ).pack(side=tk.RIGHT, padx=(self.s(4), 0))

        tk.Button(
            date_header,
            text="오늘 날짜",
            font=("Malgun Gothic", 8),
            bg=COLOR_BG_ALT,
            fg=COLOR_DEEP_NAVY,
            relief="flat",
            padx=self.s(8),
            pady=self.s(2),
            cursor="hand2",
            command=self.set_today
        ).pack(side=tk.RIGHT)

        self.entry_date = self._make_entry(form)
        self.entry_date.pack(fill=tk.X, pady=(0, self.s(12)), ipady=self.s(5))
        self.entry_date.insert(0, date.today().strftime("%Y-%m-%d"))
        self.entry_date.bind("<KeyRelease>", lambda _e: self._update_end_date_preview())

        # 4. 사용 가능 기간 (개월 수 / 일수 직접 입력 / 종료일 직접·달력 선택)
        tk.Label(form, text="사용 가능 기간 *", font=("Malgun Gothic", 9, "bold"), bg=COLOR_BG_WHITE, fg=COLOR_DEEP_NAVY).pack(anchor="w", pady=(0, self.s(4)))

        self.period_mode = tk.StringVar(value="months")
        mode_row = tk.Frame(form, bg=COLOR_BG_WHITE)
        mode_row.pack(fill=tk.X, pady=(0, self.s(8)))

        for text, val in (("개월 수", "months"), ("일수 직접 입력", "days"), ("종료일 (직접/달력)", "end_date")):
            tk.Radiobutton(
                mode_row,
                text=text,
                variable=self.period_mode,
                value=val,
                font=("Malgun Gothic", 9),
                bg=COLOR_BG_WHITE,
                fg=COLOR_DEEP_NAVY,
                activebackground=COLOR_BG_WHITE,
                selectcolor=COLOR_LIGHT_SKY,
                cursor="hand2",
                command=self._on_period_mode_change,
            ).pack(side=tk.LEFT, padx=(0, self.s(10)))

        self.period_input_container = tk.Frame(form, bg=COLOR_BG_WHITE)
        self.period_input_container.pack(fill=tk.X, pady=(0, self.s(6)))

        # (A) 개월 수 입력 (기존 테스트 호환을 위해 속성명 entry_period 유지)
        self.frame_months = tk.Frame(self.period_input_container, bg=COLOR_BG_WHITE)
        self.entry_period = self._make_entry(self.frame_months)
        self.entry_period.pack(side=tk.LEFT, fill=tk.X, expand=True, ipady=self.s(5))
        self.entry_period.bind("<KeyRelease>", lambda _e: self._update_end_date_preview())
        tk.Label(self.frame_months, text=" 개월", font=("Malgun Gothic", 9), bg=COLOR_BG_WHITE, fg=COLOR_MUTED_GRAY).pack(side=tk.LEFT, padx=(self.s(6), 0))

        # (B) 일수 직접 입력
        self.frame_days = tk.Frame(self.period_input_container, bg=COLOR_BG_WHITE)
        self.entry_days = self._make_entry(self.frame_days)
        self.entry_days.pack(side=tk.LEFT, fill=tk.X, expand=True, ipady=self.s(5))
        self.entry_days.bind("<KeyRelease>", lambda _e: self._update_end_date_preview())
        tk.Label(self.frame_days, text=" 일 (예: 14, 45, 90)", font=("Malgun Gothic", 9), bg=COLOR_BG_WHITE, fg=COLOR_MUTED_GRAY).pack(side=tk.LEFT, padx=(self.s(6), 0))

        # (C) 종료일 직접 입력 / 달력 선택
        self.frame_end_date = tk.Frame(self.period_input_container, bg=COLOR_BG_WHITE)
        self.entry_end_date = self._make_entry(self.frame_end_date)
        self.entry_end_date.pack(side=tk.LEFT, fill=tk.X, expand=True, ipady=self.s(5))
        self.entry_end_date.insert(0, (date.today() + timedelta(days=30)).strftime("%Y-%m-%d"))
        self.entry_end_date.bind("<KeyRelease>", lambda _e: self._update_end_date_preview())
        tk.Button(
            self.frame_end_date,
            text="📅 달력에서 선택",
            font=("Malgun Gothic", 9, "bold"),
            bg=COLOR_LIGHT_SKY,
            fg=COLOR_POINT_SKY,
            relief="flat",
            padx=self.s(10),
            pady=self.s(4),
            cursor="hand2",
            command=self._pick_end_date_calendar,
        ).pack(side=tk.LEFT, padx=(self.s(8), 0))

        self.frame_months.pack(fill=tk.X)

        self.lbl_end_preview = tk.Label(
            form,
            text="",
            font=("Malgun Gothic", 8, "bold"),
            bg=COLOR_BG_WHITE,
            fg=COLOR_POINT_SKY,
        )
        self.lbl_end_preview.pack(anchor="w", pady=(self.s(2), self.s(4)))

        # 하단 액션 버튼 프레임
        btn_frame = tk.Frame(self, bg=COLOR_BG_SUB, padx=self.s(20), pady=self.s(12))
        btn_frame.pack(fill=tk.X, side=tk.BOTTOM)

        tk.Button(
            btn_frame,
            text="취소",
            font=("Malgun Gothic", 9),
            bg=COLOR_BORDER,
            fg=COLOR_DEEP_NAVY,
            relief="flat",
            padx=self.s(16),
            pady=self.s(6),
            cursor="hand2",
            command=self.destroy
        ).pack(side=tk.RIGHT, padx=(self.s(6), 0))

        tk.Button(
            btn_frame,
            text="저장하기",
            font=("Malgun Gothic", 9, "bold"),
            bg=COLOR_POINT_SKY,
            fg="#FFFFFF",
            relief="flat",
            padx=self.s(18),
            pady=self.s(6),
            cursor="hand2",
            command=self.on_save
        ).pack(side=tk.RIGHT)

    def _populate_initial_data(self):
        if not self.initial_data:
            return
        self.entry_name.delete(0, tk.END)
        self.entry_name.insert(0, self.initial_data["name"])

        cat = self.initial_data.get("category", "")
        if cat in self.category_options and cat != CUSTOM_CATEGORY_OPTION:
            self.combo_category.set(cat)
        else:
            self.combo_category.set(CUSTOM_CATEGORY_OPTION)
            self._on_category_change()
            self.entry_custom_category.delete(0, tk.END)
            self.entry_custom_category.insert(0, cat)

        self.entry_date.delete(0, tk.END)
        self.entry_date.insert(0, self.initial_data["open_date"])

        months = int(self.initial_data.get("period_months") or 0)
        p_disp = str(self.initial_data.get("period_display") or "")
        end_dt = str(self.initial_data.get("end_date") or "")

        if months > 0:
            self.period_mode.set("months")
            self._on_period_mode_change()
            self.entry_period.delete(0, tk.END)
            self.entry_period.insert(0, str(months))
        elif p_disp.endswith("일") and p_disp[:-1].isdigit():
            self.period_mode.set("days")
            self._on_period_mode_change()
            self.entry_days.delete(0, tk.END)
            self.entry_days.insert(0, p_disp[:-1])
        else:
            self.period_mode.set("end_date")
            self._on_period_mode_change()
            self.entry_end_date.delete(0, tk.END)
            self.entry_end_date.insert(0, end_dt or self.initial_data["open_date"])

    def _resize_to_fit(self):
        self.update_idletasks()
        w = max(self.winfo_reqwidth(), self.s(460))
        h = self.winfo_reqheight()
        self.geometry(f"{w}x{h}")

    def _on_category_change(self, _event=None):
        if self.combo_category.get() == CUSTOM_CATEGORY_OPTION:
            self.custom_cat_frame.pack(fill=tk.X, pady=(0, self.s(4)), after=self.combo_category)
            self.entry_custom_category.focus()
        else:
            self.custom_cat_frame.pack_forget()
        self._resize_to_fit()

    def _on_period_mode_change(self):
        for frame in (self.frame_months, self.frame_days, self.frame_end_date):
            frame.pack_forget()

        mode = self.period_mode.get()
        if mode == "months":
            self.frame_months.pack(fill=tk.X)
            self.entry_period.focus()
        elif mode == "days":
            self.frame_days.pack(fill=tk.X)
            self.entry_days.focus()
        else:
            self.frame_end_date.pack(fill=tk.X)
            self.entry_end_date.focus()
        self._update_end_date_preview()
        self._resize_to_fit()

    def set_today(self):
        self.entry_date.delete(0, tk.END)
        self.entry_date.insert(0, date.today().strftime("%Y-%m-%d"))
        self._update_end_date_preview()

    def _pick_open_date_calendar(self):
        dlg = CalendarDialog(self, initial_date=self.entry_date.get().strip(), title="개봉일 / 구매일 선택")
        self.wait_window(dlg)
        if dlg.result:
            self.entry_date.delete(0, tk.END)
            self.entry_date.insert(0, dlg.result)
            self._update_end_date_preview()

    def _pick_end_date_calendar(self):
        dlg = CalendarDialog(self, initial_date=self.entry_end_date.get().strip(), title="사용 종료일 선택")
        self.wait_window(dlg)
        if dlg.result:
            self.entry_end_date.delete(0, tk.END)
            self.entry_end_date.insert(0, dlg.result)
            self._update_end_date_preview()

    def _update_end_date_preview(self):
        open_str = self.entry_date.get().strip()
        try:
            open_dt = datetime.strptime(open_str, "%Y-%m-%d").date()
        except ValueError:
            self.lbl_end_preview.config(text="개봉일을 YYYY-MM-DD 형식으로 입력하거나 달력으로 선택하세요.", fg=COLOR_MUTED_GRAY)
            return

        mode = self.period_mode.get()
        if mode == "months":
            val = self.entry_period.get().strip()
            if val.isdigit() and int(val) > 0:
                end_str = data_manager.calculate_end_date(open_str, int(val))
                self.lbl_end_preview.config(text=f"📅 예상 사용 종료일: {end_str}", fg=COLOR_POINT_SKY)
            else:
                self.lbl_end_preview.config(text="개월 수를 1 이상의 숫자로 입력해 주세요.", fg=COLOR_MUTED_GRAY)
        elif mode == "days":
            val = self.entry_days.get().strip()
            if val.isdigit() and int(val) > 0:
                end_dt = open_dt + timedelta(days=int(val))
                self.lbl_end_preview.config(text=f"📅 예상 사용 종료일: {end_dt.strftime('%Y-%m-%d')}", fg=COLOR_POINT_SKY)
            else:
                self.lbl_end_preview.config(text="사용 일수를 1 이상의 숫자로 입력해 주세요.", fg=COLOR_MUTED_GRAY)
        else:
            end_str = self.entry_end_date.get().strip()
            try:
                end_dt = datetime.strptime(end_str, "%Y-%m-%d").date()
                diff = (end_dt - open_dt).days
                if diff < 0:
                    self.lbl_end_preview.config(text="⚠️ 종료일이 개봉일보다 빠릅니다.", fg=COLOR_DANGER_RED)
                else:
                    self.lbl_end_preview.config(text=f"📅 설정된 사용 기간: 총 {diff}일 ({end_str}까지)", fg=COLOR_POINT_SKY)
            except ValueError:
                self.lbl_end_preview.config(text="종료일을 YYYY-MM-DD 형식으로 입력하거나 달력으로 선택하세요.", fg=COLOR_MUTED_GRAY)

    def on_save(self):
        name = self.entry_name.get().strip()
        selected_cat = self.combo_category.get().strip()
        if selected_cat == CUSTOM_CATEGORY_OPTION:
            category = self.entry_custom_category.get().strip()
        else:
            category = selected_cat
        open_date = self.entry_date.get().strip()

        # 1. 필수값 누락 검증
        if not name:
            messagebox.showwarning("입력 오류", "제품명을 입력해 주세요.", parent=self)
            self.entry_name.focus()
            return
        if not category or category == CUSTOM_CATEGORY_OPTION:
            messagebox.showwarning("입력 오류", "제품 분류를 선택하거나 추가할 분류명을 입력해 주세요.", parent=self)
            if selected_cat == CUSTOM_CATEGORY_OPTION:
                self.entry_custom_category.focus()
            else:
                self.combo_category.focus()
            return
        if not open_date:
            messagebox.showwarning("입력 오류", "구매일 또는 개봉일을 입력해 주세요.", parent=self)
            self.entry_date.focus()
            return

        # 2. 날짜 형식 검증 (YYYY-MM-DD)
        try:
            open_dt = datetime.strptime(open_date, "%Y-%m-%d").date()
        except ValueError:
            messagebox.showwarning(
                "날짜 형식 오류",
                "날짜 형식이 올바르지 않습니다.\n'YYYY-MM-DD' 형식으로 입력해 주세요. (예: 2026-10-01)",
                parent=self
            )
            self.entry_date.focus()
            return

        # 3. 사용 가능 기간 검증 (개월 수 / 일수 / 종료일)
        mode = self.period_mode.get()
        period_months = 0
        end_date_str = ""
        period_display = ""

        if mode == "months":
            period_str = self.entry_period.get().strip()
            if not period_str:
                messagebox.showwarning("입력 오류", "사용 가능 기간을 입력해 주세요.", parent=self)
                self.entry_period.focus()
                return
            try:
                period_months = int(period_str)
                if period_months <= 0:
                    raise ValueError
            except ValueError:
                messagebox.showwarning("숫자 입력 오류", "사용 가능 기간은 1 이상의 정수로 입력해 주세요. (예: 6)", parent=self)
                self.entry_period.focus()
                return
            end_date_str = data_manager.calculate_end_date(open_date, period_months)
            period_display = f"{period_months}개월"

        elif mode == "days":
            days_str = self.entry_days.get().strip()
            try:
                days_val = int(days_str)
                if days_val <= 0:
                    raise ValueError
            except ValueError:
                messagebox.showwarning("숫자 입력 오류", "사용 일수는 1 이상의 정수로 입력해 주세요. (예: 45)", parent=self)
                self.entry_days.focus()
                return
            end_date_str = (open_dt + timedelta(days=days_val)).strftime("%Y-%m-%d")
            period_display = f"{days_val}일"

        else:
            end_date_str = self.entry_end_date.get().strip()
            try:
                end_dt = datetime.strptime(end_date_str, "%Y-%m-%d").date()
            except ValueError:
                messagebox.showwarning(
                    "날짜 형식 오류",
                    "종료일 형식이 올바르지 않습니다.\n'YYYY-MM-DD' 형식으로 입력하거나 달력에서 선택해 주세요.",
                    parent=self
                )
                self.entry_end_date.focus()
                return
            diff_days = (end_dt - open_dt).days
            if diff_days < 0:
                messagebox.showwarning("기간 오류", "사용 종료일은 구매일/개봉일보다 빠를 수 없습니다.", parent=self)
                self.entry_end_date.focus()
                return
            period_display = f"{diff_days}일 (종료일 지정)"

        self.result = {
            "name": name,
            "category": category,
            "open_date": open_date,
            "period_months": period_months,
            "end_date": end_date_str,
            "period_display": period_display,
        }
        self.destroy()


class LifeCheckUI:
    """LifeCheck 메인 윈도우 UI 클래스"""
    def __init__(self, root: tk.Tk):
        self.root = root
        self.scale = get_dpi_scale(self.root)
        self.root.title("LifeCheck - 생활용품 사용 기간 관리 프로그램")
        self.root.geometry(f"{self.s(1180)}x{self.s(720)}")
        self.root.minsize(self.s(1020), self.s(620))
        self.root.configure(bg=COLOR_BG_SUB)

        # 현재 활성화된 메뉴 이름
        self.current_menu = "전체 제품"
        self.menu_buttons = {}
        self.category_buttons = {}

        # 데이터 저장소 초기화
        product_manager.init_storage()

        # UI 스타일 설정
        self.setup_styles()

        # 레이아웃 생성
        self.create_layout()

        # 첫 화면(전체 제품) 표시
        self.switch_view("전체 제품")
        self.root.after_idle(self.show_startup_alert)

    def s(self, px: int) -> int:
        """DPI 배율에 맞게 픽셀 치수를 보정합니다."""
        return max(1, int(round(px * self.scale)))

    def setup_styles(self):
        style = ttk.Style()
        style.theme_use("clam")

        # Treeview 스타일 (모던 화이트 & 하늘색 포인트)
        style.configure(
            "Treeview.Heading",
            font=("Malgun Gothic", 9, "bold"),
            background=COLOR_LIGHT_SKY,
            foreground=COLOR_DEEP_NAVY,
            relief="flat",
            borderwidth=0,
            padding=self.s(7)
        )
        style.map("Treeview.Heading", background=[("active", COLOR_HOVER_SKY)])

        style.configure(
            "Treeview",
            font=("Malgun Gothic", 9),
            background=COLOR_BG_WHITE,
            fieldbackground=COLOR_BG_WHITE,
            foreground=COLOR_DEEP_NAVY,
            rowheight=self.s(34),
            bordercolor=COLOR_BORDER,
            borderwidth=0
        )
        style.map(
            "Treeview",
            background=[("selected", COLOR_LIGHT_SKY)],
            foreground=[("selected", COLOR_POINT_SKY)]
        )

        style.configure(
            "TCombobox",
            padding=self.s(3),
            bordercolor=COLOR_BORDER,
            arrowsize=self.s(13)
        )

    def create_layout(self):
        # 1. 왼쪽 사이드바
        self.sidebar = tk.Frame(self.root, bg=COLOR_BG_WHITE, width=self.s(220), highlightthickness=1, highlightbackground=COLOR_BORDER)
        self.sidebar.pack(side=tk.LEFT, fill=tk.Y)
        self.sidebar.pack_propagate(False)

        # 사이드바 로고 영역
        logo_frame = tk.Frame(self.sidebar, bg=COLOR_BG_WHITE, height=self.s(78), padx=self.s(20), pady=self.s(15))
        logo_frame.pack(fill=tk.X)
        logo_frame.pack_propagate(False)

        tk.Label(
            logo_frame,
            text="✨ LifeCheck",
            font=("Malgun Gothic", 14, "bold"),
            bg=COLOR_BG_WHITE,
            fg=COLOR_POINT_SKY
        ).pack(anchor="w")

        tk.Label(
            logo_frame,
            text="생활용품 사용 기간 관리",
            font=("Malgun Gothic", 8),
            bg=COLOR_BG_WHITE,
            fg=COLOR_MUTED_GRAY
        ).pack(anchor="w")

        # 구분선
        tk.Frame(self.sidebar, bg=COLOR_BORDER, height=1).pack(fill=tk.X, padx=self.s(10), pady=(0, self.s(10)))

        # 사이드바 메뉴 목록
        menu_items = [
            ("📊 대시보드", "대시보드"),
            ("📦 전체 제품", "전체 제품"),
            ("⚠️ 기간 임박", "기간 임박"),
            ("🚨 기간 만료", "기간 만료"),
            ("📋 사용 완료 이력", "사용 완료 이력"),
            ("🗑️ 휴지통", "휴지통"),
            ("⚙️ 설정", "설정")
        ]

        menu_container = tk.Frame(self.sidebar, bg=COLOR_BG_WHITE)
        menu_container.pack(fill=tk.X, padx=self.s(10))

        for label_text, key in menu_items:
            btn = tk.Button(
                menu_container,
                text="  " + label_text,
                font=("Malgun Gothic", 9, "bold"),
                anchor="w",
                bg=COLOR_BG_WHITE,
                fg=COLOR_DEEP_NAVY,
                activebackground=COLOR_LIGHT_SKY,
                activeforeground=COLOR_POINT_SKY,
                relief="flat",
                padx=self.s(10),
                pady=self.s(10),
                cursor="hand2",
                command=lambda k=key: self.switch_view(k)
            )
            btn.pack(fill=tk.X, pady=self.s(2))
            self.menu_buttons[key] = btn

        # 사이드바 하단 정보 영역 (은은한 회색 톤)
        bottom_card = tk.Frame(
            self.sidebar,
            bg=COLOR_BG_SUB,
            padx=self.s(12),
            pady=self.s(10),
            highlightthickness=1,
            highlightbackground=COLOR_BORDER,
        )
        bottom_card.pack(side=tk.BOTTOM, fill=tk.X, padx=self.s(10), pady=self.s(15))
        tk.Label(
            bottom_card,
            text="LifeCheck 생활용품 관리",
            font=("Malgun Gothic", 8),
            bg=COLOR_BG_SUB,
            fg=COLOR_MUTED_GRAY,
            justify="left",
        ).pack(anchor="w")

        # 2. 오른쪽 메인 콘텐츠 영역
        self.main_container = tk.Frame(self.root, bg=COLOR_BG_SUB)
        self.main_container.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True)

        # 상단 헤더 바
        self.create_top_header()

        # 동적 콘텐츠 뷰 영역 (메뉴별 전환)
        self.content_frame = tk.Frame(self.main_container, bg=COLOR_BG_SUB, padx=self.s(24), pady=self.s(16))
        self.content_frame.pack(fill=tk.BOTH, expand=True)

    def create_top_header(self):
        top_bar = tk.Frame(self.main_container, bg=COLOR_BG_WHITE, height=self.s(78), padx=self.s(24), highlightthickness=1, highlightbackground=COLOR_BORDER)
        top_bar.pack(fill=tk.X)
        top_bar.pack_propagate(False)

        left_info = tk.Frame(top_bar, bg=COLOR_BG_WHITE)
        left_info.pack(side=tk.LEFT, fill=tk.Y, pady=self.s(12))

        self.lbl_view_title = tk.Label(
            left_info,
            text="전체 제품 관리",
            font=("Malgun Gothic", 13, "bold"),
            bg=COLOR_BG_WHITE,
            fg=COLOR_DEEP_NAVY
        )
        self.lbl_view_title.pack(anchor="w")

        self.lbl_view_desc = tk.Label(
            left_info,
            text="등록된 모든 생활용품을 조회하고, 신규 등록·수정·삭제를 진행할 수 있습니다.",
            font=("Malgun Gothic", 8),
            bg=COLOR_BG_WHITE,
            fg=COLOR_MUTED_GRAY
        )
        self.lbl_view_desc.pack(anchor="w")

        # 우측 오늘 날짜
        right_info = tk.Frame(top_bar, bg=COLOR_BG_WHITE)
        right_info.pack(side=tk.RIGHT, fill=tk.Y, pady=self.s(18))
        today_str = date.today().strftime("%Y년 %m월 %d일")
        tk.Label(
            right_info,
            text=f"📅 오늘 기준일: {today_str}",
            font=("Malgun Gothic", 9, "bold"),
            bg=COLOR_LIGHT_SKY,
            fg=COLOR_POINT_SKY,
            padx=self.s(10),
            pady=self.s(4)
        ).pack()

    def update_sidebar_selection(self, selected_key):
        """선택된 사이드바 메뉴 버튼에 연한 하늘색 하이라이트 적용"""
        for key, btn in self.menu_buttons.items():
            if key == selected_key:
                btn.configure(
                    bg=COLOR_LIGHT_SKY,
                    fg=COLOR_POINT_SKY
                )
            else:
                btn.configure(
                    bg=COLOR_BG_WHITE,
                    fg=COLOR_DEEP_NAVY
                )

    def switch_view(self, view_name):
        """사이드바 메뉴 클릭 시 해당 화면으로 전환"""
        self.current_menu = view_name
        self.update_sidebar_selection(view_name)

        # 기존 콘텐츠 위젯 삭제
        for widget in self.content_frame.winfo_children():
            widget.destroy()

        if view_name == "전체 제품":
            self.lbl_view_title.config(text="전체 제품 관리")
            self.lbl_view_desc.config(text="사용 중인 생활용품을 조회하고 관리합니다.")
            self.render_products_view()

        elif view_name == "대시보드":
            self.lbl_view_title.config(text="대시보드 (Dashboard)")
            self.lbl_view_desc.config(text="생활용품 현황 및 핵심 통계를 한눈에 확인합니다.")
            self.render_dashboard_view()

        elif view_name == "기간 임박":
            alert_days = data_manager.load_config().get("alert_days", data_manager.DEFAULT_ALERT_DAYS)
            self.lbl_view_title.config(text="기간 임박 제품")
            self.lbl_view_desc.config(text=f"사용 기간이 {alert_days}일 이내로 남은 제품들을 별도로 확인합니다.")
            self.render_status_list_view("기간임박")

        elif view_name == "기간 만료":
            self.lbl_view_title.config(text="기간 만료 제품")
            self.lbl_view_desc.config(text="사용 가능 기간이 종료된 제품들을 확인하고 교체 여부를 결정합니다.")
            self.render_status_list_view("기간만료")

        elif view_name == "사용 완료 이력":
            self.lbl_view_title.config(text="사용 완료 및 교체 이력")
            self.lbl_view_desc.config(text="사용을 마친 제품의 보관 이력을 확인하고, 같은 제품을 간편하게 다시 등록합니다.")
            self.render_history_view()

        elif view_name == "휴지통":
            self.lbl_view_title.config(text="휴지통")
            self.lbl_view_desc.config(text="삭제한 제품을 임시 보관합니다. 여기서 복원하거나 영구 삭제할 수 있습니다.")
            self.render_trash_view()

        elif view_name == "설정":
            self.lbl_view_title.config(text="환경 설정")
            self.lbl_view_desc.config(text="기간 임박 기준(7일/14일/30일)을 설정하고 config.json에 저장합니다.")
            self.render_settings_view()

    # ================= 1. 전체 제품 화면 (기능 1 중심) =================

    def _get_available_categories(self):
        """기본 분류 + CSV에 저장된 사용자 추가 분류 목록을 반환합니다."""
        cats = list(DEFAULT_CATEGORIES)
        for p in product_manager.get_all_products():
            c = str(p.get("category") or "").strip()
            if c and c not in cats:
                cats.append(c)
        return cats

    def render_products_view(self):
        """생활용품 목록 조회, 분류별 보기 창, 등록, 수정, 삭제 화면"""
        # 1. 상단 요약 카드 및 액션 툴바
        top_action_frame = tk.Frame(self.content_frame, bg=COLOR_BG_SUB)
        top_action_frame.pack(fill=tk.X, pady=(0, self.s(12)))

        # 좌측 요약 박스
        summary_card = tk.Frame(
            top_action_frame,
            bg=COLOR_BG_WHITE,
            padx=self.s(18),
            pady=self.s(10),
            highlightthickness=1,
            highlightbackground=COLOR_BORDER
        )
        summary_card.pack(side=tk.LEFT)

        self.lbl_summary_title = tk.Label(
            summary_card,
            text="등록된 생활용품",
            font=("Malgun Gothic", 8),
            bg=COLOR_BG_WHITE,
            fg=COLOR_MUTED_GRAY
        )
        self.lbl_summary_title.pack(anchor="w")
        self.lbl_total_count = tk.Label(
            summary_card,
            font=("Malgun Gothic", 14, "bold"),
            bg=COLOR_BG_WHITE,
            fg=COLOR_POINT_SKY
        )
        self.lbl_total_count.pack(anchor="w")

        # 우측 액션 버튼들
        btn_box = tk.Frame(top_action_frame, bg=COLOR_BG_SUB)
        btn_box.pack(side=tk.RIGHT, pady=self.s(5))

        tk.Button(
            btn_box,
            text="➕ 새 제품 등록",
            font=("Malgun Gothic", 10, "bold"),
            bg=COLOR_POINT_SKY,
            fg="#FFFFFF",
            relief="flat",
            padx=self.s(16),
            pady=self.s(7),
            cursor="hand2",
            command=self.open_add_dialog
        ).pack(side=tk.LEFT, padx=self.s(4))

        tk.Button(
            btn_box,
            text="✏️ 선택 수정",
            font=("Malgun Gothic", 9),
            bg=COLOR_BG_WHITE,
            fg=COLOR_DEEP_NAVY,
            relief="flat",
            highlightthickness=1,
            highlightbackground=COLOR_BORDER,
            padx=self.s(12),
            pady=self.s(6),
            cursor="hand2",
            command=self.open_edit_dialog
        ).pack(side=tk.LEFT, padx=self.s(4))

        tk.Button(
            btn_box,
            text="🗑️ 선택 삭제",
            font=("Malgun Gothic", 9),
            bg=COLOR_BG_WHITE,
            fg=COLOR_DANGER_RED,
            relief="flat",
            highlightthickness=1,
            highlightbackground=COLOR_BORDER,
            padx=self.s(12),
            pady=self.s(6),
            cursor="hand2",
            command=self.handle_delete
        ).pack(side=tk.LEFT, padx=self.s(4))

        tk.Button(
            btn_box,
            text="사용 완료",
            font=("Malgun Gothic", 9),
            bg=COLOR_BG_WHITE,
            fg=COLOR_DEEP_NAVY,
            relief="flat",
            highlightthickness=1,
            highlightbackground=COLOR_BORDER,
            padx=self.s(12),
            pady=self.s(6),
            cursor="hand2",
            command=self.handle_complete,
        ).pack(side=tk.LEFT, padx=self.s(4))

        tk.Button(
            btn_box,
            text="🔄",
            font=("Malgun Gothic", 9),
            bg=COLOR_BG_WHITE,
            fg=COLOR_MUTED_GRAY,
            relief="flat",
            highlightthickness=1,
            highlightbackground=COLOR_BORDER,
            padx=self.s(8),
            pady=self.s(6),
            cursor="hand2",
            command=self.load_product_table
        ).pack(side=tk.LEFT, padx=self.s(4))

        # 검색 / 분류 / 상태 / 정렬 바
        filters = tk.Frame(self.content_frame, bg=COLOR_BG_SUB)
        filters.pack(fill=tk.X, pady=(0, self.s(12)))

        self.product_query = tk.StringVar()
        ttk.Label(filters, text="제품명").pack(side=tk.LEFT, padx=(0, self.s(5)))
        ttk.Entry(filters, textvariable=self.product_query, width=20).pack(side=tk.LEFT, padx=(0, self.s(12)))

        ttk.Label(filters, text="분류").pack(side=tk.LEFT, padx=(0, self.s(5)))
        self.category_filter = ttk.Combobox(filters, state="readonly", width=12)
        self.category_filter.pack(side=tk.LEFT, padx=(0, self.s(12)))

        ttk.Label(filters, text="상태").pack(side=tk.LEFT, padx=(0, self.s(5)))
        self.product_status_filter = ttk.Combobox(
            filters, state="readonly", width=10,
            values=("전체", "사용 가능", "기간 임박", "기간 만료"),
        )
        self.product_status_filter.current(0)
        self.product_status_filter.pack(side=tk.LEFT, padx=(0, self.s(12)))

        self.sort_by_remaining = False
        self.product_sort_button = ttk.Button(
            filters, text="등록순", width=12, command=self.toggle_product_sort,
        )
        self.product_sort_button.pack(side=tk.LEFT)

        # 2. 본문 2단 분할: [좌] 제품 분류별 보기 창 | [우] 제품 목록 표
        body_frame = tk.Frame(self.content_frame, bg=COLOR_BG_SUB)
        body_frame.pack(fill=tk.BOTH, expand=True)

        category_panel = tk.Frame(
            body_frame,
            bg=COLOR_BG_WHITE,
            width=self.s(190),
            highlightthickness=1,
            highlightbackground=COLOR_BORDER,
            padx=self.s(12),
            pady=self.s(14),
        )
        category_panel.pack(side=tk.LEFT, fill=tk.Y, padx=(0, self.s(12)))
        category_panel.pack_propagate(False)

        tk.Label(
            category_panel,
            text="📂 제품 분류별 보기",
            font=("Malgun Gothic", 10, "bold"),
            bg=COLOR_BG_WHITE,
            fg=COLOR_DEEP_NAVY,
        ).pack(anchor="w", pady=(0, self.s(3)))

        tk.Label(
            category_panel,
            text="분류를 눌러 모아봅니다.",
            font=("Malgun Gothic", 8),
            bg=COLOR_BG_WHITE,
            fg=COLOR_MUTED_GRAY,
        ).pack(anchor="w", pady=(0, self.s(8)))

        tk.Frame(category_panel, bg=COLOR_BORDER, height=1).pack(fill=tk.X, pady=(0, self.s(8)))

        self.category_list_frame = tk.Frame(category_panel, bg=COLOR_BG_WHITE)
        self.category_list_frame.pack(fill=tk.BOTH, expand=True)

        right_panel = tk.Frame(body_frame, bg=COLOR_BG_SUB)
        right_panel.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True)

        table_card = tk.Frame(
            right_panel,
            bg=COLOR_BG_WHITE,
            highlightthickness=1,
            highlightbackground=COLOR_BORDER,
            padx=self.s(10),
            pady=self.s(10)
        )
        table_card.pack(fill=tk.BOTH, expand=True)

        columns = ("id", "name", "category", "open_date", "period_months", "end_date", "remaining_days", "status")
        self.tree = ttk.Treeview(table_card, columns=columns, show="headings", selectmode="browse")

        self.tree.heading("id", text="ID")
        self.tree.heading("name", text="제품명")
        self.tree.heading("category", text="제품 분류")
        self.tree.heading("open_date", text="구매일 / 개봉일")
        self.tree.heading("period_months", text="사용 가능 기간")
        self.tree.heading("end_date", text="사용 기한")
        self.tree.heading("remaining_days", text="남은 기간")
        self.tree.heading("status", text="상태")

        self.tree.column("id", width=self.s(42), minwidth=self.s(42), anchor="center", stretch=False)
        self.tree.column("name", width=self.s(130), minwidth=self.s(110), anchor="w")
        self.tree.column("category", width=self.s(85), minwidth=self.s(76), anchor="center")
        self.tree.column("open_date", width=self.s(108), minwidth=self.s(100), anchor="center")
        self.tree.column("period_months", width=self.s(105), minwidth=self.s(92), anchor="center")
        self.tree.column("end_date", width=self.s(102), minwidth=self.s(96), anchor="center")
        self.tree.column("remaining_days", width=self.s(122), minwidth=self.s(112), anchor="center")
        self.tree.column("status", width=self.s(72), minwidth=self.s(70), anchor="center")

        self.tree.tag_configure("odd", background=COLOR_BG_SUB)
        self.tree.tag_configure("even", background=COLOR_BG_WHITE)

        self.layout_scrollable_table(self.tree)

        self.tree.bind("<Double-1>", lambda _event: self.open_edit_dialog())

        self.load_product_table()
        self.product_query.trace_add("write", lambda *_: self.load_product_table())
        self.category_filter.bind("<<ComboboxSelected>>", lambda _: self.load_product_table())
        self.product_status_filter.bind("<<ComboboxSelected>>", lambda _: self.load_product_table())

        tip_lbl = tk.Label(
            right_panel,
            text="💡 왼쪽 [제품 분류별 보기]에서 분류를 선택해 모아보고, 항목을 더블 클릭하면 정보를 수정할 수 있습니다.",
            font=("Malgun Gothic", 8),
            bg=COLOR_BG_SUB,
            fg=COLOR_MUTED_GRAY
        )
        tip_lbl.pack(anchor="w", pady=(self.s(8), 0))

    @staticmethod
    def layout_scrollable_table(tree):
        table_card = tree.master
        horizontal = ttk.Scrollbar(table_card, orient=tk.HORIZONTAL, command=tree.xview)
        vertical = ttk.Scrollbar(table_card, orient=tk.VERTICAL, command=tree.yview)
        tree.configure(xscrollcommand=horizontal.set, yscrollcommand=vertical.set)

        table_card.columnconfigure(0, weight=1)
        table_card.rowconfigure(0, weight=1)
        tree.grid(row=0, column=0, sticky="nsew")
        horizontal.grid(row=1, column=0, sticky="ew")
        vertical.grid(row=0, column=1, sticky="ns")

    def toggle_product_sort(self):
        self.sort_by_remaining = not self.sort_by_remaining
        self.product_sort_button.config(text="남은 기간순" if self.sort_by_remaining else "등록순")
        self.load_product_table()

    def _select_category_from_panel(self, category_name: str):
        """왼쪽 분류별 보기 창 클릭 시 필터 콤보박스와 표를 함께 갱신"""
        if category_name == "전체":
            self.category_filter.current(0)
        else:
            self.category_filter.set(category_name)
        self.load_product_table()

    def _render_category_panel(self, products, active_category):
        if not hasattr(self, "category_list_frame") or not self.category_list_frame.winfo_exists():
            return

        for w in self.category_list_frame.winfo_children():
            w.destroy()
        self.category_buttons = {}

        cats = list(DEFAULT_CATEGORIES)
        for p in products:
            c = str(p.get("category") or "").strip()
            if c and c not in cats:
                cats.append(c)

        counts = {"전체": len(products)}
        for c in cats:
            counts[c] = sum(1 for p in products if p.get("category") == c)

        items = [("전체", "전체 보기")] + [(c, c) for c in cats]
        for key, label in items:
            is_active = (active_category is None and key == "전체") or (active_category == key)
            cnt = counts.get(key, 0)
            btn = tk.Button(
                self.category_list_frame,
                text=f"  {label} ({cnt})",
                font=("Malgun Gothic", 9, "bold" if is_active else "normal"),
                anchor="w",
                bg=COLOR_LIGHT_SKY if is_active else COLOR_BG_WHITE,
                fg=COLOR_POINT_SKY if is_active else COLOR_DEEP_NAVY,
                activebackground=COLOR_LIGHT_SKY,
                activeforeground=COLOR_POINT_SKY,
                relief="flat",
                padx=self.s(8),
                pady=self.s(6),
                cursor="hand2",
                command=lambda k=key: self._select_category_from_panel(k),
            )
            btn.pack(fill=tk.X, pady=self.s(2))
            self.category_buttons[key] = btn

    def load_product_table(self):
        """CSV에서 데이터를 읽어 분류 패널, 표, 요약 카드를 새로고침"""
        for item in self.tree.get_children():
            self.tree.delete(item)

        products = data_manager.get_products_with_status()
        selected_cat = self.category_filter.get()
        category = None if selected_cat in ("", "전체") else selected_cat
        categories = list(DEFAULT_CATEGORIES)
        for p in products:
            c = str(p.get("category") or "").strip()
            if c and c not in categories:
                categories.append(c)
        self.category_filter.configure(values=["전체", *categories])
        if category not in categories:
            category = None
        self.category_filter.current(0 if category is None else categories.index(category) + 1)

        self._render_category_panel(products, category)

        status = self.product_status_filter.get().replace(" ", "") if self.product_status_filter.current() > 0 else None
        matches = data_manager.search_products(
            products, query=self.product_query.get(), category=category,
            status=status, sort_by_remaining=self.sort_by_remaining,
        )
        for idx, p in enumerate(matches):
            remaining = "-" if p['status'] == '계산오류' else self._format_remaining_text(p['remaining_days'])
            period_text = p.get("period_display") or f"{p['period_months']}개월"
            tag = "even" if idx % 2 == 0 else "odd"
            self.tree.insert(
                "",
                tk.END,
                values=(
                    p["id"], p["name"], p["category"], p["open_date"],
                    period_text, p["end_date"], remaining, p["status"],
                ),
                tags=(tag,),
            )

        if hasattr(self, "lbl_summary_title"):
            self.lbl_summary_title.config(text="등록된 생활용품" if category is None else f"분류: {category}")
        self.lbl_total_count.config(text=f"{len(matches)} / {len(products)}개")

    def open_add_dialog(self, initial_data=None):
        """제품 신규 등록 팝업창 열기"""
        dialog = ProductDialog(
            self.root,
            title="새 생활용품 등록",
            initial_data=initial_data,
            available_categories=self._get_available_categories(),
        )
        self.root.wait_window(dialog)

        if dialog.result:
            try:
                new_p = product_manager.add_product(**dialog.result)
            except (OSError, csv.Error, ValueError) as exc:
                messagebox.showerror("등록 실패", str(exc), parent=self.root)
                return
            messagebox.showinfo("등록 완료", f"'{new_p['name']}' 제품이 성공적으로 등록되었습니다.")
            if self.current_menu == "전체 제품":
                self.load_product_table()
            else:
                self.switch_view("전체 제품")

    def open_edit_dialog(self):
        """선택된 제품 수정 팝업창 열기"""
        selected = self.tree.selection()
        if not selected:
            messagebox.showwarning("선택 오류", "수정할 제품을 목록에서 먼저 클릭하여 선택해 주세요.")
            return

        values = self.tree.item(selected[0])["values"]
        product_id = int(values[0])
        product_data = product_manager.get_product_by_id(product_id)

        if not product_data:
            messagebox.showerror("오류", "해당 제품 데이터를 찾을 수 없습니다.")
            return

        dialog = ProductDialog(
            self.root,
            title="제품 정보 수정",
            initial_data=product_data,
            available_categories=self._get_available_categories(),
        )
        self.root.wait_window(dialog)

        if dialog.result:
            success = product_manager.update_product(
                product_id=product_id,
                **dialog.result,
            )
            if success:
                messagebox.showinfo("수정 완료", f"'{dialog.result['name']}' 제품 정보가 성공적으로 수정되었습니다.")
                self.load_product_table()
            else:
                messagebox.showerror("수정 실패", "제품 수정 중 오류가 발생했습니다.")

    def handle_delete(self):
        """선택된 제품을 휴지통으로 이동 처리"""
        selected = self.tree.selection()
        if not selected:
            messagebox.showwarning("선택 오류", "삭제할 제품을 목록에서 먼저 클릭하여 선택해 주세요.")
            return

        values = self.tree.item(selected[0])["values"]
        product_id = int(values[0])
        product_name = values[1]

        confirm = messagebox.askyesno(
            "휴지통 이동 확인",
            f"'{product_name}' 제품을 휴지통으로 보내시겠습니까?\n\n[휴지통] 메뉴에서 다시 복원하거나 영구 삭제할 수 있습니다."
        )
        if not confirm:
            return

        success = data_manager.trash_product(product_id)
        if success:
            messagebox.showinfo("휴지통 이동 완료", f"'{product_name}' 제품이 휴지통으로 이동되었습니다.")
            self.load_product_table()
        else:
            messagebox.showerror("삭제 실패", "제품을 휴지통으로 이동하는 중 오류가 발생했습니다.")

    def handle_complete(self):
        selected = self.tree.selection()
        if not selected:
            messagebox.showwarning("선택 오류", "사용 완료 처리할 제품을 선택해 주세요.", parent=self.root)
            return

        product_id, name, *_ = self.tree.item(selected[0], "values")
        completed_date = simpledialog.askstring(
            "사용 완료", f"'{name}' 제품의 사용 완료일을 입력해 주세요. (YYYY-MM-DD)",
            initialvalue=date.today().isoformat(), parent=self.root,
        )
        if completed_date is None:
            return

        try:
            completed = data_manager.complete_product(int(product_id), completed_date)
        except (OSError, csv.Error, ValueError) as exc:
            messagebox.showerror("사용 완료 처리 실패", str(exc), parent=self.root)
            return

        self.load_product_table()
        if completed:
            messagebox.showinfo("사용 완료", "사용 완료 이력에 보관했습니다.", parent=self.root)
        else:
            messagebox.showwarning("처리 실패", "제품이 없거나 이미 사용 완료 처리되었습니다.", parent=self.root)

    def show_startup_alert(self):
        alert_days = data_manager.load_config()["alert_days"]
        products = data_manager.get_products_with_status(alert_days=alert_days)
        alerts = data_manager.search_products(
            [p for p in products if p["status"] in ("기간임박", "기간만료")],
            sort_by_remaining=True,
        )
        if not alerts:
            return

        expired = sum(p["status"] == "기간만료" for p in alerts)
        lines = [f"임박 기준 {alert_days}일 · 기간 임박 {len(alerts) - expired}개 · 기간 만료 {expired}개", ""]
        for product in alerts[:10]:
            remaining = self._format_remaining_text(product["remaining_days"])
            lines.append(f"• {product['name']} ({remaining})")
        if len(alerts) > 10:
            lines.append(f"외 {len(alerts) - 10}개")
        messagebox.showinfo("교체 시기 안내", "\n".join(lines), parent=self.root)


    # ================= 2. 대시보드 화면 =================

    def render_dashboard_view(self):
        """대시보드 화면"""
        config = data_manager.load_config()
        alert_days = config.get("alert_days", data_manager.DEFAULT_ALERT_DAYS)
        counts = data_manager.get_summary_counts(alert_days=alert_days)

        # 요약 카드 그리드
        cards_frame = tk.Frame(self.content_frame, bg=COLOR_BG_SUB)
        cards_frame.pack(fill=tk.X, pady=(0, 20))

        # 카드 1: 전체 제품
        self._create_stat_card(cards_frame, "📦 전체 등록 제품", f"{counts['total']}개", "기능 1에서 관리 중", COLOR_POINT_SKY)

        # 카드 2: 기간 임박 제품
        self._create_stat_card(cards_frame, "⚠️ 기간 임박 제품", f"{counts['urgent']}개", f"기준: {alert_days}일 이내 남음", COLOR_WARNING_AMBER)

        # 카드 3: 기간 만료 제품
        self._create_stat_card(cards_frame, "🚨 기간 만료 제품", f"{counts['expired']}개", "사용 종료일 경과", COLOR_DANGER_RED)

        # 바로가기 안내 카드
        action_card = tk.Frame(self.content_frame, bg=COLOR_BG_WHITE, padx=25, pady=25, highlightthickness=1, highlightbackground=COLOR_BORDER)
        action_card.pack(fill=tk.BOTH, expand=True)

        tk.Label(
            action_card,
            text="✨ LifeCheck 기본 기능 안내",
            font=("Malgun Gothic", 12, "bold"),
            bg=COLOR_BG_WHITE,
            fg=COLOR_DEEP_NAVY
        ).pack(anchor="w", pady=(0, 8))

        guide_text = (
            "• '전체 제품' 메뉴에서 생활용품의 신규 등록, 조회, 수정, 삭제가 작동하며 'data/products.csv'에 저장됩니다.\n"
            f"• 개봉일과 사용 개월 수를 기준으로 종료일(말일 보정 포함) 및 남은 기간을 자동 계산합니다. (현재 임박 기준: {alert_days}일 이내)\n"
            "• 왼쪽 사이드바 또는 아래 바로가기 버튼을 통해 '기간 임박', '기간 만료', '설정' 화면으로 이동할 수 있습니다."
        )
        tk.Label(
            action_card,
            text=guide_text,
            font=("Malgun Gothic", 9),
            bg=COLOR_BG_WHITE,
            fg=COLOR_MUTED_GRAY,
            justify="left"
        ).pack(anchor="w", pady=(0, 20))

        nav_frame = tk.Frame(action_card, bg=COLOR_BG_WHITE)
        nav_frame.pack(anchor="w")

        tk.Button(
            nav_frame,
            text="👉 전체 제품 관리",
            font=("Malgun Gothic", 10, "bold"),
            bg=COLOR_POINT_SKY,
            fg="#FFFFFF",
            relief="flat",
            padx=15,
            pady=8,
            cursor="hand2",
            command=lambda: self.switch_view("전체 제품")
        ).pack(side=tk.LEFT, padx=(0, 8))

        tk.Button(
            nav_frame,
            text="⚠️ 기간 임박 보기",
            font=("Malgun Gothic", 9, "bold"),
            bg=COLOR_LIGHT_SKY,
            fg=COLOR_POINT_SKY,
            relief="flat",
            padx=14,
            pady=8,
            cursor="hand2",
            command=lambda: self.switch_view("기간 임박")
        ).pack(side=tk.LEFT, padx=(0, 8))

        tk.Button(
            nav_frame,
            text="🚨 기간 만료 보기",
            font=("Malgun Gothic", 9, "bold"),
            bg=COLOR_BG_WHITE,
            fg=COLOR_DANGER_RED,
            relief="solid",
            bd=1,
            padx=14,
            pady=7,
            cursor="hand2",
            command=lambda: self.switch_view("기간 만료")
        ).pack(side=tk.LEFT, padx=(0, 8))

        tk.Button(
            nav_frame,
            text="⚙️ 임박 기준 설정",
            font=("Malgun Gothic", 9),
            bg=COLOR_BG_WHITE,
            fg=COLOR_DEEP_NAVY,
            relief="solid",
            bd=1,
            padx=14,
            pady=7,
            cursor="hand2",
            command=lambda: self.switch_view("설정")
        ).pack(side=tk.LEFT)

    def _create_stat_card(self, parent, title, value, subtext, color):
        card = tk.Frame(
            parent,
            bg=COLOR_BG_WHITE,
            padx=20,
            pady=15,
            highlightthickness=1,
            highlightbackground=COLOR_BORDER
        )
        card.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=5)

        tk.Label(card, text=title, font=("Malgun Gothic", 9, "bold"), bg=COLOR_BG_WHITE, fg=COLOR_MUTED_GRAY).pack(anchor="w")
        tk.Label(card, text=value, font=("Malgun Gothic", 16, "bold"), bg=COLOR_BG_WHITE, fg=color).pack(anchor="w", pady=4)
        tk.Label(card, text=subtext, font=("Malgun Gothic", 8), bg=COLOR_BG_WHITE, fg=COLOR_MUTED_GRAY).pack(anchor="w")

    # ================= 3. 기간 임박 / 기간 만료 필터 화면 =================

    def render_status_list_view(self, status_filter: str):
        """기간 임박 또는 기간 만료 제품 필터링 목록 화면"""
        is_urgent = status_filter == "기간임박"
        accent_color = COLOR_WARNING_AMBER if is_urgent else COLOR_DANGER_RED
        card_title = "⚠️ 기간 임박 제품" if is_urgent else "🚨 기간 만료 제품"

        top_action_frame = tk.Frame(self.content_frame, bg=COLOR_BG_SUB)
        top_action_frame.pack(fill=tk.X, pady=(0, 15))

        summary_card = tk.Frame(
            top_action_frame,
            bg=COLOR_BG_WHITE,
            padx=18,
            pady=10,
            highlightthickness=1,
            highlightbackground=COLOR_BORDER
        )
        summary_card.pack(side=tk.LEFT)

        tk.Label(summary_card, text=card_title, font=("Malgun Gothic", 8), bg=COLOR_BG_WHITE, fg=COLOR_MUTED_GRAY).pack(anchor="w")
        self.lbl_status_count = tk.Label(
            summary_card,
            text="총 0개",
            font=("Malgun Gothic", 14, "bold"),
            bg=COLOR_BG_WHITE,
            fg=accent_color
        )
        self.lbl_status_count.pack(anchor="w")

        btn_box = tk.Frame(top_action_frame, bg=COLOR_BG_SUB)
        btn_box.pack(side=tk.RIGHT, pady=5)

        tk.Button(
            btn_box,
            text="⚙️ 임박 기준 설정",
            font=("Malgun Gothic", 9),
            bg=COLOR_LIGHT_SKY,
            fg=COLOR_POINT_SKY,
            relief="flat",
            padx=12,
            pady=7,
            cursor="hand2",
            command=lambda: self.switch_view("설정")
        ).pack(side=tk.LEFT, padx=5)

        tk.Button(
            btn_box,
            text="🔄 새로고침",
            font=("Malgun Gothic", 9),
            bg=COLOR_BG_WHITE,
            fg=COLOR_DEEP_NAVY,
            relief="solid",
            bd=1,
            padx=12,
            pady=6,
            cursor="hand2",
            command=lambda sf=status_filter: self.load_status_table(sf)
        ).pack(side=tk.LEFT, padx=5)

        table_card = tk.Frame(
            self.content_frame,
            bg=COLOR_BG_WHITE,
            highlightthickness=1,
            highlightbackground=COLOR_BORDER,
            padx=10,
            pady=10
        )
        table_card.pack(fill=tk.BOTH, expand=True)

        columns = ("id", "name", "category", "open_date", "period_months", "end_date", "remaining", "status")
        self.status_tree = ttk.Treeview(table_card, columns=columns, show="headings", selectmode="browse")

        self.status_tree.heading("id", text="ID")
        self.status_tree.heading("name", text="제품명")
        self.status_tree.heading("category", text="제품 분류")
        self.status_tree.heading("open_date", text="개봉일")
        self.status_tree.heading("period_months", text="사용 기간")
        self.status_tree.heading("end_date", text="사용 기한")
        self.status_tree.heading("remaining", text="남은 기간")
        self.status_tree.heading("status", text="상태")

        self.status_tree.column("id", width=40, minwidth=40, anchor="center", stretch=False)
        self.status_tree.column("name", width=145, minwidth=120, anchor="w")
        self.status_tree.column("category", width=90, minwidth=75, anchor="center")
        self.status_tree.column("open_date", width=100, minwidth=95, anchor="center")
        self.status_tree.column("period_months", width=90, minwidth=85, anchor="center")
        self.status_tree.column("end_date", width=100, minwidth=94, anchor="center")
        self.status_tree.column("remaining", width=120, minwidth=115, anchor="center")
        self.status_tree.column("status", width=80, minwidth=70, anchor="center")

        self.status_tree.tag_configure("urgent", foreground="#B45309", background="#FFFBEB")
        self.status_tree.tag_configure("expired", foreground="#B91C1C", background="#FEF2F2")

        self.layout_scrollable_table(self.status_tree)

        self.lbl_status_tip = tk.Label(
            self.content_frame,
            text="",
            font=("Malgun Gothic", 8),
            bg=COLOR_BG_SUB,
            fg=COLOR_MUTED_GRAY
        )
        self.lbl_status_tip.pack(anchor="w", pady=(8, 0))

        self.load_status_table(status_filter)

    def _format_remaining_text(self, remaining_days: int) -> str:
        """남은 일수를 D-Day 표기 문자열로 변환"""
        if remaining_days > 0:
            return f"D-{remaining_days} ({remaining_days}일 남음)"
        if remaining_days == 0:
            return "D-Day (오늘 만료)"
        return f"D+{-remaining_days} ({-remaining_days}일 지남)"

    def load_status_table(self, status_filter: str):
        """data_manager 계산 결과를 기준으로 기간 임박/만료 표를 갱신"""
        for item in self.status_tree.get_children():
            self.status_tree.delete(item)

        alert_days = data_manager.load_config().get("alert_days", data_manager.DEFAULT_ALERT_DAYS)
        filtered = data_manager.filter_products_by_status(status_filter, alert_days=alert_days)
        tag = "urgent" if status_filter == "기간임박" else "expired"

        for p in filtered:
            self.status_tree.insert(
                "",
                tk.END,
                values=(
                    p["id"],
                    p["name"],
                    p["category"],
                    p["open_date"],
                    p.get("period_display") or f"{p['period_months']}개월",
                    p["end_date"],
                    self._format_remaining_text(p["remaining_days"]),
                    p["status"],
                ),
                tags=(tag,)
            )

        self.lbl_status_count.config(text=f"총 {len(filtered)}개")

        if status_filter == "기간임박":
            self.lbl_view_desc.config(text=f"사용 기간이 {alert_days}일 이내로 남은 제품들을 별도로 확인합니다.")
            if filtered:
                self.lbl_status_tip.config(text=f"💡 현재 임박 기준: {alert_days}일 이내 (남은 일수가 적은 순으로 정렬됩니다.)")
            else:
                self.lbl_status_tip.config(text=f"✅ 현재 임박 기준({alert_days}일 이내)에 해당하는 기간 임박 제품이 없습니다.")
        else:
            if filtered:
                self.lbl_status_tip.config(text="💡 사용 종료일이 지난 제품입니다. [전체 제품] 메뉴에서 수정 또는 삭제할 수 있습니다.")
            else:
                self.lbl_status_tip.config(text="✅ 현재 사용 기간이 만료된 제품이 없습니다.")

    # ================= 4. 환경 설정 화면 =================

    def render_settings_view(self):
        """기간 임박 기준일(7/14/30일) 설정 및 config.json 저장 화면"""
        config = data_manager.load_config()
        current_days = config.get("alert_days", data_manager.DEFAULT_ALERT_DAYS)

        card = tk.Frame(
            self.content_frame,
            bg=COLOR_BG_WHITE,
            padx=30,
            pady=28,
            highlightthickness=1,
            highlightbackground=COLOR_BORDER
        )
        card.pack(fill=tk.BOTH, expand=True)

        tk.Label(
            card,
            text="⏰ 기간 임박 기준일 설정",
            font=("Malgun Gothic", 12, "bold"),
            bg=COLOR_BG_WHITE,
            fg=COLOR_DEEP_NAVY
        ).pack(anchor="w", pady=(0, 6))

        tk.Label(
            card,
            text="대시보드와 '기간 임박' 화면에서 임박 상태로 판정할 남은 일수 기준을 선택하세요.",
            font=("Malgun Gothic", 9),
            bg=COLOR_BG_WHITE,
            fg=COLOR_MUTED_GRAY
        ).pack(anchor="w", pady=(0, 18))

        self.alert_days_var = tk.IntVar(value=current_days)

        options_frame = tk.Frame(card, bg=COLOR_BG_WHITE)
        options_frame.pack(fill=tk.X, pady=(0, 18))

        options = [
            (7, "7일 이내 (매우 임박 - 1주일 전 알림)"),
            (14, "14일 이내 (임박 - 2주일 전 알림)"),
            (30, "30일 이내 (기본값 - 한 달 전 알림)"),
        ]

        for days, label_text in options:
            rb = tk.Radiobutton(
                options_frame,
                text=f"  {label_text}",
                value=days,
                variable=self.alert_days_var,
                font=("Malgun Gothic", 10),
                bg=COLOR_BG_WHITE,
                fg=COLOR_DEEP_NAVY,
                activebackground=COLOR_BG_WHITE,
                selectcolor=COLOR_LIGHT_SKY,
                cursor="hand2",
                pady=6
            )
            rb.pack(anchor="w", pady=2)

        info_box = tk.Frame(card, bg=COLOR_LIGHT_SKY, padx=18, pady=14)
        info_box.pack(fill=tk.X, pady=(0, 22))

        self.lbl_current_alert = tk.Label(
            info_box,
            text=f"📌 현재 저장된 임박 기준일: {current_days}일 이내 (config.json)",
            font=("Malgun Gothic", 9, "bold"),
            bg=COLOR_LIGHT_SKY,
            fg=COLOR_POINT_SKY
        )
        self.lbl_current_alert.pack(anchor="w", pady=(0, 4))

        tk.Label(
            info_box,
            text="• 남은 일수 < 0일 → 기간만료  |  0일 ~ 기준일 → 기간임박  |  기준일 초과 → 사용가능",
            font=("Malgun Gothic", 8),
            bg=COLOR_LIGHT_SKY,
            fg=COLOR_DEEP_NAVY
        ).pack(anchor="w")

        tk.Button(
            card,
            text="💾 설정 저장하기",
            font=("Malgun Gothic", 10, "bold"),
            bg=COLOR_POINT_SKY,
            fg="#FFFFFF",
            relief="flat",
            padx=20,
            pady=9,
            cursor="hand2",
            command=self.save_alert_settings
        ).pack(anchor="w")

    def save_alert_settings(self):
        """선택된 임박 기준일을 config.json에 저장"""
        selected_days = self.alert_days_var.get()
        try:
            config = data_manager.load_config()
            config["alert_days"] = selected_days
            data_manager.save_config(config)
        except (ValueError, OSError) as e:
            messagebox.showerror("저장 오류", f"설정을 저장하는 중 오류가 발생했습니다.\n{e}")
            return

        self.lbl_current_alert.config(text=f"📌 현재 저장된 임박 기준일: {selected_days}일 이내 (config.json)")
        messagebox.showinfo("설정 저장 완료", f"기간 임박 기준일이 {selected_days}일로 저장되었습니다.\n대시보드와 기간 임박 탭에 즉시 반영됩니다.")

    # ================= 5. 사용 완료 이력 =================

    def render_history_view(self):
        completed = data_manager.get_completed_products()
        toolbar = tk.Frame(self.content_frame, bg=COLOR_BG_SUB)
        toolbar.pack(fill=tk.X, pady=(0, 12))
        tk.Label(
            toolbar, text=f"사용 완료 {len(completed)}개", bg=COLOR_BG_SUB, fg=COLOR_DEEP_NAVY,
            font=("Malgun Gothic", 10, "bold"),
        ).pack(side=tk.LEFT)
        tk.Button(
            toolbar, text="같은 제품 다시 등록", font=("Malgun Gothic", 10, "bold"),
            bg=COLOR_POINT_SKY, fg=COLOR_BG_WHITE, relief="flat", padx=14, pady=6,
            cursor="hand2", command=self.register_again,
        ).pack(side=tk.RIGHT)

        card = tk.Frame(
            self.content_frame, bg=COLOR_BG_WHITE, padx=10, pady=10,
            highlightthickness=1, highlightbackground=COLOR_BORDER,
        )
        card.pack(fill=tk.BOTH, expand=True)
        columns = ("name", "category", "open_date", "period_months", "completed_date")
        self.history_tree = ttk.Treeview(card, columns=columns, show="headings", selectmode="browse")
        headings = ("제품명", "제품 분류", "구매일 / 개봉일", "사용 가능 기간", "사용 완료일")
        for column, heading in zip(columns, headings):
            self.history_tree.heading(column, text=heading)
            self.history_tree.column(column, width=135, anchor="w" if column == "name" else "center")

        self.layout_scrollable_table(self.history_tree)

        for product in completed:
            self.history_tree.insert("", tk.END, iid=str(product["id"]), values=(
                product["name"], product["category"], product["open_date"],
                product.get("period_display") or f"{product['period_months']}개월", product["completed_date"],
            ))

    def register_again(self):
        selected = self.history_tree.selection()
        if not selected:
            messagebox.showwarning("선택 오류", "다시 등록할 제품을 이력에서 선택해 주세요.", parent=self.root)
            return
        product = product_manager.get_product_by_id(int(selected[0]))
        if product is None or product["usage_status"] != data_manager.COMPLETED:
            self.switch_view("사용 완료 이력")
            return
        self.open_add_dialog(initial_data={**product, "open_date": ""})

    # ================= 6. 휴지통 =================

    def render_trash_view(self):
        """삭제된 제품을 임시 보관하고 복원·영구 삭제하는 휴지통 화면"""
        trashed = data_manager.get_trashed_products()

        toolbar = tk.Frame(self.content_frame, bg=COLOR_BG_SUB)
        toolbar.pack(fill=tk.X, pady=(0, self.s(12)))

        self.lbl_trash_count = tk.Label(
            toolbar,
            text=f"휴지통 {len(trashed)}개",
            bg=COLOR_BG_SUB,
            fg=COLOR_DEEP_NAVY,
            font=("Malgun Gothic", 10, "bold"),
        )
        self.lbl_trash_count.pack(side=tk.LEFT)

        btn_box = tk.Frame(toolbar, bg=COLOR_BG_SUB)
        btn_box.pack(side=tk.RIGHT)

        tk.Button(
            btn_box,
            text="♻️ 선택 복원",
            font=("Malgun Gothic", 9, "bold"),
            bg=COLOR_POINT_SKY,
            fg="#FFFFFF",
            relief="flat",
            padx=self.s(14),
            pady=self.s(6),
            cursor="hand2",
            command=self.handle_restore_from_trash,
        ).pack(side=tk.LEFT, padx=(0, self.s(6)))

        tk.Button(
            btn_box,
            text="❌ 영구 삭제",
            font=("Malgun Gothic", 9),
            bg=COLOR_BG_WHITE,
            fg=COLOR_DANGER_RED,
            relief="flat",
            highlightthickness=1,
            highlightbackground=COLOR_BORDER,
            padx=self.s(12),
            pady=self.s(5),
            cursor="hand2",
            command=self.handle_permanent_delete,
        ).pack(side=tk.LEFT, padx=(0, self.s(6)))

        tk.Button(
            btn_box,
            text="🧹 휴지통 비우기",
            font=("Malgun Gothic", 9),
            bg=COLOR_BG_WHITE,
            fg=COLOR_MUTED_GRAY,
            relief="flat",
            highlightthickness=1,
            highlightbackground=COLOR_BORDER,
            padx=self.s(12),
            pady=self.s(5),
            cursor="hand2",
            command=self.handle_empty_trash,
        ).pack(side=tk.LEFT)

        card = tk.Frame(
            self.content_frame,
            bg=COLOR_BG_WHITE,
            padx=self.s(10),
            pady=self.s(10),
            highlightthickness=1,
            highlightbackground=COLOR_BORDER,
        )
        card.pack(fill=tk.BOTH, expand=True)

        columns = ("name", "category", "open_date", "period_display", "deleted_date")
        self.trash_tree = ttk.Treeview(card, columns=columns, show="headings", selectmode="browse")
        headings = ("제품명", "제품 분류", "구매일 / 개봉일", "사용 가능 기간", "삭제일")
        for column, heading in zip(columns, headings):
            self.trash_tree.heading(column, text=heading)
            self.trash_tree.column(column, width=self.s(135), anchor="w" if column == "name" else "center")

        self.layout_scrollable_table(self.trash_tree)

        for product in trashed:
            self.trash_tree.insert(
                "",
                tk.END,
                iid=str(product["id"]),
                values=(
                    product["name"],
                    product["category"],
                    product["open_date"],
                    product.get("period_display") or f"{product['period_months']}개월",
                    product.get("deleted_date") or "-",
                ),
            )

        tk.Label(
            self.content_frame,
            text="💡 복원할 항목을 클릭하고 [선택 복원]을 누르면 [전체 제품]으로 다시 돌아갑니다.",
            font=("Malgun Gothic", 8),
            bg=COLOR_BG_SUB,
            fg=COLOR_MUTED_GRAY,
        ).pack(anchor="w", pady=(self.s(8), 0))

    def handle_restore_from_trash(self):
        selected = self.trash_tree.selection()
        if not selected:
            messagebox.showwarning("선택 오류", "복원할 제품을 휴지통에서 선택해 주세요.", parent=self.root)
            return

        product_id = int(selected[0])
        product_name = self.trash_tree.item(selected[0], "values")[0]
        if data_manager.restore_product(product_id):
            messagebox.showinfo("복원 완료", f"'{product_name}' 제품이 전체 제품으로 복원되었습니다.", parent=self.root)
            self.switch_view("휴지통")
        else:
            messagebox.showerror("복원 실패", "제품을 복원하지 못했습니다.", parent=self.root)

    def handle_permanent_delete(self):
        selected = self.trash_tree.selection()
        if not selected:
            messagebox.showwarning("선택 오류", "영구 삭제할 제품을 휴지통에서 선택해 주세요.", parent=self.root)
            return

        product_id = int(selected[0])
        product_name = self.trash_tree.item(selected[0], "values")[0]
        confirm = messagebox.askyesno(
            "영구 삭제 확인",
            f"'{product_name}' 제품을 영구 삭제하시겠습니까?\n\n영구 삭제 후에는 복구할 수 없습니다.",
            parent=self.root,
        )
        if not confirm:
            return

        if data_manager.delete_product(product_id):
            messagebox.showinfo("영구 삭제 완료", f"'{product_name}' 제품이 완전히 삭제되었습니다.", parent=self.root)
            self.switch_view("휴지통")
        else:
            messagebox.showerror("삭제 실패", "영구 삭제 중 오류가 발생했습니다.", parent=self.root)

    def handle_empty_trash(self):
        trashed = data_manager.get_trashed_products()
        if not trashed:
            messagebox.showinfo("알림", "휴지통이 이미 비어 있습니다.", parent=self.root)
            return

        confirm = messagebox.askyesno(
            "휴지통 비우기 확인",
            f"휴지통에 있는 {len(trashed)}개 제품을 모두 영구 삭제하시겠습니까?\n\n삭제 후에는 복구할 수 없습니다.",
            parent=self.root,
        )
        if not confirm:
            return

        removed = data_manager.empty_trash()
        messagebox.showinfo("비우기 완료", f"휴지통의 {removed}개 제품을 영구 삭제했습니다.", parent=self.root)
        self.switch_view("휴지통")



def main():
    enable_dpi_awareness()
    root = tk.Tk()
    LifeCheckUI(root)
    root.mainloop()


if __name__ == "__main__":
    main()
