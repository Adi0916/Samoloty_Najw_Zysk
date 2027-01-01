"""Sprawozdanie SA i wykresy. Uruchom z katalogu projektu. Wymaga python-docx, Pillow i fontów Arial."""

import csv
import itertools
import zipfile
from pathlib import Path

from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor
from PIL import Image, ImageDraw, ImageFont


def read(name):
    with Path("research/sa_grid", name + ".csv").open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


rows = read("summary")
raw = read("raw")
cases = list(dict.fromkeys(r["case"] for r in rows))
short, big = "200x7", "1000x30"
duo = [short, big]
ops = ["shift", "loop", "detour", "remove", "retime", "replace", "window"]
S = {(r["case"], r["label"]): r for r in rows}
lookup = {(r["case"], r["group"], r["value"]): r["label"] for r in read("groups")}


def R(c, g, v):
    return S[c, lookup[c, g, str(v)]]


def V(c, g, v, key="gap"):
    return float(R(c, g, v)[key])


def keys(g, c=big):
    return [v for a, b, v in lookup if a == c and b == g]


def subset(data, **kw):
    return [r for r in data if all(r[k] == str(v) for k, v in kw.items())]


D = read("decisions")


def sums(data, key):
    return sum(int(x[key]) for x in data)


section = "Wrazliwosc-SA"
folder = Path("results/sa_grid/wykresy") / section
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
            "BADANIA OPERACYJNE 2      /      BADANIE SYMULOWANEGO WYŻARZANIA"
        ),
        9,
        "396277",
        True,
        "Arial",
    )
    p0 = s.footer.paragraphs[0]
    p0.alignment = 2
    ink(
        p0.add_run("BO2     /     PARAMETRY, RUCHY I WYNIKI SA                 "),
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


def bars(labels, sets, caption, unit="%", k=2, dx=235, step=None, name="porownanie"):
    step = step or (80 if len(sets) == 2 else 56)
    d, txt, done = canvas(80 + step * len(labels))
    for j, (title, vals, col) in enumerate(sets):
        x = dx + j * ((1490 - dx) // len(sets))
        d.rectangle((x, 14, x + 35, 40), fill=col)
        txt(x + 50, 27, title, 30, col, bold=True)
    mx = max(max(s[1]) for s in sets) or 1
    for i, lab in enumerate(labels):
        y = 70 + i * step + step // 2
        txt(6, y, lab, 30, bold=True)
        for j, (title, vals, col) in enumerate(sets):
            v = vals[i]
            x = dx + v / mx * (1260 - dx)
            t = y + (j - (len(sets) - 1) / 2) * 36
            if x > dx:
                d.rectangle((dx, t - 11, x, t + 11), fill=col)
            txt(x + 12, t, fmt(v, k) + unit, 28, col, bold=True)
    d.line((dx, 66, dx, 65 + len(labels) * step), fill=navy, width=2)
    done(caption, name)


def pair(group, labels, caption, field="gap", unit="%", k=2, dx=250, show=None):
    bars(
        show or list(map(str, labels)),
        [
            (size(c), [V(c, group, v, field) for v in labels], color)
            for c, color in zip(duo, [blue, green])
        ],
        caption,
        unit,
        k,
        dx,
        name=group + "-" + field,
    )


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


def network(g, x, caption, field="gap", unit="%", k=2):
    labs = [100, 200, 500, 1000]
    matrix(
        [str(t) for t in labs],
        ["1 dzień", "7 dni", "30 dni"],
        [[V(f"{t}x{j}", g, x, field) for j in [1, 7, 30]] for t in labs],
        "Lotniska    /    " + str(x),
        caption,
        unit,
        k,
        name=g + "-" + str(x),
    )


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
        + ". Nad strzałką podano sloty odlotu i lądowania, pod nią zysk danego lotu. Odstępy między portami są umowne.",
        move + "-schemat",
    )


def operatorChart(op):
    network(
        "only",
        op,
        "Mediana luki do DP dla samego "
        + op
        + " po 1200 próbach ze startu profit_time. Ciemniejsze pole oznacza większą lukę na tym wykresie.",
    )


def simple_page(t, title, scheme, how, why, example, comment):
    chapter(t + "   " + title)
    p(how)
    code(scheme)
    diagram(t)
    p(example)
    h("Kiedy warto użyć tego ruchu")
    p(why)
    operatorChart(t)
    p(comment)


def export():
    Path("output/pdf").mkdir(exist_ok=True, parents=True)
    doc.save("output/" + section + ".docx")
    with zipfile.ZipFile(
        folder.parent / (section + ".zip"), "w", zipfile.ZIP_DEFLATED
    ) as z:
        for name in names:
            z.write(folder / name, name)
    print(section, len(names))


C = {(r["case"], r["label"]): r for r in read("context-summary")}


def context(c, l, m, k):
    return float(C[c, l][m + "_" + k])


def paired_methods(c, labs, caption, metric="gap", unit="%", k=2, show=None):
    bars(
        show or labs,
        [
            (m, [context(c, l, m, metric) for l in labs], col)
            for m, col in [("SA", green), ("LS", gold)]
        ],
        caption,
        unit,
        k,
        dx=305,
        name="SA-LS-" + c + "-" + metric,
    )


def span(c, g):
    return max(V(c, g, v) for v in keys(g)) - min(V(c, g, v) for v in keys(g))


doc.add_heading("Na co najbardziej reaguje wyżarzanie?", 0)
doc.add_heading("Analiza wrażliwości SA w planowaniu lotów", 1)
p(
    "Na sieci 1000 lotnisk i 30 dni o wyniku najsilniej decydowały plan początkowy, rodzaj ruchu i jego waga. Spośród parametrów samego wyżarzania największe znaczenie miały liczba prób oraz temperatura początkowa. Zmiana krzywej chłodzenia nabrała znaczenia przy bardzo wysokiej temperaturze startowej."
)
factors = [
    "start",
    "only",
    "share",
    "steps",
    "initial",
    "curve",
    "final",
    "level",
    "alpha",
]
bars(
    [
        "Plan początkowy",
        "Pojedynczy ruch",
        "Udział window",
        "Liczba prób",
        "Temperatura T₀",
        "Krzywa przy 10 tys.",
        "Temperatura Tₖ",
        "Próby na poziom",
        "Mnożnik α",
    ],
    [
        (size(c), [span(c, g) for g in factors], col)
        for c, col in zip(duo, [blue, green])
    ],
    "Wrażliwość w punktach procentowych. Długość słupka to różnica między największą i najmniejszą medianą luki po zmianie danego parametru. Większy słupek oznacza silniejszą zależność w zbadanym zakresie.",
    unit=" p.p.",
    k=2,
    dx=395,
    step=73,
    name="wrazliwosc",
)
h("Jak czytać ranking")
p(
    "Dla 1000 × 30 skrajne starty dają luki 33,79% i 6,33%. Ich różnica przed zaokrągleniem to 27,47 punktu. Zmiana Tₖ przy stałym T₀ dała rozstęp zaledwie 0,15 punktu. Porównujemy zaobserwowane zakresy. Nie są to udziały w wariancji ani niezależne efekty przyczynowe."
)
p(
    "Jeśli masz już dobry harmonogram, zacznij od zmiany ruchów. Jeżeli potrzebujesz rzeczywistego wyżarzania z możliwością pogorszeń, zostaw dodatnią wagę ruchom innym niż window i retime. Na pustym starcie konieczny jest loop."
)
note(
    "BO2    /    12 instancji, 11 100 przebiegów SA w badaniu parametrów. Osobna seria zestawia SA z LS. Ilustracje każdego ruchu znajdują się w Atlasie ruchów SA."
)
chapter("1. Warunki porównania")
p(
    "Jeden samolot startuje z EPWA i musi wrócić przed końcem horyzontu lub dokładnie na jego granicy. Jeden slot trwa 15 minut, obsługa między lotami 8 slotów. Maksymalizujemy przychód ze sprzedaży do 180 biletów na lot pomniejszony o koszty zmienne. DP wyznacza optimum dla tej samej siatki i horyzontu."
)
code(
    "Luka [%] = 100 × (zysk DP − rekord metody) / zysk DP\nWrażliwość [p.p.] = największa mediana luki − najmniejsza mediana luki"
)
p(
    "Dla każdego ustawienia policzono medianę z 30 ziaren 60–89. Wartość 0% oznacza trafienie optimum. Każdy punkt porównujemy przy tym samym modelu, zmieniając wskazany parametr. Wspólne punkty obliczono raz i wykorzystano na kilku wykresach."
)
h("Punkt odniesienia M50")
p(
    "Profit_time wybiera lot według zysku na slot czekania, lotu i obsługi z rezerwą na powrót. M50 zaczyna od tego planu, losuje 1200 propozycji, chłodzi geometrycznie od 10 000 do 100 zł po 10 prób na poziom. Wagi w kolejności poniżej wynoszą [1, 1, 1, 1, 1, 1, 6]. Ostatni ruch ma szansę 6/12, pozostałe po 1/12."
)
code(
    "shift     przesuwa jeden odlot o 15–120 minut\nloop      dodaje wycieczkę A → X → A przed dalszą podróżą\ndetour    rozbija lot A → B na A → X → B\nremove    wycina fragment, łączy końce lub usuwa cykl\nretime    dobiera godziny dla 2–6 lotów bez zmiany portów\nreplace   podmienia środkowy port w A → B → C na X\nwindow    planuje od nowa fragment 2–4 starych lotów metodą DP"
)
p(
    "Dawne base oznaczało domyślne temperatury i cztery klasyczne ruchy. Tu domyślne parametry temperatury badamy także przy nowych wagach. M50 i wariant czterech ruchów są rozróżnione na wykresach."
)
h("Co mierzy eksperyment")
p(
    "Pełne sieci 100, 200, 500 i 1000 portów badano na 1, 7 i 30 dni. Na dziesięciu instancjach użyto 16 ustawień, a na dwóch pogłębionych po 105. Łącznie 370 zestawień i 13 545 000 prób. Ziarna opisują losowość algorytmu na ustalonym rynku. Zwiększenie zakresu testowanych wartości mogłoby zmienić ranking wrażliwości."
)
chapter("2. Ruchy i ich wagi")
pair(
    "only",
    ops,
    "Tylko jeden ruch w całym przebiegu SA. Polecenie z jedną dodatnią wagą nie losuje innego operatora przy nieudanej próbie.",
)
perc = [0, 10, 25, 50, 75, 90, 100]
pair(
    "share",
    perc,
    "Udział window. Resztę prawdopodobieństwa rozdzielono równo między sześć pozostałych ruchów.",
    show=[str(v) + "%" for v in perc],
)
p(
    "Przy 1000 × 30 dodanie 10% window zmniejsza medianę luki z 18,94% do 11,04%. Dalszy wzrost z 50 do 75% daje około 0,43 punktu. Najniższa mediana występuje przy 100% window na obu pokazanych sieciach."
)
p(
    "Samo window zachowuje możliwość odtworzenia poprzedniego fragmentu. Podobnie działa retime dla ustalonej trasy. Oba ruchy nie proponują strat, więc sama temperatura nie wpływa wtedy na decyzję. Ich dobry wynik pochodzi z lokalnej optymalizacji."
)
chapter("3. Start i rozmiar sieci")
starts = ["empty", "random", "profit_cost", "farthest", "profit_time"]
pair(
    "start",
    starts,
    "Luka po 1200 krokach M50. Od góry pokazano plan pusty, spójny losowy, start według zysku na koszt, według odległości i według zysku na czas.",
    dx=295,
)
p(
    "Na 1000 × 30 profit_cost rozpoczyna z kwotą 6,11 mln zł, a kończy z luką 33,79%. Pusty plan zaczyna od zera i dochodzi do 27,18%. Sam zysk początkowy nie przesądza o podatności planu na przebudowę. Na obu instancjach wygrywa profit_time."
)
network(
    "blend",
    "half",
    "Mediana luki M50 przy zmianie liczby portów i dni. Ciemniejsze pole to większa luka w obrębie rysunku.",
)
p(
    "Na 30 dni luka rośnie z 4,11% dla 100 portów do 6,75% dla 500, po czym spada do 6,33% dla 1000. Przy jednym dniu na 500 i 1000 portów sam replace wygrywa z samym window, odpowiednio 5,13% wobec 6,34% oraz 5,30% wobec 6,40%. To dwa wyjątki od przewagi window wśród pojedynczych ruchów."
)
p(
    "Wzrost liczby portów daje więcej możliwości i zmienia przypisanie naziemnej aktywności, a horyzont decyduje o liczbie miejsc do przebudowy. Wykres przedstawia efekt dla konkretnych instancji."
)
chapter("4. Temperatura początkowa i zgoda na stratę")
t0 = [100, 500, 2000, 10000, 50000, 200000, 1000000]
pair(
    "initial",
    t0,
    "Mediana luki przy zmianie T₀. Temperatura końcowa 100 zł. Dla T₀ = 100 zł temperatura jest stała.",
    show=[fmt(v, 0) + " zł" for v in t0],
    dx=285,
)
pair(
    "initial",
    t0,
    "Średnia liczba zaakceptowanych pogorszeń w jednym przebiegu 1200 prób.",
    "accepted",
    "",
    2,
    285,
    [fmt(v, 0) + " zł" for v in t0],
)
p(
    "SA porównuje propozycję z bieżącym planem. Poprawę i inny plan o równym zysku przyjmuje zawsze. Stratę D zł przyjmuje, gdy los z [0,1) jest mniejszy od exp(−D/T). Dla straty 10 000 zł szansa przy T = 10 000 wynosi 36,8%, a przy T = 500 spada do około dwóch miliardowych. Rekord jest zachowany osobno."
)
p(
    "Na 1000 × 30 zwiększenie T₀ z 500 do miliona podnosi średnią liczbę przyjętych strat z 0,20 do 53,33. Luka pogarsza się z 6,31% do 11,03%. Wysoka temperatura zwiększa swobodę przejść, ale koszt odrabiania strat może przewyższać korzyść."
)
chapter("5. Temperatura końcowa i długość poziomu")
tk = [1, 10, 100, 1000, 5000, 10000]
pair(
    "final",
    tk,
    "Zmiana Tₖ przy T₀ = 10 000 zł. Ostatni punkt utrzymuje stałą temperaturę.",
    k=3,
    show=[fmt(v, 0) + " zł" for v in tk],
)
p(
    "Na dużej sieci przy Tₖ od 1 do 10 000 zł rozstęp median wyniósł tylko 0,15 punktu. Na tygodniowej najniższą medianę dało 5000 zł, na miesięcznej 100 zł. Nie ma jednego zwycięskiego zakończenia chłodzenia dla obu przypadków."
)
levels = [1, 5, 10, 30, 100, 300, 1200]
pair(
    "level",
    levels,
    "Liczba prób L ze stałą temperaturą. Budżet N = 1200, liczba poziomów to zaokrąglenie N/L w górę.",
    k=3,
)
p(
    "Dla L = 1 temperatura zmienia się po każdej próbie, dla L = 300 są cztery poziomy. Przy L = 1200 istnieje jeden poziom i cały przebieg ma temperaturę początkową. Nawet ruch niewykonalny zużywa próbę. Na dużej sieci L = 10 i L = 30 dały taką samą medianę do trzech miejsc."
)
chapter("6. Krzywa chłodzenia i mnożnik α")
curves = ["geometric", "linear", "reciprocal"]
matrix(
    ["Geometryczna", "Liniowa", "Odwrotna"],
    ["200 × 7", "1000 × 30", "200 × 7", "1000 × 30"],
    [[V(c, g, v) for g in ["curve", "hot_curve"] for c in duo] for v in curves],
    "Temperatura początkowa      /      kolumny 1–2 po 10 tys. zł, kolumny 3–4 po 200 tys. zł",
    "Mediany luk. Dwie lewe kolumny dotyczą T₀ = 10 000 zł, dwie prawe T₀ = 200 000 zł.",
    dx=340,
    name="krzywe",
)
p(
    "Przy postępie u od 0 do 1 liniowe chłodzenie interpoluje temperaturę, odwrotne interpoluje 1/T, a geometryczne liczy T₀ × (Tₖ/T₀)ᵘ. W połowie drogi od 200 000 do 100 zł daje to odpowiednio 100 050 zł, około 200 zł i 4472 zł. Stąd duże różnice w akceptacji strat."
)
p(
    "Na 1000 × 30 rozstęp median między krzywymi rośnie z 0,15 do 7,16 punktu po podniesieniu T₀. Na gorącym starcie krzywa liniowa przyjęła średnio 80,1 pogorszenia, odwrotna 1,67. Sama nazwa krzywej ma małą wartość bez informacji o temperaturze."
)
alpha = ["auto", "0.5", "0.8", "0.9", "0.95", "0.98", "0.99", "1.0"]
pair(
    "alpha",
    alpha,
    "Chłodzenie geometryczne przy T₀ = 10 000 zł. Auto dochodzi do 100 zł na ostatnim poziomie.",
    k=3,
    show=[v.replace(".", ",") for v in alpha],
)
p(
    "Ręczne α daje Tⱼ = max(Tₖ, T₀ × αʲ). Po 119 zmianach α = 0,98 pozostawia 903,45 zł, a 0,99 aż 3024,04 zł. α = 1 wyłącza chłodzenie. W tej serii rozstęp median dla 1000 portów to 0,17 punktu. Małe różnice nie uzasadniają precyzyjnego dostrajania α na jednym rynku."
)
chapter("7. Liczba prób a koszt obliczeń")
budgets = [150, 300, 600, 1200, 2400, 4800]
pair(
    "steps",
    budgets,
    "Mediana luki M50. Pełne chłodzenie od 10 000 do 100 zł rozłożono na dostępny budżet.",
    show=[fmt(x, 0) for x in budgets],
)
pair(
    "steps",
    budgets,
    "Mediana czasu CPU w milisekundach, łącznie z zapisem diagnostyki w pamięci.",
    "cpu_ms",
    " ms",
    1,
    show=[fmt(x, 0) for x in budgets],
)
p(
    "Na największej sieci przejście od 300 do 1200 prób zmniejszyło lukę o 2,89 punktu za dodatkowe 242 ms CPU. Kolejne czterokrotne zwiększenie do 4800 prób dało 1,56 punktu za około 883 ms. Z każdej kolejnej milisekundy uzyskujemy mniej."
)
p(
    "Przy 4800 próbach mediana zysku wynosi 14 937 763 zł wobec 15 685 577 zł z dokładnego DP. Ten przebieg bada jednocześnie większą liczbę decyzji i wolniejsze chłodzenie na próbę. Dla krótszego budżetu nie obcinamy dłuższego przebiegu w połowie."
)
note(
    "Pomiar obejmuje anneal z rejestracją kroków, bez budowy grafu, startu, zapisu na dysk i niezależnej kontroli. Zegar czasu procesora w tym środowisku ma rozdzielczość około 15,6 ms. W dalszej części porównujemy SA i LS osobno bez rejestracji kroków SA."
)

chapter("8. SA i LS przy tych samych ruchach")
p(
    "LS losuje grupę dziesięciu propozycji z jednego stanu i przyjmuje najwyżej jedną ścisłą poprawę. SA reaguje na każdą propozycję i dopuszcza remisy oraz straty. Dla każdej pary zachowano wspólny plan, wagi, ziarno i budżet. Decyzje mogą rozdzielić dalsze trajektorie."
)
for c in duo:
    paired_methods(
        c,
        ["only." + o for o in ops],
        size(c)
        + ". Mediana luki przy użyciu wyłącznie wskazanego ruchu. Start profit_time, 1200 prób.",
        show=ops,
    )
p(
    "Na 1000 × 30 LS wygrało wszystkie 30 par dla detour i wszystkie dla loop. Dla replace SA wygrało 18 par. Przy samym window lepszą medianę ma LS (5,43% wobec 5,63%). Ponieważ window nie generuje strat, tę różnicę tłumaczy sposób wyboru i aktualizacji planu, a nie temperatura."
)
chapter("9. Który wariant wybrać przy ograniczonym czasie")
labs = [
    "steps.300",
    "blend.retime+window",
    "only.window",
    "blend.half",
    "steps.2400",
    "steps.4800",
]
show = [
    "M50 / 300",
    "retime + window",
    "Tylko window",
    "M50 / 1200",
    "M50 / 2400",
    "M50 / 4800",
]
paired_methods(
    big,
    labs,
    "Mediana luki na 1000 × 30. Dwa warianty bez liczby w nazwie wykonują po 1200 prób.",
    show=show,
)
paired_methods(
    big,
    labs,
    "Mediana czasu wykonania tych samych przebiegów, w milisekundach, bez śladu kroków SA.",
    "wall_ms",
    " ms",
    1,
    show,
)
p(
    "Przy krótkim budżecie SA z retime i window po połowie uzyskuje lukę 6,22% w około 146 ms. Tylko window osiąga 5,63% w 236 ms. M50 przy 1200 próbach osiąga 6,33% w 269 ms. Gdy liczy się możliwość przyjęcia straty, z tej trójki zapewnia ją tylko M50."
)
p(
    "M50 z 4800 próbami zmniejsza lukę do 4,77% w około 1023 ms. Dla LS to 4,68% w 1087 ms. W bezpośrednim porównaniu jakości każde wygrało po 15 ziaren. Zysk jakościowy ostatniego wydłużenia jest mały względem dodatkowego czasu."
)
note(
    "Czas ścienny z perf_counter obejmuje samą metodę, bez budowy grafu, startu i zewnętrznej kontroli. Serie pracowały równolegle. Są to orientacyjne mediany na jednym komputerze, bez gwarancji czasu."
)
chapter("10. Wnioski dla trzech scenariuszy")
paired_methods(
    big,
    ["blend.half", "start.random", "start.empty"],
    "1000 × 30, M50, 1200 propozycji. Wpływ początkowej postaci harmonogramu na porównanie SA i LS.",
    show=["profit_time", "Losowy", "Pusty"],
)
h("Gdy gotowy jest dobry plan")
p(
    "Przy starcie profit_time warto najpierw dobrać operatory i budżet. Dla M50 LS pokonało SA w 21 z 30 par na największej sieci. Jeśli zależy nam na samym zysku i krótkim czasie, warto sprawdzić również pojedyncze window. To wariant z lokalnym DP, bez faktycznego przyjmowania strat."
)
h("Gdy trzeba poprawić spójny plan losowy")
p(
    "Na 1000 × 30 SA z M50 wygrywa 28 z 30 par. Mediana luki wynosi 24,97% wobec 26,91% dla LS. Zmiana stanu po każdej propozycji umożliwia szybką serię poprawek. Wynik nie dowodzi, że przewaga wynika wyłącznie z przyjmowania strat."
)
h("Gdy nie ma jeszcze żadnego lotu")
p(
    "Samo window zwraca pusty plan. W parze loop i window 1% losowań loop okazał się ryzykowny. Przy 5% mediana na dużej sieci była najlepsza, lecz dwa przebiegi pozostały z zerowym rekordem. Przy 10% wszystkie 30 przebiegów osiągnęło dodatni wynik. Jeżeli można przygotować profit_time, daje dużo lepszy punkt wyjścia."
)
ps = [0, 1, 5, 10, 25, 50, 90, 100]
matrix(
    [size(c) for c in duo],
    [str(v) + "%" for v in ps],
    [[V(c, "launch", v) for v in ps] for c in duo],
    "Udział loop    /    reszta przypada na window",
    "Luka przy pustym starcie dla różnych proporcji dwóch ruchów.",
    unit="",
    k=2,
    dx=220,
    name="loop",
)
chapter("11. Na ile można ufać różnicom")
h("Rozrzut i porównania parami")
p(
    "Na 1000 × 30 środkowe 80% obserwacji luki w M50 mieściło się między percentylami 5,89% i 7,46%. Dla samego window granice wynosiły 5,21% i 6,45%. Licząc różnice zysku dla tych samych ziaren, window wygrało 23 razy na 30 i dało średnio 118 608 zł więcej. Orientacyjny przedział bootstrap 95% dla średniej różnicy to 73 957–164 554 zł."
)
p(
    "Samo obniżenie T₀ z 10 000 do 500 zł w M50 dało średnio 12 605 zł więcej. Przedział od −12 029 do 35 965 zł obejmuje zero. Nie ma wystarczających podstaw, aby tak małą poprawę uznać za stabilną. Przedziały oparto na 5000 losowaniach ze zwracaniem całych par. Nie korygowano ich na liczbę porównań."
)
h("Jak powstały wyniki")
p(
    "Współrzędne i stan aktywności pochodzą z archiwum OpenSky projektu, pliku src/sql/opensky_data.db w rewizji 3d169d8. Użyto ostatniego stanu każdego samolotu z minuty od 17.07 UTC 20 listopada 2026 r. Maszyny naziemne przypisano do najbliższego wybranego portu do 10 km. Model zakłada pełny graf. Popyt i ceny wyliczają wzory mastera. To symulacja, bez trenowania ML."
)
p(
    "Badanie czasów objęło dodatkowe 960 wykonań SA i 960 LS, po 16 wariantów na dwóch instancjach i 30 ziaren. Każde powtórzenie SA odtworzyło rekord głównej serii co do grosza. Weryfikacja obejmuje ciągłość, obsługę, powrót do bazy, zysk i granicę DP. Mierzono w Windows, Python 3.14.11, NumPy 2.5.5."
)
h("Gdzie sprawdzić konkretny wynik")
p(
    "Panel docs/Wykresy-SA.html zawiera wybór parametrów i miar. Atlas ruchów pokazuje siedem przykładów na jednej trasie. Do ponownego użycia liczb służą research/sa_grid/summary.csv i context-summary.csv. Pliki raw.csv i context.csv przechowują pojedyncze biegi. Pole cpu_ms mierzy czas procesora, wall_ms czas ścienny."
)
code(
    "Przykład wag dla M50       --sa-weights 1 1 1 1 1 1 6\nTylko window               --sa-weights 0 0 0 0 0 0 1\n10% loop i 90% window      --sa-weights 0 1 0 0 0 0 9"
)
note(
    "Pełne polecenia znajdują się w README.md. Wykresy ani wyniki nie wymagają bieżącego pobierania danych z OpenSky."
)
export()

section = "Atlas-ruchow-SA"
folder = Path("results/sa_grid/wykresy") / section
folder.mkdir(exist_ok=True, parents=True)
doc = setup(section)
series = itertools.count(1)
names = []
doc.add_heading("Atlas siedmiu ruchów w planie lotów", 0)
note(
    "Załącznik do analizy wrażliwości SA. M50 ma wektor wag [1, 1, 1, 1, 1, 1, 6]. Ostatnie wykresy pokazują dodatkowe przekroje czasu planowania i liczby lotnisk. Im mniejsza luka do DP, tym lepszy wynik."
)
p(
    "Najłatwiej rozpoznać ruch po tym, co zostaje po jego wykonaniu. Litery A, B i C oznaczają kolejne lotniska. X to proponowany port pośredni. W przykładach zachowujemy ciągłość planu, wymagany czas obsługi oraz możliwość powrotu do bazy."
)
h("Gdy chcemy zmienić wyłącznie godzinę")
p(
    "Shift próbuje przesunąć jeden odlot, a późniejsze loty mogą wymagać naprawy. Retime szuka najlepszego zestawu godzin dla kilku odcinków naraz. Oba pozostawiają te same porty i kolejność ich odwiedzin."
)
h("Gdy chcemy dodać loty")
p(
    "Loop to dodatkowa wyprawa z powrotem do tego samego portu. Detour prowadzi przez nowy port po drodze do dotychczasowego celu. Loop dodaje dwa odcinki, detour jeden."
)
h("Gdy chcemy skrócić albo zastąpić fragment")
p(
    "Remove wycina ciąg lotów i łączy jego końce, o ile istnieje skrót. Replace zastępuje port przesiadkowy innym, zachowując dwa odcinki. Window ustala, jak najlepiej przebyć fragment w wyznaczonym czasie. Może zmienić porty, godziny i liczbę odcinków."
)
h("Skąd pochodzą ilustracje")
p(
    "Każda z kolejnych siedmiu stron pokazuje inny ruch na tym samym losowym planie 200 × 7 z ziarnem profilu 100060. W każdym przykładzie losowania operatora zaczynają się od ziarna 901. Wybrano pierwszą legalną zmianę spełniającą kryteria czytelności w sa_replay.py. Zostawiono tylko różniący się fragment. Zysk jest podany dla całego planu jako różnica po i przed zmianą."
)
p(
    "Strzałka odpowiada jednemu lotowi. Przykładowo 326–328 oznacza start w slocie 326 i lądowanie w slocie 328, czyli 30 minut lotu. Godzinę można wyznaczyć, dzieląc resztę z dzielenia slotu przez 96 przez cztery. Wpisy dotyczą wspólnego zegara modelu."
)
note(
    "Diagramy pokazują możliwe propozycje przed decyzją SA. Wykresy pod nimi dotyczą osobnych serii z planem profit_time i pełnym budżetem 1200 prób. Duża poprawa w jednym przykładzie nie przesądza o wyniku całej serii."
)
simple_page(
    "shift",
    "Przesunięcie jednego odlotu",
    "A → B   o 08.00      zmienia się w      A → B   o 09.30",
    "Samolot leci tam, gdzie miał lecieć, lecz startuje wcześniej albo później. Losujemy jeden lot i przesunięcie od 1 do 8 slotów, czyli od 15 minut do 2 godzin, w jedną ze stron.",
    "Przesunięcie może przenieść sprzedaż na droższą porę dnia. Start przed gotowością odpada. Przy spóźnieniu repair przesuwa następne odloty, jeżeli zabraknie czasu na obsługę. Wtedy zmienia się zysk również z kolejnych lotów.",
    "Lot EKYT → EGNC przesunął się ze slotu 534 na 540, czyli o 90 minut. Obie godziny mają ten sam mnożnik rynku. Trasa jest inna czasowo, lecz zysk pozostaje identyczny. SA dopuszcza taki remis.",
    "Na 1000 × 30 co czwarta próba jest niewykonalna. W tych 30 biegach sam shift ani razu nie poprawił stanu. Wcześniejszy dobór godzin w profit_time ogranicza przestrzeń prostych ulepszeń.",
)
simple_page(
    "loop",
    "Dodatkowy lot tam i z powrotem",
    "A → B                zmienia się w      A → X → A → B",
    "Samolot przed dalszą podróżą leci do dodatkowego portu i wraca do miejsca, z którego wystartował. Taka pętla dodaje dwa loty. Jest jedynym z siedmiu ruchów, który może utworzyć trasę od zera.",
    "Loop wykorzystuje wolny czas, ale wymaga dwóch połączeń i obsługi. Wstawione odcinki zaczynają się najwcześniej, jak pozwala gotowość. Jeśli pętla opóźnia resztę planu poza horyzont, propozycja jest niewykonalna.",
    "Z EDFH samolot odwiedza EGAB, wraca do EDFH i dopiero potem leci do EBZW. Ostatni z tych lotów zostaje przesunięty z 326 na 354. Dwa nowe przychody z nadwyżką pokrywają spadek zysku dotychczasowego odcinka.",
    "Na 200 × 7 aż 83,7% prób odpada. Na 1000 × 30 ten odsetek spada do 21,3%. Samo dokładanie pętli nie pozwala zastąpić wcześniej wybranego portu lub usunąć zbędnego objazdu.",
)
simple_page(
    "detour",
    "Lot przez dodatkowy port",
    "A → B                zmienia się w      A → X → B",
    "Zamiast lecieć bezpośrednio do celu, samolot odwiedza po drodze inne lotnisko. Dotychczasowy lot zastępujemy dwoma, więc plan wydłuża się o jeden odcinek. Samolot nie musi wracać do A.",
    "Warto szukać objazdu, gdy dwa obsadzone loty pokrywają dodatkowy koszt i postój. Potrzebne są obie krawędzie. Repair wyznacza możliwy czas drugiego lotu oraz sprawdza następne odloty.",
    "Odlot z EDFH w slocie 326 pozostaje. Po lądowaniu w EGAC w slocie 333 samolot czeka osiem slotów na obsługę i startuje do EBZW w 341. Zamiast dotrzeć w 328, dociera w 347.",
    "Na 1000 × 30 średnia liczba popraw na przebieg wynosi 33,1. To najniższa luka spośród czterech pojedynczych ruchów klasycznych na tej instancji. Na jednej dobie mediana nie poprawia startu.",
)
simple_page(
    "remove",
    "Wycięcie fragmentu",
    "A → B → C → D        zmienia się w      A → D",
    "Wybieramy pierwszy i ostatni lot do usunięcia. Jeśli oba końce wyciętego fragmentu są tym samym lotniskiem, cały cykl znika. W przeciwnym razie wstawiamy jeden bezpośredni lot łączący końce.",
    "Ruch może usunąć stratne loty lub zrobić miejsce na późniejszą zmianę. Przy jednym wyciętym locie odtworzenie tego samego odcinka może zwrócić identyczny plan. Kosztowna utrata kilku dobrych lotów rzadko przejdzie przy niskiej temperaturze.",
    "Zamiast podróży przez EBZW samolot dociera do LTBJ bezpośrednio. Uwalnia 43 sloty przed dawnym momentem lądowania. Zysk spada o 38 796,54 zł. Przy temperaturze 10 000 zł szansa przyjęcia takiej straty to około 2,1%.",
    "W dobrym starcie na 1000 × 30 sam remove nie poprawił zysku. Zysk z wolnego czasu mógłby ujawnić się dopiero po wstawieniu innego lotu. Ten wariant nie ma takiej możliwości.",
)
simple_page(
    "retime",
    "Wspólny dobór godzin",
    "A → B → C            te same porty, nowe godziny kilku odlotów",
    "Wybieramy od dwóch do sześciu lotów i zostawiamy porty w pierwotnej kolejności. Program rozdziela dostępny czas oczekiwania między te loty tak, aby łączny zysk fragmentu był największy.",
    "Najlepiej sprawdza się, gdy pory lotów były przypadkowe. Stary układ godzin jest jedną z możliwości, więc sam retime nigdy nie musi pogorszyć wyniku. Nie pomoże, gdy potrzebny jest inny port lub dodatkowy lot.",
    "Pierwszy lot LROP → EDPT przeniesiono z 04.30 na 06.00 drugiego dnia. Włącza się poranny szczyt. Trzeci i czwarty lot ruszają wcześniej. Łączna poprawa wynosi 247 777,33 zł bez zmiany portów.",
    "Na obu głównych sieciach wszystkie próby z profit_time odtworzyły identyczny plan. Przykład powyżej pochodzi ze startu losowego. Różnica pokazuje, dlaczego warto podawać rodzaj startu przy wyniku.",
)
simple_page(
    "replace",
    "Podmiana portu pośredniego",
    "A → B → C            zmienia się w      A → X → C",
    "Wybieramy dwa sąsiednie loty i zmieniamy tylko środkowe lotnisko. Zostają dwa odcinki. Po wylosowaniu nowego portu program wspólnie dobiera obie godziny odlotów.",
    "To sposób na znalezienie lepiej płatnej pary lotów bez wydłużania listy. Nowy port może być gorszy od poprzedniego, dlatego temperatura ma znaczenie. Gdy brakuje połączenia, czasu lub wylosowano ten sam port, próba przepada.",
    "Samolot leci przez EGAB zamiast EBZW. Pierwszy odlot jest o dwa sloty wcześniej, a ostatnie lądowanie następuje w 375 zamiast w 381. Na tej parze plan zyskuje 64 528,85 zł.",
    "Na jednodniowych sieciach 500 i 1000 portów replace uzyskał najniższą medianę wśród ruchów pojedynczych. W krótkim planie wybór jednego dobrego portu może wystarczyć do istotnej zmiany wyniku.",
)
simple_page(
    "window",
    "Przebudowa krótkiej części planu",
    "A → B → C            może stać się      A → X → B → C  lub  A → C",
    "Zamrażamy wszystko przed i po wybranych 2–4 lotach. W środku samolot musi wystartować z tego samego miejsca i dotrzeć do tego samego celu na czas. Może inaczej wybrać porty, godziny i liczbę lotów.",
    "Gdy kilka decyzji zależy od siebie, najlepiej rozważyć je razem. Dopuszczone są stare porty i jeden dodatkowy cel. Dokładne DP wewnątrz tego zbioru może odtworzyć poprzedni plan. Samo window nie proponuje gorszego rozwiązania.",
    "W miejsce trzech lotów wchodzą cztery. Po pierwszym lądowaniu w LROP samolot wraca do LEBB i ponownie odwiedza LROP. Pomija EDPT i kończy w EGSS. Wszystkie loty poza pokazanym fragmentem są niezmienione.",
    "Na 1000 × 30 aż 91,6% prób pozostawiło identyczny plan, a mimo to ten wariant ma najlepszą medianę wśród pojedynczych ruchów. Rzadkie zmiany były wystarczająco wartościowe.",
)
chapter("Co dokładnie obliczają retime i window")
h("Jak wyznaczamy czas dostępny na zmianę")
p(
    "Przed przebudową wyznaczamy gotowość po locie poprzedzającym fragment. Jeżeli fragment jest pierwszy, lewy brzeg to zero. Prawy brzeg to następny odlot pomniejszony o osiem slotów obsługi. Jeśli nie ma dalszych lotów, wystarczy lądowanie do końca horyzontu. Dzięki temu oryginalna końcówka pozostaje wykonalna."
)
h("Retime i replace przy ustalonej kolejności portów")
p(
    "Niech eᵢ będzie najwcześniejszym odlotem i bez dodatkowego czekania. Jeśli po ułożeniu całego fragmentu zostaje S slotów, łączne opóźnienie może rosnąć od 0 do S. Po wykorzystaniu dwóch slotów czekania nie da się ich później odzyskać. Opóźnienia kolejnych lotów są więc niemalejące."
)
code("F(i,d) = max po u od d do S [ zysk(i,eᵢ + u) + F(i+1,u) ]")
p(
    "Dla każdego lotu procedura _fit przegląda opóźnienia od największego do zera. Zapamiętuje najlepszy uzyskany zysk i indeks decyzji. Przy remisie wybiera wcześniejszy termin. Koszt czasowy i pamięć odtwarzania są proporcjonalne do k × (S+1) dla k odcinków. Replace najpierw ustala nowy port, potem stosuje tę samą procedurę."
)
h("Window przy zmiennej trasie")
p(
    "Przy maksymalnie czterech starych lotach istnieje najwyżej pięć różnych portów. Dodajemy jeden wylosowany cel, jeśli jest nowy. W oknie pozostaje najwyżej sześć portów. Wolno czekać, wracać do wcześniej odwiedzonego portu i zakończyć wcześniej w porcie docelowym."
)
code("V(a,t) = max { V(a,t+1),  max po b [ z(a,b,t) + V(b,t+lot+obsługa) ] }")
p(
    "Zysk pobieramy z godziny globalnej. Na granicy czasowej możliwy jest wyłącznie koniec w wyznaczonym porcie. Po ostatnim lądowaniu obsługa jest już uwzględniona w granicy. Dla q portów i W slotów koszt to O(Wq²). Ta dokładność dotyczy tylko rozpatrywanego okna."
)
p(
    "Ponieważ stary fragment należy do zbioru możliwości, najlepszy wynik okna jest co najmniej tak dobry jak dotychczasowy. Wyłączne window jest więc lokalnym przeszukiwaniem z dokładną przebudową. Nie dowodzi skuteczności akceptowania strat w SA."
)

chapter("Dlaczego próba nie zawsze daje nowy plan")
pair(
    "only",
    ops,
    "Odsetek prób niewykonalnych w serii z pojedynczym operatorem.",
    "invalid",
    "%",
    1,
)
pair(
    "only",
    ops,
    "Odsetek prób zwracających dokładnie ten sam harmonogram.",
    "unchanged",
    "%",
    1,
)
p(
    "Pierwszy wykres dotyczy braku legalnego kandydata. Drugi dotyczy legalnej odpowiedzi identycznej z wejściem. Osobną kategorią jest remis, gdy różne plany dają tę samą wartość. SA może przejść do innego planu przy remisie."
)
p(
    "W obu instancjach retime odtwarza start profit_time. Window również często odtwarza plan, ale pozostałe próby wystarczają do wielu zmian. Sam udział niewykonanych lub identycznych propozycji nie wystarcza do oceny użyteczności operatora."
)


def stat(c, op, key):
    return sums(subset(D, case=c, operator=op), key)


chapter("Które ruchy ustanawiają rekordy w M50")
for key, title, caption in [
    (
        "records",
        "Rekordy",
        "Liczba nowych rekordów przypisanych ruchowi, który bezpośrednio poprawił dotychczasowe maksimum.",
    ),
    (
        "accept_worse",
        "Akceptacje strat",
        "Liczba przyjętych pogorszeń według rodzaju ruchu. Powrót do wcześniejszego rekordu nie jest nowym rekordem.",
    ),
]:
    bars(
        ops,
        [
            (size(c), [stat(c, o, key) for o in ops], col)
            for c, col in zip(duo, [blue, green])
        ],
        caption + " Suma z 30 przebiegów M50.",
        unit="",
        k=0,
        name=key,
    )
p(
    "Dla 1000 × 30 window odpowiada bezpośrednio za 2099 z 2258 nowych rekordów i 96,33% całkowitego przyrostu rekordu. Na sieci tygodniowej jest to 727 z 770 oraz 95,73%. Te udziały zależą także od przyznanych wag."
)
p(
    "Window nie przyjęło żadnej straty, bo samo nigdy jej nie proponuje. Pozostałe ruchy mogą zmienić punkt wejścia do kolejnego okna. Przypisanie rekordu ostatniej operacji nie mierzy pełnego wkładu wcześniejszych decyzji."
)
chapter("Czy dodatkowe próby pomagają na każdej sieci")
for d in [1, 7, 30]:
    matrix(
        [str(i) for i in [100, 200, 500, 1000]],
        ["300 prób", "1200 prób", "2400 prób"],
        [
            [V(f"{i}x{d}", "steps", v) for v in [300, 1200, 2400]]
            for i in [100, 200, 500, 1000]
        ],
        "Liczba lotnisk    /    " + ("1 dzień" if d == 1 else str(d) + " dni"),
        "Mediana luki przy stałych wagach M50. Ciemniejsze pole to większa luka w obrębie rysunku.",
        name=f"budzet-{d}d",
    )
p(
    "Dla 1000 × 1 ostatnie podwojenie liczby prób obniża lukę z 6,40% do 6,33%, a dla 1000 × 30 z 6,33% do 5,59%. W dłuższym planie jest więcej miejsc do przebudowy."
)
chapter("Ta sama temperatura na różnych sieciach")
for d in [1, 7, 30]:
    matrix(
        [str(i) for i in [100, 200, 500, 1000]],
        ["500 zł", "10 000 zł", "50 000 zł"],
        [
            [V(f"{i}x{d}", "initial", v) for v in [500, 10000, 50000]]
            for i in [100, 200, 500, 1000]
        ],
        "Liczba lotnisk    /    " + ("1 dzień" if d == 1 else str(d) + " dni"),
        "Temperatura początkowa a mediana luki. M50, końcowe 100 zł, 1200 prób.",
        name=f"temperatura-{d}d",
    )
p(
    "Temperaturę należy odnosić do rozkładu strat proponowanych przez wybrane ruchy. Zwiększenie samej liczby portów nie podpowiada jeszcze, czy należy zwiększyć T₀."
)

chapter("Ile trwa 1200 prób każdego ruchu")
for c in duo:
    paired_methods(
        c,
        ["only." + o for o in ops],
        size(c)
        + ". Mediana czasu ściennego w milisekundach. Każdy pasek obejmuje 30 przebiegów z jedną dodatnią wagą.",
        "wall_ms",
        " ms",
        1,
        ops,
    )
p(
    "W obu metodach startujemy z tym samym planem profit_time. Pomiar obejmuje wybór ruchu, budowę i ocenę propozycji oraz decyzje metody. Pomija przygotowanie rynku i startu. Dla SA ślad kroków jest wyłączony."
)
p(
    "Loop i detour tworzą listy możliwych portów pośrednich. Na dużym grafie rośnie koszt tego przeglądu. Window optymalizuje lokalny zbiór do sześciu portów. Dlatego jego koszt nie rośnie proporcjonalnie do całej liczby kierunków."
)
export()
