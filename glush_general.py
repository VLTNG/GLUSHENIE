# -*- coding: utf-8 -*-
"""Расчёт плотности и объёма жидкости глушения скважины (ПК, tkinter).

Объёмы считаются по геометрии: секции эксплуатационной колонны задаются
глубинами, наружным диаметром и толщиной стенки; НКТ — наружным диаметром
и толщиной стенки; длина НКТ равна глубине спуска насоса.

Запуск: python glush_general.py
"""

import math

try:
    import tkinter as tk
    from tkinter import ttk, messagebox
    HAS_TK = True
except ImportError:  # консольная среда без tkinter
    tk = None
    HAS_TK = False

# ---------------------------------------------------------------- константы ---
HYDRO_COEFF = 0.00981      # МПа на 1 м при плотности 1 г/см3
DENSITY_WATER = 0.86       # плотность при 0 % обводнённости, г/см3
DENSITY_OIL = 1.02         # плотность при 100 % обводнённости, г/см3


def parse_float(text, name):
    """Принимает и точку, и запятую; отсекает пустые и нечисловые значения."""
    text = str(text).strip().replace(",", ".")
    if not text:
        raise ValueError(f"Не заполнено поле «{name}».")
    try:
        return float(text)
    except ValueError:
        raise ValueError(f"Поле «{name}»: введите число (например, 2450 или 12,5).")


def area_mm2(d_mm):
    """Площадь круга в м2 по диаметру в мм."""
    d = d_mm / 1000.0
    return math.pi * d * d / 4.0


def validate_sections(sections, need_depth):
    """sections: список dict(from, to, dOut, wall). Возвращает отсортированный список."""
    if not sections:
        raise ValueError("Добавьте хотя бы одну секцию эксплуатационной колонны.")
    ordered = sorted(sections, key=lambda s: s["from"])
    for i, s in enumerate(ordered, 1):
        if s["to"] <= s["from"]:
            raise ValueError(f"Секция {i}: глубина «до» должна быть больше «от».")
        if s["wall"] <= 0 or s["dOut"] <= 0:
            raise ValueError(f"Секция {i}: диаметр и стенка должны быть больше нуля.")
        if s["dOut"] - 2 * s["wall"] <= 0:
            raise ValueError(f"Секция {i}: толщина стенки больше радиуса трубы.")
        if i == 1 and s["from"] > 0:
            raise ValueError("Секция 1 должна начинаться с глубины 0 м.")
        if i > 1:
            prev = ordered[i - 2]
            if s["from"] > prev["to"] + 0.001:
                raise ValueError(f"Разрыв между секциями: {prev['to']}–{s['from']} м.")
            if s["from"] < prev["to"] - 0.001:
                raise ValueError(f"Секции перекрываются: {s['from']}–{prev['to']} м.")
    last = ordered[-1]
    if last["to"] < need_depth - 0.001:
        raise ValueError(
            f"Последняя секция заканчивается на {last['to']} м, "
            f"а нужна глубина {need_depth} м (до забоя)."
        )
    return ordered


def _overlap_vol(ordered, z1, z2, area_func):
    vol = 0.0
    for s in ordered:
        lo = max(s["from"], z1)
        hi = min(s["to"], z2)
        if hi > lo:
            vol += area_func(s) * (hi - lo)
    return vol


def annulus_volume(ordered, z1, z2, tubing_outer_area):
    return _overlap_vol(ordered, z1, z2,
                        lambda s: area_mm2(s["dOut"] - 2 * s["wall"]) - tubing_outer_area)


def casing_volume(ordered, z1, z2):
    return _overlap_vol(ordered, z1, z2,
                        lambda s: area_mm2(s["dOut"] - 2 * s["wall"]))


def compute(a, b, c, d, e, f, q, o, sections, tub_d, tub_w, paker_depth=None):
    """Возвращает словарь с результатами. Глубины в метрах, давления в МПа."""
    if not 0 <= f <= 100:
        raise ValueError("Процент обводнённости должен быть от 0 до 100.")
    avg_perforation = (a + b) / 2.0
    h = avg_perforation - c
    if h <= 0:
        raise ValueError("Глубина перфораций (средняя минус удлинение) должна быть больше нуля.")
    if q <= 0 or o <= 0:
        raise ValueError("Забой и глубина спуска насоса должны быть больше нуля.")
    if q < o:
        raise ValueError("Забой не может быть меньше глубины спуска насоса.")
    if paker_depth is not None and not (0 < paker_depth < o):
        raise ValueError("Глубина установки пакера должна быть больше 0 и меньше глубины спуска насоса.")
    if tub_d <= 0 or tub_w <= 0:
        raise ValueError("Диаметр и стенка НКТ должны быть больше нуля.")
    if tub_d - 2 * tub_w <= 0:
        raise ValueError("Стенка НКТ больше радиуса трубы.")

    ordered = validate_sections(sections, max(q, o))
    for i, s in enumerate(ordered, 1):
        if min(s["to"], o) > s["from"] and s["dOut"] - 2 * s["wall"] <= tub_d:
            raise ValueError(
                f"Секция {i} (внутр. Ø {s['dOut'] - 2 * s['wall']:.1f} мм) уже НКТ "
                f"({tub_d} мм) на глубине до {min(s['to'], o)} м."
            )

    tub_outer_area = area_mm2(tub_d)
    tub_inner_area = area_mm2(tub_d - 2 * tub_w)

    density = DENSITY_WATER + (DENSITY_OIL - DENSITY_WATER) * f / 100.0
    static_pressure = (h - d) * density * HYDRO_COEFF + e
    hydro_pressure = h * density * HYDRO_COEFF

    tubing_vol = tub_inner_area * o
    casing_below_pump = casing_volume(ordered, o, q)
    total_annulus = annulus_volume(ordered, 0, o, tub_outer_area)

    result = {
        "density": density,
        "avg_perforation": avg_perforation,
        "h": h,
        "static_pressure": static_pressure,
        "hydro_pressure": hydro_pressure,
        "tubing_vol": tubing_vol,
        "casing_below_pump": casing_below_pump,
        "total_annulus": total_annulus,
        "with_paker": paker_depth is not None,
    }

    if paker_depth is not None:
        annulus_above_paker = annulus_volume(ordered, paker_depth, o, tub_outer_area)
        annulus_below_paker = annulus_volume(ordered, 0, paker_depth, tub_outer_area)
        first_cycle = casing_below_pump + tubing_vol + annulus_above_paker
        second_cycle = annulus_below_paker + tubing_vol
        result["paker_depth"] = paker_depth
        result["first_cycle"] = first_cycle
        result["second_cycle"] = second_cycle
        result["total"] = first_cycle + second_cycle
    else:
        result["volume_one_cycle"] = tubing_vol + total_annulus + casing_below_pump
    return result


def format_result(r):
    lines = [
        f"Плотность жидкости глушения:            {r['density']:.2f} г/см³",
        f"Пластовое давление:                     {r['static_pressure']:.2f} МПа",
        f"Гидростатическое давление столба:       {r['hydro_pressure']:.2f} МПа",
        "",
        "Справочно, объёмы по геометрии:",
        f"  внутри НКТ:                           {r['tubing_vol']:.2f} м³",
        f"  затрубье до насоса:                   {r['total_annulus']:.2f} м³",
        f"  колонна ниже насоса:                  {r['casing_below_pump']:.2f} м³",
    ]
    if r["with_paker"]:
        lines += [
            "",
            f"Объём 1-го цикла:                      {r['first_cycle']:.2f} м³",
            f"Объём 2-го цикла (после срыва пакера):  {r['second_cycle']:.2f} м³",
            f"Общий объём с пакером:                 {r['total']:.2f} м³",
        ]
    else:
        lines += [
            "",
            f"Объём жидкости для глушения 1 циклом:  {r['volume_one_cycle']:.2f} м³",
        ]
    return "\n".join(lines)


if HAS_TK:
    class SectionRow:
        """Строка таблицы секций колонны."""
        def __init__(self, parent, row, from_, to, d_out, wall):
            self.vars = [tk.StringVar(value=from_), tk.StringVar(value=to),
                         tk.StringVar(value=d_out), tk.StringVar(value=wall)]
            self.entries = []
            for col, var in enumerate(self.vars):
                ent = ttk.Entry(parent, textvariable=var, width=8)
                ent.grid(row=row, column=col, padx=3, pady=2)
                self.entries.append(ent)
            self.inner = ttk.Label(parent, text="—", width=8)
            self.inner.grid(row=row, column=4, padx=3, pady=2)
            self.del_btn = ttk.Button(parent, text="×", width=3,
                                      command=lambda: self.on_delete())
            self.del_btn.grid(row=row, column=5, padx=3, pady=2)
            for var in (self.vars[2], self.vars[3]):
                var.trace_add("write", lambda *_: self.update_inner())
            self.update_inner()
            self.on_delete = lambda: None

        def update_inner(self):
            try:
                d = float(self.vars[2].get().replace(",", "."))
                w = float(self.vars[3].get().replace(",", "."))
                self.inner.configure(text=f"{d - 2 * w:.1f}" if d - 2 * w > 0 else "—")
            except ValueError:
                self.inner.configure(text="—")

        def values(self):
            any_filled = any(v.get().strip() for v in self.vars)
            if not any_filled:
                return None
            return {k: parse_float(v.get(), f"секция, {n}")
                    for k, v, n in zip(("from", "to", "dOut", "wall"), self.vars,
                                       ("от", "до", "наружный диаметр", "стенка"))}


    class App(tk.Tk):
        def __init__(self):
            super().__init__()
            self.title("Расчёт глушения скважины — glush_general")
            self.resizable(False, False)

            frm = ttk.Frame(self, padding=14)
            frm.grid(row=0, column=0)

            ttk.Label(frm, text="Расчёт плотности и объёма жидкости глушения",
                      font=("Segoe UI", 12, "bold")).grid(row=0, column=0, columnspan=6, sticky="w")
            ttk.Label(frm, text="Объёмы считаются по геометрии: секции колонны, стенки колонны и НКТ",
                      foreground="#555").grid(row=1, column=0, columnspan=6, sticky="w", pady=(2, 10))

            self.vars = {}
            rows = [
                ("a", "Интервал верхних перфораций (верх), м"),
                ("b", "Интервал нижних перфораций (низ), м"),
                ("c", "Удлинение на средний интервал перфораций, м"),
                ("d", "Статический уровень в скважине, м"),
                ("e", "Избыточное давление / в затрубном пространстве, МПа"),
                ("f", "Обводнённость продукции, %"),
                ("q", "Искусственный забой, м"),
                ("o", "Глубина спуска насоса (НКТ), м"),
            ]
            row = 2
            for key, label in rows:
                ttk.Label(frm, text=label).grid(row=row, column=0, columnspan=4, sticky="w", pady=2)
                var = tk.StringVar()
                ttk.Entry(frm, textvariable=var, width=12).grid(row=row, column=4, columnspan=2, sticky="e", pady=2)
                self.vars[key] = var
                row += 1

            ttk.Separator(frm).grid(row=row, column=0, columnspan=6, sticky="ew", pady=8)
            row += 1

            ttk.Label(frm, text="Эксплуатационная колонна — секции по глубине",
                      font=("Segoe UI", 10, "bold")).grid(row=row, column=0, columnspan=6, sticky="w")
            row += 1
            headers = ["От, м", "До, м", "Наруж. Ø, мм", "Стенка, мм", "Внутр. Ø", ""]
            for col, text in enumerate(headers):
                ttk.Label(frm, text=text, foreground="#555").grid(row=row, column=col, padx=3, sticky="w")
            row += 1

            self.sections_frame = ttk.Frame(frm)
            self.sections_frame.grid(row=row, column=0, columnspan=6, sticky="w")
            self.section_rows = []
            self.add_section_row("0", "", "146", "5,5")
            row += 1

            ttk.Button(frm, text="+ Добавить секцию", command=self.add_section_row_action)\
                .grid(row=row, column=0, columnspan=2, sticky="w", pady=(4, 6))
            row += 1

            ttk.Separator(frm).grid(row=row, column=0, columnspan=6, sticky="ew", pady=8)
            row += 1

            ttk.Label(frm, text="НКТ (насосно-компрессорные трубы)",
                      font=("Segoe UI", 10, "bold")).grid(row=row, column=0, columnspan=6, sticky="w")
            row += 1
            for key, label in (("tubD", "Наружный диаметр НКТ, мм"),
                               ("tubW", "Толщина стенки НКТ, мм")):
                ttk.Label(frm, text=label).grid(row=row, column=0, columnspan=4, sticky="w", pady=2)
                var = tk.StringVar()
                ttk.Entry(frm, textvariable=var, width=12).grid(row=row, column=4, columnspan=2, sticky="e", pady=2)
                self.vars[key] = var
                row += 1

            ttk.Label(frm, text="Секции должны покрывать глубину от 0 до забоя без разрывов и наложений.",
                      foreground="#777").grid(row=row, column=0, columnspan=6, sticky="w", pady=(4, 6))
            row += 1

            self.has_paker = tk.BooleanVar(value=False)
            ttk.Checkbutton(frm, text="В скважине есть пакер", variable=self.has_paker,
                            command=self.toggle_paker).grid(row=row, column=0, columnspan=4, sticky="w")
            row += 1
            ttk.Label(frm, text="Глубина установки пакера, м").grid(row=row, column=0, columnspan=4, sticky="w", pady=2)
            var = tk.StringVar()
            self.vars["paker"] = var
            self.paker_entry = ttk.Entry(frm, textvariable=var, width=12, state="disabled")
            self.paker_entry.grid(row=row, column=4, columnspan=2, sticky="e", pady=2)
            row += 1

            btns = ttk.Frame(frm)
            btns.grid(row=row, column=0, columnspan=6, pady=(12, 8), sticky="ew")
            ttk.Button(btns, text="Рассчитать", command=self.calc).pack(side="left")
            ttk.Button(btns, text="Очистить", command=self.clear).pack(side="left", padx=6)
            row += 1

            self.out = tk.Text(frm, width=62, height=12, font=("Consolas", 10),
                               state="disabled", bg="#f4f4f4", relief="solid", borderwidth=1)
            self.out.grid(row=row, column=0, columnspan=6, sticky="ew")
            row += 1
            ttk.Label(frm, text="by vltng", foreground="#999").grid(row=row, column=0, columnspan=6, sticky="e", pady=(4, 0))

        def add_section_row(self, from_, to, d_out, wall):
            row_index = len(self.section_rows)
            sec = SectionRow(self.sections_frame, row_index, from_, to, d_out, wall)
            sec.on_delete = lambda s=sec: self.remove_section_row(s)
            self.section_rows.append(sec)
            self.renumber_sections()

        def add_section_row_action(self):
            prev_to = ""
            if self.section_rows:
                prev_to = self.section_rows[-1].vars[1].get().strip()
            self.add_section_row(prev_to, "", "", "")

        def remove_section_row(self, sec):
            if len(self.section_rows) <= 1:
                return
            sec.del_btn.destroy()
            sec.inner.destroy()
            for ent in sec.entries:
                ent.destroy()
            self.section_rows.remove(sec)
            self.renumber_sections()

        def renumber_sections(self):
            for i, sec in enumerate(self.section_rows):
                for ent in sec.entries:
                    ent.grid_configure(row=i)
                sec.inner.grid_configure(row=i)
                sec.del_btn.grid_configure(row=i)

        def toggle_paker(self):
            self.paker_entry.configure(state="normal" if self.has_paker.get() else "disabled")
            if not self.has_paker.get():
                self.vars["paker"].set("")

        def calc(self):
            labels = {
                "a": "интервал верхних перфораций", "b": "интервал нижних перфораций",
                "c": "удлинение на средний интервал", "d": "статический уровень",
                "e": "избыточное давление", "f": "обводнённость", "q": "искусственный забой",
                "o": "глубина спуска насоса", "tubD": "наружный диаметр НКТ",
                "tubW": "толщина стенки НКТ",
            }
            try:
                vals = {k: parse_float(self.vars[k].get(), labels[k]) for k in labels}
                sections = [sec.values() for sec in self.section_rows]
                sections = [s for s in sections if s is not None]
                paker = None
                if self.has_paker.get():
                    paker = parse_float(self.vars["paker"].get(), "глубина установки пакера")
                res = compute(vals["a"], vals["b"], vals["c"], vals["d"], vals["e"],
                              vals["f"], vals["q"], vals["o"], sections,
                              vals["tubD"], vals["tubW"], paker)
            except ValueError as err:
                messagebox.showwarning("Проверьте ввод", str(err))
                return
            self.show(format_result(res))

        def show(self, text):
            self.out.configure(state="normal")
            self.out.delete("1.0", "end")
            self.out.insert("1.0", text)
            self.out.configure(state="disabled")

        def clear(self):
            for var in self.vars.values():
                var.set("")
            for sec in self.section_rows:
                for w in sec.entries + [sec.inner, sec.del_btn]:
                    w.destroy()
            self.section_rows = []
            self.add_section_row("", "", "", "")
            self.has_paker.set(False)
            self.toggle_paker()
            self.show("")


if __name__ == "__main__":
    if not HAS_TK:
        raise SystemExit("Не найден tkinter. Установите Python с python.org (галочка tcl/tk).")
    App().mainloop()
