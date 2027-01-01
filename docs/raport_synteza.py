"""Sprawozdanie SA i wykresy. Uruchom z katalogu projektu. Wymaga python-docx, Pillow i fontów Arial."""

import csv
import itertools
import math
import re
import zipfile
from pathlib import Path
from statistics import mean

from classic_report import append_classic
from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor
from PIL import Image, ImageDraw, ImageFont

section = "SA-Synteza"
folder = Path("results/networks/wykresy") / section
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


def survey(name):
    return [r for c in cases for r in rows("networks/" + c, name)]


stages = ("fit", "modes", "context", "check")
planrows = [r for stage in stages for r in survey(stage + "-summary")]
group = {(r["case"], r["stage"], r["start"], r["key"]): r for r in planrows}
index = {
    (r["case"], r["stage"], r["start"], r["factor"], r["value"]): (
        r["case"],
        r["source_stage"],
        r["start"],
        r["key"],
    )
    for stage in stages
    for r in survey(stage + "-axes")
}
checks = {(r["case"], r["start"], r["run"], r["vs"]): r for r in survey("pairs")}
effects = {(r["case"], r["start"], r["factor"]): r for r in rows("networks", "effects")}


def record(s, f, k, c=wk):
    stage = f if f in ("check", "context") else "modes" if "." in f else "fit"
    return group[index[c, stage, s, f, str(k)]]


def val(s, f="ref", k="base", metric="gap", c=wk):
    return float(record(s, f, k, c)[metric])


def gap(c, s, k):
    return val(s, "check", k, c=c)


def scale(c, s):
    if c in cases:
        return val(s, c=c)
    return mean(
        100 * (1 - int(r["best"]) / int(r["dp"]))
        for r in rows("networks", "scale-" + c)
        if r["start"] == s
    )


def levels(f):
    return [k for c, z, s, field, k in index if c == wk and s == pt and field == f]


def spread(s, f, c=wk):
    return float(effects[c, s, f]["spread_pp"])


def dot(keys, series, caption, name, unit="Luka do DP (%)", left=280):
    scatter(
        keys,
        [(s, [fn(k) for k in keys], col) for s, fn, col in series],
        caption,
        name,
        unit,
        left,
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
        "Zysk po strojeniu względem "
        + ("W50" if vs == "base" else vs)
        + "  (p.p. optimum)",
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
    "Implementacja SA  1–3     /     Ruchy  4–8     /     Dane i starty  9–11\nPorównanie parametrów  12–23     /     Operatory i wagi  24–28\nLS i kontrola akceptacji  29–30     /     Walidacja i nastawy  31–37\nGUI  38     /     Bez window i retime  39–51     /     Weryfikacja  52–59"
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

h("Jedna procedura pomiarowa")
p(
    "Zapis 200 × 7 oznacza 200 portów i 7 dni. Dla 200 × 1, 200 × 7 i 1 000 × 30 stosujemy te same ziarna wyszukiwania 60–89 i wspólne starty w obrębie instancji. Przy każdym ustawieniu obliczamy średnią z 30 luk względem DP. Czas solvera mierzymy bez rejestrowania śladu, przygotowania grafu, budowy startu i zewnętrznej kontroli."
)
p(
    "Ustawienie odniesienia to W50, 1 200 prób, 10 prób na poziom, chłodzenie geometryczne od 10 000 do 100 zł z automatycznym α. Zmieniamy pojedynczy parametr, a dodatkowo badamy pary temperatura–krzywa i temperatura–udział window. Dla każdego startu i rozmiaru oddzielnie wybieramy nastawy i oceniamy je na niezależnych ziarnach."
)
note(
    f"W rozdziałach 3–8 wykonano {fmt(sum(int(r['n']) for r in planrows) + 540, 0)} biegów i {fmt(sum(int(r['n']) * int(r['steps']) for r in planrows) + 540 * 1200, 0)} propozycji, w tym 540 biegów do przekroju rozmiarów. Liczebność osobnej serii bez window i retime podano w rozdziale 10."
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
        "Start " + t + ". Ustawienia W50 i po 30 ziaren na każdej z 12 instancji.",
        "siec-" + t,
        ns,
        [
            (
                str(d) + (" dzień" if d == 1 else " dni"),
                [scale(f"{n}x{d}", t) for n in ns],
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


def vec(fn):
    return [
        (size(c), fn(c), co) for c, co in zip(cases, [blue, green, gold], strict=True)
    ]


def order_values(fn, digits=2):
    return " / ".join(fmt(fn(c), digits) for c in cases)


def signed(x):
    return ("+" if x > 0 else "") + fmt(x)


def bestof(c, s, f):
    return effects[c, s, f]["best_setting"]


def central(f, s, rel=True, metric="gap"):
    xs = [v for v in levels(f) if v != "auto"]
    log = f in ("steps", "per_level", "initial_pln", "final_pln")
    labels = ["0,50", "0,80", "0,90", "0,95", "", "", "1,00"] if f == "alpha" else None
    unit = "Zmiana luki (p.p.)" if rel else "Luka do DP (%)"
    if metric != "gap":
        unit = {"cpu_ms": "Czas CPU (ms)", "accepted": "Przyjęte straty"}[metric]

    def data(c):
        return [val(s, f, k, metric, c) - (val(s, c=c) if rel else 0) for k in xs]

    chart(
        s
        + ". "
        + (
            "Ujemna zmiana oznacza mniejszą lukę niż w ustawieniu odniesienia W50."
            if rel
            else "Średnie z 30 ziaren dla każdej instancji."
        ),
        s + "-" + f + "-" + metric,
        [float(k) for k in xs],
        vec(data),
        titles[f],
        unit,
        labels,
        log,
        height=495,
    )


def compact(v):
    return {
        "geometric": "geom.",
        "linear": "lin.",
        "reciprocal": "odwr.",
        "auto": "auto",
    }.get(v, v.replace(".", ","))


titles = {
    "initial_pln": "T₀ (zł)",
    "final_pln": "Tₖ (zł)",
    "alpha": "Mnożnik α",
    "per_level": "Próby na poziom L",
    "p0": "p₀ dla straty 10 tys. zł (%)",
    "steps": "Budżet propozycji N",
    "share": "Udział window (%)",
}


def axis_page(f, head, body, rel=True):
    chapter(head)
    for s in [rand, pt]:
        central(f, s, rel)
    if f == "steps":
        p(
            "Przy zwiększeniu liczby propozycji ze 150 do 4 800 luka maleje dla random o "
            + order_values(lambda c: val(rand, f, 150, c=c) - val(rand, f, 4800, c=c))
            + " p.p. Dla profit_time zmiana wynosi odpowiednio "
            + order_values(lambda c: val(pt, f, 150, c=c) - val(pt, f, 4800, c=c))
            + " p.p."
        )
    else:

        def minima(s):
            return " / ".join(compact(bestof(c, s, f)) for c in cases)

        p(
            "Najmniejsza średnia luka dla random wystąpiła przy nastawach "
            + minima(rand)
            + ", a dla profit_time przy "
            + minima(pt)
            + ". Kolejność sieci to 200 × 1, 200 × 7 i 1 000 × 30."
        )
    p(body)
    note(
        "Zakresy pionowe dobrano do każdego startu. Linie łączą tylko przebadane wartości. Minimum pojedynczej osi wymaga potwierdzenia na niezależnych ziarnach."
    )


axis_page(
    "initial_pln",
    "4    Temperatura początkowa a rodzaj startu",
    "Na 200 × 7 podnoszenie temperatury z 10 do 200 tys. zł zmniejsza lukę random o około 1,32 p.p., ale zwiększa ją przy profit_time o 1,62 p.p. Dla 1 000 × 30 przy profit_time rozstęp wynosi 4,47 p.p., wobec 0,81 p.p. przy random.",
)
axis_page(
    "p0",
    "4.1    Początkowa szansa przyjęcia straty",
    "Punkt 99% odpowiada T₀ bliskiej milionowi zł. Wykresy korzystają z innej siatki temperatur niż na poprzedniej stronie. Ustawienie 99% dotyczy straty 10 tys. zł przy pierwszej temperaturze. Większe straty nadal mają niższą szansę przyjęcia.",
)
axis_page(
    "final_pln",
    "4.2    Temperatura końcowa",
    "Przy Tₖ = 10 tys. zł cały bieg ma stałą temperaturę. Rozstęp między najlepszą a najgorszą średnią przy zmianie Tₖ dla random wynosi "
    + order_values(lambda c: spread(rand, "final_pln", c))
    + " p.p. Dla profit_time jest to "
    + order_values(lambda c: spread(pt, "final_pln", c))
    + " p.p.",
)
axis_page(
    "alpha",
    "4.3    Mnożnik chłodzenia geometrycznego",
    "Porównanie uwzględnia także tryb auto, czyli poziom zero na obu wykresach. Dwa punkty pomiędzy 0,95 a 1 oznaczają 0,98 i 0,99. Wartość 1 utrzymuje stałą temperaturę. Przy α = 0,50 dolna granica 100 zł obowiązuje już od ósmego poziomu.",
)
axis_page(
    "per_level",
    "4.4    Liczba prób na poziom temperatury",
    "Dla L = 1 200 przez cały bieg obowiązuje T₀. Dla L = 1 temperatura zmienia się po każdej propozycji. W 200 × 7 przy starcie random rozstęp wynosi 0,21 p.p. W porównaniu ze zmianą budżetu oznacza to niewielki potencjał poprawy.",
)


def six_matrix(factors, names, title, caption, name, unit="%", calc=None, dx=265, k=2):
    pairs = [(s, c) for s in (rand, pt) for c in cases]
    matrix(
        names,
        ["R · 1", "R · 7", "R · 30", "PT · 1", "PT · 7", "PT · 30"],
        [[calc(c, s, x) for s, c in pairs] for x in factors],
        title,
        caption,
        unit,
        k=k,
        dx=dx,
        name=name,
    )


def keynote():
    note(
        "R oznacza random, PT oznacza profit_time. Kolumny 1, 7 i 30 odpowiadają 200 × 1, 200 × 7 oraz 1 000 × 30. Ciemniejsze pole to większa wartość na danym rysunku."
    )


chapter("4.5    Interakcja temperatury i krzywej chłodzenia")
keynote()
for f, t in [("cooling", "10 000"), ("hot", "200 000")]:
    six_matrix(
        levels(f),
        ["Geometryczna", "Liniowa", "Odwrotna"],
        "T₀ = " + t + " zł    /    luka do DP",
        "Średnia luka przy identycznym Tₖ = 100 zł i L = 10. Czas pozostawania w wysokich temperaturach zależy od kształtu krzywej.",
        "chlodzenie-" + f,
        calc=lambda c, s, k, f=f: val(s, f, k, c=c),
    )
p(
    "Na 200 × 7 zmiana sposobu chłodzenia przy T₀ = 10 tys. zł ma niewielki wpływ na profit_time. Przy T₀ = 200 tys. zł rozstęp wynosi już 4,60 p.p. W tym drugim przypadku krótkie przebywanie w wysokiej temperaturze pomaga zachować jakość dobrego startu."
)
p(
    "Dla random przy T₀ = 200 tys. zł najniższe luki pośród trzech krzywych to "
    + order_values(lambda c: float(effects[c, rand, "hot"]["min_gap"]))
    + "%. Dla profit_time są to "
    + order_values(lambda c: float(effects[c, pt, "hot"]["min_gap"]))
    + "%."
)
note(
    "Rozstęp mierzy odległość między skrajnymi średnimi w konkretnej siatce. Nie jest testem istotności statystycznej."
)

axis_page(
    "steps",
    "4.6    Budżet propozycji",
    "Dla każdego budżetu chłodzenie obliczane jest od początku. Zwiększenie liczby prób poprawia pokrycie długich planów, lecz zwiększa czas obliczeń. Osobno pokazujemy przebieg jednego wyszukiwania z niezmiennym N.",
    False,
)
chapter("4.7    Czas procesora i jakość planu")
for s in (rand, pt):
    central("steps", s, False, "cpu_ms")
p(
    "Przy 1 200 próbach koszt CPU dla random w kolejnych sieciach wynosi "
    + order_values(lambda c: val(rand, metric="cpu_ms", c=c), 0)
    + " ms. Dla profit_time jest to "
    + order_values(lambda c: val(pt, metric="cpu_ms", c=c), 0)
    + " ms. Czas rzeczywisty zawiera także oczekiwanie na przydział procesora."
)
note(
    "Pomiar zaczyna się przed wywołaniem solvera, a kończy po jego powrocie. Przetwarzanie było równoległe. Czas jest orientacyjny. Jakość porównujemy przy tej samej liczbie propozycji, bez założenia równego czasu."
)

chapter("4.8    Ile strat dopuszcza wyżarzanie?")
for s in (rand, pt):
    central("initial_pln", s, False, "accepted")
p(
    "Dla random podniesienie T₀ z 10 do 200 tys. zł zmienia średnią liczbę przyjętych pogorszeń z "
    + order_values(lambda c: val(rand, metric="accepted", c=c))
    + " do "
    + order_values(lambda c: val(rand, "initial_pln", 200000, "accepted", c))
    + ". Kolejność sieci odpowiada legendzie."
)
note(
    "Licznik obejmuje wyłącznie zaakceptowane propozycje o ściśle niższym zysku. Zwiększenie liczby zaakceptowanych strat nie gwarantuje lepszego rekordu. Po każdej zmianie trasy mogą powstawać inne propozycje."
)

factors = [
    "initial_pln",
    "p0",
    "final_pln",
    "alpha",
    "per_level",
    "cooling",
    "hot",
    "steps",
    "share",
]
labs = [
    "T₀",
    "p₀",
    "Tₖ",
    "Mnożnik α",
    "Poziom L",
    "Krzywa",
    "Krzywa 200 tys.",
    "Próby N",
    "Udział window",
]
chapter("4.9    Porównanie wrażliwości w trzech sieciach")
keynote()
six_matrix(
    factors,
    labs,
    "Rozstęp średnich luk w punktach procentowych",
    "Zmiana jednego parametru przy W50. Dla udziału window zmieniamy częstość ruchu od 0 do 100%. Wiersz krzywa 200 tys. dotyczy podwyższonej temperatury początkowej.",
    "wrazliwosc",
    "",
    lambda c, s, k: spread(s, k, c),
)
for s in (rand, pt):

    def rank(c, s=s):
        i = max([0, 2, 3, 4, 5], key=lambda i: spread(s, factors[i], c))
        return f"{labs[i]} ({fmt(spread(s, factors[i], c))} p.p.)"

    p(
        "Dla "
        + s
        + " wśród ustawień chłodzenia największe rozstępy dają kolejno "
        + " / ".join(rank(c) for c in cases)
        + "."
    )
p(
    "W sieci 1 000 × 30 zmiana budżetu daje przy random rozstęp aż 19,50 p.p. Temperatura początkowa ma dużo większe znaczenie dla profit_time, ale nawet tutaj ustępuje wpływowi udziału window."
)
note(
    "Ranking chłodzenia obejmuje T₀, Tₖ, α, L i krzywą przy bazowym T₀. Pomijamy p₀ jako przeliczenie T₀, a także przekrój interakcji. Wyniki zależą od zakresu siatki."
)

chapter("4.10    Tryby smart i window")
keynote()
for mode in ("smart", "window"):
    six_matrix(
        [factors[i] for i in [0, 2, 3, 4, 5, 7]],
        [labs[i] for i in [0, 2, 3, 4, 5, 7]],
        "Tryb " + mode + "    /    rozstęp luk (p.p.)",
        "Porównanie tych samych nastaw z zachowaniem rozkładu ruchów w trybie "
        + mode
        + ".",
        "czulosc-" + mode,
        "",
        lambda c, s, k, m=mode: spread(s, m + "." + k, c),
    )
p(
    "Dla 200 × 7 w trybie smart wpływ T₀ zależy od startu. Przy profit_time rozstęp wynosi 8,19 p.p., przy random 2,14 p.p. Tryb window daje odpowiednio 4,81 i 1,27 p.p. Wbudowany tryb nadal wykonuje ruchy klasyczne, więc temperatura może zmienić wynik."
)

chapter("4.11    Czy smart i window reagują podobnie?")
for m in ("smart", "window"):
    f = m + ".initial_pln"
    x = levels(f)
    chart(
        "Random, tryb "
        + m
        + ". Odchylenie od temperatury 10 tys. zł w obrębie tego samego trybu.",
        "profil-" + m,
        [int(v) for v in x],
        vec(
            lambda c, f=f, m=m, x=x: [
                val(rand, f, v, c=c) - val(rand, "mode", m, c=c) for v in x
            ]
        ),
        "T₀ (zł)",
        "Zmiana luki (p.p.)",
        log=True,
        height=505,
    )
p(
    "W trybie smart minima na siatce T₀ dla random przypadają na "
    + order_values(lambda c: float(bestof(c, rand, "smart.initial_pln")), 0)
    + " zł. W trybie window przypadają na "
    + order_values(lambda c: float(bestof(c, rand, "window.initial_pln")), 0)
    + " zł."
)
note(
    "Kolejność sieci odpowiada legendzie. W dalszej części porównujemy bezwzględne luki trybów oraz pojedynczy ruch window, przy którym lokalna optymalizacja wyklucza pogorszenia."
)


chapter("5    Który ruch działa samodzielnie?")
keynote()
six_matrix(
    ops,
    ops,
    "Jeden operator    /    luka do DP",
    "Jedyną dodatnią wagę otrzymuje ruch z danego wiersza. Nie ma ponownego losowania po błędzie.",
    "pojedyncze",
    calc=lambda c, s, k: val(s, "single", k, c=c),
)
six_matrix(
    ops,
    ops,
    "Jeden operator    /    średni czas CPU (ms)",
    "Łączny koszt 1 200 prób. Przy tym samym budżecie lokalne DP może wymagać więcej czasu niż przesunięcie godziny odlotu.",
    "czas-pojedyncze",
    "",
    lambda c, s, k: val(s, "single", k, "cpu_ms", c),
    k=0,
)
p(
    "Dla random po zastąpieniu samego replace przez sam window luka zmniejsza się o "
    + order_values(
        lambda c: (
            val(rand, "single", "replace", c=c) - val(rand, "single", "window", c=c)
        )
    )
    + " p.p. Zmiana dotyczy swobody przebudowy trasy i możliwości zmiany liczby lotów."
)

chapter("5.1    Wbudowane tryby i jawne wagi")
keynote()
six_matrix(
    modes,
    modes,
    "Tryby    /    luka do DP",
    "Wbudowane tryby retime, replace i window przeznaczają połowę losowań na klasykę. Smart przydziela jej jedną czwartą.",
    "tryby",
    calc=lambda c, s, k: val(s, "mode", k, c=c),
)
six_matrix(
    ["four", "equal", "half", "full"],
    ["Cztery", "Siedem", "W50", "Sam window"],
    "Wektory wag    /    luka do DP",
    "Dwa pierwsze wiersze mają równe wagi w obrębie wybranego zbioru. Ostatni wiersz nie zawiera ruchów klasycznych.",
    "mieszanki",
    calc=lambda c, s, k: val(s, "mix", k, c=c),
)
p(
    "Na 200 × 7 przy random tryb window daje 10,92%, a sam window 7,26%. Różnica wynika z doboru ruchów. W50 i tryb window dają tę samą szansę przebudowy całego okna, ale tylko W50 dołącza również retime i replace."
)
note(
    "Równe wagi czterech operatorów i tryb classic mają taki sam rozkład prawdopodobieństwa. Implementacje losują inaczej, więc dla tych samych ziaren mogą dać różne wyniki."
)

axis_page(
    "share",
    "5.2    Udział ruchu window",
    "Pozostałą część prób dzielimy po równo na sześć ruchów. W punkcie 0% są nadal dostępne retime i replace. Przy 100% każdą propozycję rozwiązuje lokalne DP. Mechanizm przyjmowania strat jest wtedy nieaktywny.",
    False,
)
chapter("5.3    Start empty na 200 × 7")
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

chapter("5.4    Przebieg poprawy na 200 × 7")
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


chapter("6    Odniesienie do LS przy tych samych ruchach")
keynote()
p(
    "LS10 tworzy grupę dziesięciu propozycji z jednego planu i wybiera najlepszą ścisłą poprawę. Łącznie podejmuje 120 decyzji. SA rozpatruje 1 200 propozycji pojedynczo, przyjmuje również remisy i może przyjmować straty."
)
pairs_ls = [
    ("mix", "four", "ls.mix.four"),
    ("ref", "base", "ls.ref.base"),
    ("mode", "window", "ls.mode.window"),
    ("mode", "smart", "ls.mode.smart"),
]


def ls_gain(c, s, triple):
    f, k, other = triple
    return val(s, "context", other, c=c) - val(s, f, k, c=c)


six_matrix(
    pairs_ls,
    ["Cztery", "W50", "Tryb window", "Smart"],
    "SA − LS10 (p.p. optimum)",
    "Wartość dodatnia oznacza przewagę SA przy tych samych wagach lub trybie. Temperatura początkowa 10 tys. zł, końcowa 100 zł.",
    "ls",
    "",
    ls_gain,
)
for s in (rand, pt):
    p(
        "Dla "
        + s
        + " w W50 różnice wynoszą "
        + " / ".join(signed(ls_gain(c, s, pairs_ls[1])) for c in cases)
        + " p.p. W trybie smart jest to "
        + " / ".join(signed(ls_gain(c, s, pairs_ls[3])) for c in cases)
        + " p.p."
    )
h("Dlaczego potrzebna jest osobna kontrola?")
p(
    "Nawet przy odrzuceniu strat SA może zmieniać stan przy równym zysku. Równie ważna jest możliwość podjęcia większej liczby decyzji. Aby wyodrębnić efekt temperatury, zachowujemy kod SA i obniżamy T do 0,00001 zł. Zapisane liczniki potwierdzają, że kontrola cold nie przyjęła żadnej straty."
)

chapter("6.1    Akceptacja strat bez lokalnego DP")
keynote()
classic = [
    ("context", "four.cold"),
    ("mix", "four"),
    ("context", "four.linear"),
    ("context", "ls.mix.four"),
]
six_matrix(
    classic,
    ["cold", "SA geom.", "SA liniowe", "LS10"],
    "Tylko shift, loop, detour i remove    /    luka do DP",
    "Geom. od 10 tys. zł, liniowe od 200 tys. zł. Oba harmonogramy kończą na 100 zł. Dla każdej metody stosujemy wagi 1 1 1 1 0 0 0.",
    "klasyka",
    calc=lambda c, s, k: val(s, *k, c=c),
)


def benefit(c, s, key):
    if key == "W50":
        return val(s, "control", "cold", c=c) - val(s, c=c)
    return val(s, "context", "four.cold", c=c) - val(s, *classic[key], c=c)


six_matrix(
    [1, 2, "W50"],
    ["Cztery geom.", "Cztery lin.", "W50"],
    "Przewaga nad cold (p.p. optimum)",
    "Każdy wiersz zestawia SA z kontrolą o identycznych wagach. Przy W50 stosujemy bazowy harmonogram geometryczny.",
    "cold",
    "",
    benefit,
)
p(
    "W wariancie liniowym dla random przewaga nad kontrolą wynosi "
    + " / ".join(signed(benefit(c, rand, 2)) for c in cases)
    + " p.p. Przy profit_time wynosi "
    + " / ".join(signed(benefit(c, pt, 2)) for c in cases)
    + " p.p."
)
note(
    "Różnica obejmuje cały skutek dopuszczenia strat, w tym wpływ na dalsze losowania i osiągane stany. Dwa porównywane biegi nie muszą zobaczyć identycznych sąsiadów po zmianie decyzji."
)

chapter("7    Strojenie i niezależna weryfikacja")
p(
    "Dla każdego z pięciu startów osobno w każdej sieci wybieramy najmniejszą średnią lukę przy 1 200 propozycjach. Pierwszy wybór ogranicza się do 37 konfiguracji W50. Drugi obejmuje również ruchy i wagi, razem 62 konfiguracje dla niepustych startów i 68 dla empty. Kontrole i dodatkowe przekroje wbudowanych trybów są poza wyborem."
)
p(
    "W próbie kontrolnej ziarna wyszukiwania wynoszą 910000–910029, a ziarna losowego startu 1110000–1110029. Dla każdej pary porównywanych metod liczymy różnicę w procentach optimum DP. Dodatni wynik oznacza przewagę dostrojonej konfiguracji."
)
six_matrix(
    ["base", "thermal", "tuned", "cold", "LS10", "smart"],
    ["Bazowe W50", "Strojone W50", "Pełny wybór", "cold", "LS10", "Smart"],
    "Weryfikacja    /    średnia luka do DP",
    "R oznacza random, PT oznacza profit_time. Oznaczenia 1, 7 i 30 odpowiadają 200 × 1, 200 × 7 i 1 000 × 30. LS10 i cold mają ruchy pełnego wyboru z tej samej kolumny.",
    "check",
    calc=gap,
)
p(
    "Dla random średnia poprawa po samym dostrojeniu temperatur W50 wynosi "
    + " / ".join(
        signed(float(checks[c, rand, "thermal", "base"]["adv_pp"])) for c in cases
    )
    + " p.p. Po dopuszczeniu zmiany ruchów otrzymujemy "
    + " / ".join(
        signed(float(checks[c, rand, "tuned", "base"]["adv_pp"])) for c in cases
    )
    + " p.p."
)
note(
    "Przedziały na kolejnych stronach to percentyle 2,5 i 97,5 z 5 000 losowań po 30 par z powtórzeniami. Są orientacyjne, bez poprawki na wielokrotne porównania. Dane rynku i graf pozostają stałe."
)


def profile_page(i, c, text):
    chapter(f"7.{i}    {size(c)}    /    wynik po strojeniu")
    dist_chart(c, "base")
    matrix(
        ["Bazowe W50", "Pełny wybór", "LS10"],
        starts,
        [
            [val(s, "check", key, "wall_ms", c) for s in starts]
            for key in ["base", "tuned", "LS10"]
        ],
        "Czas rzeczywisty solvera (ms)",
        "Średnia z 30 wywołań. Krótki czas może również oznaczać wiele szybkich odrzuceń niewykonalnych propozycji.",
        "",
        0,
        300,
        "czas-" + c,
    )
    for s in [rand, pt]:
        r = checks[c, s, "tuned", "base"]
        other = checks[c, s, "tuned", "LS10"]
        p(
            f"{s} uzyskuje lukę {fmt(gap(c, s, 'tuned'))}% wobec bazowych {fmt(gap(c, s, 'base'))}%. Wygrywa z W50 w {r['wins']} z 30 porównań. Średnia różnica względem LS10 wynosi {signed(float(other['adv_pp']))} p.p. z przedziałem od {fmt(other['low_pp'])} do {fmt(other['high_pp'])}."
        )
    note(text)


profile_page(
    1,
    day,
    "Dla obu głównych startów przedziały względem bazowego W50 obejmują zero. Wygrana na etapie strojenia nie wystarcza do wykazania przewagi na innych planach.",
)
profile_page(
    2,
    wk,
    "Dla random zmiana temperatury początkowej na 200 tys. zł poprawiła wynik na zbiorze do strojenia, lecz nie potwierdziła poprawy w próbie kontrolnej. Korzyść przyniósł wybór pojedynczego ruchu window.",
)
profile_page(
    3,
    mo,
    "Przy obu głównych startach wybrano sam window. Kontrola cold daje te same rekordy. Poprawa względem W50 wynika z lokalnej przebudowy trasy. Dłuższy horyzont i większa sieć zmieniają się jednocześnie.",
)


def name_of(row):
    if row["mode"] != "weighted":
        return "tryb " + row["mode"]
    w = row["weights"]
    names = {
        "0 0 0 0 0 0 1": "sam window",
        "1 1 1 1 1 1 54": "W90",
        "1 1 1 1 1 1 18": "W75",
        "1 1 1 1 1 1 6": "W50",
        "0 10 0 0 0 0 90": "loop + window",
    }
    return names.get(w, w)


def config_line(c, s, method):
    r = record(s, "check", method, c)
    temp = fmt(r["t0"], 0) + " → " + fmt(r["tk"], 0)
    if name_of(r) == "sam window":
        temp = "bez strat"
    curve = compact(r["cooling"]) if r["alpha"] == "" else "α " + compact(r["alpha"])
    if name_of(r) == "sam window":
        curve = "—"
    return f"{s:<12} {name_of(r):<15} {temp:<17} {curve:<9} {r['level']:>4}"


def settings(i, c, conclusion):
    chapter("8." + str(i) + "    Nastawy dla " + size(c))
    note(
        "Budżet N = 1 200. Kwoty w zł zaokrąglono do jedności. L to liczba prób na poziom. Dla harmonogramu geometrycznego bez jawnego α mnożnik wyznaczany jest automatycznie."
    )
    for title, v in [
        ("Stałe wagi W50, dobór parametrów temperatury", "thermal"),
        ("Dobór parametrów z możliwością zmiany ruchów", "tuned"),
    ]:
        h(title)
        code(
            "Start        Ruchy           T₀ → Tₖ           Krzywa       L\n"
            + "\n".join(config_line(c, s, v) for s in starts)
        )
    dot(
        starts,
        [
            ("Bazowe", lambda s: gap(c, s, "base"), gray),
            ("Strojone W50", lambda s: gap(c, s, "thermal"), blue),
            ("Pełny wybór", lambda s: gap(c, s, "tuned"), green),
        ],
        "Średnia luka w niezależnej próbie. W każdym wierszu porównujemy identyczne wejścia.",
        "ustawienia-" + c,
    )
    p(conclusion)
    note(
        "W50, W75 i W90 mają sześć wag równych 1, a siódmą odpowiednio 6, 18 i 54. Loop + window to 10% i 90%. Sam window ma wagi 0 0 0 0 0 0 1. Nie proponuje strat, więc T nie ma wpływu. Pełne nastawy zapisano w check-summary.csv i choices.csv w katalogu danej sieci."
    )


settings(
    1,
    day,
    "Dla random po strojeniu samej temperatury luka wyniosła 4,11%, a przy wybranym udziale 75% window uzyskano 4,14%. Przy profit_time strojenie chłodzenia W50 dało 3,33%, a W90 dało 3,75%. Nie ma podstaw, aby w każdym krótkim planie zwiększać udział window.",
)
settings(
    2,
    wk,
    "Dla najwyższego zysku spośród pięciu wybranych ustawień SA najlepiej wypadł profit_time z samym window. W przypadku empty mechanizm przyjmowania strat pozwala zbudować plan, który później można poprawiać lokalnym DP.",
)
settings(
    3,
    mo,
    "Przy 1 000 lotnisk i 30 dniach zacząłbym od profit_time i samego window. Skok między 5,74% i 21,54% luki przy zmianie startu na random jest większy niż rozstęp dla dowolnego parametru chłodzenia. Przy ograniczonym czasie warto najpierw zadbać o jakość startu.",
)
append_classic(
    doc,
    chapter,
    h,
    p,
    note,
    code,
    chart,
    matrix,
    scatter,
    rows,
    fmt,
    size,
    cases,
    starts,
    (blue, green, gold, gray),
    canvas,
)
export()
