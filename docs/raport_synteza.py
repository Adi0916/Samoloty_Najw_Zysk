"""Sprawozdanie SA i wykresy. Uruchom z katalogu projektu. Wymaga python-docx, Pillow i fontów Arial."""

import csv
import itertools
import math
import re
import zipfile
from pathlib import Path
from statistics import mean

from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor
from PIL import Image, ImageDraw, ImageFont

section = "SA-Synteza"
folder = Path("results/synthesis/wykresy") / section
folder.mkdir(exist_ok=True, parents=True)


def fmt(x, k=2):
    return f"{float(x):,.{k}f}".replace(",", " ").replace(".", ",")


def size(c):
    return c.replace("x", " × ")


def xml(t, **attrs):
    e = OxmlElement("w:" + t)
    for k, v in attrs.items():
        e.set(qn("w:" + k), str(v))
    return e


def ink(r, size, clr="182935", bold=False, font="Times New Roman"):
    r.font.name = font
    r.font.size = Pt(size)
    r.font.color.rgb = RGBColor.from_string(clr)
    r.bold = bold
    return r


def setup(section):
    doc = Document()
    s = doc.sections[0]
    s.page_width = Inches(8.5)
    s.page_height = Inches(11)
    s.left_margin = s.right_margin = s.top_margin = s.bottom_margin = Inches(1)
    s.header_distance = s.footer_distance = Inches(0.46)
    for sty, size in [
        ("Normal", 12),
        ("Heading 1", 15),
        ("Heading 2", 13),
        ("Title", 18),
    ]:
        z = doc.styles[sty]
        z.font.name = "Times New Roman"
        z.font.size = Pt(size)
        z.font.color.rgb = RGBColor.from_string("000000")
        z.font.bold = sty != "Normal"
        z.paragraph_format.space_before = Pt(5 if sty == "Heading 2" else 0)
        z.paragraph_format.space_after = Pt(6)
        z.paragraph_format.line_spacing = 1.1
        z.element.get_or_add_rPr().append(xml("lang", val="pl-PL"))
    ink(
        s.header.paragraphs[0].add_run(
            "BADANIA OPERACYJNE 2      /      PLANOWANIE LOTÓW     /     SYNTEZA SA"
        ),
        9,
        "396277",
        True,
        "Arial",
    )
    p0 = s.footer.paragraphs[0]
    p0.alignment = 2
    ink(
        p0.add_run("BO2     /     SYMULOWANE WYŻARZANIE                 "),
        9,
        "396277",
        True,
        "Arial",
    )
    p0._p.append(xml("fldSimple", instr="PAGE"))

    doc.core_properties.title = section
    doc.core_properties.author = "BO2"
    return doc


def typography(t):
    return re.sub(r"(?<=\d) (?=\d{3}\b|zł\b|ms\b|tys\.|p\.p\.)", "\u00a0", t)


def p(t):
    return doc.add_paragraph(typography(t))


def h(t):
    return doc.add_heading(t, 2)


def chapter(t):
    a = doc.add_heading(t, 1)
    a.paragraph_format.page_break_before = True


def note(t):
    a = doc.add_paragraph()
    a.paragraph_format.space_before = Pt(3)
    ink(a.add_run(typography(t)), 10.5, "3B596C")


def code(t):
    a = doc.add_paragraph()
    a.paragraph_format.line_spacing = 1.05
    a.paragraph_format.keep_together = True
    a._p.get_or_add_pPr().append(xml("shd", fill="EDF5F4"))
    ink(a.add_run(t), 9.2, "103B46", False, "Consolas")


doc = setup(section)
navy = "#16324b"
green = "#00776a"
gold = "#b35316"
gray = "#627484"
blue = "#285a91"
red = "#a83d35"
series = itertools.count(1)
names = []


def canvas(height):
    im = Image.new("RGB", (1490, height), "white")
    d = ImageDraw.Draw(im)

    def label(x, y, s, sz=31, color=navy, anchor="lm", bold=False):
        # Windows Arial nie zawiera wszystkich znaków indeksu dolnego.
        s = s.replace("₀", "0").replace("ₖ", "k")
        f = ImageFont.truetype(
            "C:/Windows/Fonts/" + ("arialbd" if bold else "arial") + ".ttf", sz
        )
        d.text((x, y), s, font=f, anchor=anchor, fill=color)

    def done(t, name="wykres"):
        i = next(series)
        name = f"{i:02}-{name}.png"
        names.append(name)
        im.save(folder / name)
        doc.add_picture(str(folder / name), width=Inches(6.48))
        doc.paragraphs[-1].paragraph_format.keep_with_next = True
        note(f"Rys. {i}. " + t)

    return d, label, done


def ticks(low, high):
    unit = 10 ** math.floor(math.log10((high - low) / 5))
    step = next(
        m * unit
        for m in (1, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10)
        if m * unit >= (high - low) / 5
    )
    return [i * step for i in range(math.ceil(low / step), math.floor(high / step) + 1)]


def chart(
    t,
    name,
    xs,
    series,
    xtitle,
    yt,
    labels=None,
    log=False,
    floor=None,
    ceil=None,
    height=545,
    marks=True,
):
    d, txt, done = canvas(height)
    X0, X1 = 138, 1395
    top, bot = 108, height - 115
    flat = [v for _, vs, _ in series for v in vs]
    span = max(max(flat) - min(flat), 0.01)
    lo = min(flat) - span * 0.1 if floor is None else floor
    hi = max(flat) + span * 0.1 if ceil is None else ceil
    if min(flat) >= 0 and lo < 0 and floor is None:
        lo = 0
    if floor is not None and ceil is None:
        hi = max(hi, lo + 0.01)

    def tr(v):
        return math.log10(v) if log else v

    def X(v):
        return X0 + (X1 - X0) * (tr(v) - tr(xs[0])) / (tr(xs[-1]) - tr(xs[0]))

    def Y(v):
        return bot - (bot - top) * (v - lo) / (hi - lo)

    txt(6, 29, yt, 29, navy, bold=True)
    for j, (title, vs, color) in enumerate(series):
        x = (326 if len(series) > 3 else 470) + j * (
            (1150 if len(series) > 3 else 1010) // len(series)
        )
        d.line((x, 30, x + 42, 30), fill=color, width=7)
        txt(x + 51, 30, title, 26 if len(series) > 3 else 29, color, bold=True)
    for v in ticks(lo, hi):
        y = Y(v)
        d.line((X0, y, X1, y), fill="#cddadf", width=2)
        txt(
            X0 - 17,
            y,
            fmt(v, 2 if hi - lo < 3 else 1 if hi - lo < 50 else 0),
            28,
            gray,
            "rm",
        )
    if lo < 0 < hi:
        d.line((X0, Y(0), X1, Y(0)), fill=gray, width=3)
    if labels is None:
        labels = [fmt(x, 0) for x in xs]
    for k, l in zip(xs, labels):
        if l:
            x = X(k)
            d.line((x, bot, x, bot + 8), fill=gray, width=2)
            txt(x, bot + 36, l, 27, navy, "mm")
    txt(
        755,
        height - 23,
        xtitle + ("   •   skala logarytmiczna" if log else ""),
        29,
        gray,
        "mm",
        True,
    )
    for j, (title, vs, color) in enumerate(series):
        coords = [(X(k), Y(v)) for k, v in zip(xs, vs, strict=True)]
        if max(vs) == min(vs):
            for xx in range(X0, X1, 34):
                d.line((xx, coords[0][1], xx + 20, coords[0][1]), fill=color, width=5)
        else:
            d.line(coords, fill=color, width=6)
            if marks:
                for x, y in coords:
                    d.ellipse(
                        (x - 9, y - 9, x + 9, y + 9),
                        fill=color,
                        outline="white",
                        width=2,
                    )
    done(t, name)


def scatter(labels, sets, caption, name, unit="Luka do DP (%)", left=305):
    d, txt, done = canvas(147 + len(labels) * 56)
    flat = [v for _, vs, _ in sets for v in vs]
    lo, hi = min(flat), max(flat)
    dx = max(hi - lo, 0.01)
    lo -= dx * 0.07
    hi += dx * 0.07

    def x(v):
        return left + (v - lo) / (hi - lo) * (1420 - left)

    txt(4, 26, unit, 27, navy, bold=True)
    for j, (l, vs, col) in enumerate(sets):
        a0 = 430 + j * (1050 // len(sets))
        d.ellipse((a0 - 10, 15, a0 + 10, 35), fill=col)
        txt(a0 + 22, 25, l, 30, col, bold=True)
    for v in ticks(lo, hi):
        xx = x(v)
        d.line(
            (xx, 115, xx, 125 + len(labels) * 56),
            fill=gray if v == 0 else "#d3e2e8",
            width=3 if v == 0 else 2,
        )
        txt(xx, 83, fmt(v, 1 if dx > 5 else 2), 28, gray, "mm")
    for i, l in enumerate(labels):
        y = 141 + 56 * i
        txt(6, y, l, 29, bold=True)
        d.line((left, y, 1420, y), fill="#e8eef0", width=2)
        for j, (_, vs, col) in enumerate(sets):
            xx = x(vs[i])
            yy = y + 13 * (j - (len(sets) - 1) / 2)
            d.ellipse(
                (xx - 10, yy - 10, xx + 10, yy + 10), fill=col, outline="white", width=1
            )
    done(caption, name)


def matrix(labels, columns, values, title, caption, unit="%", k=2, dx=255, name="mapa"):
    d, txt, done = canvas(132 + len(labels) * 74)
    txt(4, 26, title, 33, navy, bold=True)
    w = (1480 - dx) / len(columns)
    for i, x in enumerate(columns):
        txt(dx + i * w + w / 2, 85, x, 29, navy, "mm", True)
    low = min(map(min, values))
    high = max(map(max, values))
    for j, (lab, row) in enumerate(zip(labels, values)):
        y = 153 + j * 74
        txt(4, y, lab, 30, bold=True)
        for i, val in enumerate(row):
            u = (val - low) / (high - low or 1)
            col = tuple(round(243 + (q - 243) * u) for q in (13, 67, 92))
            x = dx + i * w
            d.rounded_rectangle((x, y - 34, x + w - 6, y + 34), radius=6, fill=col)
            txt(
                x + w / 2 - 3,
                y,
                fmt(val, k) + unit,
                29,
                "white" if u > 0.55 else "#102330",
                "mm",
                True,
            )
    done(caption, name)


def diagram(move):
    data = subset(read("examples"), operator=move)
    delta = int(data[0]["delta_grosz"]) / 100
    d, txt, done = canvas(470)
    for i, (phase, label, col) in enumerate(
        [("before", "PRZED", gray), ("after", "PO", green)]
    ):
        flights = subset(data, phase=phase)
        ports = [flights[0]["origin"]] + [r["destination"] for r in flights]
        y = 98 + i * 198
        txt(4, y, label, 32, col, bold=True)

        count = len(flights)

        def X(j, count=count):
            return 230 + 1150 * j / count

        for j, r in enumerate(flights):
            x0 = X(j) + 87
            x1 = X(j + 1) - 87
            d.line((x0, y, x1, y), fill=col, width=5)
            d.polygon([(x1, y), (x1 - 20, y - 12), (x1 - 20, y + 12)], fill=col)
            mid = (x0 + x1) / 2
            txt(mid, y - 61, r["departure"] + "–" + r["arrival"], 31, col, "mm", True)
            txt(
                mid,
                y + 63,
                fmt(int(r["profit_grosz"]) / 100, 2) + " zł",
                29,
                navy,
                "mm",
            )
        for j, port in enumerate(ports):
            x = X(j)
            d.rounded_rectangle((x - 84, y - 34, x + 84, y + 34), 12, fill=col)
            txt(x, y, port, 34, "white", "mm", True)
    txt(4, 437, "Zmiana zysku całego planu", 32, navy, bold=True)
    txt(
        1476,
        437,
        ("+" if delta > 0 else "") + fmt(delta) + " zł",
        37,
        green if delta >= 0 else red,
        "rm",
        True,
    )
    done(
        "Ruch "
        + move
        + ". Nad strzałką są sloty odlotu i lądowania, pod nią zysk lotu.",
        move + "-schemat",
    )


def export():
    Path("output/pdf").mkdir(exist_ok=True, parents=True)
    doc.save("output/" + section + ".docx")
    with zipfile.ZipFile(
        folder.parent / (section + ".zip"), "w", zipfile.ZIP_DEFLATED
    ) as z:
        for name in names:
            z.write(folder / name, name)
    print(section, len(names))


def rows(folder, name):
    with Path("research", folder, name + ".csv").open(encoding="utf-8-sig") as src:
        return list(csv.DictReader(src))


def read(name):
    return rows("sa_grid", name)


def subset(data, **kw):
    return [r for r in data if all(r[k] == v for k, v in kw.items())]


starts = ["profit_time", "random", "profit_cost", "farthest", "empty"]
pt, rand, pc, far, emp = starts
ops = ["shift", "loop", "detour", "remove", "retime", "replace", "window"]
modes = ["classic", "retime", "replace", "window", "smart"]
colors = [blue, gold, "#71519E", green, "#8a4356"]
day, wk, mo = "200x1", "200x7", "1000x30"
cases = [day, wk, mo]
grid = {(r["case"], r["label"]): r for r in read("summary")}
plain = {(r["case"], r["panel"], r["run"], r["vs"]): r for r in rows("plain", "pairs")}
planrows = [
    r
    for stage in ("fit", "modes", "check")
    for r in rows("synthesis", stage + "-summary")
]
group = {(r["case"], r["stage"], r["start"], r["key"]): r for r in planrows}
index = {
    (r["case"], r["stage"], r["start"], r["factor"], r["value"]): (
        r["case"],
        r["source_stage"],
        r["start"],
        r["key"],
    )
    for stage in ("fit", "modes", "check")
    for r in rows("synthesis", stage + "-axes")
}
checks = {
    (r["case"], r["start"], r["run"], r["vs"]): r for r in rows("synthesis", "pairs")
}
choices = {r["start"]: r for r in rows("synthesis", "choices")}


def record(s, f, k, c=wk):
    stage = "check" if f == "check" else "modes" if "." in f else "fit"
    return group[index[c, stage, s, f, str(k)]]


def val(s, f="ref", k="base", metric="gap", c=wk):
    return float(record(s, f, k, c)[metric])


def gap(c, s, k):
    return val(s, "check", k, c=c)


def old(c, k, field="mean_gap"):
    return float(grid[c, k][field])


def levels(f):
    return [k for c, z, s, field, k in index if c == wk and s == pt and field == f]


def spread(s, f):
    scores = [val(s, f, k) for k in levels(f)]
    return max(scores) - min(scores)


def line(
    f,
    title,
    caption,
    log=False,
    labels=None,
    xs=None,
    relative=True,
    choose=None,
    height=530,
):
    xs = xs or levels(f)
    series = [
        (s, [val(s, f, k) - (val(s) if relative else 0) for k in xs], col)
        for s, col in zip(starts, colors)
        if not choose or s in choose
    ]
    chart(
        caption,
        f,
        [float(k) for k in xs],
        series,
        title,
        "Zmiana luki (p.p.)" if relative else "Luka do DP (%)",
        labels,
        log,
        height=height,
    )


def dot(keys, series, caption, name, unit="Luka do DP (%)", left=280):
    scatter(
        keys,
        [(s, [fn(k) for k in keys], col) for s, fn, col in series],
        caption,
        name,
        unit,
        left,
    )


def compare_modes(f, title, caption, labels=None, log=False, xs=None):
    xs = xs or levels(f)
    chart(
        caption,
        "tryby-" + f,
        [float(k) for k in xs],
        [
            (t, [val(rand, m + f, k) for k in xs], co)
            for t, m, co in [
                ("W50", "", blue),
                ("window", "window.", green),
                ("smart", "smart.", gold),
            ]
        ],
        title,
        "Luka do DP (%)",
        labels,
        log,
        height=510,
    )


def dist_chart(c, vs):
    d, txt, done = canvas(491)
    data = [checks[c, s, "tuned", vs] for s in starts]
    vals = [[float(r[k]) for k in ("low_pp", "adv_pp", "high_pp")] for r in data]
    lo = min([0] + [v[0] for v in vals]) - 0.3
    hi = max([0] + [v[2] for v in vals]) + 0.3

    def X(v):
        return 282 + 1000 * (v - lo) / (hi - lo)

    txt(
        8,
        28,
        "Zysk po strojeniu względem " + vs + "  (p.p. optimum)",
        33,
        navy,
        bold=True,
    )
    for k in ticks(lo, hi):
        x = X(k)
        txt(x, 89, fmt(k, 1), 30, gray, "mm")
        d.line(
            (x, 119, x, 474),
            fill=gray if k == 0 else "#d3e1e6",
            width=3 if k == 0 else 2,
        )
    for i, (l, v, h) in enumerate(vals):
        y = 155 + 70 * i
        color = green if v > 0 else gold
        txt(5, y, starts[i], 32, navy, bold=True)
        d.line((X(l), y, X(h), y), fill=color, width=5)
        for t in (l, h):
            d.line((X(t), y - 13, X(t), y + 13), fill=color, width=4)
        d.ellipse((X(v) - 11, y - 11, X(v) + 11, y + 11), fill=color)
        txt(1476, y, ("+" if v > 0 else "") + fmt(v), 32, color, "rm", True)
    done(
        "Niezależna próba "
        + size(c)
        + ". Odcinki pokazują przedziały 95% dla średnich różnic po 30 parach. Po prawej od zera wygrywa wybrana konfiguracja.",
        "porownanie-" + vs,
    )


doc.add_heading("Symulowane wyżarzanie w planowaniu lotów", 0)
note("Sprawozdanie zbiorcze   /   Jeden samolot   /   Pięć startów   /   Siedem ruchów")
h("1    Implementacja i cel obliczeń")
p(
    "Samolot wylatuje z Warszawy (EPWA) i przed końcem horyzontu musi wrócić do bazy. Szukamy kolejności lotów oraz godzin ich wykonania, które maksymalizują sumę przychodów z biletów pomniejszoną o koszty zmienne. Plan pusty daje zero. Plan może kilkakrotnie odwiedzić ten sam port."
)
code(
    "Z(plan) = suma po lotach [liczba pasażerów × cena − koszt lotu]\nLuka (%) = 100 × (Z optymalne − Z najlepszego planu) / Z optymalne"
)
p(
    "Jedna doba ma 96 kwadransów. Między lądowaniem i kolejnym wylotem potrzeba co najmniej ośmiu slotów na obsługę. Wyloty mogą być późniejsze, więc wartość tego samego połączenia może się zmienić wraz z porą dnia."
)
h("Od reprezentacji planu do wyniku")
p(
    "W models.py obiekt Flight opisuje lot przez port początkowy, końcowy i slot odlotu. FlightSchedule przechowuje ich uporządkowaną sekwencję. Problem zawiera dostępne trasy i zysk kierunku zależny od czasu. Funkcja schedule_profit_grosz w calculations.py sumuje kwoty w groszach."
)
p(
    "W annealing.py funkcja anneal sprawdza poprawność startu, zapamiętuje osobno plan bieżący i najlepszy, a następnie losuje sąsiadów. Plan bieżący może przejściowo tracić. Funkcja zwraca rekord po ponownej walidacji planu i wartości zysku."
)
h("Trzy pytania badawcze")
p(
    "Jak zmienia się wynik po zastąpieniu zachłannego startu planem losowym? Ile zależy od chłodzenia, a ile od konstrukcji sąsiada? Czy wybrane ustawienia działają także przy innych ziarnach i dłuższym horyzoncie?"
)
note(
    "Przeszukiwanie lokalne (LS) służy jako porównanie pomocnicze. Programowanie dynamiczne (DP) wyznacza optimum tego samego modelu."
)
h("Gdzie szukać wyników")
note(
    "Implementacja SA  1–3     /     Ruchy  4–8     /     Dane i starty  9–11\nWrażliwość  12–17     /     Operatory i wagi  18–21     /     Porównanie z LS  22–23\nSprawdzenie na nowych ziarnach  24–27     /     Zestawienie nastaw  28–29"
)

chapter("1.1    Jak przebiega jedna iteracja")
p(
    "SAConfig w annealing.py przechowuje budżet, temperatury, długość poziomu, rodzaj chłodzenia, opcjonalne α i wagi ruchów. Obiekt Random(seed) oddziela losowanie wyszukiwania od losowania planu wejściowego."
)
code(
    "bieżący = start, rekord = lepszy ze startu i planu pustego\npowtórz N razy dla i = 0, ..., N−1\n    T = temperatura(i)\n    kandydat = losowy sąsiad(bieżący)\n    pomiń próbę niewykonalną lub identyczną z bieżącym\n    Δ = zysk(kandydat) − zysk(bieżący)             [zł]\n    jeśli Δ ≥ 0 lub losowanie U < exp(Δ / T)\n        bieżący = kandydat\n        jeśli poprawiono rekord, zapamiętaj bieżący\nzwróć rekord"
)
p(
    "Każda próba przesuwa zegar chłodzenia. Przy stracie D zł funkcja acceptance_probability dzieli zmianę w groszach przez 100, a następnie oblicza exp(−D/T). Dwa różne harmonogramy o równym zysku mogą się nawzajem zastąpić."
)
h("Jedna propozycja, dwie decyzje")
p(
    "W sieci 200 × 7 przy ziarnie 60 pierwsza propozycja remove zmniejszyła zysk o 184 876,31 zł. Wylosowano U = 0,2656. Przy 10 000 zł prawdopodobieństwo przyjęcia było poniżej 0,000001%. Przy 200 000 zł wzrosło do 39,68%, więc ruch został przyjęty."
)
traces = [read("trace-200x7-" + name) for name in ("main", "hot")]
x = list(range(121))
chart(
    "Pierwsze 120 prób obu przebiegów. Szukając lepszej trasy, algorytm może oddalić się od zapamiętanego rekordu.",
    "decyzja",
    x,
    [
        (name, [float(r[col]) / 1e8 for r in traces[j][:121]], co)
        for name, col, j, co in [
            ("10 tys. · stan", "current_grosz", 0, blue),
            ("200 tys. · stan", "current_grosz", 1, gold),
            ("200 tys. · rekord", "best_grosz", 1, green),
        ]
    ],
    "Numer propozycji",
    "Zysk (mln zł)",
    [str(v) if v % 20 == 0 else "" for v in x],
    height=485,
    marks=False,
)

chapter("1.2    Temperatura i kryterium zakończenia")
p(
    "Przy budżecie N i długości poziomu L numer poziomu wynosi j = ⌊i/L⌋, gdzie pierwsza próba ma indeks zero. Numer ostatniego poziomu to J = ⌊(N−1)/L⌋. Gdy J jest dodatnie, postęp chłodzenia wynosi u = j/J."
)
code(
    "Geometryczne    T = T₀ × (Tₖ / T₀)ᵘ\nLiniowe         T = (1−u) × T₀ + u × Tₖ\nOdwrotne        T = 1 / [(1−u)/T₀ + u/Tₖ]\nRęczne α        T = max(Tₖ, T₀ × αʲ)"
)
p(
    "W wariancie geometrycznym z automatycznym mnożnikiem kończymy dokładnie na Tₖ, jeśli są przynajmniej dwa poziomy. Dla N = 1 200, L = 10 oraz temperatur od 10 000 do 100 zł otrzymujemy α ≈ 0,962. Ręczne α może pozostawić wyższą temperaturę na końcu. Przy α = 1 lub L ≥ N temperatura jest stała."
)
x = list(range(120))
chart(
    "Szansa przyjęcia straty 10 tys. zł w kolejnych poziomach przy T₀ = 10 tys. zł i Tₖ = 100 zł.",
    "akceptacja",
    x,
    [
        (nm, [100 * math.exp(-10000 / fn(j / 119)) for j in x], co)
        for nm, fn, co in zip(
            ["Geometryczne", "Liniowe", "Odwrotne"],
            [
                lambda u: 10000 * 0.01**u,
                lambda u: 10000 - 9900 * u,
                lambda u: 1 / ((1 - u) / 10000 + u / 100),
            ],
            [blue, gold, green],
        )
    ],
    "Numer poziomu",
    "P(przyjęcia) (%)",
    [str(i) if i % 20 == 0 or i == 119 else "" for i in x],
    floor=0,
    ceil=40,
    height=510,
    marks=False,
)
h("Jak interpretować p₀")
p(
    "Jeśli chcemy na początku przyjmować stratę D z szansą p₀, wybieramy T₀ = −D/ln(p₀). W badaniu D = 10 000 zł. Szansa 50% odpowiada T₀ około 14 427 zł. Jest to druga skala opisu tej samej temperatury. Rzeczywisty odsetek przyjęć zależy też od wielkości proponowanych strat."
)
note(
    "Po N próbach wyszukiwanie się kończy. best_step wskazuje ostatnią ścisłą poprawę rekordu. final_grosz opisuje stan końcowy, a operating_profit_grosz zysk zwróconego planu."
)

chapter("2    Ruchy zmieniające czas lub długość planu")
h("shift    /    Przesunięcie jednego odlotu")
p(
    "Losujemy lot oraz przesunięcie o 1–8 kwadransów wcześniej lub później. Procedura repair w moves.py w razie potrzeby opóźnia następne loty. Zbyt wczesny odlot lub przekroczenie horyzontu powoduje odrzucenie."
)
diagram("shift")
p(
    "Przesunięcie o 90 minut zachowało zysk. SA może przejść do tego planu dzięki akceptacji remisu. Zmienił się zapas czasu dla sąsiednich lotów."
)
h("loop    /    Wstawienie pętli")
p(
    "W luce w porcie A dodajemy A–X–A. Pętla wraca do miejsca rozpoczęcia, więc zachowuje ciągłość. Może wypchnąć dalsze loty poza horyzont."
)
diagram("loop")
note(
    "Na wszystkich schematach pokazano zmieniony fragment przebiegu dla modelu 200 × 7. Odstępy między portami są umowne. Każdy ruch jest osobną propozycją dla tego samego losowego planu."
)

chapter("2.1    Dodawanie i usuwanie przesiadek")
h("detour    /    Zamiana jednego lotu na dwa")
p(
    "Zamiast lecieć z A do B, planujemy A–X–B. Dochodzi jeden lot i obsługa w X. W przykładzie dodatkowy przychód pokrywa koszt zmiany i pozostaje wystarczająco dużo czasu na dalszą część planu."
)
diagram("detour")
h("remove    /    Skrócenie planu")
p(
    "Wybieramy spójny podciąg lotów. Gdy końce są różne, zastępujemy go lotem bezpośrednim. Gdy końce się pokrywają, usuwamy cały powrót."
)
diagram("remove")
p(
    "Tutaj zysk maleje, ale samolot dociera do LTBJ o 43 kwadranse wcześniej. Po akceptacji takiej straty algorytm może wykorzystać powstały czas na inną trasę."
)

chapter("2.2    Lokalne dobieranie godzin")
h("retime    /    Ta sama trasa, inne godziny")
p(
    "Wybieramy od dwóch do sześciu lotów. Funkcja bounds w neighborhoods.py wyznacza najwcześniejszy dopuszczalny wylot i ostateczny termin lądowania. Algorytm _fit rozdziela dostępny czas oczekiwania, maksymalizując zysk przy ustalonej kolejności portów."
)
diagram("retime")
h("replace    /    Zmiana jednego portu pośredniego")
p(
    "Dla A–B–C losujemy nowy port X i wyznaczamy godziny dla A–X–C. Liczba lotów pozostaje stała. Jeżeli oba loty nie mieszczą się między sąsiadami, propozycja przepada."
)
diagram("replace")
note(
    "Pierwotna trasa pozostaje dopuszczalna dla retime, więc optymalizacja jej godzin nie pogarsza zysku. Przy replace stary port znika i taki gwarantowany wynik już nie obowiązuje."
)

chapter("2.3    Przebudowa fragmentu przez window")
p(
    "Losujemy od dwóch do czterech kolejnych lotów, zachowujemy oba końce fragmentu i godziny poza nim. Do portów fragmentu dodajemy jeden wylosowany port. Funkcja rebuild_window rozważa loty między portami tego ograniczonego zbioru i możliwość oczekiwania."
)
diagram("window")
p(
    "Z trzech lotów powstają cztery. Poprzedni fragment jest jednym z dopuszczalnych rozwiązań, więc dokładne DP w oknie może utrzymać lub poprawić zysk. Liczba lotów wyjściowych zależy od czasu i dostępnych portów."
)
h("Co dokładnie rozwiązuje lokalne DP")
p(
    "Stan V(A,t) opisuje najlepszy zysk od portu A i chwili t do ustalonego końca okna. Przeglądamy czas od końca. Możemy poczekać jeden slot albo odlecieć do B, dodać zysk tego lotu i wynik po obsłudze w B. Zapisane decyzje odtwarzają trasę. Koszt rośnie w przybliżeniu jak szerokość okna razy kwadrat liczby jego portów."
)
h("Dlaczego sama temperatura może nie mieć znaczenia")
p(
    "Przy jedynym aktywnym ruchu window propozycja nigdy nie obniża zysku. W tym przypadku SA nie wykonuje losowania akceptacji straty. Dla ustalonego startu i ziarna zmiana T₀, Tₖ lub α nie zmienia ścieżki. W mieszance pozostałe ruchy mogą już powodować straty."
)
note(
    "Przykłady pochodzą z research/sa_grid/examples.csv. Generuje je showcase w sa_replay.py, ziarno planu 100060, ziarno ruchu 901. To przykłady mechanizmu, a nie średnie efekty ruchów."
)


chapter("2.4    Tryb, pojedynczy ruch i lista wag")
p(
    "Nazwa window ma w interfejsie dwa znaczenia zależnie od sposobu wywołania. Wybór trybu wywołuje choose_move z neighborhoods.py. Podanie wektora wag uruchamia weighted_proposal w weights.py. W raporcie określenie „sam window” zawsze oznacza pojedynczy operator."
)


def mixes():
    d, txt, done = canvas(574)
    shades = [blue, "#487fa7", "#71519e", "#aa6894", gold, "#bd8440", green]
    for i, op in enumerate(ops):
        x = [5, 182, 339, 541, 752, 965, 1227][i]
        d.rectangle((x, 15, x + 22, 39), fill=shades[i])
        txt(x + 31, 28, op, 29, navy, bold=True)
    for i, (tag, ws) in enumerate(
        [
            ("classic", [1] * 4 + [0] * 3),
            ("tryb window", [1] * 4 + [0, 0, 4]),
            ("smart", [1] * 4 + [4] * 3),
            ("równe", [1] * 7),
            ("W50", [1] * 6 + [6]),
            ("W90", [1] * 6 + [54]),
            ("sam window", [0] * 6 + [1]),
        ]
    ):
        y = 105 + i * 70
        txt(5, y, tag, 32, bold=True)
        for j, w in enumerate(ws):
            x = 265 + 1200 * sum(ws[:j]) / sum(ws)
            width = 1200 * w / sum(ws)
            if w:
                d.rectangle((x, y - 23, x + width - 2, y + 23), fill=shades[j])
                if width >= 95:
                    txt(
                        x + width / 2,
                        y,
                        fmt(w * 100 / sum(ws), 1 if w * 100 % sum(ws) else 0) + "%",
                        26,
                        "white",
                        "mm",
                        True,
                    )
    done(
        "Szanse wylosowania przed kontrolą wykonalności dla planu z co najmniej dwoma lotami. Przy W90 każdy pozostały operator ma po 1⅔%.",
        "rozklady",
    )


mixes()
h("Jak zbudować te same ustawienia")
code(
    "kolejność      shift loop detour remove retime replace window\nW50              1     1     1      1      1      1      6\nW90              1     1     1      1      1      1     54\nsam window       0     0     0      0      0      0      1"
)
p(
    "W trybie smart po 25% przypada na retime, replace, window i całą klasykę, czyli po 6,25% na każdy z czterech klasycznych ruchów. Wbudowane tryby retime, replace i window dzielą próby po połowie między wskazany operator i klasykę."
)
p(
    "Dla planu krótszego niż dwa loty wbudowany tryb przechodzi do klasyki. Jawne wagi zachowują zera. Jeśli nie da się zastosować wylosowanego ruchu, tracimy próbę. Z pustego planu tylko loop potrafi wstawić pierwsze loty."
)
note(
    "W50 i W90 oznaczają w tym raporcie mieszanki wszystkich siedmiu ruchów z odpowiednio 50% i 90% udziałem window. Pojedynczy ruch ma wagę dodatnią wyłącznie na jednej pozycji."
)

chapter("3    Metodyka badań numerycznych")
h("Jedna instancja, wiele planów")
p(
    "Sieci mają 100, 200, 500 albo 1 000 lotnisk, horyzont wynosi 1, 7 albo 30 dni. Dla każdej pary różnych portów istnieje kierunek lotu. Sieć 1 000 × 30 ma 999 000 kierunków i 2 880 slotów. Zysk odnosimy do wartości DP dla tej samej sieci, zapisanej w research/dense/info.csv."
)
p(
    "Zamrożony wycinek z projektu zawiera współrzędne lotnisk i aktywność naziemną z OpenSky z 20 listopada 2026, od 17.07 do 17.08 UTC. Liczymy ostatni stan maszyny w tej minucie. Pełny graf jest konstrukcją testową. Liczby pasażerów i ceny to wartości modelowe."
)
code(
    "popyt bazowy = 95 + min(60, aktywność obu portów łącznie)\ncena bazowa w zł = 220 + 0,42 × dystans w kilometrach\nzysk = pasażerowie po ograniczeniu pojemnością × cena − koszt"
)
p(
    "W dense_model.py mnożnik rynku m zależy od chwili odlotu. Popyt mnożymy przez m, cenę przez 0,85 + 0,20m. Przychody oraz koszty obliczamy dla jednej maszyny. Zmiana liczby lotnisk zmienia też dostępne kierunki i ich aktywność."
)
h("Jak połączono wcześniejsze serie")
p(
    "Z sa_grid wzięto pełne grafy i próby z ziarnami 60–89. Wspólne konfiguracje rozpoznano po starcie, pełnych parametrach i wagach. Zgodność potwierdzają zysk początkowy, liczba lotów i DP. Z danych moves oraz plain korzystamy w osobnych porównaniach ze względu na odmienne ziarna lub nastawy."
)
p(
    "Zestawienia jakości pokazują średnie. W starszych zestawieniach często podawano medianę. Tutaj odczytujemy średnią lub obliczamy ją z pojedynczych prób. Nie uśredniamy wyników różnych rozmiarów sieci."
)
note(
    "Synteza obejmuje 16 800 biegów, w tym 14 580 nowych i 2 220 wykorzystanych z sa_grid. Na punkt przypada 30 ziaren. Odtworzenia do wykresów nie zwiększają liczby prób. Luki w procentach porównujemy przez różnicę w punktach procentowych (p.p.)."
)

chapter("3.1    Pięć sposobów zbudowania startu")
p(
    "profit_time ocenia przyrost zysku na slot zajęty przez oczekiwanie, lot i obsługę. Sprawdza wyloty do 32 slotów naprzód. profit_cost preferuje duży zysk względem kosztu lotu, a farthest najdalszy nieodwiedzony port. Dwie ostatnie konstrukcje unikają powtórzeń portów przed zamknięciem trasy. Zachowujemy najlepszy prefiks z powrotem do EPWA."
)
p(
    "random losuje kierunek z pozostawionym czasem na powrót i opóźnia odlot o 0–32 sloty w granicach dostępnego czasu. Generator nie odczytuje zysku. Ziarna planu to 100060–100089. empty zaczyna bez lotów. Przy ustalonym starcie deterministycznym zmienia się wyłącznie ziarno wyszukiwania."
)
dot(
    starts,
    [
        ("Start", lambda s: val(s, metric="start_gap"), gray),
        ("Po SA", lambda s: val(s), green),
    ],
    "Średnia luka przed i po 1 200 próbach w 200 × 7. Wariant bazowy W50, chłodzenie geometryczne z 10 000 do 100 zł, 10 prób na poziom.",
    "start",
)
h("Ile początkowej przewagi pozostaje?")
p(
    "Dla profit_time i random początkowe luki to 23,54% i 73,96%. Po wyżarzaniu maleją do 4,53% oraz 11,32%. Różnica spada z 50,42 do 6,79 p.p. Z losowego planu uzyskujemy większą poprawę, lecz wyższy zysk końcowy daje profit_time."
)
p(
    "profit_cost zaczyna od 72 lotów, profit_time od 22, a random średnio od 22,2. Duża liczba lotów może ograniczać miejsce na dokładanie kolejnych odcinków. Wysoka wartość startu zmniejsza też potencjał dalszej poprawy."
)
note(
    "Każda konfiguracja w danym punkcie używa dokładnie tego samego startu co pozostałe warianty dla tego ziarna. Losowania dalszych ruchów mogą się rozchodzić po różnych decyzjach."
)

chapter("3.2    Znaczenie rozmiaru sieci i liczby dni")
for key, t in [("blend.half", "profit_time"), ("start.random", "random")]:
    ns = [100, 200, 500, 1000]
    chart(
        "Start "
        + t
        + ". Wcześniejsza seria sa_grid, te same ustawienia W50 i po 30 ziaren na każdej z 12 instancji.",
        "siec-" + t,
        ns,
        [
            (
                str(d) + (" dzień" if d == 1 else " dni"),
                [old(f"{n}x{d}", key) for n in ns],
                co,
            )
            for d, co in zip((1, 7, 30), (blue, green, gold))
        ],
        "Liczba lotnisk",
        "Luka do DP (%)",
        floor=0,
        ceil=27,
        height=500,
    )
p(
    "Przy 200 × 1 na losowym starcie średnia luka jest o 0,16 p.p. mniejsza niż przy profit_time. Przy 200 × 7 jest już większa o 6,79 p.p. Dla 1 000 × 30 różnica rośnie do 18,30 p.p. przy tym samym budżecie 1 200 prób."
)
p(
    "Dwa plany o podobnej długości mogą mieć zupełnie inną jakość. Na długim horyzoncie każde lokalne okno obejmuje mniejszą część planu. Stały budżet daje wtedy mniej okazji do przebudowy poszczególnych odcinków."
)
note(
    "Wspólna skala osi pionowych pozwala porównać wysokość krzywych. Linie pomiędzy pomiarami ułatwiają śledzenie trendu. Nie oznaczają pomiarów pośrednich."
)

chapter("4    Wrażliwość na temperaturę początkową")
line(
    "initial_pln",
    "T₀ (zł)",
    "Zmiana względem W50 przy T₀ = 10 tys. zł dla tego samego startu. Wartość poniżej zera oznacza poprawę.",
    True,
)
line(
    "p0",
    "p₀ dla straty 10 000 zł (%)",
    "Nastawy przeliczone na T₀. Punkt p₀ = 99% odpowiada około 995 tys. zł. Oś pionowa porównuje z tym samym wariantem bazowym.",
)
p(
    "Dla profit_time podniesienie T₀ ze 100 do miliona zł zwiększa lukę z 4,33% do 8,30%. Dla empty zmniejsza ją z 20,18% do 11,39%. Ta sama zmiana działa więc w przeciwnych kierunkach."
)
p(
    "Dla random najlepszą średnią w siatce T₀ daje 200 tys. zł i luka 9,99%. Przy milionie jest to już 11,50%. Najlepszy punkt skali p₀ nie musi dawać tego samego wyniku, gdyż obie siatki obejmują różne temperatury."
)
note(
    "W całej analizie jednej osi pozostałe ustawienia to W50, N = 1 200, L = 10, T₀ = 10 000 zł, Tₖ = 100 zł i automatyczne chłodzenie geometryczne, poza wyraźnie zaznaczonymi zmianami."
)

chapter("4.1    Temperatura końcowa i współczynnik α")
line(
    "final_pln",
    "Tₖ (zł)",
    "Różnica wobec końcowych 100 zł. Gdy Tₖ = 10 tys. zł, nie zachodzi chłodzenie.",
    True,
)
alpha = levels("alpha")[1:]
labs = ["0,50", "0,80", "0,90", "0,95", "", "", "1,00"]
line(
    "alpha",
    "Ręczny mnożnik α",
    "Różnica względem automatycznego α ≈ 0,962. Widoczne punkty między 0,95 a 1 odpowiadają 0,98 i 0,99.",
    xs=alpha,
    labels=labs,
)
p(
    "Dla random luka przy zmianie Tₖ mieści się między 10,92% i 11,41%. Dla profit_time rozstęp wynosi jedynie 0,09 p.p. Dla empty pozostawienie wysokiej temperatury zmniejsza ryzyko utknięcia przy zerowym zysku."
)
p(
    "Przy α = 1 luka dla empty wynosi 12,72%, a dla α = 0,50 wynosi 17,40%. Dla profit_cost kierunek jest przeciwny. Widać, że zalecenie wolnego chłodzenia zależy od rodzaju planu początkowego."
)

chapter("4.2    Długość poziomu i kształt chłodzenia")
line(
    "per_level",
    "Liczba prób na poziom L",
    "Łącznie 1 200 prób. Dla L = 1 200 algorytm pozostaje w temperaturze początkowej do końca.",
    True,
    height=470,
)


def matrix_starts(labels, values, title, caption, name, unit="%", k=2, dx=265):
    matrix(labels, starts, values, title, caption, unit, k, dx, name)


matrix_starts(
    [
        "Geom. 10 tys.",
        "Lin. 10 tys.",
        "Odw. 10 tys.",
        "Geom. 200 tys.",
        "Lin. 200 tys.",
        "Odw. 200 tys.",
    ],
    [[val(s, f, k) for s in starts] for f in ("cooling", "hot") for k in levels(f)],
    "Luka do DP przy dwóch temperaturach początkowych",
    "Kolejno chłodzenie geometryczne, liniowe i odwrotne. Ciemniejsze pole to większa luka. Wartości porównujemy w obrębie kolumny.",
    "chlodzenie",
)
p(
    "Dla random zmiana L daje rozstęp 0,21 p.p. Przy wysokim T₀ ważniejszy jest sposób chłodzenia. Przy 200 tys. zł średnia luka jest równa 9,99% dla krzywej geometrycznej, 11,23% dla liniowej i 10,08% dla odwrotnej."
)
note(
    "Wartości Tₖ = T₀, α = 1 i L = N opisują ten sam przebieg stałej temperatury. Zbieżność ich wyników jest kontrolą spójności implementacji."
)

chapter("4.3    Liczba prób i czas wyszukiwania")
line(
    "steps",
    "Budżet propozycji N",
    "Każdy budżet ma osobny, pełny cykl chłodzenia. Na tej stronie pokazujemy poziom luki, bez odejmowania wartości bazowej.",
    True,
    relative=False,
    height=485,
)
n = levels("steps")
chart(
    "Start random. Średni czas CPU solvera w milisekundach. Wartości służą ocenie skali kosztu i zależą od obciążenia komputera.",
    "koszt",
    [int(k) for k in n],
    [
        (t, [val(rand, m + "steps", k, "cpu_ms") for k in n], co)
        for t, m, co in [
            ("W50", "", blue),
            ("window", "window.", green),
            ("smart", "smart.", gold),
        ]
    ],
    "Budżet propozycji N",
    "Czas CPU (ms)",
    log=True,
    floor=0,
    height=480,
)
p(
    "Dla random przy 150 próbach W50 pozostawia 22,75% luki. Po 1 200 próbach jest to 11,32%, a po 4 800 już 6,38%. Dla profit_time te same budżety dają 7,65%, 4,53% i 2,94%. Większy budżet zmniejsza różnicę między startami."
)
note(
    "Poza pomiarem pozostają przygotowanie grafu, konstrukcja startu i zewnętrzna weryfikacja. Starsze punkty sa_grid obejmują rejestrowanie śladu. Pomiary w nowej serii uruchamiano równolegle. Porównanie czasu na wspólnych warunkach podano też w końcowej próbie."
)


chapter("4.4    Random, smart i tryb window")
p(
    "Na tych samych losowych planach 200 × 7 zmieniamy każdy parametr także dla wbudowanych trybów smart i window. Krzywe pokazują średnią z 30 startów. Im niżej jest punkt, tym większa część optymalnego zysku została osiągnięta."
)
compare_modes(
    "initial_pln",
    "T₀ (zł)",
    "Losowy start. W50 i tryb window mają po 50% szans na przebudowę okna, ale inaczej dzielą pozostałe próby.",
    log=True,
)
compare_modes(
    "alpha",
    "Ręczny mnożnik α",
    "Losowy start. Dla α = 0,50 smart kończy z luką 12,97%, dla 0,95 z 14,11%. Wahania samego trybu window są mniejsze.",
    xs=alpha,
    labels=labs,
)
p(
    "Przy random wbudowany smart uzyskuje najlepszy spośród tych punktów T₀ przy 50 tys. zł, a tryb window przy 200 tys. zł. Przy profit_time smart z wysoką temperaturą traci znacznie więcej. Podniesienie T₀ z 500 do miliona zł zwiększa lukę z 5,21% do 13,40%."
)
note(
    "Dla smart tylko jedna na cztery próby średnio dotyczy window. Różnice jakości między trybami obejmują cały rozkład ruchów i sposób losowania."
)

chapter("4.5    Które parametry są najbardziej odczuwalne?")
factors = [
    "initial_pln",
    "final_pln",
    "alpha",
    "per_level",
    "cooling",
    "steps",
    "share",
]
labs2 = ["T₀", "Tₖ", "α", "Poziom L", "Krzywa", "Próby N", "Udział window"]
matrix_starts(
    labs2,
    [[spread(s, f) for s in starts] for f in factors],
    "Rozstęp średnich luk przy W50 (p.p.)",
    "Różnica między najgorszym a najlepszym punktem osobno dla każdego parametru. Przy zmianie udziału window zmieniają się wagi wszystkich ruchów.",
    "czulosc",
    "",
)
matrix(
    labs2[:-1],
    ["PT · smart", "PT · window", "R · smart", "R · window"],
    [
        [spread(s, m + "." + f) for s in [pt, rand] for m in ["smart", "window"]]
        for f in factors[:-1]
    ],
    "Rozstęp średnich luk w trybach wbudowanych (p.p.)",
    "PT oznacza profit_time, R oznacza random. Duża liczba wskazuje, że wybór nastawy mocno zmieniał średni wynik.",
    unit="",
    name="czulosc-trybow",
)
p(
    "Dla random w W50 największe rozstępy dają udział window i budżet. Wśród samych parametrów cieplnych najsilniejszy jest T₀. Dla profit_cost większy wpływ miało Tₖ. W smart przy profit_time rozstęp dla T₀ przewyższa nawet rozstęp dla liczby prób."
)
note(
    "To analiza w granicach przetestowanych zakresów. Rozstęp może być duży przez jeden skrajny punkt. Nie jest miarą istotności statystycznej ani pochodną funkcji celu."
)

chapter("5    Siedem ruchów pojedynczo")
matrix_starts(
    ops,
    [[val(s, "single", op) for s in starts] for op in ops],
    "Jeden aktywny operator, 1 200 prób",
    "Średnia luka do DP. Ciemniejsze pole oznacza większą lukę. Dla empty sześć operatorów nigdy nie zbuduje pierwszego lotu.",
    "pojedyncze",
)
dot(
    ops,
    [
        ("profit_time", lambda k: val(pt, "single", k, "cpu_ms"), blue),
        ("random", lambda k: val(rand, "single", k, "cpu_ms"), gold),
    ],
    "Średni czas CPU dla pojedynczego ruchu jako jedynego generatora przez cały bieg, w serii sa_grid. Liczba prób jest identyczna.",
    "koszt-ruchow",
    "Czas CPU (ms)",
)
p(
    "Na random sam shift ma lukę 58,03%, sam replace 24,56%, a sam window 7,26%. Na profit_time sam shift pozostawia 23,54%, dokładnie tyle co plan początkowy. Miejsce na poprawę zależy więc od części rozwiązania, którą wolno zmieniać."
)
note(
    "Wyższy koszt window wynika z lokalnego DP dla każdego wylosowanego fragmentu. Przy tym samym czasie zegarowym liczba wykonanych propozycji może być różna."
)

chapter("5.1    Mieszanki i wagi ruchów")
matrix_starts(
    modes,
    [[val(s, "mode", m) for s in starts] for m in modes],
    "Wbudowane tryby wyszukiwania",
    "Luka przy T₀ = 10 tys. zł. W trzech środkowych wierszach połowa losowań przypada na klasykę. W ostatnim wierszu jest to jedna czwarta.",
    "wbudowane",
)
line(
    "share",
    "Udział window wśród prób (%)",
    "Jawne wagi, pozostałe sześć ruchów ma równe udziały. Pusty plan analizujemy osobno na kolejnej stronie.",
    relative=False,
    choose=starts[:4],
    height=555,
)
p(
    "Dla random sześć ruchów bez window daje średnią lukę 33,76%. Równe wagi siedmiu ruchów dają 16,88%, W50 daje 11,32%, W90 daje 8,33%, a sam window 7,26%. Dla profit_time wzrost z 75% do 90% nie przynosi poprawy."
)
note(
    "Bez window nadal dopuszczamy retime i replace. Klasyczne cztery ruchy z wektorem 1 1 1 1 0 0 0 dają osobno 43,57% dla random. Wbudowany classic stosuje inny sposób losowania i osiąga 43,31%."
)

chapter("5.2    Dlaczego pusty plan potrzebuje temperatury?")
p(
    "Przy W90 tylko 1/60 losowań przypada na loop. Pierwsza pętla startuje o najwcześniejszej godzinie i może być stratna. Dopóki plan jest pusty, operator window nie ma żadnego fragmentu do przebudowy."
)
launch = rows("synthesis", "launch")
xx = list(range(0, 1201, 30))
chart(
    "Udział uruchomień z co najmniej jednym dodatnim rekordem do danej próby. Każda linia obejmuje 30 ziaren dla W90, start empty.",
    "pierwszy-zysk",
    xx,
    [
        (
            nm,
            [
                100
                * sum(
                    1
                    for r in launch
                    if r["key"] == key
                    and r["first_positive"]
                    and int(r["first_positive"]) <= t
                )
                / 30
                for t in xx
            ],
            co,
        )
        for key, nm, co in [
            ("share500.90", "500 zł", blue),
            ("share.90", "10 tys. zł", gold),
            ("share200000.90", "200 tys. zł", green),
        ]
    ],
    "Numer propozycji",
    "Dodatni rekord (%)",
    [str(t) if t % 150 == 0 else "" for t in xx],
    floor=0,
    ceil=100,
    height=510,
    marks=False,
)
h("To samo ziarno, dwa różne przebiegi")
p(
    "Przy ziarnie 60 oraz T₀ = 10 tys. zł żadna propozycja nie została zaakceptowana. Przy T₀ = 200 tys. zł w kroku 27 weszła pętla ze stratą 3 996 zł. W kroku 28 pojawił się pierwszy dodatni rekord. Ostateczny zysk wyniósł 3 187 556,15 zł."
)
p(
    "Dla 500 zł bez zysku zakończyło się 16 z 30 biegów, dla 10 tys. zł było ich 14, a dla 200 tys. zł żaden. Przy najwyższej z tych temperatur w 29 przypadkach pierwszy zaakceptowany ruch był stratny. Średnia luka spadła z 53,89% przy 10 tys. zł do 9,90% przy 200 tys. zł."
)
dot(
    starts[:4],
    [
        ("500 zł", lambda s: val(s, "share500", 90), blue),
        ("10 tys. zł", lambda s: val(s, "share", 90), gold),
        ("200 tys. zł", lambda s: val(s, "share200000", 90), green),
    ],
    "Dla porównania, te same temperatury i W90 przy czterech niepustych startach. Dla random luka zmienia się tylko z 8,33% do 8,26%.",
    "w90-temperatury",
)

chapter("5.3    Przebieg poprawy na tych samych planach")
for s in (rand, pt):
    records = rows("synthesis", "progress-" + s)

    def trajectory(k, records=records):
        return [
            mean(
                100 * (1 - int(r["best"]) / int(r["dp"]))
                for r in records
                if r["key"] == k and int(r["step"]) == t
            )
            for t in xx
        ]

    chart(
        "Start "
        + s
        + ". Średnia luka rekordu w przebiegu zaplanowanym na 1 200 prób. Próbki co 30 propozycji.",
        "przebieg-" + s,
        xx,
        [
            (t, trajectory(k), co)
            for k, t, co in [
                ("ref.base", "W50", blue),
                ("mode.smart", "smart", gold),
                ("single.window", "sam window", green),
            ]
        ],
        "Numer propozycji",
        "Luka do DP (%)",
        [str(t) if t % 150 == 0 else "" for t in xx],
        height=505,
        marks=False,
    )
p(
    "Na random po 30 propozycjach luka spada z 73,96% do 29,35% dla samego window, 35,28% dla W50 i 38,91% dla smart. Po 600 propozycjach wynosi odpowiednio 10,37%, 14,77% i 17,90%. Przy profit_time także prowadzi sam window."
)
note(
    "Osie pionowe mają różne zakresy. Ten wykres śledzi jedną trajektorię na ziarno. W badaniu budżetu przy zmianie N od początku przelicza się harmonogram temperatury."
)

chapter("6    Wcześniejsze wyniki i odniesienie do LS")
p(
    "W poprzedniej serii moves testowano pięć wbudowanych trybów przy T₀ = 500 zł, Tₖ = 100 zł, 1 200 próbach i ziarnach 30–59. Pokazujemy je oddzielnie. LS10 wykonuje 120 decyzji, wybierając najlepszą ścisłą poprawę z dziesięciu sąsiadów na decyzję."
)
archive = {s: rows("moves", name) for s, name in [(pt, "raw"), (rand, "random")]}


def hist(c, s, method, m):
    return mean(
        float(r["gap_pct"])
        for r in archive[s]
        if r["case"] == c and r["method"] == method and r["mode"] == m
    )


for c in [wk, mo]:
    matrix(
        modes,
        ["PT · SA", "PT · LS10", "R · SA", "R · LS10"],
        [
            [hist(c, s, method, k) for s in [pt, rand] for method in ["SA500", "LS"]]
            for k in modes
        ],
        "Wcześniejsza seria    /    " + size(c),
        "Średnia luka do DP. PT to profit_time, R to random. Każda para SA i LS10 korzysta ze wspólnego startu.",
        "%",
        name="historia-" + c,
    )
p(
    "Na random przy 1 000 × 30 tryb window osiągnął 25,02% wobec 26,83% LS10. Dla profit_time wartości to 6,73% i 6,05%, więc kierunek różnicy się zmienia. W obu porównaniach zmiana startu daje większą różnicę niż wybór SA lub LS10."
)

chapter("6.1    Co pozostaje bez lokalnego DP?")
p(
    "Poprzednia seria plain badała wyłącznie losowe starty. Poniżej izolujemy cztery ruchy klasyczne. W wariancie cold zachowujemy przechodzenie między równymi planami i ustawiamy temperaturę na 0,00001 zł. Każda strata choćby o grosz jest wtedy odrzucana."
)
plainidx = {
    (r["case"], r["panel"], r["factor"], r["value"]): r["run"]
    for r in rows("plain", "axes")
}


def prev(c, f, k, other="LS10", stage="validation"):
    return float(plain[c, stage, plainidx[c, stage, f, k], other]["adv_pp"])


chart(
    "Wcześniejsza walidacja dla 30 losowych planów i dwóch ziaren na plan. Użyto T₀ = 10 tys. zł i Tₖ = 100 zł. Dodatnia różnica oznacza przewagę SA.",
    "klasyka",
    ns,
    [
        (
            str(d) + (" dzień" if d == 1 else " dni"),
            [prev(f"{k}x{d}", "control", "SA") for k in ns],
            co,
        )
        for d, co in zip((1, 7, 30), (blue, green, gold))
    ],
    "Liczba lotnisk",
    "SA − LS10 (p.p.)",
    height=475,
)
dot(
    cases,
    [
        (
            "Wobec LS10",
            lambda c: prev(c, "selected", "linear", "LS10", "holdout"),
            blue,
        ),
        (
            "Wobec cold",
            lambda c: prev(c, "selected", "linear", "cold", "holdout"),
            green,
        ),
    ],
    "Osobne sprawdzenie wariantu liniowego od 200 tys. do 100 zł. Tym razem przypada jedno ziarno na każdy z 30 nowych planów.",
    "klasyka-strojenie",
    "Przewaga (p.p.)",
)
p(
    "Dla jednej doby bazowe SA wygrywa średnio o 2,39–3,66 p.p. Dla 200 × 1 po strojeniu wygrywa z LS10 na 29 z 30 nowych profili, średnio o 12,86 p.p. Względem cold jest to 9,69 p.p. Przy tygodniu i miesiącu ten sam wariant przegrywa z LS10 o 4,06 i 3,79 p.p."
)
note(
    "Różnice dotyczą tej samej klasycznej rodziny ruchów. Nie wolno ich dodawać do przewag uzyskanych po dołączeniu lokalnego DP."
)


chapter("7    Strojenie i sprawdzenie na nowych ziarnach")
p(
    "Dla każdego startu osobno wybieramy najmniejszą średnią lukę na 200 × 7. Budżet to zawsze 1 200 propozycji. W pierwszym wyborze zmieniamy tylko parametry chłodzenia W50. W drugim dopuszczamy też zmianę operatora lub wag. Ustawienie cold jest kontrolą, więc wyłączamy je z rankingu."
)
p(
    "Pierwszy wybór obejmuje 37 konfiguracji, drugi 62 dla startów niepustych i 68 dla empty. Dodatkowe przekroje smart i window służą osobnej analizie wrażliwości. Nie dobieramy po fakcie zwycięzcy spośród wyników na nowych ziarnach."
)
dist_chart(wk, "base")
p(
    "Na nowych ziarnach pełne strojenie poprawia średnią dla wszystkich pięciu startów. Dla random wybrana konfiguracja wygrywa 24 razy na 30 i daje średnio o 78 003 zł większy zysk na plan. Dla profit_time wygrywa 23 razy, zyskując średnio 25 242 zł."
)
h("Skąd pochodzą przedziały")
p(
    "Ziarnom wyszukiwania 910000–910029 przypisano nowe losowe starty 1110000–1110029. Te same pary są stosowane dla porównywanych metod. Losujemy 5 000 razy po 30 par z powtórzeniami i bierzemy percentyle 2,5 i 97,5 średnich różnic."
)
note(
    "Przedziały są orientacyjne i nie mają korekty za wielokrotne porównania. Nowe ziarna sprawdzają powtarzalność na danym modelu. Nie są nowym pomiarem rzeczywistego rynku."
)

chapter("7.1    Temperatura czy lepszy operator?")


def holdout(s, method):
    return gap(wk, s, method)


dot(
    starts,
    [
        ("W50", lambda s: holdout(s, "base"), gray),
        ("Chłodzenie", lambda s: holdout(s, "thermal"), blue),
        ("Pełny wybór", lambda s: holdout(s, "tuned"), green),
    ],
    "Średnie luki dla nowych ziaren w 200 × 7. Chłodzenie oznacza regulację przy zachowaniu W50. Pełny wybór pozwala zmieniać również ruchy.",
    "wybor",
)
p(
    "Przy random wybór T₀ = 200 tys. zł na serii do strojenia obniżył lukę z 11,32% do 9,99%. Na nowych planach dał 11,22% wobec bazowych 10,66%. Średnia przewaga wyniosła −0,56 p.p. z przedziałem od −1,83 do 0,73. Nie potwierdzono poprawy."
)
p(
    "Dla empty przy stałych wagach obniżono lukę z 15,65% do 10,81%. Wybrany wariant W90 dał 10,36%. W porównaniu z W90 bez pogorszeń przewaga wyniosła 52,61 p.p. W kontroli aż 17 z 30 biegów zakończyło się zerowym rekordem."
)
h("Kontrola dla samych ruchów window")
p(
    "Przy profit_time, random i profit_cost pełny wybór wskazał sam window. Przy tej samej sekwencji losowań kontrola cold kończyła z identycznym rekordem. Poprawę wobec W50 wyjaśnia częstsze rozwiązywanie lokalnego problemu przez DP."
)
p(
    "Przy farthest wybrano W90, ale wobec tej samej mieszanki bez pogorszeń różnica wyniosła −0,27 p.p. z przedziałem od −1,03 do 0,48. To zbyt mało, by przypisać przewagę wyżarzaniu."
)
note(
    "Przy pustym starcie łatwo stworzyć słabą kontrolę, ograniczając częstość loop. Wysoka przewaga nad takim wariantem nie oznacza przewagi nad każdą metodą startu."
)

chapter("7.2    Jakość i czas na tle LS10")
matrix_starts(
    ["Wybrane SA", "LS10", "cold", "smart"],
    [[gap(wk, s, key) for s in starts] for key in ["tuned", "LS10", "cold", "smart"]],
    "Średnia luka po 1 200 propozycjach",
    "Nowe ziarna, 200 × 7. LS10 i cold mają te same wagi co wybrane SA w danej kolumnie. Smart ma własny rozkład i bazowe temperatury.",
    "kontekst",
)
dot(
    starts,
    [
        ("W50", lambda s: val(s, "check", "base", "wall_ms"), gray),
        ("Wybrane SA", lambda s: val(s, "check", "tuned", "wall_ms"), green),
        ("LS10", lambda s: val(s, "check", "LS10", "wall_ms"), gold),
    ],
    "Średni czas rzeczywisty pojedynczego wywołania w nowej próbie. Identyczny budżet propozycji nie gwarantuje identycznego kosztu.",
    "czas-kontrola",
    "Czas (ms)",
)
p(
    "Dla random wybrane SA ma lukę 8,48%, LS10 ma 8,83%. Różnica +0,34 p.p. ma przedział od −0,55 do 1,24. Dla profit_time LS10 wygrywa średnio o 0,15 p.p., także bez jednoznacznego rozstrzygnięcia. Dla profit_cost przewaga SA wynosi 2,01 p.p. [1,03 do 2,98]."
)
p(
    "Dla empty LS10 kończy bez zysku w 16 z 30 przypadków. Krótszy czas przy bardzo słabym wyniku bierze się częściowo z tanich prób zastosowania ruchu do pustego planu."
)
note(
    "W 200 × 7 dla random czas rośnie z około 243 ms dla W50 do 364 ms dla samego window. Ta poprawa jakości kosztuje około połowę czasu bazowego więcej."
)

chapter("7.3    Czy nastawy przenoszą się na inne sieci?")
for method, t in [("base", "Bazowe W50"), ("tuned", "Wybrane na 200 × 7")]:
    matrix_starts(
        [size(c) for c in cases],
        [[gap(c, s, method) for s in starts] for c in cases],
        t + "    /    luka do DP",
        "Porównanie po 30 ziarnach dla każdego startu i rozmiaru. Kolor opisuje poziom luki w obrębie rysunku.",
        "transfer-" + method,
    )
p(
    "Przy 200 × 1 wybrane ustawienia dają bardzo podobne wyniki z profit_time i random. Luki wynoszą 3,60% i 3,61%. Najmniejszą średnią w tej próbie ma farthest z W90, czyli 3,35%. Różnice rzędu kilku dziesiątych punktu warto traktować ostrożnie."
)
p(
    "Przy 1 000 × 30 sam window z profit_time osiąga 5,74%, a z random 21,54%. Taki sam operator i taki sam budżet nie usuwają początkowej przewagi planu zachłannego. Przy tej wielkości problemu najpierw warto zadbać o jakość startu."
)
note(
    "Zmiana z 200 × 7 na 1 000 × 30 jednocześnie zmienia liczbę lotnisk i dni. Ich osobne przekroje pokazano w części 3.2. Na sieciach dodatkowych sprawdzono przeniesienie wyboru, bez powtórnego strojenia."
)

chapter("8    Zestawienie nastaw według startu")
h("Gdy chcemy zachować wszystkie ruchy i wagi W50")
p(
    "Wspólne są N = 1 200, L = 10 i chłodzenie geometryczne z automatycznym α. Zmieniają się temperatury. Poniżej podano minima z serii strojenia. Rysunek pokazuje wynik na oddzielnych ziarnach dla 200 × 7."
)
code(
    "profit_time     T₀ =     100 zł      Tₖ = 100 zł     stała\nrandom          T₀ = 200 000 zł      Tₖ = 100 zł\nprofit_cost     T₀ =  10 000 zł      Tₖ =  10 zł\nfarthest        T₀ =  50 000 zł      Tₖ = 100 zł\nempty           T₀ ≈ 994 992 zł      Tₖ = 100 zł     p₀ = 99%"
)
dot(
    starts,
    [
        ("Bazowe W50", lambda s: gap(wk, s, "base"), gray),
        ("Po strojeniu W50", lambda s: gap(wk, s, "thermal"), blue),
    ],
    "Wyniki przy stałych wagach 1 1 1 1 1 1 6. Zmiana temperatur wyraźnie pomogła przy pustym starcie. Dla random na nowych profilach średnia była słabsza.",
    "wybor-temperatur",
)
h("Jak użyć tej listy")
p(
    "Dla profit_time i profit_cost różnice względem bazowego W50 na nowych ziarnach są mniejsze niż 0,01 p.p. Przy random pozostałbym przy bazowych temperaturach, jeśli wagi muszą zostać zachowane. Dla farthest poprawa wyniosła 0,75 p.p., lecz przedział obejmuje zero. Dla empty poprawa o 4,85 p.p. ma dodatni przedział od 1,11 do 11,19."
)
note(
    "Wersja ze stałą temperaturą 100 zł jest przypadkiem granicznym T₀ = Tₖ. Wariant p₀ = 99% w pliku wynikowym ma dokładną wartość −10 000 / ln(0,99)."
)

chapter("8.1    Końcowy wybór ruchów i parametrów")
p(
    "W każdym przypadku sprawdzono 1 200 propozycji, 10 prób na poziom i chłodzenie geometryczne z automatycznym α. Poniższe wektory są zgodne z kolejnością parametrów w weights.py."
)
code(
    "start           shift loop detour remove retime replace window\nprofit_time       0     0     0      0      0      0      1\nrandom            0     0     0      0      0      0      1\nprofit_cost       0     0     0      0      0      0      1\nfarthest          1     1     1      1      1      1     54\nempty             1     1     1      1      1      1     54"
)
p(
    "Pierwsze trzy starty używają samego window. W pomiarze ustawiono 10 000 → 100 zł. Temperatura nie wpływa wtedy na decyzje. Dwa ostatnie używają W90 i 200 000 → 100 zł. Tu część ruchów może obniżyć zysk."
)
dot(
    starts,
    [
        ("W50", lambda s: val(s, "check", "base", "profit_pln") / 1e6, gray),
        ("Pełny wybór", lambda s: val(s, "check", "tuned", "profit_pln") / 1e6, green),
    ],
    "Średni zysk na nowych ziarnach, 200 × 7. Najlepszy wynik pośród pięciu wybranych wariantów SA daje profit_time i sam window, około 3 458 908 zł.",
    "zysk",
    "Zysk (mln zł)",
)
h("Wniosek końcowy")
p(
    "Do maksymalizacji zysku w tym modelu zacząłbym od profit_time i lokalnej przebudowy okna. Do badania mechanizmu wyżarzania wybrałbym empty i W90 oraz porównanie z cold. Dla random największą potwierdzoną korzyść dała zmiana częstości window. Samo podniesienie temperatury okazało się zawodne na nowych planach."
)
note(
    "Wybór dotyczy zbadanej siatki i budżetu. Nie jest dowodem globalnej optymalności. Pełne nastawy i wyniki kontrolne zawierają pliki choices.csv, check-summary.csv i pairs.csv w research/synthesis."
)
export()
