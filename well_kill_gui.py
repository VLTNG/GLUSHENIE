# -*- coding: utf-8 -*-
"""Расчёт плотности и объёма жидкости глушения скважины (колонна 146 x 5,5 мм).

Графический интерфейс на tkinter (входит в Python, ставить ничего не нужно).
Запуск: python well_kill_gui.py
"""

try:
    import tkinter as tk
    from tkinter import ttk, messagebox
    HAS_TK = True
except ImportError:  # консольная среда без tkinter
    tk = None
    HAS_TK = False

# ---------------------------------------------------------------- константы ---
# Литры на метр длины (по методике расчёта):
L_PER_M_OPEN_HOLE = 13.6   # интервал от насоса до забоя (q - o)
L_PER_M_TUBING = 3.0       # внутри НКТ
L_PER_M_ANNULUS = 9.5      # затрубное пространство (колонна - НКТ)
# Гидростатический коэффициент: 1 м столба жидкости плотностью 1 г/см3 = 0.00981 МПа
HYDRO_COEFF = 0.00981
DENSITY_WATER = 0.86       # плотность при 0 % обводнённости, г/см3
DENSITY_OIL = 1.02         # плотность при 100 % обводнённости, г/см3


def parse_float(text, name):
    """Принимает и точку, и запятую; отсекает пустые и нечисловые значения."""
    text = text.strip().replace(",", ".")
    if not text:
        raise ValueError(f"Не заполнено поле «{name}».")
    try:
        return float(text)
    except ValueError:
        raise ValueError(f"Поле «{name}»: введите число (например, 2450 или 12,5).")


def compute(a, b, c, d, e, f, q, o, paker_depth=None):
    """Возвращает словарь с результатами. Все глубины в метрах, давление в МПа."""
    if not 0 <= f <= 100:
        raise ValueError("Процент обводнённости должен быть от 0 до 100.")
    avg_perforation = (a + b) / 2
    h = avg_perforation - c
    if h <= 0:
        raise ValueError("Глубина перфораций (средняя минус удлинение) должна быть больше нуля.")
    if q <= 0 or o <= 0:
        raise ValueError("Забой и глубина спуска насоса должны быть больше нуля.")
    if q < o:
        raise ValueError("Забой (q) не может быть меньше глубины спуска насоса (o).")
    if paker_depth is not None and not 0 < paker_depth < o:
        raise ValueError("Глубина установки пакера должна быть больше 0 и меньше глубины спуска насоса.")

    density = DENSITY_WATER + (DENSITY_OIL - DENSITY_WATER) * f / 100.0
    static_pressure = (h - d) * density * HYDRO_COEFF + e
    hydro_pressure = h * density * HYDRO_COEFF

    open_hole_vol = (q - o) * L_PER_M_OPEN_HOLE / 1000.0
    tubing_vol = o * L_PER_M_TUBING / 1000.0

    result = {
        "density": density,
        "avg_perforation": avg_perforation,
        "h": h,
        "static_pressure": static_pressure,
        "hydro_pressure": hydro_pressure,
        "open_hole_vol": open_hole_vol,
        "tubing_vol": tubing_vol,
    }

    if paker_depth is not None:
        annulus_above_paker = (o - paker_depth) * L_PER_M_ANNULUS / 1000.0
        first_cycle = open_hole_vol + tubing_vol + annulus_above_paker
        second_cycle = paker_depth * L_PER_M_ANNULUS / 1000.0 + tubing_vol
        result["with_paker"] = True
        result["paker_depth"] = paker_depth
        result["first_cycle"] = first_cycle
        result["second_cycle"] = second_cycle
        result["total"] = first_cycle + second_cycle
    else:
        annulus_full = o * L_PER_M_ANNULUS / 1000.0
        result["with_paker"] = False
        result["volume_one_cycle"] = open_hole_vol + tubing_vol + annulus_full
    return result


def format_result(r):
    lines = [
        f"Плотность жидкости глушения:            {r['density']:.2f} г/см³",
        f"Пластовое давление:                     {r['static_pressure']:.2f} МПа",
        f"Гидростатическое давление столба:       {r['hydro_pressure']:.2f} МПа",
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
    class App(tk.Tk):
        def __init__(self):
            super().__init__()
            self.title("Расчёт глушения скважины 146×5,5")
            self.resizable(False, False)

            frm = ttk.Frame(self, padding=16)
            frm.grid(row=0, column=0)

            ttk.Label(frm, text="Расчёт плотности и объёма жидкости глушения",
                      font=("Segoe UI", 12, "bold")).grid(row=0, column=0, columnspan=2, sticky="w")
            ttk.Label(frm, text="Эксплуатационная колонна 146 мм, стенка 5,5 мм",
                      foreground="#555").grid(row=1, column=0, columnspan=2, sticky="w", pady=(2, 12))

            self.vars = {}
            rows = [
                ("a", "Интервал верхних перфораций (верх), м"),
                ("b", "Интервал нижних перфораций (низ), м"),
                ("c", "Удлинение на средний интервал перфораций, м"),
                ("d", "Статический уровень в скважине, м"),
                ("e", "Избыточное давление / в затрубном пространстве, МПа"),
                ("f", "Обводнённость продукции, %"),
                ("q", "Искусственный забой, м"),
                ("o", "Глубина спуска насоса, м"),
            ]
            row = 2
            for key, label in rows:
                ttk.Label(frm, text=label).grid(row=row, column=0, sticky="w", pady=3)
                var = tk.StringVar()
                ttk.Entry(frm, textvariable=var, width=12).grid(row=row, column=1, sticky="e", pady=3)
                self.vars[key] = var
                row += 1

            self.has_paker = tk.BooleanVar(value=False)
            ttk.Checkbutton(frm, text="В скважине есть пакер", variable=self.has_paker,
                            command=self.toggle_paker).grid(row=row, column=0, columnspan=2, sticky="w", pady=(8, 2))
            row += 1

            ttk.Label(frm, text="Глубина установки пакера, м").grid(row=row, column=0, sticky="w", pady=3)
            self.paker_entry = ttk.Entry(frm, textvariable=self.vars.setdefault("paker", tk.StringVar()),
                                         width=12, state="disabled")
            self.paker_entry.grid(row=row, column=1, sticky="e", pady=3)
            row += 1

            btns = ttk.Frame(frm)
            btns.grid(row=row, column=0, columnspan=2, pady=(12, 8), sticky="ew")
            ttk.Button(btns, text="Рассчитать", command=self.calc).pack(side="left")
            ttk.Button(btns, text="Очистить", command=self.clear).pack(side="left", padx=6)
            row += 1

            self.out = tk.Text(frm, width=58, height=9, font=("Consolas", 10),
                               state="disabled", bg="#f4f4f4", relief="solid", borderwidth=1)
            self.out.grid(row=row, column=0, columnspan=2, sticky="ew")

        def toggle_paker(self):
            self.paker_entry.configure(state="normal" if self.has_paker.get() else "disabled")
            if not self.has_paker.get():
                self.vars["paker"].set("")

        def calc(self):
            labels = {
                "a": "интервал верхних перфораций", "b": "интервал нижних перфораций",
                "c": "удлинение на средний интервал", "d": "статический уровень",
                "e": "избыточное давление", "f": "обводнённость", "q": "искусственный забой",
                "o": "глубина спуска насоса",
            }
            try:
                vals = {k: parse_float(self.vars[k].get(), labels[k]) for k in labels}
                paker = None
                if self.has_paker.get():
                    paker = parse_float(self.vars["paker"].get(), "глубина установки пакера")
                res = compute(vals["a"], vals["b"], vals["c"], vals["d"], vals["e"],
                              vals["f"], vals["q"], vals["o"], paker)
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
            self.has_paker.set(False)
            self.toggle_paker()
            self.show("")


if __name__ == "__main__":
    App().mainloop()
