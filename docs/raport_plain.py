"""Sprawozdanie SA i wykresy. Uruchom z katalogu projektu. Wymaga python-docx, Pillow i fontów Arial."""

import csv
import itertools
import math
import zipfile
from pathlib import Path

from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor
from PIL import Image, ImageDraw, ImageFont


def read(name):
    with Path("research/plain", name + ".csv").open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


section = "SA-losowy-start"
folder = Path("results/plain/wykresy") / section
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
            "BADANIA OPERACYJNE 2      /      SA ORAZ LS     /     LOSOWY START"
        ),
        9,
        "396277",
        True,
        "Arial",
    )
    p0 = s.footer.paragraphs[0]
    p0.alignment = 2
    ink(
        p0.add_run("BO2     /     ANALIZA WRAŻLIWOŚCI SA                 "),
        9,
        "396277",
        True,
        "Arial",
    )
    p0._p.append(xml("fldSimple", instr="PAGE"))

    doc.core_properties.title = section
    doc.core_properties.author = "BO2"
    return doc


def p(t):
    return doc.add_paragraph(t)


def h(t):
    return doc.add_heading(t, 2)


def chapter(t):
    a = doc.add_heading(t, 1)
    a.paragraph_format.page_break_before = True


def note(t):
    a = doc.add_paragraph()
    a.paragraph_format.space_before = Pt(3)
    ink(a.add_run(t), 10.5, "3B596C")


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


a, b = "200x7", "1000x30"
day = "200x1"
duo = [day, a, b]


def codekey(c, f, k, panel="sweep"):
    return c, panel, links[c, panel, f, str(k)]


links = {
    (r["case"], r["panel"], r["factor"], r["value"]): r["run"] for r in read("axes")
}
metrics = {(r["case"], r["panel"], r["run"]): r for r in read("summary")}
pairs = {(r["case"], r["panel"], r["run"], r["vs"]): r for r in read("pairs")}


def row(c, f, k, panel="sweep"):
    return metrics[codekey(c, f, k, panel)]


def val(c, f, k, col="gap", panel="sweep"):
    return float(row(c, f, k, panel)[col])


def pair(c, f, k, vs="LS10", panel="sweep"):
    return pairs[(*codekey(c, f, k, panel), vs)]


def adv(c, f, k, vs="LS10", panel="sweep"):
    return float(pair(c, f, k, vs, panel)["adv_pp"])


def options(f, panel="sweep"):
    return [k for c, z, o, k in links if c == a and z == panel and o == f]


def spread(c, f):
    return max(val(c, f, v) for v in options(f)) - min(val(c, f, v) for v in options(f))


ns = [100, 200, 500, 1000]
days = [1, 7, 30]
cases = [f"{n}x{d}" for d in days for n in ns]
curves = read("curves")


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

    txt(6, 29, yt, 31, navy, bold=True)
    for j, (title, vs, color) in enumerate(series):
        x = 491 + j * (1000 // len(series))
        d.line((x, 30, x + 42, 30), fill=color, width=7)
        txt(x + 57, 30, title, 29, color, bold=True)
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


def axis(
    f,
    x,
    title,
    caption,
    log=False,
    labels=None,
    col="gap",
    yt="Średnia luka do DP (%)",
    floor=None,
    panel="sweep",
):
    chart(
        caption,
        f + "-" + col,
        [float(i) for i in x],
        [
            (size(c), [val(c, f, i, col, panel) for i in x], co)
            for c, co in zip(duo, [gold, blue, green])
        ],
        title,
        yt,
        labels,
        log,
        floor,
    )


def scatter(labels, sets, caption, name, unit="Luka do DP (%)", left=305):
    d, txt, done = canvas(147 + len(labels) * 56)
    flat = [v for _, vs, _ in sets for v in vs]
    lo, hi = min(flat), max(flat)
    dx = max(hi - lo, 0.01)
    lo -= dx * 0.07
    hi += dx * 0.07

    def x(v):
        return left + (v - lo) / (hi - lo) * (1420 - left)

    txt(4, 26, unit, 29, navy, bold=True)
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


def forest():
    d, txt, done = canvas(810)
    txt(6, 28, "Sieć", 31, bold=True)
    txt(320, 28, "Lepszy LS", 32, gold, "mm", True)
    txt(1080, 28, "Lepsze SA", 32, green, "mm", True)
    ps = [pair(c, "control", "SA", "LS10", "validation") for c in cases]
    lim = math.ceil(max(abs(float(r[k])) for r in ps for k in ["low_pp", "high_pp"]))

    def X(v):
        return 757 + 500 * v / lim

    for k in [-lim, -lim / 2, 0, lim / 2, lim]:
        x = X(k)
        txt(x, 82, fmt(k, 1), 30, gray, "mm")
        d.line(
            (x, 108, x, 786),
            fill=gray if k == 0 else "#d3e1e6",
            width=3 if k == 0 else 2,
        )
    for i, (c, r) in enumerate(zip(cases, ps)):
        y = 139 + 53 * i + (i // 4) * 14
        mid, l, h = [float(r[k]) for k in ["adv_pp", "low_pp", "high_pp"]]
        col = green if mid > 0 else gold
        txt(5, y, size(c), 29, navy, bold=True)
        d.line((X(l), y, X(h), y), fill=col, width=5)
        for v in [l, h]:
            d.line((X(v), y - 9, X(v), y + 9), fill=col, width=3)
        d.ellipse((X(mid) - 10, y - 10, X(mid) + 10, y + 10), fill=col)
        txt(1476, y, ("+" if mid > 0 else "") + fmt(mid), 30, col, "rm", True)
    done(
        "Średnia przewaga SA nad LS w punktach procentowych optimum. Kropka to różnica średnich, odcinek to orientacyjny przedział bootstrap 95% dla 30 profili. Każdy profil ma dwa ziarna wyszukiwania.",
        "przewaga",
    )


colors = [gold, blue, green]


def sets(fn):
    return [(size(c), fn(c), co) for c, co in zip(duo, colors)]


def advantage_axis(
    f, x, title, caption, vs="LS10", panel="sweep", log=True, labels=None
):
    chart(
        caption,
        f + "-" + vs,
        [float(k) for k in x],
        sets(lambda c: [adv(c, f, k, vs, panel) for k in x]),
        title,
        "SA − " + vs + " (p.p.)",
        labels,
        log,
    )


doc.add_heading("Kiedy wyżarzanie poprawia plan lotów?", 0)
p(
    "Losowy start, 1 200 prób i cztery klasyczne ruchy. Porównujemy symulowane wyżarzanie (SA) z przeszukiwaniem lokalnym wybierającym najlepszą z dziesięciu propozycji (LS10). Wyłączyliśmy window i retime we wszystkich próbach."
)
note(
    "Wariant bazowy używa ruchów shift, loop, detour i remove po 25%. Temperatura spada geometrycznie z 10 000 do 100 zł co 10 prób. Start losujemy bez oceny opłacalności."
)
forest()
h("Jedna doba sprzyja wyżarzaniu")
p(
    "Na każdej z czterech sieci jednodniowych SA osiąga wyższy średni zysk. Przy 200 lotniskach wygrywa na 23 z 30 profili. Różnica wynosi średnio 20 524 zł na plan, czyli 3,66 punktu procentowego zysku optymalnego."
)
p(
    "Dla tygodnia i miesiąca wyższą średnią ma LS10. Dla tygodnia przy 500 i 1 000 lotniskach przedział obejmuje zero. Dla miesiąca przewaga LS10 sięga 2,20 p.p. i jest widoczna przy wszystkich rozmiarach sieci."
)
note(
    "Zapis 200 × 7 oznacza 200 lotnisk i 7 dni. Wyniki dotyczą pełnych grafów z modelowaną ekonomią. Odniesieniem jest optimum wyznaczone przez programowanie dynamiczne (DP)."
)
p(
    "Po dostrojeniu dla 200 × 1 przewaga nad LS10 na nowych planach wyniosła 12,86 p.p. Wyniki niezależnej próby i porównanie z wersją odrzucającą pogorszenia są na stronie 15."
)

chapter("01   Jak oddzielić wpływ temperatury od wpływu ruchu")
h("Wspólny start")
p(
    "Losujemy z EPWA kolejny osiągalny kierunek, rezerwując czas na powrót do bazy. Przed wylotem dodajemy losowo od 0 do 32 kwadransów oczekiwania, najwyżej tyle, ile zostaje wolnego czasu. Po locie obowiązuje 8 kwadransów obsługi. Generator nie zna zysku połączeń. Każdy start jest niepusty i przechodzi walidację."
)
p(
    "W obrębie pary obie metody dostają identyczny plan, ziarno i wagi ruchów. Po różnych decyzjach mogą losować inne propozycje. Każda próba zużywa budżet, także niewykonalna. Zysk oceniamy na najlepszym znalezionym planie."
)
h("Cztery sposoby podejmowania decyzji")
p(
    "SA bada jednego sąsiada. Przechodzi do innego planu o równym lub wyższym zysku. Dla straty D w zł losuje U z przedziału [0, 1) i przechodzi, gdy U < exp(−D/T). Rekord pozostaje w pamięci, nawet jeśli bieżący plan traci."
)
p(
    "Kontrola cold uruchamia ten sam kod przy stałej temperaturze 0,00001 zł. Nawet przy stracie jednego grosza wykładnik wynosi −1 000. W danych liczba przyjętych strat wynosi zero. Nadal można przejść do innego planu o równym zysku."
)
p(
    "LS1 przyjmuje wyłącznie ścisłą poprawę. LS10 wykonuje 120 decyzji, każdorazowo losując 10 sąsiadów z tego samego planu. Wybiera najlepszego, tylko jeśli zysk rośnie. Porównanie z cold najlepiej izoluje wpływ dopuszczania strat."
)
h("Jak czytać liczby")
code(
    "luka (%) = 100 × (DP − rekord) / DP\nprzewaga SA (p.p.) = luka konkurenta − luka SA"
)
p(
    "Najpierw uśredniamy różnice po ziarnach wyszukiwania danego profilu, potem po 30 profilach. Losujemy z powtórzeniami całe profile 5 000 razy i bierzemy percentyle 2,5 i 97,5. Przedziały są orientacyjne, bez korekty za wiele porównań."
)
note(
    "Walidacja obejmuje 12 instancji i dwa ziarna na każdy start. Strojenie obejmuje trzy instancje, inne 30 startów i jedno ziarno na start. Niezależne sprawdzenie wykorzystuje trzeci zbiór startów. Ta sama liczba prób może oznaczać inny czas wykonania."
)

chapter("02   Ile zysku daje samo przyjmowanie strat?")
for temp in [10000, 50000]:
    chart(
        "Przewaga nad cold przy T₀ = "
        + fmt(temp, 0)
        + " zł. Powyżej zera korzystne było dopuszczenie pogorszeń.",
        "cold-" + str(temp),
        ns,
        [
            (
                str(d) + (" dzień" if d == 1 else " dni"),
                [
                    adv(f"{n}x{d}", "temperature", temp, "cold", "validation")
                    for n in ns
                ],
                co,
            )
            for d, co in zip(days, colors)
        ],
        "Liczba lotnisk",
        "SA − cold (p.p.)",
        height=495,
    )
p(
    "Przy jednej dobie korzyść względem cold rośnie z 1,46–2,55 p.p. do 2,71–4,54 p.p. po podniesieniu temperatury początkowej. Dla 200 lotnisk i 50 000 zł mamy +3,73 p.p. względem cold i +5,71 p.p. względem LS10."
)
p(
    "Przy 1 000 lotnisk i 30 dniach ten sam wzrost temperatury pogłębia stratę do cold z 0,18 do 1,06 p.p. Przy 10 000 zł różnica względem LS1 wynosi jedynie −0,02 p.p., choć względem LS10 to −1,57 p.p. Wybór najlepszego z grupy ma tu znaczenie."
)
note(
    "W obu seriach Tₖ = 100 zł, 10 prób na poziom, chłodzenie geometryczne i cztery równe wagi. Zmiana temperatury zmienia również kolejne odwiedzane plany."
)

chapter("03   Temperatura początkowa i skala pogorszeń")
t = options("initial_pln")
advantage_axis(
    "initial_pln",
    t,
    "Temperatura początkowa T₀ (zł)",
    "Średnia przewaga na zbiorze do strojenia. Poziom zero oznacza taki sam zysk jak LS10.",
)
axis(
    "initial_pln",
    t,
    "Temperatura początkowa T₀ (zł)",
    "Odsetek wśród wszystkich proponowanych pogorszeń, łącznie dla 30 uruchomień. Liczba dopuszczalnych propozycji zależy od trajektorii.",
    True,
    col="accept_pct",
    yt="Przyjęte straty (%)",
)
p(
    "Dla 200 × 1 wzrost T₀ z 10 tys. do miliona zł podnosi średnią liczbę przyjętych strat z 1,2 do 41,2. Luka maleje z 35,84% do 29,44%. Na 1 000 × 30 liczba przyjętych strat rośnie z 4,4 do 82,9, a luka rośnie z 48,68% do 49,77%."
)
note(
    "Dla każdej temperatury użyto tych samych profili. Odległość pozioma na obu osiach X odpowiada ilorazowi temperatur. Linie łączą zbadane punkty."
)

chapter("04   Prawdopodobieństwo przyjęcia straty")
p(
    "Ustalamy stratę odniesienia D = 10 000 zł. Parametr p₀ oznacza szansę przyjęcia dokładnie tej straty na pierwszym poziomie. Zadając p₀, jednocześnie wyznaczamy T₀. Dla 50% otrzymujemy 14 427 zł, a dla 99% około 995 tys. zł."
)
code("T₀ = −10 000 / ln(p₀)        P(przyjęcia straty D) = exp(−D/T)")
x = list(range(0, 50001, 1000))
chart(
    "Reguła akceptacji dla trzech stałych temperatur. Przy stracie zero każdy odmienny plan jest przyjmowany.",
    "p-strata",
    x,
    [
        (fmt(t, 0) + " zł", [100 * math.exp(-v / t) for v in x], co)
        for t, co in zip((2000, 10000, 50000), colors)
    ],
    "Strata na jednej propozycji (zł)",
    "P(przyjęcia) (%)",
    [fmt(v, 0) if v % 10000 == 0 else "" for v in x],
    floor=0,
    ceil=100,
    height=445,
    marks=False,
)
q = options("p0", "p0")
advantage_axis(
    "p0",
    q,
    "p₀ dla straty 10 000 zł (%)",
    "Wyniki ośmiu nastaw. Procent na osi X dotyczy jednej kwoty na początku. Odsetek przyjęć z całego biegu jest inny.",
    "LS10",
    "p0",
    False,
)
p(
    "Zwiększenie p₀ z 1% do 99% zmniejsza lukę dla jednej doby o 7,94 p.p., a zwiększa ją dla tygodnia o 2,07 p.p. Ten efekt i wpływ T₀ opisują ten sam mechanizm."
)

chapter("05   Temperatura końcowa i długość poziomu")
axis(
    "final_pln",
    options("final_pln"),
    "Temperatura końcowa Tₖ (zł)",
    "Mniejsza luka jest lepsza. Przy Tₖ = T₀ = 10 000 zł temperatura pozostaje stała.",
    True,
)
axis(
    "per_level",
    options("per_level"),
    "Liczba prób na poziom L",
    "Przy automatycznym chłodzeniu liczba poziomów wynosi zaokrąglone w górę N/L. Dla L = 1 200 przez cały bieg obowiązuje T₀.",
    True,
)
p(
    "Przy jednej dobie podniesienie Tₖ z 1 do 10 000 zł zmniejsza lukę z 36,26% do 32,77%. Dla tygodnia rozstęp średnich wynosi 0,62 p.p., a dla miesiąca 0,45 p.p. Samo częstsze obniżanie temperatury ma niewielki wpływ przy L od 1 do 30."
)
note(
    "Ostatni punkt obu wykresów realizuje ten sam przebieg temperatur. Nie jest to drugi niezależny dowód skuteczności stałej temperatury."
)


chapter("06   Mnożnik α i sposób chłodzenia")
p(
    "Poziomy numerujemy od j = 0 do 119. W trybie automatycznym geometrycznym α = (100/10 000)^(1/119) ≈ 0,962. Ręczne α narzuca dolną granicę Tₖ. Przy α = 0,99 ostatnia temperatura to około 3 024 zł, a przy α = 1 chłodzenia brak."
)
code("T(j) = max(Tₖ, T₀ × αʲ)             j = indeks próby // L")
al = options("alpha")[1:]
chart(
    "Pełny zakres α. Szybkie chłodzenie przy α = 0,50 daje dla doby o 4,53 p.p. większą lukę niż stała temperatura.",
    "alfa",
    [float(k) for k in al],
    sets(lambda c: [adv(c, "alpha", k) for k in al]),
    "Mnożnik α",
    "SA − LS10 (p.p.)",
    ["0,50", "0,80", "0,90", "0,95", "", "", "1,00"],
    height=450,
)
chart(
    "Powiększenie końca zakresu względem kontroli cold. Przy 200 × 7 najlepsze ręczne α w tej próbie to 0,99. Przy 1 000 × 30 było to 0,95.",
    "alfa-zoom",
    [float(k) for k in al[2:]],
    sets(lambda c: [adv(c, "alpha", k, "cold") for k in al[2:]]),
    "Mnożnik α od 0,90 do 1,00",
    "SA − cold (p.p.)",
    ["0,90", "0,95", "0,98", "0,99", "1,00"],
    height=450,
)
note(
    "Na wykresach użyto dwóch różnych punktów odniesienia. Położenie linii względem zera mówi, z którym konkurentem SA wygrywa. Dobór α na podstawie małych różnic średnich dla długich planów jest obarczony dużą niepewnością."
)

chapter("07   Krzywa chłodzenia zależy od T₀")
u = list(range(120))
curvenames = ["Geometryczna", "Liniowa", "Odwrotna"]
chart(
    "Przy tych samych końcach krzywa liniowa najdłużej utrzymuje wysoką temperaturę. Odwrotna liniowo zmienia odwrotność temperatury.",
    "krzywe",
    u,
    [
        (nm, [fn(j / 119) / 1000 for j in u], co)
        for nm, fn, co in zip(
            curvenames,
            [
                lambda v: 200000 * (100 / 200000) ** v,
                lambda v: (1 - v) * 200000 + v * 100,
                lambda v: 1 / ((1 - v) / 200000 + v / 100),
            ],
            colors,
        )
    ],
    "Numer poziomu",
    "Temperatura (tys. zł)",
    [str(j) if j % 20 == 0 or j == 119 else "" for j in u],
    floor=0,
    ceil=200,
    height=495,
    marks=False,
)
levels = [(f, k) for f in ("cooling", "hot_curve") for k in options(f)]
scatter(
    [nm + " · " + v for v in ["10 tys.", "200 tys."] for nm in curvenames],
    sets(lambda c: [adv(c, f, k) for f, k in levels]),
    "Przewaga nad LS10 dla T₀ = 10 tys. i 200 tys. zł, przy Tₖ = 100 zł. Każdy punkt jest średnią z 30 planów.",
    "rodzaj",
    "SA − LS10 (p.p.)",
    left=397,
)
p(
    "Przy 200 × 1 oraz T₀ = 200 tys. zł przejście z krzywej odwrotnej na liniową zmniejsza lukę z 38,03% do 27,42%. Dla 1 000 × 30 kierunek zmiany jest przeciwny. Luka rośnie z 48,47% do 50,87%."
)
note(
    "To przykład współdziałania dwóch parametrów. Ranking sposobów chłodzenia uzyskany tylko przy jednej temperaturze może ukryć dużą różnicę w osiąganych wynikach."
)

chapter("08   Ile prób warto wykonać?")
n = options("steps")
advantage_axis(
    "steps",
    n,
    "Budżet propozycji N",
    "Każdy budżet ma własny pełny cykl chłodzenia. LS10 wykonuje N/10 decyzji i losuje dziesięć propozycji w każdej.",
)
axis(
    "steps",
    n,
    "Budżet propozycji N",
    "Średni czas pojedynczego wywołania SA. Mierzony zegarem ściennym, bez budowania danych, przygotowania startu i końcowej kontroli.",
    True,
    col="wall_ms",
    yt="Czas SA (ms)",
    floor=0,
)
p(
    "Dla jednej doby SA przechodzi od straty 1,87 p.p. przy 150 próbach do przewagi 3,70 p.p. przy 4 800. Dla miesiąca przy 150 próbach przewaga wynosi aż 11,91 p.p., choć względem cold jest to −0,12 p.p. LS10 ma wtedy zaledwie 15 decyzji."
)
note(
    "W 1 000 × 30 zwiększenie budżetu z 1 200 do 4 800 zmniejsza lukę SA o 1,49 p.p. Koszt rośnie z 1,15 do 4,75 s. Pomiary równoległe zależą od obciążenia komputera. CSV zawiera również czas procesora."
)

chapter("09   Jak powstaje przewaga w trakcie biegu")
for c in [day, b]:
    xx = list(range(0, 1201, 50))
    chart(
        size(c)
        + ". Średnia luka najlepszego planu od początku biegu. Wszystkie metody wychodzą z tych samych 30 planów.",
        c + "-przebieg",
        xx,
        [
            (
                m,
                [
                    float(r["best_gap"])
                    for r in curves
                    if r["case"] == c and r["method"] == m
                ],
                co,
            )
            for m, co in zip(["LS10", "cold", "SA"], [gold, blue, green])
        ],
        "Wykorzystane propozycje",
        "Luka do DP (%)",
        [str(i) if i % 200 == 0 else "" for i in xx],
        height=525,
        marks=False,
    )
p(
    "Dla doby LS10 i SA po 200 próbach mają luki 38,50% i 38,58%. LS10 niewiele już poprawia plan. SA schodzi do 35,84%. Dla miesiąca LS10 po 200 próbach ma jeszcze 64,71% luki, lecz przy 600 próbach dogania SA i kończy z luką 46,45% wobec 48,68%."
)
note(
    "Tu śledzimy co 50 propozycji jeden przebieg zaplanowany na 1 200 prób. W badaniu budżetu na poprzedniej stronie zmienia się też tempo chłodzenia. Rekordy końcowe obu sposobów pomiaru dla N = 1 200 sprawdzono dla każdego ziarna."
)

chapter("10   Który ruch pomaga i dlaczego?")
p(
    "shift przesuwa wylot o 1–8 kwadransów w przód lub w tył. loop wstawia powrót A–X–A. detour zastępuje A–B przez A–X–B. remove usuwa fragment, w razie potrzeby łączy końce bezpośrednio. Procedura repair opóźnia kolidujące loty albo odrzuca niewykonalny plan."
)
p(
    "replace zamienia A–B–C na A–X–C i dobiera godziny obu lotów przez lokalne DP. Dlatego pokazujemy go osobno. Podstawowe cztery ruchy nie korzystają z takiej optymalizacji godzin."
)
moves = options("mix_SA")[:6]
scatter(
    moves[:5] + ["cztery razem"],
    sets(lambda c: [val(c, "mix_SA", k) for k in moves]),
    "Jakość SA z jednym dostępnym ruchem i z czterema równymi wagami. Im dalej w lewo, tym lepszy plan.",
    "ruchy",
)
scatter(
    moves[:5] + ["cztery razem"],
    sets(lambda c: [adv(c, "mix_SA", k) for k in moves]),
    "Przewaga nad LS10 przy identycznym zbiorze ruchów. Wysoka przewaga nad konkurentem może współistnieć z niską jakością bezwzględną.",
    "ruchy-ls",
    "SA − LS10 (p.p.)",
)
p(
    "Dla 200 × 1 sam shift wygrywa z LS10 o 13,13 p.p., ale pozostawia lukę 44,39%. Sam replace osiąga dużo mniejszą lukę 12,03%, choć LS10 jest przy nim średnio o 1,12 p.p. lepszy."
)

chapter("11   Czy przewagę przy shift daje temperatura?")
for vs in ("LS10", "cold"):
    labels = [f"{m} · {size(c)}" for m in ["shift", "replace"] for c in duo]
    records = [
        pair(c, "check_" + m, "SA", vs, "confirm")
        for m in ["shift", "replace"]
        for c in duo
    ]
    scatter(
        labels,
        [
            (name, [float(r[k]) for r in records], co)
            for name, k, co in [
                ("Dolna granica", "low_pp", gray),
                ("Średnia", "adv_pp", green),
                ("Górna granica", "high_pp", blue),
            ]
        ],
        f"Porównanie z {vs} na profilach walidacyjnych. Skrajne punkty wyznaczają orientacyjny przedział 95%.",
        "potwierdzenie-" + vs,
        "SA − " + vs + " (p.p.)",
        left=346,
    )
p(
    "Dla 200 × 7 sam shift daje przewagę 6,79 p.p. nad LS10 i wygrywa na 30 z 30 profili. Względem cold różnica to tylko +0,18 p.p. [−0,24 do 0,59]. Dla doby shift daje dokładnie ten sam rekord co cold dla każdego profilu po uśrednieniu."
)
p(
    "Możliwe wyjaśnienie daje sposób liczenia przychodów. W tym samym przedziale taryfowym różne godziny mogą dać identyczny zysk. Kontrola cold przechodzi w tygodniu średnio przez 587 remisów na bieg z samym shift. LS odrzuca remisy."
)
note(
    "Dla 1 000 × 30 z samym replace przewaga nad LS10 wynosi 3,04 p.p., a nad cold 0,35 p.p. [0,01 do 0,71]. Drugi wynik wymaga ostrożności przy tak wielu porównaniach."
)

chapter("12   Co zmieniają wagi wyboru ruchów")
mixes = options("mix_SA")[5:]
labels = [
    "cztery równe",
    "bez shift",
    "bez loop",
    "bez detour",
    "bez remove",
    "shift 50%",
    "loop 50%",
    "detour 50%",
    "remove 50%",
    "pięć równych",
    "replace 50%",
]
scatter(
    labels,
    sets(lambda c: [val(c, "mix_SA", k) for k in mixes]),
    "Średnia luka do optimum. Dla czterech ruchów udział 50% wynika z wag 3, 1, 1, 1 z trójką przy wyróżnionym ruchu. Dla replace są to cztery jedynki i czwórka.",
    "wagi",
)
h("Usuwanie fragmentów bywa potrzebne")
p(
    "Dla jednej doby sam remove ma lukę 65,46%. Usunięcie go z mieszanki też pogarsza wynik, z 35,84% do 45,64%. Skrócenie planu może otworzyć miejsce na lepsze połączenie w kolejnym kroku. Samo skracanie nie pozwala go dodać."
)
h("Znaczenie lokalnej optymalizacji")
p(
    "Dla 1 000 × 30 równy udział pięciu ruchów obniża lukę z 48,68% do 44,23%, a 50% replace do 38,96%. Przy tej ostatniej mieszance przewaga SA nad LS10 to tylko 0,12 p.p. Poprawa jakości po dodaniu operatora dotyczy obu metod."
)
code(
    "shift  loop  detour  remove  retime  replace  window\n  1      1      1       1       0       0        0   klasyczne\n  1      1      1       1       0       4        0   replace 50%"
)
note(
    "Waga określa szansę wylosowania ruchu przed sprawdzeniem wykonalności. Zera są wiążące. Algorytm nie losuje zamiennika po nieudanej próbie."
)


chapter("13   Które parametry zmieniają wynik najmocniej?")
factors = ["steps", "initial_pln", "alpha", "final_pln", "per_level", "cooling"]
scatter(
    [
        "Budżet N",
        "Temperatura T₀",
        "Mnożnik α",
        "Temperatura Tₖ",
        "Długość L",
        "Krzywa",
    ],
    sets(lambda c: [spread(c, f) for f in factors]),
    "Rozstęp średnich luk, czyli różnica między najgorszym i najlepszym punktem na badanej osi. Większa wartość oznacza większą wrażliwość w sprawdzonym zakresie.",
    "rozstep",
    "Rozstęp (p.p.)",
)
h("Krótki plan")
p(
    "Dla 200 × 1 najsilniej działa T₀ z rozstępem 7,90 p.p. Dalej są liczba prób z 6,73 p.p. i α z 4,53 p.p. Warto zacząć od sprawdzenia temperatury i dopiero potem zmieniać liczbę prób. Zwiększenie budżetu pociąga za sobą wyraźny wzrost kosztu."
)
h("Dłuższe plany")
p(
    "Dla 200 × 7 i 1 000 × 30 rozstęp związany z budżetem wynosi odpowiednio 8,98 oraz 8,49 p.p. Wpływ T₀ jest mniejszy, a dla pozostałych parametrów przy ustawieniach bazowych rozstęp nie przekracza 0,80 p.p."
)
p(
    "Dłuższy plan daje więcej miejsc na ruch i jego naprawę. Możliwa interpretacja jest taka, że 1 200 prób wystarcza do wykorzystania nowych możliwości po pogorszeniu na krótkiej trasie. Przy dłuższej część budżetu upływa na odbudowie planu. To hipoteza o mechanizmie, a nie osobno zmierzony czas odbudowy."
)
note(
    "Każdorazowo zmieniamy jeden parametr przy pozostałych bazowych. Zakres badanych wartości wpływa na ranking. Osobno sprawdzono interakcję T₀ z krzywą. Pomijamy p₀ jako przeliczenie T₀. Ustawienia α i L zawierają też wariant bez chłodzenia."
)

chapter("14   Sprawdzenie na nowych losowych planach")
p(
    "Po strojeniu wybraliśmy trzy ustawienia do sprawdzenia na kolejnych 30 startach każdej instancji. Trzymamy cztery równe wagi, L = 10, N = 1 200 i dolną temperaturę 100 zł. Dla kontroli ponownie liczymy wariant bazowy, LS10 i cold."
)


def testseries(c, vs):
    return [
        adv(c, f, k, vs, "holdout")
        for f, k in [
            ("control", "SA"),
            ("selected", "constant"),
            ("selected", "geometric"),
            ("selected", "linear"),
        ]
    ]


for vs in ("LS10", "cold"):
    scatter(
        ["Geom. 10 tys.", "Stała 10 tys.", "Geom. 1 mln", "Liniowa 200 tys."],
        sets(lambda c, vs=vs: testseries(c, vs)),
        f"Przewaga na nowych profilach względem {vs}. Kwoty w nazwach oznaczają początkową temperaturę w złotych.",
        "nowe-" + vs,
        "SA − " + vs + " (p.p.)",
    )
p(
    "Przy 200 × 1 wariant liniowy daje 410 778 zł wobec 338 732 zł dla LS10. Wygrywa 29 z 30 razy. Przewaga to +12,86 p.p. [10,48 do 15,26] nad LS10 i +9,69 p.p. [6,80 do 12,47] nad cold. Luka do DP wciąż wynosi 26,69%."
)
p(
    "Dla 200 × 7 ten sam wariant wygrywa z LS10 tylko 4 razy i traci 4,06 p.p. Przy 1 000 × 30 przegrywa na wszystkich 30 planach ze średnią stratą 3,79 p.p."
)
note(
    "Czas wariantu liniowego i LS10 w tej serii wynosił odpowiednio 52 i 47 ms dla doby, 116 i 111 ms dla tygodnia oraz 732 i 729 ms dla miesiąca. Mierzono równy budżet prób."
)

chapter("15   Wnioski i sposób odtworzenia")
h("Decyzja dla badanego modelu")
p(
    "Dla 200 lotnisk i jednej doby warto zacząć od liniowego chłodzenia z 200 000 do 100 zł w 120 poziomach po 10 prób. Jest to najlepiej sprawdzony tutaj wariant jednodniowy spośród czterech konfiguracji SA z ostatniej serii. Dla pozostałych rozmiarów sieci jednodniowej sprawdzono osobno geometryczne T₀ = 50 000 zł."
)
p(
    "Dla tygodnia i miesiąca przy 1 200 propozycjach punktem wyjścia będzie LS10. Przy bardzo małym budżecie warto też sprawdzić LS1 lub cold. Jeśli można zmieniać ruchy, w pierwszej kolejności warto zbadać replace, który sam dobiera czasy dwóch lotów."
)
h("Dane i granice badania")
p(
    "Plik research/dense/airports.csv zawiera zamrożony wycinek lotnisk i aktywności naziemnej z projektu. Model tworzy wszystkie n(n−1) kierunków. Ceny i popyt są modelowane na podstawie dystansu, aktywności i pory, bez ML. Optima pochodzą z research/dense/info.csv. Nie są to dane sprzedażowe linii lotniczych."
)
p(
    "Łącznie wykonano 15 300 biegów i 18 967 500 propozycji w 414 grupach. Użyto 540 par instancji i ziarna startu. Dodatkowe 270 odtworzeń do wykresów przebiegu nie zwiększa liczby niezależnych obserwacji. Nowe ziarna zmieniają plany, ale sieci i model rynku pozostają te same."
)
h("Od pomiaru do wykresu")
p(
    "W katalogu research plik plain_design.py określa parametry, plain_bench.py mierzy algorytmy, plain_summary.py łączy pary, a plain_curves.py odtwarza przebiegi. Dane do raportu są w research/plain. Klucz case, panel, run łączy ustawienia w axes.csv z wynikami w raw.csv, summary.csv i pairs.csv."
)
note(
    "Polecenia odtworzenia i opis kolumn są w README projektu. Plik docs/raport_plain.py rysuje wykresy z dołączonych średnich. Wnioski liczbowe w tekście dotyczą dołączonej serii."
)

Path("output").mkdir(exist_ok=True)
doc.save("output/SA-losowy-start.docx")
with zipfile.ZipFile(
    folder.parent / "SA-losowy-wykresy.zip", "w", zipfile.ZIP_DEFLATED
) as z:
    for name in names:
        z.write(folder / name, name)
print(len(names), "wykresów")
