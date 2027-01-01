"""Rozdział o kontroli wpływu akceptacji pogorszeń oraz przykład z aplikacji."""

from docx.shared import Inches


def append_classic(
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
    colors,
    canvas,
):
    blue, green, _, gray = colors
    pt, rand = starts[:2]
    focus = (rand, pt)
    labs = ["R · 1", "R · 7", "R · 30", "PT · 1", "PT · 7", "PT · 30"]
    targets = [(c, s) for s in focus for c in cases]
    data = {}
    pairs = {}
    count = proposals = 0
    for c in cases:

        def load(key, c=c):
            return rows("classic/" + c, key)

        series = {}
        for r in load("summary"):
            series[r["stage"], r["start"], r["key"]] = r
            count += int(r["n"])
            proposals += int(r["n"]) * int(r["steps"])
        for r in load("axes"):
            data[c, r["start"], r["factor"], r["value"]] = series[
                r["stage"], r["start"], r["key"]
            ]
        for r in load("pairs"):
            pairs[c, r["start"], r["run"], r["vs"]] = r

    def get(c, s, f, k, m="gap"):
        return float(data[c, s, f, k][m])

    def adv(c, s, k, vs, m="adv_pp"):
        return float(pairs[c, s, k, vs][m])

    def levels(f):
        return [v for c, s, q, v in data if (c, s, q) == (cases[0], pt, f)]

    def heat(labels, fields, fn, title, caption, name, unit="%", digits=2):
        matrix(
            labels,
            labs,
            [[fn(c, s, v) for c, s in targets] for v in fields],
            title,
            caption,
            unit,
            digits,
            300,
            name,
        )

    def key():
        note(
            "R to random, PT to profit_time. Liczby 1, 7 i 30 oznaczają kolejno sieci 200 × 1, 200 × 7 i 1 000 × 30. Ciemniejsze pole wskazuje większą wartość."
        )

    chapter("9    Uruchomienie SA w oknie programu")
    p(
        "Przycisk Wyżarzanie SA otwiera okno wyboru sieci, lotniska i parametrów. Bazę wybieramy z portów danej sieci. W poniższym przykładzie samolot startuje z Warszawy i wraca do EPWA. Siedem wag 1 1 1 1 0 0 0 włącza wyłącznie cztery ruchy klasyczne."
    )
    for image, caption in [
        (
            "dlg",
            "Ustawienia dla 200 lotnisk i 7 dni. Ziarno 60, profit_time, T₀ = 10 000 zł, Tₖ = 100 zł, 10 prób na poziom.",
        ),
        (
            "route",
            "Po naciśnięciu Oblicz trasę SA pojawia się 33-odcinkowy harmonogram. D1 oznacza pierwszy dzień. Mapa bazowa © OpenStreetMap contributors.",
        ),
    ]:
        doc.add_picture("docs/sa-" + image + ".jpg", width=Inches(4.95))
        doc.paragraphs[-1].alignment = 1
        note(caption)
    p(
        "Zysk wzrósł o 117 373,90 zł do 2 863 441,62 zł. DP daje 3 591 394,39 zł. To przykład pojedynczego biegu. Trzy przyjęte straty same w sobie nie wyjaśniają poprawy."
    )

    chapter("10    Czy pomaga samo wyżarzanie?")
    p(
        "W rozdziałach 10–12 wyłączamy window i retime. W głównym teście pomijamy także replace, bo procedura _fit dobiera najlepsze godziny dwóch lotów. Wpływ replace mierzymy oddzielnie. Tym sposobem w podstawowym porównaniu żaden ruch nie rozwiązuje lokalnego zadania DP."
    )
    h("Co zmienia się między metodami")
    p(
        "Cztery ruchy mają po 25% szans. Shift przesuwa odlot, loop dodaje powrót przez pośredni port, detour wstawia przesiadkę, a remove skraca trasę. Niewykonalna próba zużywa budżet. Każda metoda zwraca najlepszy osiągnięty zysk."
    )
    code(
        "SA      jedna propozycja, remisy i losowa akceptacja strat\ncold    jak SA, przy T = 0,00001 zł żadna strata nie przechodzi\nLS1     jedna propozycja, tylko ścisła poprawa\nLS10    wybór najlepszej poprawy z dziesięciu propozycji"
    )
    p(
        "Cold daje najbliższą kontrolę mechanizmu Metropolisa. Używa tych samych losowań dla pogorszeń do pierwszej różnicy decyzji. LS1 odrzuca też remisy i inaczej zużywa liczby losowe. Przy N = 1 200 LS10 podejmuje 120 decyzji, a SA do 1 200. Równa liczba propozycji nie zapewnia równego czasu CPU."
    )
    h("Jak odczytać przewagę")
    code(
        "przewaga [p.p.] = luka porównywanej metody − luka SA\nluka [%] = 100 × (DP − najlepszy zysk) / DP"
    )
    p(
        "Dodatnia różnica oznacza przewagę SA. Wykresy wrażliwości pokazują wyniki strojenia dla ziaren 60–89. Wybór przy stałym N sprawdzamy na ziarnach 910000–910029. Dla random każda para ma identyczny profil. Dla pozostałych startów zmienia się tylko losowanie w trakcie poszukiwań."
    )
    p(
        f"W tej części wykonano {fmt(count + 1620, 0)} uruchomień i {fmt(proposals + 567000, 0)} propozycji, w tym 1 620 biegów sprawdzających krótsze budżety. Dla każdej z 15 kombinacji sieci i startu jest 100 unikalnych ustawień strojenia po 30 powtórzeń. Wspólne konfiguracje weryfikacji liczymy raz."
    )
    note(
        "Zachowano sieci, bazę EPWA i funkcję celu z rozdziału 3. Wylosowanie portu pośredniego w pełnej sieci wykorzystuje indeks zamiast budowania listy. Zgodność zysków z serią czterech ruchów sprawdzają testy. Czas porównujemy wewnątrz tej części."
    )

    def chart_pair(f, title, xlabel, body, metric="adv", log=False):
        chapter(title)
        values = levels(f)
        is_alpha = f == "alpha"
        xs = list(range(len(values))) if is_alpha else [float(v) for v in values]

        def point(c, s, v):
            if metric == "adv":
                ref = (
                    get(c, s, "steps_LS10", v)
                    if f == "steps"
                    else get(c, s, "control", "LS10")
                )
                return ref - get(c, s, f, v)
            return get(c, s, f, v, metric)

        units = {
            "adv": "SA − LS10 (p.p.)",
            "cpu_ms": "Czas CPU (ms)",
            "accepted_worse": "Przyjęte straty",
        }
        for s in focus:
            chart(
                f"{s}. Średnie z 30 par dla każdej sieci.",
                "kl-" + f + "-" + metric + "-" + s,
                xs,
                [
                    (size(c), [point(c, s, v) for v in values], color)
                    for c, color in zip(cases, colors)
                ],
                xlabel,
                units[metric],
                labels=[v.replace(".", ",") for v in values] if is_alpha else None,
                log=log,
            )
        if metric == "adv":
            for s in focus:
                points = [
                    max([(point(c, s, v), v) for v in values], key=lambda q: q[0])
                    for c in cases
                ]
                p(
                    s
                    + " — najlepsza średnia względem LS10 dla 1 / 7 / 30 dni wynosi "
                    + " / ".join(fmt(a) for a, b in points)
                    + " p.p. przy nastawach "
                    + " / ".join(b.replace(".", ",") for a, b in points)
                    + "."
                )
        p(body)
        note(
            "Inne parametry pozostają stałe. Bazowo T₀ = 10 000 zł, Tₖ = 100 zł, 10 prób na poziom, chłodzenie geometryczne do Tₖ i N = 1 200. Punkty powyżej zera wskazują wyższy zysk SA."
            if metric == "adv"
            else "Podano średnie z etapu strojenia. Czas budowy grafu i planu początkowego pozostaje poza pomiarem."
        )

    chart_pair(
        "initial_pln",
        "10.1    Temperatura początkowa",
        "T₀ (zł)",
        "Przy T₀ = 100 zł temperatura jest stała i rzadko wystarcza do przyjęcia dużej straty. Przy T₀ = 1 mln zł początek pozwala na bardzo głębokie pogorszenia. O wyniku decyduje też czas pozostały na odbudowę planu.",
        log=True,
    )
    chart_pair(
        "p0",
        "10.2    Szansa przyjęcia straty na starcie",
        "p₀ dla straty 10 tys. zł (%)",
        "Punkty są innym sposobem określenia T₀. Dla straty 10 000 zł i p₀ = 50% mamy T₀ ≈ 14 427 zł. Ta sama temperatura daje większą szansę przyjęcia mniejszych strat. p₀ nie oznacza odsetka przyjętych ruchów.",
    )
    chart_pair(
        "final_pln",
        "10.3    Temperatura końcowa",
        "Tₖ (zł)",
        "Tₖ = 10 000 zł utrzymuje stałą temperaturę. Obniżenie Tₖ ogranicza akceptację pod koniec i zmienia pośrednie temperatury w całym automatycznym harmonogramie.",
        log=True,
    )
    chart_pair(
        "alpha",
        "10.4    Mnożnik temperatury",
        "α na poziom • kategorie",
        "Auto dobiera α tak, aby w ostatnim poziomie osiągnąć Tₖ. Jawne α = 0,5 szybko dochodzi do dolnej granicy. Przy α = 1 temperatura pozostaje stała. Oś pokazuje kolejne sprawdzone ustawienia w równych odstępach.",
    )
    chart_pair(
        "per_level",
        "10.5    Liczba prób na poziom",
        "L (próby)",
        "Dla L = 1 temperatura zmienia się po każdej propozycji. L = 1 200 daje jeden poziom przy T₀. W pozostałych punktach zmienia się liczba stopni pomiędzy tymi samymi temperaturami.",
        log=True,
    )
    chart_pair(
        "steps",
        "10.6    Kiedy zwiększenie budżetu pomaga SA?",
        "Budżet propozycji N",
        "Każdy punkt porównuje metody przy identycznym N. Wydłużenie biegu zwiększa liczbę poziomów i zmienia automatycznie wyliczone α. Nie są to kolejne odczyty z jednego przebiegu.",
        log=True,
    )
    chart_pair(
        "steps",
        "10.7    Koszt obliczeniowy",
        "Budżet propozycji N",
        "Czas procesora zależy też od liczby lotów, które trzeba sprawdzić przy naprawie trasy. W krótkich przebiegach rozdzielczość zegara CPU może zniekształcać pomiar. Czas rzeczywisty zapisano osobno w wall_ms.",
        "cpu_ms",
        True,
    )
    chart_pair(
        "initial_pln",
        "10.8    Ile strat przyjęto?",
        "T₀ (zł)",
        "Porównaj z rozdziałem 10.1. Wyższa liczba akceptacji nie musi oznaczać wyższej jakości. Gdy plan się skraca lub zapełnia, zmienia się też zbiór wykonalnych propozycji.",
        "accepted_worse",
        True,
    )
    chapter("10.9    Krzywa chłodzenia i wrażliwość")
    key()
    curves = ["geometric", "linear", "reciprocal"]
    heat(
        [
            "Geom. · 10 tys.",
            "Lin. · 10 tys.",
            "Odwr. · 10 tys.",
            "Geom. · 200 tys.",
            "Lin. · 200 tys.",
            "Odwr. · 200 tys.",
        ],
        [(f, v) for f in ("cooling", "hot_curve") for v in curves],
        lambda c, s, t: get(c, s, "control", "LS10") - get(c, s, *t),
        "Przewaga SA nad LS10 (p.p.)",
        "Krzywa przy dwóch temperaturach początkowych. Ujemna liczba oznacza niższy zysk SA.",
        "kl-krzywe",
        "",
    )
    factors = [
        "initial_pln",
        "p0",
        "final_pln",
        "alpha",
        "per_level",
        "cooling",
        "hot_curve",
        "steps",
    ]

    def span(c, s, f):
        g = [get(c, s, f, v) for v in levels(f)]
        return max(g) - min(g)

    heat(
        ["T₀", "p₀", "Tₖ", "α", "Poziom L", "Krzywa", "Krzywa 200 tys.", "Budżet N"],
        factors,
        span,
        "Rozstęp średniej luki (p.p.)",
        "Różnica skrajnych średnich. Zakres badanych wartości wpływa na kolejność czynników.",
        "kl-wrazliwosc",
        "",
    )
    note(
        "Przekroje T₀ i p₀ opisują tę samą decyzję w różnych skalach. Nie sumujemy ich rozstępów. Porównanie krzywych przy 200 tys. zł pokazuje, czy wynik zależy od tempa wygaszania dużych strat."
    )
    chapter("11    Pojedyncze ruchy i zmiany wag")
    key()
    solo = ["shift", "loop", "detour", "remove", "replace"]
    mixes = [
        "four",
        "no_shift",
        "no_loop",
        "no_detour",
        "no_remove",
        "shift50",
        "loop50",
        "detour50",
        "remove50",
        "five",
        "replace50",
    ]
    ml = [
        "Klasyczne",
        "Bez shift",
        "Bez loop",
        "Bez detour",
        "Bez remove",
        "Shift 50%",
        "Loop 50%",
        "Detour 50%",
        "Remove 50%",
        "Z replace",
        "Replace 50%",
    ]

    def mixgain(c, s, v, other="LS10"):
        return get(c, s, "mix_" + other, v) - get(c, s, "mix_SA", v)

    heat(
        solo,
        solo,
        lambda c, s, v: get(c, s, "mix_SA", v),
        "Luka przy jednym ruchu (%)",
        "Tylko jeden ruch ma wagę dodatnią. Punkt startowy określa, co dany ruch może zmienić.",
        "kl-solo",
    )
    heat(
        solo,
        solo,
        mixgain,
        "Przewaga SA nad LS10 (p.p.)",
        "LS10 korzysta z dokładnie tego samego pojedynczego ruchu.",
        "kl-solo-ls",
        "",
    )
    p(
        "Shift zmienia tylko godziny, remove może tylko skracać, loop i detour tylko wydłużają trasę. Jeżeli nie ma miejsca na wstawienie lotu, samo podniesienie temperatury nie utworzy wolnego czasu. Replace zachowuje liczbę odcinków i dobiera godziny przez _fit. Pokazujemy go jako osobny wariant bez window i retime."
    )
    note(
        "Waga dodatnia nie gwarantuje zmiany trasy. Wylosowanie niewykonalnego ruchu nadal zużywa jedną próbę."
    )

    chapter("11.1    Jak ruchy zmieniają przewagę SA?")
    key()
    for other in ("LS10", "cold"):
        if other == "cold":
            chapter("11.2    Wagi a efekt przyjmowania strat")
            key()
        heat(
            ml,
            mixes,
            lambda c, s, v, other=other: mixgain(c, s, v, other),
            "Przewaga SA nad " + other + " (p.p.)",
            "Każda para ma identyczny rozkład ruchów i budżet 1 200 propozycji.",
            "kl-wagi-" + other,
            "",
        )
        if other == "LS10":
            h("Jak zmienić rozkład losowania")
            code(
                "Kolejność    shift  loop  detour  remove  retime  replace  window\nKlasyczne       1     1      1       1       0       0       0\nBez loop        1     0      1       1       0       0       0\nDetour 50%      1     1      3       1       0       0       0\nZ replace       1     1      1       1       0       1       0"
            )
            p(
                "Przy random w sieci jednodniowej przewaga SA jest największa po wyłączeniu detour. To wynik względny. Wyłączenie ruchu może pogorszyć LS10 bardziej niż SA. Dlatego strojenie minimalizuje lukę do DP zamiast maksymalizować różnicę między metodami."
            )
            p(
                "Na długim horyzoncie przy profit_time wszystkie badane mieszanki na tym wykresie dają przewagę LS10. Dla random wyłączenie loop zmniejsza stratę SA. Niezależną próbę pokazują rozdziały 12.2 i 12.3."
            )
    note(
        "Wariant 50% przyznaje połowę losowań wskazanemu ruchowi. Reszta jest rozłożona równomiernie. Dwa ostatnie wiersze z replace są poza doborem nastaw dla czterech klasycznych ruchów."
    )
    h("Co można przypisać temperaturze")
    p(
        "Cold przyjmuje remisy i działa krok po kroku, tak jak SA. Wyłączenie akceptacji strat jest jedyną zmianą reguły decyzji. Dodatnia różnica względem cold wskazuje na korzyść z tej reguły w danym zestawie prób. Po zmianie planu następne propozycje mogą być inne."
    )
    p(
        "Przy random na 200 × 1 wyłączenie detour daje przewagę 6,47 p.p. nad LS10 oraz 2,88 p.p. nad cold. Zatem wynik względem LS10 obejmuje również inne cechy procesu wyboru sąsiada. W dłuższych horyzontach te dwa porównania także mogą prowadzić do różnych wniosków."
    )
    note(
        "Oba wykresy pochodzą ze strojenia przy T₀ = 10 tys. zł. Ocena po dobraniu nastaw korzysta z osobnych ziaren."
    )

    chapter("12    Sprawdzenie na niezależnych ziarnach")
    key()
    p(
        "Dla każdego startu i sieci wybieramy najmniejszą średnią lukę z etapu strojenia przy 1 200 próbach. T oznacza dobór parametrów temperatury przy czterech równych wagach. T + ruchy poszerza zbiór kandydatów o alternatywne wagi i pojedyncze klasyczne ruchy przy domyślnej temperaturze. Nie jest to pełny iloczyn nastaw."
    )
    heat(
        ["Bazowe SA", "T", "T + ruchy", "cold", "LS1", "LS10"],
        ["base", "thermal", "full", "thermal.cold", "thermal.LS1", "thermal.LS10"],
        lambda c, s, v: get(c, s, "check", v),
        "Luka do optimum DP (%)",
        "Kontrole mają cztery równe wagi. Wariant T + ruchy ma własne dopasowane kontrole na kolejnych stronach.",
        "kl-check",
    )
    heat(
        [
            "T vs LS10",
            "T vs LS1",
            "T vs cold",
            "T vs baza",
            "T + ruchy vs LS10",
            "T + ruchy vs cold",
        ],
        [
            ("thermal", "LS10"),
            ("thermal", "LS1"),
            ("thermal", "cold"),
            ("thermal", "base"),
            ("full", "LS10"),
            ("full", "cold"),
        ],
        lambda c, s, v: adv(c, s, *v),
        "Średnia przewaga SA (p.p.)",
        "Przy porównaniu z LS lub cold metody w parze dostają identyczne wagi.",
        "kl-check-pairs",
        "",
    )
    note(
        "Dla każdej różnicy liczymy percentylowy przedział 95% z 5 000 losowań ze zwracaniem 30 par. Przedziały są punktowe, bez korekty na wiele porównań. Niezależność dotyczy ziaren weryfikacji. Nie badano tu nowych danych o popycie."
    )

    def intervals(c, run):
        d, txt, done = canvas(482)
        values = [
            (s, k, *(adv(c, s, run, k, m) for m in ("low_pp", "adv_pp", "high_pp")))
            for s in starts
            for k in ("LS10", "cold")
        ]
        vmin = min(0, min(v[2] for v in values))
        vmax = max(0, max(v[4] for v in values))
        x = lambda v: 260 + 1040 * (v - vmin) / (vmax - vmin or 1)
        txt(
            5,
            28,
            ("T" if run == "thermal" else "T + ruchy") + "  •  przewaga (p.p.)",
            32,
            bold=True,
        )
        for j, (k, col) in enumerate([("LS10", blue), ("cold", green)]):
            txt(665 + j * 350, 30, "SA względem " + k, 28, col, bold=True)
        for j in range(6):
            v = vmin + (vmax - vmin) * j / 5
            txt(x(v), 88, fmt(v, 2), 27, gray, "mm")
            d.line((x(v), 116, x(v), 461), fill="#d3e2e8", width=2)
        d.line((x(0), 114, x(0), 462), fill=gray, width=4)
        for i, (s, k, l, v, u) in enumerate(values):
            y = 143 + 68 * (i // 2) + 24 * (i % 2)
            col = blue if k == "LS10" else green
            if i % 2 == 0:
                txt(5, y + 12, s, 29, bold=True)
            d.line((x(l), y, x(u), y), fill=col, width=5)
            for w in (l, u):
                d.line((x(w), y - 7, x(w), y + 7), fill=col, width=4)
            d.ellipse((x(v) - 8, y - 8, x(v) + 8, y + 8), fill=col)
            txt(1476, y, fmt(v), 24, col, "rm", True)
        done(
            "Średnie i przedziały 95%. Po prawej od zera wygrywa SA. Pasek przecinający zero nie rozstrzyga kierunku przewagi.",
            "kl-przedzial-" + c + run,
        )

    for i, c in enumerate(cases, 1):
        chapter(f"12.{i}    {size(c)}   /   kiedy pomaga temperatura?")
        intervals(c, "thermal")
        if i == 1:
            trace = rows("classic/200x1", "trace")[:61]
            chart(
                "Pierwsze 60 prób dla profit_time, ziarno 910003. Pierwszy udany bieg według numeru ziarna. W tej sieci wybory T oraz T + ruchy są identyczne dla wszystkich startów.",
                "kl-epwa",
                list(range(61)),
                [
                    (label, [int(r[k]) / 100000 for r in trace], col)
                    for label, k, col in [
                        ("Stan SA", "current", blue),
                        ("Rekord SA", "best", green),
                        ("Rekord cold", "cold", gray),
                    ]
                ],
                "Numer próby",
                "Zysk (tys. zł)",
                labels=[str(i) if i % 10 == 0 else "" for i in range(61)],
                marks=False,
                height=460,
            )
        else:
            intervals(c, "full")
        for s in focus:
            q = pairs[c, s, "thermal", "LS10"]
            v = pairs[c, s, "thermal", "cold"]
            p(
                f"{s}. Przy równych wagach T wygrywa z LS10 w {q['wins']} parach, remisuje w {q['ties']} i przegrywa w {q['losses']}. Średnia przewaga nad LS10 wynosi {fmt(q['adv_pp'])} p.p. (95% od {fmt(q['low_pp'])} do {fmt(q['high_pp'])}), a nad cold {fmt(v['adv_pp'])} p.p. (od {fmt(v['low_pp'])} do {fmt(v['high_pp'])})."
            )
        note(
            [
                "W kroku 2 loop obniżył zysk o 10 948,26 zł. Los 0,0705 był mniejszy od szansy akceptacji 0,8911. W kroku 47 detour ustanowił rekord 470 221,13 zł. Cold pozostał na 456 962,86 zł. To ilustracja, a nie dodatkowa próba.",
                "Po wyłączeniu loop dla random luka SA maleje do 40,58%. LS10 z tym samym zestawem wciąż ma średnio o 0,32 p.p. niższą lukę. Przedział obejmuje zero. Sama zmiana wag wpływa na obie metody.",
                "Dla profit_time wybrano sam detour w wariancie T + ruchy. Z tą samą wagą LS10 uzyskał o 3,79 p.p. niższą lukę. Akceptacja strat pogorszyła wynik względem cold o 1,01 p.p.",
            ][i - 1]
        )
    chapter("12.4    Koszt i niezależna weryfikacja")
    key()
    methods = ["thermal", "thermal.cold", "thermal.LS1", "thermal.LS10"]
    for field, title in [("cpu_ms", "Czas procesora"), ("wall_ms", "Czas rzeczywisty")]:
        heat(
            ["SA · T", "cold", "LS1", "LS10"],
            methods,
            lambda c, s, k, field=field: get(c, s, "check", k, field),
            title + " (ms)",
            "Średnia dla 1 200 propozycji przy równych wagach. Osobny pomiar dla każdego biegu.",
            "kl-" + field,
            "",
            1,
        )
    heat(
        ["SA · T", "cold", "LS1", "LS10"],
        methods,
        lambda c, s, k: get(c, s, "check", k, "best") / 100000000,
        "Średni zysk operacyjny (mln zł)",
        "Zyski w złotych podzielone przez milion. Porównuj metody w obrębie jednej kolumny.",
        "kl-zysk",
        "",
        3,
    )
    note(
        "Czas CPU dotyczy procesu. Czas rzeczywisty obejmuje również oczekiwanie na procesor. Część pomiarów wykonywano równolegle. Małe różnice czasów nie są podstawą rankingu. Obliczenia dotyczą wyłącznie przeszukiwania."
    )

    chapter("12.5    Czy przewaga utrzymuje się przy małym budżecie?")
    short = {
        (c, r["start"], int(r["n"]), r["vs"]): float(r["adv_pp"])
        for c in cases
        for r in rows("classic/" + c, "short-pairs")
    }
    key()
    for vs in ("LS10", "cold"):
        heat(
            ["150", "300", "600", "1 200"],
            [150, 300, 600, 1200],
            lambda c, s, n, vs=vs: (
                adv(c, s, "base", vs) if n == 1200 else short[c, s, n, vs]
            ),
            "Bazowe SA względem " + vs + " (p.p.)",
            "Wiersze oznaczają liczbę propozycji. Cztery równe wagi, chłodzenie geometryczne od 10 000 do 100 zł.",
            "kl-short-" + vs,
            "",
        )
    p(
        "Przy random na 1 000 × 30 po 150 i 300 próbach SA pokonało LS10 w każdej z 30 par, średnio o 11,32 i 8,38 p.p. W porównaniu z cold średnie wyniosły −0,33 i +0,10 p.p. Oba przedziały 95% względem cold obejmują zero."
    )
    p(
        "LS10 ma wtedy tylko 15 lub 30 decyzji. SA i cold mogą poprawiać plan po każdej propozycji. Wynik wskazuje na znaczenie częstych aktualizacji. Nie wykazuje korzyści z przyjmowania strat. Przy 600 próbach LS10 już prowadzi o 0,77 p.p. (95% od 0,24 do 1,31)."
    )
    note(
        "To dodatkowy test na ziarnach weryfikacyjnych, motywowany zmianą znaku na wykresie 10.6. Dla N = 1 200 wykorzystano punkt bazowy weryfikacji. Przedziały i liczby zwycięstw są w short-pairs.csv oraz pairs.csv."
    )
    chapter("12.6    Kiedy wybrać SA, a kiedy LS?")
    h("Jeden dzień i losowy plan")
    p(
        "To najwyraźniejszy przypadek korzyści z akceptacji strat wśród dwóch głównych startów. Z temperaturą początkową 200 000 zł i liniowym chłodzeniem luka wyniosła 27,52% wobec 37,53% dla LS10 oraz 37,54% dla cold. SA wygrało z LS10 w 25 na 30 par. Przewaga nad obiema kontrolami wynosiła około 10 p.p. optimum."
    )
    p(
        "Krótki plan można przebudować kilkoma zmianami. Wyjęcie opłacalnego odcinka bywa konieczne, aby zwolnić czas na lepszą kombinację. To możliwe wyjaśnienie. Wnioskowanie o wpływie dopuszczenia strat opiera się na porównaniu z cold, nie na pojedynczym przebiegu."
    )
    h("Jeden dzień i start profit_time")
    p(
        "Przy bazowych 10 000 zł wystąpiło 30 remisów z LS10. Po ustawieniu p₀ = 90% dla straty 10 tys. zł, czyli T₀ około 94 912 zł, pojawiło się siedem wygranych i 23 remisy. Przewaga 0,62 p.p. oznacza średnio 3 484,06 zł. Większość przebiegów nadal kończyła się wynikiem startowym."
    )
    h("Dłuższe horyzonty")
    p(
        "Na 200 × 7 i 1 000 × 30 dla random i profit_time wybrałbym LS10 wśród badanych metod z czterema równymi wagami. Dla random średnia przewaga LS10 nad dostrojonym SA wyniosła 1,44 i 1,82 p.p. Dla profit_time było to 1,12 i 1,35 p.p. W każdym z tych czterech porównań przedział różnicy wyklucza zero."
    )
    p(
        "Przy 1 200 próbach długi plan ma mniej prób na jeden lot. LS10 może uniknąć kosztownej odbudowy po usunięciu fragmentu. Różnicy między sieciami nie da się przypisać tylko liczbie dni, ponieważ w największej sieci zmienia się także liczba lotnisk."
    )
    h("Znaczenie punktu startowego")
    p(
        "Przy profit_cost na 200 × 7 i 1 000 × 30 SA z doborem temperatury pokonało LS10 w każdej z 30 par. Średnie przewagi wyniosły 9,13 i 9,04 p.p. W obu sieciach przewaga nad cold także miała dodatnią dolną granicę przedziału. Takie zwycięstwo dotyczy wspólnego startu. Inny start może dać wyższy końcowy zysk."
    )
    note(
        "Zalecenia dotyczą badanych rozkładów, sieci, modelu cen oraz ustalonego budżetu. Wynik przy 1 200 próbach nie przesądza o rankingu przy równym czasie zegarowym."
    )
    chapter("12.7    Wybór ustawień i wnioski")

    def describe(c, s):
        r = data[c, s, "check", "thermal"]
        t = data[c, s, "check", "full"]
        cool = {"geometric": "geom.", "linear": "lin.", "reciprocal": "odwr."}[
            r["cooling"]
        ]
        return f"{s:12} {float(r['t0']):8.0f} {float(r['tk']):6.0f} {r['level']:>5} {cool:6} {r['alpha'] or 'auto':5} {t['mix']}"

    for c in cases:
        h(size(c))
        code(
            "Start              T₀     Tₖ     L Krzywa α     T + ruchy\n"
            + "\n".join(describe(c, s) for s in starts)
        )
    p(
        "Pierwsze kolumny dotyczą T przy czterech równych wagach i 1 200 próbach. Jeżeli ostatnia kolumna wskazuje four, T + ruchy ma te same parametry. Przy innym wpisie użyto bazowego harmonogramu 10 000 → 100 zł, L = 10. Symbol no_ wyłącza operator, a 50 daje mu połowę wagi."
    )

    def labels(vs):
        names = [
            s + " (" + size(c) + ")"
            for c, s in targets
            if adv(c, s, "thermal", vs, "low_pp") > 0
        ]
        return ", ".join(names) if names else "brak takich przypadków"

    p(
        "Dla dwóch głównych startów dolna granica przedziału 95% dla T jest dodatnia względem LS10 w następujących przypadkach — "
        + labels("LS10")
        + ". W porównaniu z cold — "
        + labels("cold")
        + "."
    )
    note(
        "Dokładne nastawy T₀ dla osi p₀, wagi i wyniki wszystkich startów są w research/classic/<sieć>/summary.csv. Połącz z axes.csv według stage, start i key. W parach z pairs.csv dodatnie adv_pp przemawia za SA."
    )
