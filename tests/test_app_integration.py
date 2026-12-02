import functools
import tempfile
import tkinter as tk
import unittest
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import patch

import app
import data_manager
import product_manager


class IntegratedAppTests(unittest.TestCase):
    def setUp(self):
        try:
            self.root = tk.Tk()
        except tk.TclError as exc:
            self.skipTest(f"Tk unavailable: {exc}")
        self.root.withdraw()
        self.addCleanup(self.root.destroy)
        folder = Path(self.enterContext(tempfile.TemporaryDirectory(dir=Path(__file__).parent)))
        self.products = folder / "products.csv"
        config = folder / "config.json"
        self.today = date.today()
        self.products.write_text(
            "id,name,category,open_date,period_months\n"
            f"1,Lotion A,화장품,{self.today},1\n"
            "2,Lotion B,화장품,2020-01-01,1\n"
            f"3,Lotion C,세정용품,{self.today},2\n",
            encoding="utf-8-sig",
        )
        read_products = data_manager.load_products
        write_products = data_manager.save_products
        write_config = data_manager.save_config
        tests_data = {
            "load_products": lambda filepath=None: read_products(self.products),
            "save_products": lambda products, filepath=None: write_products(products, self.products),
            "load_config": functools.partial(data_manager.load_config, config),
            "save_config": lambda settings, filepath=None: write_config(settings, config),
        }
        self.enterContext(patch.multiple(data_manager, **tests_data))
        self.enterContext(patch.object(product_manager, "CSV_PATH", self.products))
        self.info = self.enterContext(patch("app.messagebox.showinfo"))
        self.ui = app.LifeCheckUI(self.root)
        self.root.update_idletasks()

    def visible_ids(self):
        return [int(self.ui.tree.set(row, "id")) for row in self.ui.tree.get_children()]

    def test_search_category_status_and_remaining_order(self):
        self.ui.product_query.set("  LOTION ")
        self.ui.category_filter.set("화장품")
        self.ui.load_product_table()
        self.assertEqual(self.ui.product_sort_button["text"], "등록순")
        self.assertEqual(self.visible_ids(), [1, 2])

        self.ui.product_sort_button.invoke()
        self.assertEqual(self.ui.product_sort_button["text"], "남은 기간순")
        self.assertEqual(self.visible_ids(), [2, 1])
        self.ui.product_sort_button.invoke()
        self.assertEqual(self.ui.product_sort_button["text"], "등록순")
        self.assertEqual(self.visible_ids(), [1, 2])

        self.ui.product_status_filter.set("기간 만료")
        self.ui.load_product_table()
        self.assertEqual(self.visible_ids(), [2])
        self.ui.product_query.set("결과 없음")
        self.assertEqual(self.visible_ids(), [])

    def test_usage_deadline_is_displayed_in_product_views(self):
        first_row, second_row, *_ = self.ui.tree.get_children()
        self.assertEqual(self.ui.tree.heading("end_date", "text"), "사용 기한")
        self.assertEqual(self.ui.tree.set(first_row, "end_date"), data_manager.calculate_end_date(self.today.isoformat(), 1))
        self.assertEqual(self.ui.tree.set(second_row, "end_date"), "2020-02-01")

        self.ui.switch_view("기간 만료")
        (expired_row,) = self.ui.status_tree.get_children()
        self.assertEqual(self.ui.status_tree.heading("end_date", "text"), "사용 기한")
        self.assertEqual(self.ui.status_tree.set(expired_row, "end_date"), "2020-02-01")

    def test_tables_scroll_in_both_directions_at_minimum_window_size(self):
        self.root.attributes("-alpha", 0.0)
        width, height = self.root.minsize()
        self.root.geometry(f"{width}x{height}")
        self.root.deiconify()

        tables = (
            ("전체 제품", "tree"),
            ("기간 임박", "status_tree"),
            ("기간 만료", "status_tree"),
            ("사용 완료 이력", "history_tree"),
        )
        for view, table_attribute in tables:
            with self.subTest(view=view):
                self.ui.switch_view(view)
                tree = getattr(self.ui, table_attribute)
                if view == "사용 완료 이력":
                    tree.column("name", width=800, minwidth=800)
                for _ in range(40):
                    tree.insert("", "end")
                self.root.update()

                horizontal = tree.master.grid_slaves(row=1, column=0)[0]
                vertical = tree.master.grid_slaves(row=0, column=1)[0]
                for scrollbar, position in ((horizontal, tree.xview), (vertical, tree.yview)):
                    self.assertTrue(scrollbar.winfo_ismapped())
                    self.assertLess(position()[1], 1.0)
                    scrollbar.tk.call(scrollbar["command"], "moveto", 1.0)
                    self.root.update_idletasks()
                    self.assertGreater(position()[0], 0.0)
                    self.assertEqual(position()[1], 1.0)
                    self.assertEqual(scrollbar.get(), position())

    def test_completion_and_reregistration_keep_old_data(self):
        row = self.ui.tree.get_children()[1]
        self.ui.tree.selection_set(row)
        original = self.products.read_bytes()
        tomorrow = (self.today + timedelta(days=1)).isoformat()
        with patch("app.simpledialog.askstring", return_value=tomorrow), patch("app.messagebox.showerror") as error:
            self.ui.handle_complete()
            error.assert_called_once()
        self.assertEqual(self.products.read_bytes(), original)

        with patch("app.simpledialog.askstring", return_value=self.today.isoformat()):
            self.ui.handle_complete()
        self.assertEqual(self.visible_ids(), [1, 3])
        self.assertEqual(data_manager.get_summary_counts()["total"], 2)
        self.assertEqual(data_manager.filter_products_by_status("기간만료"), [])

        self.info.reset_mock()
        self.ui.show_startup_alert()
        self.assertNotIn("Lotion B", str(self.info.call_args))

        self.ui.switch_view("사용 완료 이력")
        self.assertEqual(self.ui.history_tree.get_children(), ("2",))
        self.ui.history_tree.selection_set("2")
        initial_values = []
        dialog_class = app.ProductDialog

        def fill_dialog(*args, **kwargs):
            dialog = dialog_class(*args, **kwargs)
            initial_values.extend([
                dialog.entry_name.get(), dialog.combo_category.get(),
                dialog.entry_period.get(), dialog.entry_date.get(),
            ])
            dialog.set_today()
            dialog.after_idle(dialog.on_save)
            return dialog

        with patch("app.ProductDialog", side_effect=fill_dialog):
            self.ui.register_again()
        self.assertEqual(initial_values, ["Lotion B", "화장품", "1", ""])
        self.assertEqual(self.ui.current_menu, "전체 제품")
        self.assertEqual(self.visible_ids(), [1, 3, 4])
        old_product = product_manager.get_product_by_id(2)
        self.assertEqual(old_product["completed_date"], self.today.isoformat())
        self.assertEqual(product_manager.get_product_by_id(4)["usage_status"], data_manager.IN_USE)

    def test_saved_history_appears_newest_first_and_excludes_active_products(self):
        products = data_manager.load_products()
        products[1].update(usage_status=data_manager.COMPLETED, completed_date="2020-02-02")
        products.append({
            **products[1], "id": 4, "name": "Older lotion", "completed_date": "2020-01-15",
        })
        data_manager.save_products(products)

        self.ui.load_product_table()
        self.assertEqual(self.visible_ids(), [1, 3])
        self.info.reset_mock()
        self.ui.show_startup_alert()
        self.info.assert_not_called()

        self.ui.switch_view("사용 완료 이력")
        self.assertEqual(self.ui.history_tree.get_children(), ("2", "4"))
        self.assertEqual(self.ui.history_tree.set("2", "completed_date"), "2020-02-02")

    def test_startup_alert_uses_saved_threshold_and_ignores_search(self):
        data_manager.add_product(
            "Nine days", "화장품", "2026-01-01", 1, filepath=self.products,
        )
        self.ui.switch_view("설정")
        self.ui.alert_days_var.set(7)
        self.ui.save_alert_settings()
        self.assertEqual(data_manager.load_config()["alert_days"], 7)
        self.ui.switch_view("전체 제품")
        self.ui.product_query.set("없는 제품")
        self.assertEqual(self.visible_ids(), [])
        self.info.reset_mock()
        fixed_date = date(2026, 1, 23)
        with patch.object(
            data_manager, "get_products_with_status",
            functools.partial(data_manager.get_products_with_status, base_date=fixed_date),
        ):
            self.ui.show_startup_alert()
            notice = self.info.call_args.args[1]
            self.assertIn("Lotion B", notice)
            self.assertNotIn("Nine days", notice)
            data_manager.save_config({"alert_days": 14})
            self.ui.show_startup_alert()
            self.assertIn("Nine days", self.info.call_args.args[1])
