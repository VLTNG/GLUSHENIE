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


# ------------------------------------------------- расчёт срыва НКТ ---
STEEL_DENSITY = 7.85      # г/см3
G_ACCEL = 9.80665         # м/с2

# Примерные табличные значения (можно менять в интерфейсе)
DEFAULT_STEELS = [
    {"name": "Д", "yield_mpa": 380.0, "joint_pct": 100.0},
    {"name": "К", "yield_mpa": 500.0, "joint_pct": 100.0},
    {"name": "Е", "yield_mpa": 550.0, "joint_pct": 100.0},
    {"name": "Л", "yield_mpa": 650.0, "joint_pct": 100.0},
    {"name": "М", "yield_mpa": 750.0, "joint_pct": 100.0},
]
DEFAULT_SPO = [
    {"spo": 0.0, "pct": 100.0},
    {"spo": 4.0, "pct": 95.0},
    {"spo": 10.0, "pct": 85.0},
]


def spo_factor(spo, spo_table):
    if not spo_table:
        raise ValueError("Добавьте хотя бы одну строку в таблицу прочности резьбы от СПО.")
    ordered = sorted(spo_table, key=lambda x: x["spo"])
    if spo <= ordered[0]["spo"]:
        return ordered[0]["pct"] / 100.0
    last = ordered[-1]
    if spo >= last["spo"]:
        return last["pct"] / 100.0
    for i in range(1, len(ordered)):
        if spo <= ordered[i]["spo"]:
            a, b = ordered[i - 1], ordered[i]
            k = (spo - a["spo"]) / (b["spo"] - a["spo"])
            return (a["pct"] + (b["pct"] - a["pct"]) * k) / 100.0
    return last["pct"] / 100.0


def compute_pull_assembly(sections, steels, spo_table, sf, rho,
                          packer_kg, esp_stages, esp_stage_kg,
                          cable_entry_kg, cable_kg_per_m, cable_length=None):
    """Компоновка НКТ из секций разных групп/размеров + оборудование.

    sections: [{grade, d, wall, length, spo}]
    steels: [{name, yield_mpa, joint_pct}]
    """
    if not sections:
        raise ValueError("Добавьте хотя бы одну секцию НКТ.")
    if not steels:
        raise ValueError("Добавьте хотя бы одну группу стали в справочник.")
    steel_map = {}
    for i, st in enumerate(steels, 1):
        name = st["name"].strip()
        if not name:
            raise ValueError(f"Справочник сталей, строка {i}: укажите группу.")
        if name in steel_map:
            raise ValueError(f"Справочник сталей: группа «{name}» указана дважды.")
        if st["yield_mpa"] <= 0:
            raise ValueError(f"Сталь {name}: предел текучести должен быть больше нуля.")
        if not (0 < st["joint_pct"] <= 100):
            raise ValueError(f"Сталь {name}: прочность резьбы должна быть от 0 до 100 %.")
        steel_map[name] = st
    if sf <= 0:
        raise ValueError("Коэффициент запаса прочности должен быть больше нуля.")
    if rho < 0 or rho >= STEEL_DENSITY:
        raise ValueError("Плотность жидкости должна быть от 0 до 7,85 г/см³.")
    for label, val in (("вес пакера", packer_kg), ("число ступеней ЭЦН", esp_stages),
                       ("вес ступени ЭЦН", esp_stage_kg), ("вес кабельного ввода", cable_entry_kg),
                       ("вес 1 м кабеля", cable_kg_per_m)):
        if val < 0:
            raise ValueError("Значения оборудования не могут быть отрицательными.")

    buoy = 1 - rho / STEEL_DENSITY
    total_len = 0.0
    result_sections = []
    for idx, sec in enumerate(sections, 1):
        grade = sec["grade"].strip()
        st = steel_map.get(grade)
        if not st:
            raise ValueError(f"Секция {idx}: группа стали «{grade}» не найдена в справочнике.")
        d, wall, length, spo = sec["d"], sec["wall"], sec["length"], sec["spo"]
        if d <= 0 or wall <= 0:
            raise ValueError(f"Секция {idx}: диаметр и стенка должны быть больше нуля.")
        if d - 2 * wall <= 0:
            raise ValueError(f"Секция {idx}: толщина стенки больше радиуса трубы.")
        if length <= 0:
            raise ValueError(f"Секция {idx}: длина должна быть больше нуля.")
        if spo < 0:
            raise ValueError(f"Секция {idx}: число СПО не может быть отрицательным.")

        inner = d - 2 * wall
        area = math.pi / 4.0 * (d * d - inner * inner)
        mass_per_m = area * 1e-6 * STEEL_DENSITY * 1000
        weight_air = mass_per_m * length * G_ACCEL / 1000.0
        yield_load = st["yield_mpa"] * area / 1000.0
        thread_pct = st["joint_pct"] * spo_factor(spo, spo_table)
        allow = yield_load / sf * thread_pct / 100.0
        total_len += length
        result_sections.append({
            "grade": grade, "d": d, "wall": wall, "inner": inner, "length": length,
            "spo": spo, "area": area, "mass_per_m": mass_per_m, "weight_air": weight_air,
            "yield_load": yield_load, "thread_pct": thread_pct, "allow": allow,
            "weight_fluid": weight_air * buoy,
        })

    if cable_length is None:
        cable_length = total_len
    if cable_length < 0:
        raise ValueError("Длина кабеля не может быть отрицательной.")
    esp_kg = esp_stages * esp_stage_kg
    cable_kg = cable_kg_per_m * cable_length
    equip_kg = packer_kg + esp_kg + cable_entry_kg + cable_kg
    section_weight_air = sum(x["weight_air"] for x in result_sections)
    equip_air = equip_kg * G_ACCEL / 1000.0
    total_air = section_weight_air + equip_air
    total_fluid = total_air * buoy

    weight_above_fluid = 0.0
    max_hook = float("inf")
    limit_idx = -1
    for i, x in enumerate(result_sections):
        limit = x["allow"] + weight_above_fluid
        if limit < max_hook:
            max_hook = limit
            limit_idx = i
        weight_above_fluid += x["weight_fluid"]
    reserve = max_hook - total_fluid

    return {
        "sections": result_sections, "sf": sf, "rho": rho, "buoy": buoy,
        "packer_kg": packer_kg, "esp_stages": esp_stages, "esp_stage_kg": esp_stage_kg,
        "esp_kg": esp_kg, "cable_entry_kg": cable_entry_kg,
        "cable_kg_per_m": cable_kg_per_m, "cable_length": cable_length,
        "cable_kg": cable_kg, "equip_kg": equip_kg,
        "section_weight_air": section_weight_air,
        "total_air": total_air, "total_fluid": total_fluid,
        "max_hook": max_hook, "limit_idx": limit_idx, "reserve": reserve,
    }


def format_pull(r):
    def ts(kn):
        return kn / 9.80665

    lines = ["Секции НКТ (сверху вниз):"]
    for i, s in enumerate(r["sections"], 1):
        lines.append(
            f"  {i}) {s['grade']} {s['d']:g}×{s['wall']:g}×{s['length']:g} м, СПО {s['spo']:g}: "
            f"вес {s['weight_air'] / G_ACCEL:.2f} т, допустимое {s['allow']:.1f} кН "
            f"({ts(s['allow']):.1f} тс), резьба {s['thread_pct']:.0f}%"
        )
    lines += [
        "",
        f"Масса НКТ:                    {r['section_weight_air'] / G_ACCEL:.2f} т",
        f"Пакер:                        {r['packer_kg']:.1f} кг",
        f"ЭЦН ({r['esp_stages']:g} ступ. × {r['esp_stage_kg']:.1f} кг): {r['esp_kg']:.1f} кг",
        f"Кабельный ввод:               {r['cable_entry_kg']:.1f} кг",
        f"Кабель ({r['cable_length']:.0f} м × {r['cable_kg_per_m']:.2f} кг/м): {r['cable_kg']:.1f} кг",
        f"Итого на воздухе:             {r['total_air']:.1f} кН ({ts(r['total_air']):.2f} тс)",
        f"Вес в жидкости (ρ={r['rho']:g}):     {r['total_fluid']:.1f} кН ({ts(r['total_fluid']):.2f} тс)",
        "",
        f"Максимальное усилие на крюке:  {r['max_hook']:.1f} кН ({ts(r['max_hook']):.1f} тс)",
        f"  лимит по секции {r['limit_idx'] + 1} (сверху вниз)",
    ]
    if r["reserve"] >= 0:
        lines.append(f"Доп. нагрузка сверх веса:      {r['reserve']:.1f} кН "
                     f"({ts(r['reserve']):.2f} тс) — запас до допустимого")
    else:
        lines.append(
            f"ВНИМАНИЕ: вес колонны в жидкости превышает допустимое усилие на "
            f"{abs(r['reserve']):.1f} кН ({ts(abs(r['reserve'])):.2f} тс)!"
        )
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

            self.notebook = ttk.Notebook(self)
            self.notebook.pack(fill="both", expand=True)
            frm = ttk.Frame(self.notebook, padding=14)
            self.notebook.add(frm, text="Глушение скважины")
            pull_tab = ttk.Frame(self.notebook, padding=14)
            self.notebook.add(pull_tab, text="Срыв колонны НКТ")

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
            self.build_pull_tab(pull_tab)

        def _make_row(self, parent, cls, defaults, cols):
            row_frame = ttk.Frame(parent)
            row_frame.pack(fill="x", pady=1)
            vars_ = [tk.StringVar(value=d) for d in defaults]
            entries = []
            for var, width in zip(vars_, cols):
                ent = ttk.Entry(row_frame, textvariable=var, width=width)
                ent.pack(side="left", padx=2)
                entries.append(ent)
            btn = ttk.Button(row_frame, text="×", width=3)
            btn.pack(side="left", padx=2)
            return {"frame": row_frame, "vars": vars_, "entries": entries, "btn": btn}

        def _destroy_row(self, container, rowd):
            rowd["frame"].destroy()
            container.remove(rowd)

        def build_pull_tab(self, tab):
            ttk.Label(tab, text="Расчёт максимального веса для срыва колонны НКТ",
                      font=("Segoe UI", 12, "bold")).pack(anchor="w")
            ttk.Label(tab, text="Компоновка из разных труб (Ø, стенка, группа стали, СПО), ЭЦН, кабель, пакер, кабельный ввод",
                      foreground="#555").pack(anchor="w", pady=(2, 8))

            # --- секции НКТ
            ttk.Label(tab, text="Секции колонны НКТ (сверху вниз)", font=("Segoe UI", 10, "bold")).pack(anchor="w")
            hdr = ttk.Frame(tab)
            hdr.pack(fill="x")
            for text, w in (("Группа", 7), ("Ø, мм", 7), ("Стенка, мм", 9), ("Длина, м", 8), ("СПО", 6)):
                ttk.Label(hdr, text=text, width=w, foreground="#555").pack(side="left", padx=2)
            self.pull_sec_frame = ttk.Frame(tab)
            self.pull_sec_frame.pack(fill="x")
            self.pull_sec_rows = []
            self.add_pull_section("Д", "73", "5,5", "", "0")
            ttk.Button(tab, text="+ Добавить секцию НКТ",
                       command=lambda: self.add_pull_section("Д", "", "", "", "0")).pack(anchor="w", pady=(4, 2))
            ttk.Label(tab, text="Например: 73Е 600 м + 73Д 500 м + 60Д 200 м. СПО снижает прочность резьбы по таблице ниже.",
                      foreground="#777").pack(anchor="w", pady=(0, 8))

            # --- справочник сталей
            ttk.Label(tab, text="Справочник сталей (можно менять)", font=("Segoe UI", 10, "bold")).pack(anchor="w")
            hdr2 = ttk.Frame(tab)
            hdr2.pack(fill="x")
            for text, w in (("Группа", 8), ("Предел текучести, МПа", 20), ("Прочность резьбы, %", 18)):
                ttk.Label(hdr2, text=text, width=w, foreground="#555").pack(side="left", padx=2)
            self.steel_frame = ttk.Frame(tab)
            self.steel_frame.pack(fill="x")
            self.steel_rows = []
            for st in DEFAULT_STEELS:
                self.add_steel_row(st["name"], f"{st['yield_mpa']:g}", f"{st['joint_pct']:g}")
            ttk.Button(tab, text="+ Добавить группу",
                       command=lambda: self.add_steel_row("", "", "100")).pack(anchor="w", pady=(4, 2))
            ttk.Label(tab, text="Начальные значения примерные (Д 380, К 500, Е 550, Л 650, М 750 МПа) — правьте под свои таблицы.",
                      foreground="#777").pack(anchor="w", pady=(0, 8))

            # --- СПО
            ttk.Label(tab, text="Прочность резьбы от числа СПО", font=("Segoe UI", 10, "bold")).pack(anchor="w")
            hdr3 = ttk.Frame(tab)
            hdr3.pack(fill="x")
            for text, w in (("СПО", 8), ("Прочность резьбы, % от новой", 24)):
                ttk.Label(hdr3, text=text, width=w, foreground="#555").pack(side="left", padx=2)
            self.spo_frame = ttk.Frame(tab)
            self.spo_frame.pack(fill="x")
            self.spo_rows = []
            for sp in DEFAULT_SPO:
                self.add_spo_row(f"{sp['spo']:g}", f"{sp['pct']:g}")
            ttk.Button(tab, text="+ Добавить строку",
                       command=lambda: self.add_spo_row("", "")).pack(anchor="w", pady=(4, 2))
            ttk.Label(tab, text="Примерные значения: 0 СПО — 100 %, 4 — 95 %, 10 — 85 %; между точками — линейная интерполяция.",
                      foreground="#777").pack(anchor="w", pady=(0, 8))

            # --- оборудование и параметры
            ttk.Label(tab, text="Оборудование, жидкость и запас", font=("Segoe UI", 10, "bold")).pack(anchor="w")
            self.pull_vars = {}
            eq = ttk.Frame(tab)
            eq.pack(fill="x")
            fields = [
                ("pPacker", "Вес пакера, кг", "0"),
                ("pEspStages", "Число ступеней ЭЦН", "0"),
                ("pEspStage", "Вес одной ступени ЭЦН, кг", "0"),
                ("pCableEntry", "Вес кабельного ввода, кг", "0"),
                ("pCablePerM", "Вес 1 м кабеля, кг/м", "0"),
                ("pCableLen", "Длина кабеля, м (пусто = длина колонны)", ""),
                ("pRho", "Плотность жидкости, г/см³", "1,0"),
                ("pSF", "Коэффициент запаса прочности", "1,5"),
            ]
            for i, (key, label, default) in enumerate(fields):
                ttk.Label(eq, text=label).grid(row=i, column=0, sticky="w", pady=1)
                var = tk.StringVar(value=default)
                ttk.Entry(eq, textvariable=var, width=12).grid(row=i, column=1, sticky="e", pady=1, padx=(8, 0))
                self.pull_vars[key] = var

            btns = ttk.Frame(tab)
            btns.pack(fill="x", pady=(8, 4))
            ttk.Button(btns, text="Рассчитать", command=self.pull_calc).pack(side="left")
            ttk.Button(btns, text="Очистить", command=self.pull_clear).pack(side="left", padx=6)

            self.pull_out = tk.Text(tab, width=70, height=14, font=("Consolas", 9),
                                    state="disabled", bg="#f4f4f4", relief="solid", borderwidth=1)
            self.pull_out.pack(fill="x")
            ttk.Label(tab, text="by vltng", foreground="#999").pack(anchor="e", pady=(4, 0))

        # --- строки таблиц режима «Срыв НКТ»
        def add_pull_section(self, grade, d, wall, length, spo):
            rowd = self._make_row(self.pull_sec_frame, "sec", [grade, d, wall, length, spo], [6, 7, 8, 8, 6])
            rowd["btn"].configure(command=lambda: self.remove_pull_row(self.pull_sec_rows, rowd))
            self.pull_sec_rows.append(rowd)

        def add_steel_row(self, name, yield_m, joint_pct):
            rowd = self._make_row(self.steel_frame, "steel", [name, yield_m, joint_pct], [7, 18, 16])
            rowd["btn"].configure(command=lambda: self.remove_pull_row(self.steel_rows, rowd))
            self.steel_rows.append(rowd)

        def add_spo_row(self, spo, pct):
            rowd = self._make_row(self.spo_frame, "spo", [spo, pct], [7, 22])
            rowd["btn"].configure(command=lambda: self.remove_pull_row(self.spo_rows, rowd))
            self.spo_rows.append(rowd)

        def remove_pull_row(self, container, rowd):
            if len(container) <= 1:
                return
            self._destroy_row(container, rowd)

        def read_pull_sections(self):
            out = []
            for i, rowd in enumerate(self.pull_sec_rows, 1):
                vals = [v.get().strip() for v in rowd["vars"]]
                if not any(vals):
                    continue
                out.append({
                    "grade": vals[0],
                    "d": parse_float(vals[1], f"секция НКТ {i}, диаметр"),
                    "wall": parse_float(vals[2], f"секция НКТ {i}, стенка"),
                    "length": parse_float(vals[3], f"секция НКТ {i}, длина"),
                    "spo": parse_float(vals[4], f"секция НКТ {i}, СПО"),
                })
            return out

        def read_steels(self):
            out = []
            for i, rowd in enumerate(self.steel_rows, 1):
                vals = [v.get().strip() for v in rowd["vars"]]
                if not any(vals):
                    continue
                name = vals[0]
                out.append({
                    "name": name,
                    "yield_mpa": parse_float(vals[1], f"сталь {name or i}, предел текучести"),
                    "joint_pct": parse_float(vals[2], f"сталь {name or i}, прочность резьбы"),
                })
            return out

        def read_spo(self):
            out = []
            for i, rowd in enumerate(self.spo_rows, 1):
                vals = [v.get().strip() for v in rowd["vars"]]
                if not any(vals):
                    continue
                out.append({
                    "spo": parse_float(vals[0], f"таблица СПО, строка {i}, СПО"),
                    "pct": parse_float(vals[1], f"таблица СПО, строка {i}, прочность"),
                })
            return out

        def pull_calc(self):
            labels = {
                "pPacker": "вес пакера", "pEspStages": "число ступеней ЭЦН",
                "pEspStage": "вес одной ступени ЭЦН", "pCableEntry": "вес кабельного ввода",
                "pCablePerM": "вес 1 м кабеля", "pRho": "плотность жидкости",
                "pSF": "коэффициент запаса прочности",
            }
            try:
                vals = {k: parse_float(self.pull_vars[k].get(), labels[k]) for k in labels}
                cable_text = self.pull_vars["pCableLen"].get().strip()
                cable_len = parse_float(cable_text, "длина кабеля") if cable_text else None
                res = compute_pull_assembly(
                    self.read_pull_sections(), self.read_steels(), self.read_spo(),
                    vals["pSF"], vals["pRho"], vals["pPacker"], vals["pEspStages"],
                    vals["pEspStage"], vals["pCableEntry"], vals["pCablePerM"], cable_len)
            except ValueError as err:
                messagebox.showwarning("Проверьте ввод", str(err))
                return
            self.pull_out.configure(state="normal")
            self.pull_out.delete("1.0", "end")
            self.pull_out.insert("1.0", format_pull(res))
            self.pull_out.configure(state="disabled")

        def pull_clear(self):
            for container, add_fn, defaults in (
                (self.pull_sec_rows, lambda: self.add_pull_section("Д", "", "", "", "0"), None),
                (self.steel_rows, lambda: self.add_steel_row("Д", "380", "100"), None),
                (self.spo_rows, lambda: self.add_spo_row("0", "100"), None),
            ):
                for rowd in list(container):
                    rowd["frame"].destroy()
                container.clear()
                if add_fn is not None:
                    add_fn()
            # вернуть полные значения по умолчанию
            for rowd in list(self.steel_rows):
                rowd["frame"].destroy()
            self.steel_rows.clear()
            for st in DEFAULT_STEELS:
                self.add_steel_row(st["name"], f"{st['yield_mpa']:g}", f"{st['joint_pct']:g}")
            for rowd in list(self.spo_rows):
                rowd["frame"].destroy()
            self.spo_rows.clear()
            for sp in DEFAULT_SPO:
                self.add_spo_row(f"{sp['spo']:g}", f"{sp['pct']:g}")
            defaults = {"pPacker": "0", "pEspStages": "0", "pEspStage": "0", "pCableEntry": "0",
                        "pCablePerM": "0", "pCableLen": "", "pRho": "1,0", "pSF": "1,5"}
            for k, var in self.pull_vars.items():
                var.set(defaults.get(k, ""))
            self.pull_out.configure(state="normal")
            self.pull_out.delete("1.0", "end")
            self.pull_out.configure(state="disabled")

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
