[English version](../../en/specification/scope.md)

# Smart Boiler for Versatile Thermostat — zakres

Status: aktualny.

Ogólny zakres wtyczki, obowiązujący dla każdej instalacji. Zasady pracy i sprawdzone fakty:
`CLAUDE.md`. Plan rozwoju: `docs/pl/development/plan.md`. „Decyzja n” i „odpowiedź X” dotyczą
decyzji użytkownika z 2026-09-26/27 i odpowiedzi z 2026-09-27 w `docs/en/development/plans/plan-0.2.2.md`;
S-n i P-n dotyczą problemów z `docs/en/development/reviews/review-2026-09-26.md`. „(tymczasowe)”
oznacza wartość lub regułę będącą własnym wyborem wtyczki: nie pochodzi z opublikowanego
źródła ani z danych samego kotła i jest sprawdzana ponownie na danych prawdziwych kotłów.

## 1. Czym jest

**Natywna wtyczka Versatile Thermostat (VT), która optymalizuje pracę kotła centralnego ogrzewania**
— na gaz, olej, prąd lub inne paliwo; dowolny kocioł, z którym może rozmawiać Home Assistant (§5 „Kotły”;
pompy ciepła wykluczone): mniej i dłuższe palenia, więcej kondensacji tam, gdzie kocioł kondensuje, mniej
paliwa na stopniodzień — przy tym samym komforcie w pokojach i bez psucia modeli pokojów w algorytmach stref.
To, co wtyczka potrafi, zależy od tego, co może zapisać łączność z kotłem (§5): temperaturę wody albo
tylko włączanie i wyłączanie; dane o kondensacji i gazie wymagają kondensacyjnego kotła gazowego
i sygnałów dla nich.

Jej przewaga nad samym kotłem: wie z VT, czego naprawdę potrzebują pokoje.

**Czym nie jest:** regulatorem pokojów (pokoje należą do VT i jego algorytmów stref), sterowaniem zaworami
(jeden wąski wyjątek, domyślnie wyłączony: §9),
sterownikiem pompy ciepła (wykluczona) ani niczym, co wysyła dane na zewnątrz. Asystent AI, którego
użytkownik ustawi w Home Assistancie, może czytać dane wtyczki przez jej narzędzia tylko do odczytu
(§7, „We wszystkich etapach”) i wysyła to, co przeczyta, do wybranego przez użytkownika dostawcy AI.

## 2. Dlaczego wtyczka

- Funkcja centralnego kotła w VT umie tylko włączać i wyłączać.
- Autor VT odmówił sterowania temperaturą wody w kotle (zgłoszenia #660, #451) i kieruje nowe funkcje
  do wtyczek (#2010).
- W ekosystemie VT nie ma wtyczki do kotła ani do OpenTherm (sprawdzone 2026-09-24).
  `vtherm_pellet_stove` (2026-09-22) steruje centralnym piecem na pelet — to wzór, jak wtyczka
  steruje źródłem ciepła.

## 3. Zasady

1. **Natywna** — instalacja z HACS i config flow; użytkownik nie potrzebuje automatyzacji, skryptów, blueprintów,
   pomocników ani YAML (testowy HA może ich używać).
2. **Uniwersalna** — kotły, obiegi, strefy i algorytmy stref opisują profile, odpowiedzi kreatora
   i wykryte możliwości, nigdy stałe wartości. Brak możliwości wyłącza funkcję z widocznym powodem.
   Encje, które pokazują dane wtyczki, tworzy wtyczka; encje, których potrzebuje — wejścia
   i cele zapisu — wskazuje użytkownik w config flow. Większość instalacji podaje tylko część wejść:
   każda funkcja działa z tym, co ma, a brak danych nigdy sam nie wyłącza grzania
   (reguła braku danych, §7). Wymienione wyjątki są w zasadzie 12. Jeden z nich nie ma limitu czasu
   i jest wyborem samego użytkownika, domyślnie wyłączonym: przy włączonym limicie otwartych
   zaworów zawór, którego nie da się odczytać, liczy się jako zamknięty, a to może zablokować
   grzanie na tak długo, jak długo trwa (zasada 12, wyjątek 8).
3. **Centralna woda, lokalne zawory** — każdy obieg ma jedną temperaturę wody i własną krzywą; wtyczka ustala ją
   centralnie (tryb nastawy zasilania), zostawia ją własnej regulacji kotła (tryb podobny do termostatu, później)
   albo zasila obieg, który ma własny sterownik; obieg za zaworem mieszającym dostaje własną wodę,
   a jego zawór prowadzi wtyczka (I28). Strefy dławią przepływ swoimi zaworami; informacja płynie od kotła
   do stref. Kocioł włączany i wyłączany przekaźnikiem (klasa 3) dostaje tylko włączanie i wyłączanie grzania:
   temperatura jego wody zostaje po stronie kotła.
4. **Nie psuć innych modeli** — mów algorytmom stref, kiedy kocioł nie daje ciepła (jeden czujnik
   „nie daje ciepła”, który użytkownik wybiera w SmartPI 1.0 albo używa w automatyzacji); nigdy nie
   wstrzymuj ani nie zmieniaj ich nauki (I12.9, decyzja użytkownika z 2026-11-25). VT, który pyta
   wtyczki o swój kocioł (od wersji 14), też się dowiaduje, gdy wtyczka wstrzymuje grzanie, więc
   jego Auto-TPI nie uczy się z cykli bez ciepła (W61, §7).
5. **Bezpieczna** — stałe zabezpieczenia z zasady 11 działają zawsze; limity ustawia użytkownik,
   z ostrożnymi wartościami domyślnymi.
6. **Lokalna** — nic nie jest wysyłane na zewnątrz.
7. **Angielski z tłumaczeniami HA** — nic widocznego dla użytkownika nie jest wpisane na sztywno.
8. **Domyślnie podpowiedzi** — automatyczne zmiany tylko w paśmie strojenia.
9. **Pogoda liczona raz** — krzywa grzewcza jest kanałem pogody; sygnały ze stref tylko ją korygują.
   Algorytm strefy z własnym składnikiem temperatury zewnętrznej (`tpi_coef_ext` w TPI, `u_ff1` w SmartPI)
   liczy pogodę drugi raz; dokumentacja mówi, jak go ustawić obok wtyczki. Składnik TPI jest ustawieniem;
   SmartPI 0.4.0 uczy się własnego składnika temperatury zewnętrznej (`u_ff1`), którego nie da się ustawić,
   i dokumentacja o tym mówi (S-50).
10. **Dwa rodzaje użytkowników** — zwykły użytkownik dostaje działające ustawienia domyślne, mało pytań i proste
    ustalenia; zaawansowany dostaje każdy parametr, diagnostykę i możliwość nadpisania. Poziom zmienia to,
    co widać, nigdy to, jak wtyczka się zachowuje. Przy przejściu z zaawansowanego na prosty
    użytkownik wybiera, czy przywrócić ustawienia zaawansowane do wartości domyślnych, czy zostawić je ukryte;
    zostawione ustawienia nadal działają, a prosty widok pokazuje, że niektóre ustawienia zaawansowane
    różnią się od domyślnych.
11. **Użytkownik decyduje, mając informacje** — wybory dotyczące sterowania należą do użytkownika: droga zapisu,
    sposób oddania sterowania, tryb sterowania (nastawa zasilania, włącz/wyłącz, a później tryb podobny do termostatu),
    limity, krzywa, granice spalin; kiedy grzać, decyduje VT
    (zasada 12), z wyjątkiem temperatury na zewnątrz: odcięcie zewnętrzne (W33) też jest wyborem
    użytkownika, **domyślnie włączonym** przy 20 °C z pasmem 1 K — opcja, która jest
    włączona od początku, z jednorazowym powiadomieniem po aktualizacji, bo wyłączenie przy
    ciepłej pogodzie to to, co sterowniki producentów robią fabrycznie. Drugą jest przełącznik
    „Nie respektuj limitów poniżej 7 °C” każdego pokoju (W67), **na początku włączony dla każdego
    pokoju**: działa tylko tam, gdzie wybrany jest limit otwartych zaworów, i tylko przepuszcza
    wezwanie, które VT albo Zone Boiler Demand już wysyła. Limit otwartych zaworów
    (W61), najkrótsza przerwa po grzaniu (W4) i ostatnie zawory trzymane otwarte dla pompy (W9) też
    są wyborem użytkownika, **domyślnie wyłączonym** (zasada 12, wyjątki od 8 do 10).
    Każdy wybór ma ostrożną wartość domyślną i opis tego, co robi i czym grozi — w config flow
    i w dokumentacji.
    Stałe zabezpieczenia, nie opcje, przy każdym zapisie (nastawa zasilania, włączanie i wyłączanie c.o.,
    wartości trybu podobnego do termostatu wysyłane do kotła, przekaźnik): żadnego zapisu bez
    świeżych danych wejściowych — sterowanie temperaturą wody wymaga znanych sygnałów płomienia i zasilania,
    a łącznością przekaźnika jest sam przekaźnik; wartości w twardych granicach, z wyjątkiem „wyłączone”
    i wartości oddania, które mają własne kontrole (§7) — wartość oddania nadal mieści się w maksimum obiegu
    i w najwyższej temperaturze wody (S-21); nic nie jest zapisywane do pamięci trwałej kotła — sterowanie zapisuje
    tylko do celów, których wartości wygasają albo które urządzenie trzyma (§7); nic nie jest
    zapisywane do ciepłej wody — „grzej wodę teraz” tylko prosi automatyzację użytkownika (I22), a
    jedyny zapis, jaki został, to jednorazowe przywrócenie przy pierwszym starcie zadanej, którą
    usunięte wbudowane „grzej teraz” zostawiło podniesioną (§7); strażnik tempa zapisu przed pętlą
    wymykającą się spod kontroli (powtórzony zapis czeka najwyżej jeden krok sterowania); odczyt zwrotny każdego
    zapisu albo wartość oznaczona jako niepotwierdzona, gdy nic niezależnego od wtyczki jej nie zgłasza — własny
    zgłaszany stan przekaźnika potwierdza przekaźnik, ale nie to, że kocioł grzeje; wartość zmienioną z zewnątrz
    oceniają cztery klasy — zgubione polecenie jest wysyłane ponownie, wartość ignorowana od początku nie jest już
    wysyłana, obcięcie jest akceptowane, a inny sterownik jest nadpisany raz, po czym wtyczka ustępuje z pełnym
    bezpiecznym oddaniem sterowania — nigdy walka (§7); oddanie sterowania przy każdym wyjściu w bezpiecznej kolejności
    (jeden wyjątek: zapis ustawień, gdy sterowanie grzeje przez nastawę, która sama wygasa, §7),
    ze zdjętymi wszystkimi nadpisaniami, nigdy niewstrzymywane przez strażnika i ponawiane do potwierdzenia —
    z wyjątkiem celu, który inny sterownik przejmuje po oddaniu: ten liczy się jako oddany, oraz
    oddania zaworu mieszającego, które się nie udało, gdy wtyczka już tym zaworem nie steruje: o
    nim mówi jedno zgłoszenie i nie ponawia się go (§7); sterowanie tylko ze znanym oddaniem
    i, przy
    sterowaniu nastawą, ze źródłem potwierdzonej nastawy; przy awarii czujnika zewnętrznego
    bezpieczna nastawa awaryjna, nigdy brak ciepła, albo w trybie podobnym do termostatu
    wyczyszczone jego wartości, żeby własne sterowanie kotła działało dalej; bit włączenia c.w.u.
    zostawiony taki, jaki był. Wartości limitów są opcjami; same zabezpieczenia nie są i żadne z
    nich nie decyduje, czy grzać (zasada 12). Limit otwartych zaworów i najkrótsza przerwa wstrzymują
    grzanie, ale to opcje, które włącza użytkownik, a nie zabezpieczenia tego rodzaju. Przekaźnik, który nie zgłasza własnego stanu, jest
    sterowany ślepymi powtórzeniami i pokazany jako „sterowany bez potwierdzenia”; świeżość dotyczy
    wtedy wejść decyzji — stref i temperatury zewnętrznej.
12. **VT decyduje, czy grzać** — centralny kocioł VT, z własnymi progami i opóźnieniem włączenia,
    przełącza pomocnika, za którym idzie wtyczka (I12): grzanie włącza się i wyłącza tak, jak
    decyduje VT — włącza od razu, wyłącza, gdy „wyłącz” VT trwa przez czas przytrzymania, bo VT
    na chwilę gaśnie na przełomie swoich cykli (I12.23, I17.1; jego długość z danych instalacji,
    I26.2) — a gdy wtyczka grzeje, kiedy VT zaczyna odliczać opóźnienie włączenia, dopiero po tym
    odliczaniu (I23: opóźnienie pozwala wolnym zaworom otworzyć się przed startem kotła; gdy kocioł
    grzeje, czekanie nic nie daje); oba przytrzymania, gdy płomień jest znany, tylko wtedy, gdy
    palnik się pali (I26.1), a pracująca ciepła woda kończy je lub im zapobiega, płomień znany
    czy nie; gdy płomień nie jest znany — nie wskazano sygnału płomienia, sygnał
    jest niedostępny albo nieświeży ponad swój limit wieku — oba działają według czasu:
    przytrzymanie „wyłącz” VT przez obowiązujący czas przytrzymania (domyślnie 120 s),
    a przytrzymanie przez opóźnienie włączenia VT przez opóźnienie VT + 30 s, najwyżej 630 s
    (formularz VT przyjmuje 0–600 s). Tylko ścieżka przekaźnika idzie wtedy dalej, gdy płomień nie
    jest znany (na ścieżce wody żaden zapis nie następuje), więc kocioł, który stanął na własnym
    termostacie, może się tam zapalić ponownie w trakcie przytrzymania; wtyczka decyduje tylko o
    tym, jak ciepła
    jest woda — krzywa, limity i rampa. Poza tymi przytrzymaniami i wyjątkami wymienionymi niżej nic, co
    wtyczka liczy lub odmierza, nie wstrzymuje ani nie utrzymuje grzania wbrew VT: stary kocioł z wysoką minimalną mocą sam często się włącza i wyłącza,
    a jego blokowanie zostawiłoby dom zimny. Częste starty to informacja — alarm z progiem i diagnoza.
    (Decyzja użytkownika z 2026-09-25.) Wymienione wyjątki, każdy ze swoim powodem (§7; decyzje
    użytkownika z 2026-09-26/27, szósty z 2026-12-18, od ósmego do dziesiątego z 2027-01-01):
    1. Okres rozpoznania, najwyżej 10 min po starcie Home Assistanta lub przeładowaniu VT: żadnej nowej
       decyzji, ostatnie polecenie zostaje. Powód: strefy zgłaszają się jedna po drugiej. Dwie rzeczy
       i tak wyłączają zachowane „grzej”: własna usterka kotła (wyjątek 4) i, gdy jest włączony,
       limit otwartych zaworów (wyjątek 8).
    2. Okres karencji: strefa, która staje się nieznana, zachowuje swoją ostatnią odpowiedź przez 10 min. Powód:
       przeładowanie jednej strefy nie powinno ani uruchamiać, ani zatrzymywać kotła.
    3. Brak grzania, gdy każda strefa jest nieznana albo decyzja VT jest nieznana (pomocnik ani
       włączony, ani wyłączony), po okresie karencji, i nie ma działającego termostatu (§7) — chyba
       że prosi obieg prowadzony przez inną automatykę (wyjątek 7). Powód: nic nie może poprosić
       o ciepło (decyzja 3).
    4. Zwykłe „wyłączone”, gdy kocioł zgłasza usterkę, która go zatrzymuje (znane „włączone” trzymane 5 min,
       tymczasowe). Powód: wtyczka idzie za własną logiką kotła.
    5. Utrata łączności z kotłem: od pierwszego kroku żadnego zapisu bez świeżych danych, potem oddanie sterowania
       po 5 min — przy bramce samodzielnej grzanie się zatrzymuje — albo, dla przekaźnika, alarm i brak oddania (decyzja
       z 2026-09-25; §5 klasa 3). W międzyczasie `CS` bramki samodzielnej wygasa w ciągu około minuty, więc
       kocioł zatrzymuje się i startuje ponownie, gdy dane wrócą (dodatkowy start), a trzymane polecenie
       zostaje do 5 min, o cokolwiek prosi VT.
    6. Odcięcie zewnętrzne (W33): powyżej temperatury na zewnątrz (domyślnie 20 °C, 10–30 °C;
       powrót przy progu pomniejszonym o pasmo 0,5–3 K, domyślnie 1 K) centralne ogrzewanie jest
       wstrzymane, cokolwiek woła VT, także wezwania przeciwmrozowe; ciepła woda i obieg
       prowadzony przez inną automatykę nie są ruszane. Powód: wybór użytkownika, jak
       wyłączenie przy ciepłej pogodzie u producentów, by oszczędzać paliwo w łagodne dni. Porównuje
       skuteczną temperaturę zewnętrzną krzywej. Zabezpieczenie przed zepsutym czujnikiem
       zostaje: po godzinie krzywej bez bieżącego odczytu albo po 6 godzinach źródła, które nic nie
       raportuje, odcięcie puszcza, a grzanie idzie za VT — zepsuty czujnik nigdy nie zostawia
       domu w chłodzie. Zapisana wartość, której nie da się użyć, wyłącza odcięcie, ze
       zgłoszeniem naprawy.
    7. Obieg prowadzony przez inną automatykę, który prosi o ciepło: grzeje, cokolwiek decyduje
       VT, także gdy decyzja VT jest nieznana, o ile nie ma działającego termostatu (przy nim
       kocioł jest oddany termostatowi, wyjątek 3; I8, decyzja F3). Powód: może zasilać
       zasobnik. Nigdy wbrew własnej usterce kotła, nigdy w miejsce okresu rozpoznania (wyjątek
       1: żadnej nowej decyzji), nigdy w najkrótszej przerwie (wyjątek 9) i mimo odcięcia
       zewnętrznego (wyjątek 6). Przy włączonym limicie
       otwartych zaworów (wyjątek 8) czeka na zawory pokoi, chyba że użytkownik zaznaczył, że ten
       obieg ma własną drogę dla wody.
    8. Limit otwartych zaworów (W61), **wybór użytkownika, na początku bez blokady**: „Start dopiero przy
       otwartych zaworach” daje dwie odpowiedzi: „Nie, tylko alarm”, ustawioną na początku, i „Tak,
       blokada i alarm”, czyli ten limit. Otwarcia zaworów w pokojach są sumowane w procentach; włączony przekaźnik
       liczy się jako 100, gdy jego siłownik miał czas się otworzyć. Grzanie rusza dopiero, gdy suma
       osiągnie jedną liczbę (domyślnie 50 %), a staje, gdy przez ustawiony czas czekania jest
       poniżej drugiej, niższej (domyślnie 25 %), albo przez 3 minuty, gdy każdy zawór jest odczytany
       i zamknięty. Gdy limit wstrzymuje, wezwanie VT, także
       przeciwmrozowe, poza pokojem blisko zamarzania, który zdejmuje limit (niżej), nie daje ciepła i nie dostaje go żaden inny obieg. Dalej działają tylko ciepła
       woda i obieg z własną drogą dla wody (wyjątek 7). Powód: kocioł, który pali na prawie zamknięte
       zawory, dostaje za mało wody, przegrzewa się, staje i startuje wciąż od nowa. Limit nie
       zastępuje obejścia i nie obiecuje najmniejszego przepływu, którego wymaga producent kotła.
       Cena: pokój, który woła sam, a otwiera się za mało, nie dostaje ciepła, poza zamarzaniem (niżej). Limit
       puszcza sam, gdy zawory są dość otwarte. Mówi o nim czujnik binarny „Grzanie wstrzymane”,
       z powodem; po godzinie, gdy pokojowi brakuje 1 K lub więcej, także zgłoszenie.

       **Zablokowanie grzania** to jego najostrzejsza część. Zawór, którego nie da się odczytać, od
       razu liczy się jako zamknięty: może być zamknięty, a wtyczka nie zgaduje. Gdy pokój prosi
       o ciepło, jego zaworu nie da się odczytać albo nigdy nie mówi on o swoim otwarciu, a inne
       zawory nie są dość otwarte, grzanie jest zablokowane **bez limitu czasu**, poza pokojem blisko zamarzania, który zdejmuje limit
       (niżej). Dom może się wtedy wychłodzić, a rury zamarznąć. Tak zdecydował właściciel: kto chce, by kocioł
       nigdy nie pracował na zamknięte zawory, włącza limit, a wszyscy inni zostawiają go
       wyłączonego. Po 2 minutach mówi o tym alarm „Grzanie zablokowane: nie da się odczytać zaworu”,
       ze zgłoszeniem naprawy na poziomie błędu, które wymienia pokoje i zawory, a gdy któryś pokój
       jest bliski zamarznięcia, mówi to osobnymi słowami. Zablokowanie kończy się samo, gdy zawór znów da
       się odczytać, a suma wystarcza, gdy inne zawory są dość otwarte albo gdy żaden taki pokój już
       nie prosi. Wtyczka nigdy nie puszcza sama dlatego, że minął jakiś czas: wyjście należy do
       użytkownika, to przycisk w tym zgłoszeniu, który ustawia opcję z powrotem na „Nie, tylko
       alarm”. Limit zostaje potem wyłączony, dopóki użytkownik nie wybierze znowu „Tak, blokada
       i alarm”. Zapisane liczby, których nie da się użyć, wyłączają
       limit, ze zgłoszeniem naprawy.

       **Pokoje za małe na samodzielne grzanie** (W66): użytkownik może oznaczyć pokoje, na początku żaden
       nie jest oznaczony. Dla limitu oznaczony pokój liczy się tylko razem z innymi, więc kocioł nie
       grzeje dla niego samego. Powód: włączony przekaźnik liczy się jako 100, więc bez oznaczenia jedna
       łazienka na przekaźniku sama uruchamia kocioł. Cena: taki pokój czeka, w łagodne dni godzinami,
       a gdy inne pokoje są wyłączone, nie dostaje ciepła. Obie listy są w zakładce „Pokoje i limity” (niżej).

       **Blisko zamarzania** (W67), **wybór użytkownika dla każdego pokoju, na początku włączony dla
       każdego**: pokój, który jest poniżej 7 °C, aż wróci do 9 °C, prosi o ciepło, a jego własny zawór
       nie jest na pewno zamknięty, zdejmuje limity: żadne oznaczenie się nie liczy, a ani wstrzymanie przez limit,
       ani blokada nie wstrzymują grzania. VT albo Zone Boiler Demand nadal muszą wołać: wtyczka nie chroni
       przed zamarznięciem. Powód: oznaczenie i limit chronią kocioł, a zimny pokój nie jest ich sprawą;
       właściciel, 2027-01-01. Cena: kocioł może się przegrzewać i często startować przy zaworze otwartym
       tylko na kilka procent, a alarm braku przepływu przychodzi tylko, gdy każdy zawór jest na 5 % lub
       mniej, więc między tym a około 22 % nic nie ostrzega. Pokoje stale zimne albo na ochronie przed
       mrozem zdejmowałyby limity przez całą zimę: użytkownik je odznacza.
    9. Najkrótsza przerwa po grzaniu (W4), **wybór użytkownika, domyślnie wyłączona**: „Najkrótsza
       przerwa po grzaniu”, 3 do 10 minut, 5 po włączeniu. Liczy się od kroku, w którym wtyczka
       wyłącza grzanie, z jakiegokolwiek powodu — „wyłącz” VT, limit, odcięcie zewnętrzne,
       „Stopped”, usterka kotła, obieg, który przestaje prosić — a nie od zgaśnięcia płomienia;
       oddanie sterowania nie jest zatrzymaniem. Dopóki trwa, nic nie rusza: żaden pokój, żadne
       wezwanie przeciwmrozowe, żaden obieg, także zaznaczony i zasobnik. Nigdy nie zatrzymuje
       palenia, a ciepła woda, którą kocioł grzeje sam, nie jest ruszana; przerwa liczy się dalej
       pod nią. Powód: kocioł, który startuje raz po razie w ciągu minut, w domu z przekaźnikami
       albo ogrzewaniem podłogowym. Większość kotłów czeka sama po paleniu (producenci: od 2,5 do
       5 minut fabrycznie): najpierw tam. Cena: pokoje czekają dłużej, także w mróz; zasobnik do 10
       minut; klimakonwektory stygną w parę minut. Nie zastępuje limitu otwartych zaworów ani
       odwrotnie, i nie obiecuje żadnej liczby zaoszczędzonych startów: nie zmierzono jej dla
       żadnego domu. Trwa po restarcie, tylko w swojej reszcie. Czujnik binarny „Grzanie
       wstrzymane” to mówi, z powodem. Zapisana wartość, której nie da się użyć, wyłącza przerwę,
       ze zgłoszeniem naprawy, a sterowanie działa.
    10. Wołają już tylko trzymane zawory (W9), **tylko przy wyborze użytkownika** „Trzymaj ostatnie
        zawory otwarte do zatrzymania pompy”, domyślnie wyłączonym: gdy wtyczka trzyma zawór otwarty
        dla pompy, każdy pokój jest znany i żaden inny nie woła, wezwanie VT liczy się jako jego
        „wyłącz”, ze zwykłym przytrzymaniem tego „wyłącz” od tej chwili. Powód: VT nadal liczy
        trzymany zawór jako otwarty i kazałby kotłowi palić dla pokoju, który nie chce już ciepła.
        Sam trzymany pokój nigdy nie woła. Obieg prowadzony przez inną automatykę, który prosi, nadal
        grzeje. Trwa to tyle, co trzymanie i zamykanie po nim, które liczy się najwyżej 10 minut:
        zaworem, który się do tego czasu nie zamknie, zajmuje się alarm, a grzanie nie jest przez niego
        wstrzymywane. W okresie rozpoznania nic z tego nie działa. Czujnik binarny
        „Grzanie wstrzymane” to mówi, z powodem.

    Ochrona przed mrozem i opóźnienie włączenia też były wyjątkami do I12; teraz oba należą do VT:
    preset ochrony przed mrozem albo tryb centralny VT sprawia, że zimny pokój woła, a kocioł
    centralny VT odczekuje własne opóźnienie, zanim włączy pomocnika (I12.8, I12.10). Takie wezwanie
    przeciwmrozowe nie ma własnej drogi obok wyjątków 6 i 8.

    Oddanie sterowania, którego wymagają reguły — inny sterownik, błąd wewnętrzny, własny monitor wtyczki
    niedziałający przez 5 min, kocioł ignorujący „wyłączenie grzania” od początku sesji,
    wyjście — nie jest decyzją o tym, czy grzać: oddaje kocioł jego własnemu sterowaniu albo termostatowi, a przy bramce
    samodzielnej zatrzymuje grzanie (§5). Przeciwdziałanie częstym startom, później, ma być rozstrzygnięte
    w świetle tej zasady (decyzja 13).
13. **Ograniczona nauka** — każda wartość, którą wtyczka sama dostosowuje lub której się uczy, teraz i w późniejszych
    wydaniach, podlega stałym regułom, które nie są opcjami: (1) twarde pasmo wokół jej punktu wyjścia
    (wpis użytkownika albo wartość domyślna), którego nigdy nie opuszcza; (2) ograniczone tempo zmian, na godzinę
    i na dobę; (3) zmienia się tylko wtedy, gdy spełnione są wszystkie inne kryteria — komfort w każdej strefie,
    żadna strefa nie jest przegrzana, cykle kotła nie stają się częstsze, każdy limit jest dotrzymany — i cofa się,
    gdy któreś z nich się pogarsza; (4) celem jest pasmo „wystarczająco dobrze”, nie optimum: nauka w nim
    się zatrzymuje; (5) zamraża się w nietypowych warunkach — c.w.u., luki w danych, oddanie sterowania,
    skrajna pogoda (temperatura zewnętrzna poniżej projektowej temperatury zewnętrznej albo zmieniająca się
    szybciej niż 2 K na godzinę; tymczasowe); (6) na brzegu pasma informuje zamiast naciskać dalej —
    punkt wyjścia jest prawdopodobnie zły; (7) każda wyuczona wartość jest widoczna i można ją zresetować;
    wartości sesji są resetowane przy oddaniu sterowania i na końcu sesji; wyuczone
    właściwości kotła (najniższa temperatura wody, gdy tryb „zastosuj” nauczy się jej, później) są zachowywane
    i resetowane, gdy użytkownik je zresetuje albo gdy zmieni się wejście, na którym się opierają; własny
    wpis użytkownika nigdy nie jest resetowany (decyzja 2, S-58). Doprowadzanie jednej wielkości do ideału może
    zepsuć inną: ogrzać jeden pokój, przegrzać resztę. (Decyzja użytkownika z 2026-09-25.) Wartości reguł —
    pasmo, tempa, warunki zamrożenia — są stałe; jedyne opcje to to, czy funkcja nauki działa (wyłączone /
    podpowiedzi / zastosuj) oraz pasmo strojenia z zasady 8 (Niskie / Średnie / Wysokie / Własne)
    (tymczasowe). Każda wartość pokazuje swoje źródło — domyślna dla klasy kotła, wpis użytkownika,
    zmierzona, wyuczona; wpis użytkownika zawsze wygrywa ze zmierzonymi i wyuczonymi wartościami,
    a „zastosuj” (później) porusza się tylko w paśmie
    wokół niego (S-58). Pod sterowaniem istnieje jedna wyuczona wartość, z własnymi, węższymi
    regułami: przytrzymanie „wyłącz” VT (I12.23, I26.2) — pasmo 0–180 s od domyślnych 120 s,
    najwyżej 30 s na dobę, liczone na nowo każdego dnia z ostatnich 7 dni; jest pokazane ze swoim
    źródłem w stanie sterowania (`vt_off_hold_s`, `vt_off_hold_source`), bez resetu i bez
    przełącznika (decyzja właściciela z 2026-12-21).

14. **Pokoje się nagrzewają, a kocioł staje** — celem są pokoje w nastawach i kocioł, który wtedy
    staje do następnego wezwania. Obie skrajności są złe: palenie na minimum przez całą dobę, bo
    pokoje nigdy się nie nagrzewają, i częste starty — około 30 na godzinę; kilka startów na godzinę
    jest w porządku (decyzja właściciela, 2026-11-29). Kocioł, który długo pracuje, gdy pokoje
    wołają na zmianę, jest w porządku; te same pokoje wołające godzinami bez przerwy — nie, i
    wtyczka to mówi („Pokoje wciąż wołają”: pokój woła 6 h, a kocioł ani razu nie ma postoju, te
    same pokoje przez cały ten czas poniżej nastaw o 0,5 K lub więcej — więcej niż zwykłe wahanie
    regulatora pokoju — albo przy pełnym zapotrzebowaniu w VT; źródła w tabeli stałych wartości).
    „Wołanie” nie oznacza tu nigdy „otwartego zaworu”: pokój, który regulator PI trzyma w nastawie,
    otwiera zawór przez część czasu. Czy kocioł staje, gdy pokoje są ciepłe, decyduje kocioł
    centralny VT (zasada 12): VT liczy zawór trzymany częściowo otwarty jako aktywne urządzenie,
    więc przy progu jednego urządzenia kocioł prawie nie staje — wtyczka pokazuje, ile czasu minęło
    od ostatniego zatrzymania kotła (postój: nic nie prosi o ciepło dłużej niż jeden okres
    regulacji pokoi, I20.1; płomień zgaszony przy trwającym wezwaniu to taktowanie kotła, nigdy
    zatrzymanie) oraz jaką część ostatniej doby któryś pokój był aktywny, a VT wołał kocioł.
    Progów i licznika VT nie ma w `vtherm_api`, a
    wtyczka nigdy ich nie czyta: strona Smart Boiler pokazuje dwie encje progów VT wybrane w
    ustawieniach i pozwala administratorowi je zmienić przez własne `number.set_value` Home
    Assistanta (I14.12, uwaga 30 właściciela). Przy włączonym limicie otwartych zaworów kocioł staje
    też wtedy, gdy zawory są prawie zamknięte, cokolwiek mówi VT (zasada 12, wyjątek 8); przy
    włączonej najkrótszej przerwie nie startuje znowu, zanim przerwa minie (wyjątek 9).

## 4. Poziomy użytkowników

| Obszar | Zwykły użytkownik | Zaawansowany użytkownik |
|---|---|---|
| Kreator | najpierw sposób podłączenia kotła (z niego wynika klasa kotła), tryb sterowania (bez wartości domyślnej), źródło ciepła i typ kotła z jego technologią — kondensacyjny, niskotemperaturowy albo standardowy (decyzja właściciela z 2026-11-30; wcześniej kondensacja tak albo nie) — i priorytetem c.w.u. (I6, `docs/en/development/plans/plan-i6-connection-setup.md`); przy pełnym sterowaniu lub sterowaniu włącz/wyłącz także pozycje sterowania w konfiguracji — urządzenie sterujące, temperatura wody z kotła, zachowanie sterowania, reakcje alarmów, każda jako jeden formularz pokazywany tam, gdzie ma zastosowanie (I8 H); nachylenie i przesunięcie krzywej zmienia się na stronie Smart Boiler, zaczynając od wartości domyślnej (I14.12) —, sterowanie nadal wyłączone (decyzja 11 z I6; włączane potem w „Trybie sterowania”, I11); pozycja „Interfejs kotła” — tematy MQTT, bramka tam, gdzie skonfigurowano więcej niż jedną, topologia bramki i to, co jest podłączone do zacisków termostatu bramki (decyzja 1), wskaźnik restartu, tylko to, czego używa połączenie i tryb (I8 D2) —; odczyty zwrotne wśród sygnałów kotła (I8 D3); obiegi — każdy jako osobna pozycja menu, z nazwą, do czterech, usuwany zaznaczeniem pola; przy jednym obiegu każdy pokój oznaczony w VT jest w nim, a jego formularz pyta tylko, które pokoje mają ogrzewanie podłogowe albo konwektory; przy kilku każdy obieg ma listę pokoi, które zasila, a spośród nich tych z ogrzewaniem podłogowym i konwektorami, a dla pokoju, który zasila tylko w części — urządzeniami tego pokoju — pokój w dwóch obiegach należy do każdego przez swoje urządzenia (I8 F1, F2, F4; I8.8c; I12.11) —, temperatura zewnętrzna przy najsilniejszym mrozie (punkt krzywej, gdy jest krzywa; w innym razie z obciążeniem projektowym, I8 E3) i limity ciśnienia wody z instrukcji kotła; na drogach zapisu przez encję i przez przekaźnik pole wyboru „kocioł ma własny sterownik pokojowy” (odpowiedzi F, M); na drodze przez przekaźnik własne ustawienia przekaźnika i pole wyboru „to jest osobny styk przekaźnika, a nie ustawienie zapisane w pamięci kotła” (odpowiedź G); w ESPHome pole wyboru „bezpieczne wartości startowe i krótki `reboot_timeout` API” (decyzja 3 z I6) | każde pole profilu, wartości zmierzone, obciążenie budynku z własnych obliczeń |
| Ocena | diagnoza kotła: w porządku, warto się przyjrzeć albo za mało danych, każdy powód prostymi słowami (I15.3) | wszystkie metryki, na zakres temperatury zewnętrznej, surowe dane cykli |
| Sterowanie | domyślnie wyłączone; po włączeniu sterowanie działa automatycznie w wybranym trybie; zmiany krzywej: podpowiedzi (domyślnie) albo automatycznie w ustawionym paśmie (Niskie / Średnie / Wysokie) | pasmo własne, nadpisania pojedynczych parametrów, ręczna edycja wyuczonych wartości, reset do profilu |
| Alarmy | rozsądne reakcje domyślne | progi dla każdego alarmu; reakcja tylko tam, gdzie pozwala na nią decyzja 7 (§7) |
| Przerwy, które kocioł robi sam | **Nie daje ciepła** jest w nich wyłączony, jak dotąd | przełącznik **Licz przerwy, które kocioł robi sam** (**Ogrzewanie**, domyślnie wyłączony), pokazany, gdy sterowanie jest ustawione, wskazane są płomień i **Pompa pracuje**, a ciepła woda jest wiadomo wyłączona; z nim powód `boiler_pause` i atrybut `boiler_pauses` |
| Diagnostyka | ukryta | parametry modelu, pewność, powody odrzucenia próbek |
| Limit otwartych zaworów | **Start dopiero przy otwartych zaworach** w **Trybie sterowania**, wybór: **Nie, tylko alarm** (na początku) albo **Tak, blokada i alarm**; przy drugim pokazuje swoje liczby, każdą z wartością na początek; widoczny tylko tam, gdzie VT pyta wtyczki o swój kocioł (od VT 14) | to samo |
| Najkrótsza przerwa po grzaniu | ukryta | **Najkrótsza przerwa po grzaniu** w **Trybie sterowania**, domyślnie wyłączona, z **Długość przerwy** (3 do 10 minut, 5 po włączeniu); widoczna tam, gdzie VT pyta wtyczki o swój kocioł (od VT 14) albo gdzie jedna jest zapisana |
| Ostatnie zawory trzymane otwarte dla pompy | ukryte, ale widoczne, gdy opcja jest włączona | **Trzymaj ostatnie zawory otwarte do zatrzymania pompy** w **Trybie sterowania**, domyślnie wyłączone; oferowane tylko tam, gdzie może działać: VT 14 lub nowszy, niezaznaczone obejście ani sprzęgło hydrauliczne i pokój z zaworem, który VT reguluje w procentach |
| Strona „Smart Boiler” i karty | strona w menu bocznym (domyślnie włączona, ukrywa ją ustawienie) i pięć kart — stan, schemat, krzywa, ostatnie 24 h, modulacja palnika; widzi je każdy, zmienia coś tylko administrator, po potwierdzeniu, przez sprawdzenia samych ustawień (I10, decyzje użytkownika z 2026-11-18) | to samo; rampę i odstęp decyzji zmienia się ze strony tylko na poziomie zaawansowanym (I14.12) |
| Nauka | sterowanie używa jednej wyuczonej wartości, przytrzymania „wyłącz” VT (zasada 13); późniejsza nauka włączana w bezpiecznych granicach | wstrzymanie i wznowienie, pasmo strojenia (zasada 13), okna nauki |

Przejście z zaawansowanego na proste oferuje „przywróć ustawienia zaawansowane do wartości domyślnych” (domyślnie
niezaznaczone). Nigdy nie rusza wyuczonych wartości; mają one własny przycisk „przywróć domyślne
wartości profilu”.

Profile kotłów — z „zresetuj do profilu” i „przywróć domyślne wartości profilu” — pojawią się później;
do tego czasu wartości domyślne daje klasa kotła.

## 5. Sprzęt, obiegi i algorytmy stref

### Kotły — każdy kocioł, który komunikuje się z HA

To, co wtyczka może zrobić, zależy od tego, co integracja potrafi zapisać:

| Klasa | Przykłady | Zakres | Od wydania |
|---|---|---|---|
| 1. Nastawa zasilania | OpenTherm (OTGW, DIYLess, ESPHome), EMS-ESP, część rozwiązań z ebusd | pełny | 0.2 |
| 2. Tylko parametry krzywej | BSB-LAN, ViCare | tylko podpowiedzi (S-56) | później |
| 3. Włącz/wyłącz | przekaźnik na zaciskach termostatu pokojowego kotła albo encja termostatu kotła przełączana między grzaniem a wyłączeniem | włączanie i wyłączanie grzania tak, jak decyduje kocioł centralny VT, z zabezpieczeniami wtyczki | 0.2.2 |
| 4. Tylko odczyt | dowolny | monitor | 0.2 (zbudowany jako 0.1) |

- Odczyt działa z każdą integracją: użytkownik przypisuje każdy sygnał do encji w kreatorze
  konfiguracji; możliwości wynikają z wypełnionych pól.
- Tryb sterowania, jeden naraz, do wyboru przez użytkownika: **nastawa zasilania** (od 0.2) —
  wtyczka ustala temperaturę wody ze swojej krzywej i zapisuje nastawę; **włącz/wyłącz** (od 0.2.2,
  przekaźnik); **jak termostat** (później) — wtyczka włącza i wyłącza grzanie zgodnie z decyzją
  VT i wysyła do kotła temperaturę pokojową i nastawę, albo ich różnicę, dla
  strefy, która prosi o ciepło i której brakuje go najbardziej, a o temperaturze wody decyduje
  własna regulacja kotła; w tym trybie wtyczka nie zmienia ani krzywej, ani temperatury wody.
  Potrzebuje urządzenia, które przyjmuje te wartości (OpenTherm ID 24 / 16 przez wbudowaną obsługę
  albo encje wskazane przez użytkownika) oraz kotła, który z nich korzysta (§5, „Tryb jak
  termostat”).
- Zapis (od 0.2), w tej kolejności: (1) zapisywalna encja wskazana przez użytkownika — z dowolnej
  integracji, także encja stworzona przez użytkownika; (2) wbudowana obsługa urządzeń bez takiej
  encji — najpierw OTGW, przez `opentherm_gw` albo przez firmware bramki po MQTT; (3) od 0.2.2
  przekaźnik dla kotła włącz/wyłącz (klasa 3); (4) w przeciwnym razie tylko monitorowanie, z
  pokazaną przyczyną.
- **Połączenie** (I6, `docs/en/development/plans/plan-i6-connection-setup.md` decyzje 1–5;
  tymczasowe): pierwszy panel konfiguracji pyta, jak kocioł jest podłączony, a odpowiedź ustala
  klasę kotła (co połączenie potrafi), oferowane ścieżki zapisu, oferowane typy zapisu i sposoby
  oddania sterowania, to, czy wymagany jest włącznik grzania, oraz podpowiadane encje; sekcja
  sterowania, która nie pasuje do połączenia, albo topologia inna niż „wirtualna” przy ESPHome lub
  EMS-ESP, jest zablokowana.

  | Połączenie | Ścieżka zapisu | Typy zapisu | Oddanie sterowania | Włącznik grzania | Klasa |
  |---|---|---|---|---|---|
  | OpenTherm Gateway (integracja) | `opentherm_gw` | stałe (`CS` wygasający, `CH=` trzymany) | bezpieczne oddanie sterowania | wbudowany | nastawa zasilania |
  | Firmware OTGW po MQTT | `otgw_mqtt` | jak wyżej | jak wyżej | wbudowany | nastawa zasilania |
  | ESPHome OpenTherm | encja, wirtualna | trzymany, trzymany (oferowane) | wartość (oferowane) | wymagany | nastawa zasilania |
  | EMS-ESP | encja, wirtualna | nastawa wygasająca (oferowane) | limit czasu urządzenia, 1 min (oferowane) | niepotrzebny: „wyłączone” to jego nastawa 0 | nastawa zasilania |
  | Przekaźnik | przekaźnik | — | jego stan spoczynku | — | włącz/wyłącz |
  | Inna zapisywalna encja, np. moduł Wi-Fi kotła albo integracja producenta | encja | deklaruje użytkownik | wybiera użytkownik | wymagany | nastawa zasilania |
  | Inna integracja, tylko odczyt | brak | — | — | — | tylko odczyt |

  - ESPHome: ESP zachowuje ostatnią nastawę i włączenie CH do swojego restartu (jego API
    `reboot_timeout`, domyślnie 15 min), po czym wraca do skonfigurowanych wartości startowych;
    sterowanie wymaga zaznaczenia przez użytkownika, że te wartości są bezpieczne, a limit czasu
    krótki (bez tego jest blokada). Przewodnik użytkownika podaje przykładową konfigurację, z
    `force_update: true` na czujnikach; czujnik liczbowy, który w pierwszych sześciu godzinach
    działania nigdy nie powtarza niezmienionej wartości, jest wskazany w zgłoszeniu naprawy.
  - EMS-ESP: „wyłączone” to nastawa 0, czyli jego własne, opisane w dokumentacji „Force Heating
    Off”, zapisywane co 30 s jako wartość wygasająca — decyzja 11 z
    `docs/en/development/plans/plan-0.2.2.md` uchylona tylko dla EMS-ESP (użytkownik, 2026-10-08),
    i tylko przy nastawie zadeklarowanej jako wygasająca, tak aby zatrzymany Home Assistant
    zostawiał kocioł na jego własnym sterowaniu w ciągu około minuty. Wartość 0, którą kocioł od
    początku ignoruje, blokuje sterowanie i oddaje sterowanie, tak jak robi to odpowiedź O dla
    włącznika grzania. Nie wiadomo, co robi pompa przy 0; teksty o tym mówią.
  - Usługa w chmurze (użytkownik, 2026-11-22): cel zapisu, którego integracja podaje w manifeście
    `cloud_polling` albo `cloud_push`, jest odrzucany w formularzach i blokuje sterowanie, przy
    każdym połączeniu; nadal można go monitorować. Bez internetu nie ma oddania kotła, a liczba
    wywołań jest ograniczona (darmowy plan Viessmanna: 1450 na dobę, z czego odpytywanie przez
    Home Assistant zajmuje 1440). Pomocnika albo mostu MQTT przed chmurą nie widać.
  - Wpis utworzony przed I6 nie ma tych odpowiedzi i działa jak dawniej: bez nowej blokady; opcje
    pokazują panele, wstępnie wypełnione z zapisanej ścieżki zapisu tam, gdzie ta wskazuje
    połączenie.
  - Moduł Wi-Fi kotła albo integracja producenta (T11 szablonów urządzeń, decyzja właściciela z
    2026-12-05) nie jest już osobnym wyborem: od innej zapisywalnej encji różnił się tylko
    domyślną klasą. Wpis, który go wybrał, zachowuje go i działa jak dawniej: tylko odczyt, chyba
    że wybrano pełne sterowanie; pierwszy panel pokazuje go jako inną zapisywalną encję.
- **Źródło ciepła i typ kotła** (I6, decyzje 7 i 8): gaz (ziemny lub LPG), olej, prąd albo inne —
  pellet i biomasa później — decydują o tym, które pola, sygnały i alarmy mają zastosowanie (kocioł
  elektryczny nie ma płomienia, spalin, kondensacji ani gazu: jego sygnał płomienia oznacza „grzanie
  włączone”; olej nie ma licznika gazu). Typ kotła ma standardowe nazwy — jednofunkcyjny z
  zasobnikiem c.w.u. lub bez, combi, combi z wbudowanym zasobnikiem — potem kondensacyjny (tylko
  gaz i olej) i, dla każdego kotła, który grzeje c.w.u., czy c.w.u. ma priorytet (domyślnie), czy
  nie; bez priorytetu c.w.u. ani nie włącza „nie daje ciepła”, ani nie oznacza ciepła jako
  niedostępnego dla stref.
- Sterowanie włącza się tylko ze znanym sposobem oddania sterowania, wybranym przez użytkownika: dla
  wbudowanego OTGW jest to bezpieczne oddanie sterowania opisane niżej; dla wskazanej encji —
  wartość, zadeklarowana wraz ze skutkiem (własne sterowanie urządzenia wraca albo grzanie się
  zatrzymuje) i zakończona dopiero po odczycie zwrotnym, własny limit czasu urządzenia, albo
  przełącznik z zadeklarowanym typem zapisu (typ zapisywany na stałe nie jest używany, P-40); dla
  przekaźnika — jego stan spoczynku. Tryb tylko monitorowania nie jest sposobem oddania sterowania
  (S-59). Do czego prowadzi oddanie sterowania, zależy od topologii.
- **Bezpieczne oddanie sterowania** (decyzja użytkownika z 2026-09-26/27), w tej kolejności, jedna
  część po drugiej od razu, każda próbowana bez względu na to, co robią pozostałe, bez czekania na
  odczyt zwrotny i bez czekania, aż woda ostygnie (tymczasowe): (1) woda na ustawioną najniższą
  temperaturę wody; (2) grzanie włączone tam, gdzie kocioł wraca do termostatu albo do własnego
  sterowania — na bramce zawsze `CH=1`, które zdejmuje tylko własne `CH=0` wtyczki (w pracy
  samodzielnej `CS=0` nadal zatrzymuje grzanie); włącznik grzania na ścieżce encji nie jest
  włączany tam, gdzie zadeklarowanym skutkiem jest „grzanie się zatrzymuje” (S-27); (3) zwolnienie
  — `CS=0` na bramce, wartość oddania sterowania, wyłączony przełącznik sterowania zewnętrznego albo
  limit czasu. Przekaźnik zamiast tego przechodzi do stanu spoczynku. Ta sama kolejność obowiązuje,
  gdy wtyczka ustępuje innemu sterownikowi (§7, odpowiedź H): oddawany jest każdy cel, nawet ten,
  który trzyma inny sterownik, a każda część jest zapisywana raz.
  - Jedno wyjście tego nie robi: zapis ustawień, gdy sterowanie grzeje przez nastawę, która sama
    wygasa w ciągu minuty — bramka OpenTherm, której nastawa jest zapisywana jako wygasająca,
    a zwolnieniem jest oddanie sterowania (samodzielna, z niczym na zaciskach termostatu, albo
    z termostatem OpenTherm), albo wybrana encja (także EMS-ESP) z wygasającą nastawą,
    limitem czasu jako oddaniem sterowania, bez przełącznika grzania albo z wygasającym, i z
    limitem czasu jednej minuty — a zapisane ustawienia zostawiają sterowanie włączone, na tej samej
    ścieżce zapisu i tym samym połączeniu (§7). Nowe uruchomienie przejmuje sterowanie w czasie
    wygasania; jeśli tego nie zrobi, własne sterowanie kotła wraca w czasie wygasania (przy
    samodzielnej bramce grzanie się zatrzymuje). `CH=` bramki nigdy nie wygasa.
  - Tam, gdzie cel jest zadeklarowany jako trzymany (urządzenie zachowuje ostatnią otrzymaną
    wartość: ESPHome, DIYLess i podobne; nie `selflowtemp` w EMS-ESP, które wygasa w ciągu około
    minuty), a zwolnienie nie jest potwierdzone, kocioł zostaje na najniższej temperaturze wody:
    alarm włącza się od razu, a zwolnienie jest ponawiane co minutę, aż zostanie potwierdzone.
  - Cel, który po oddaniu sterowania przejmuje inny sterownik, liczy się jako oddany, bez
    ponawiania: nastawa — gdy stała, obca wartość utrzymuje się przez 2 ponowienia (3, gdy nie
    wiadomo, czy pracuje c.w.u.; nic nie jest oceniane w czasie poboru c.w.u. ani przez 2 min po
    nim), liczone dopiero wtedy, gdy zapis oddania sterowania wykonany przez wtyczkę do tego celu
    dotarł w tej zaległości, i nie wtedy, gdy ślad awarii jego urządzenia albo restartu, widziany od tego zapisu,
    mówi, że urządzenie ją straciło (trzymany master, który restartuje się podczas oddania
    sterowania, wraca ze swoją własną wartością startową: F7 z J4); cel dwuwartościowy (włącznik
    grzania, przełącznik sterowania zewnętrznego, przekaźnik po oddaniu innym niż ustąpienie,
    tymczasowe) — gdy jego stan z oddania sterowania został raz odczytany, a potem zmienił się
    bez śladu awarii. Wcześniej cel pozostaje zaległy i jest ponawiany. To zmienia „ponawiane co
    minutę, aż zostanie potwierdzone” tylko w tym przypadku.
  - Tam, gdzie wartość oddania sterowania dla celu trzymanego jest zadeklarowana jako „własne
    sterowanie urządzenia wraca” (albo przejmuje własny regulator pokojowy kotła), wartość inna
    niż zapisana jest oczekiwanym wynikiem, a nie innym sterownikiem (ustalenie F27 z J4,
    2026-11-30): zwolnienie widać jak przy celu wygasającym — wartość oddania sterowania albo
    wartość odległa o ponad 0,5 K zarówno od ostatniej wartości wtyczki, jak i od właśnie
    zapisanej najniższej temperatury wody, zgłoszona po poleceniu — albo po takiej wartości
    utrzymanej bez zmian przez 2 ponowienia (3, gdy nie wiadomo, czy pracuje c.w.u.; ta sama
    przerwa na c.w.u.). Jedno i drugie liczy się dopiero wtedy, gdy zapis
    oddania sterowania dotarł w tej zaległości i od tej pory nie było śladu awarii ani restartu
    (F7). Dla takiego celu nie powstaje `hand_back_taken_by_other`; urządzenie, które wciąż ma
    najniższą temperaturę wody albo wartość wtyczki, jest ponawiane jak wyżej.
  - Brakujący albo `unavailable` cel oznacza, że oddanie sterowania się nie udało: Home Assistant
    odrzuca takie wywołanie bez błędu. Cel `unknown` jest zapisywany i liczy się dopiero po
    odczycie zwrotnym (S-28). Encja z `assumed_state` albo bez raportu niezależnego od wtyczki jest
    „niepotwierdzona” i tak to pokazuje (S-09).
  - Oddanie sterowania przez limit czasu uznaje się za zwolnione, gdy odczyt zwrotny wróci w
    granice 0.5 K od poziomu wyjściowego sesji, albo gdy jest dalej niż 0.5 K zarówno od ostatniej
    wartości wtyczki, jak i od właśnie zapisanej najniższej temperatury wody (urządzenie, którego
    własna wartość się porusza). Formularz pyta o limit czasu urządzenia przy tej metodzie;
    sprawdzenie liczy od ostatniego zapisu, a `hand_back_failed` pojawia się 3 min po tym limicie
    czasu bez zwolnienia. Nie zapisuje ponowień, a do tego czasu cel pozostaje zaległy i jest
    pokazywany (S-20; decyzja 5 z `docs/en/development/plans/plan-0.2.3.md`; tymczasowe).
  - Wartość oddania sterowania jest zwolniona tylko z najniższej temperatury wody: maksimum obiegu i
    najwyższa temperatura wody nadal obowiązują (S-21). „Wyłączone” jest odrzucane w granicach 0.5
    K od wartości oddania sterowania zadeklarowanej jako „własne sterowanie urządzenia wraca”
    (S-49). Po oddaniu sterowania jedynym maksimum jest własne maksimum kotła albo termostatu
    ściennego: niemieszana pętla ogrzewania podłogowego zostaje przy nim, jak mówią teksty o
    przekaźniku.
  - Zaległe oddanie sterowania można rozliczyć ręcznie: jego zgłoszenie naprawy pojawia się od
    razu dla jednostki bez encji sterowania albo gdy nie dało się odczytać opcji, które przejęły
    kocioł; w pozostałych przypadkach dopiero po nieudanym oddaniu, a na stałe, gdy wpis jest
    wyładowywany z zaległością (w ciągu minuty od startu zgłoszenie pozostawione przez ostatnie
    zatrzymanie zostaje bez zmian). Użytkownik potwierdza, że kocioł znów działa na własnym
    sterowaniu; wtyczka zapomina wtedy zaległość i przestaje ponawiać (S-45).
  - Usunięcie wpisu: Home Assistant nie daje prawa weta. Wtyczka robi ostatnią próbę, a jeśli się
    nie uda, wystawia trwałe zgłoszenie naprawy (S-54).
- Klasa 2: tylko podpowiedzi; wtyczka nie zapisuje parametrów krzywej, bo są trwałe (S-56).
- Klasa 3 — przekaźnik (od 0.2.2, tak jak działa centralny kocioł VT; decyzja 13): bez czasomierzy
  przeciw krótkim cyklom i bez limitu liczby startów, których centralny kocioł VT też nie ma. Limit
  otwartych zaworów (§7, domyślnie wyłączony) działa tu tak jak na ścieżce wody, ze swoimi dwoma
  czasami: otwierania siłownika w pokoju i czekania przed zatrzymaniem. Tak samo najkrótsza
  przerwa po grzaniu (§7, domyślnie wyłączona): przekaźnik w niej zostaje wyłączony.
  - Ścieżka zapisu „przekaźnik” to przełącznik albo encja termostatu kotła przełączana między
    grzaniem a wyłączeniem; `input_boolean` jest odrzucany, bo niczego nie potwierdza. Części
    dotyczące temperatury wody (krzywa, limity, rampa) nie mają zastosowania i są ukryte.
  - Wtyczka nie może odczytać własnych ustawień przekaźnika, więc formularz pyta o nie jako o
    deklarację użytkownika (wartości domyślne tymczasowe): zaznaczenie „to jest osobny styk
    przekaźnika, a nie ustawienie zapisane w pamięci kotła”, bez którego sterowanie nie startuje, z
    blokadą podającą przyczynę (odpowiedź G); jego stan po zaniku zasilania (wyłączony / włączony /
    ostatni / nie wiem; domyślnie „nie wiem”, traktowane jako „może być włączony”); jego własny
    czasomierz wyłączenia (brak / jego długość, 10–120 min — krótszy jest odrzucany, a zapisany
    krótszy jest odczytywany jako „nie wiem”, z ostrzeżeniem w logu (decyzja użytkownika z
    2026-10-03) / nie wiem; domyślnie „nie wiem”, traktowane jako „może go mieć”); czy raportuje
    swój stan (tak / nie / nie wiem; domyślnie „nie wiem”, traktowane jako „nie” — encja z
    `assumed_state` zawsze liczy się jako „nie”); odstęp powtarzania, 10–300 s, domyślnie 300 s.
  - Płomień i zasilanie są opcjonalne dla całego wpisu; sterowanie temperaturą wody dostaje
    blokadę tam, gdzie brakuje któregoś z nich.
  - Łącznością jest przekaźnik: dostępny i, tam gdzie raportuje, w poleconym stanie. Przekaźnik poza
    zasięgiem po 5 min wywołuje alarm „przekaźnik nieosiągalny” i zgłoszenie naprawy, a po powrocie
    dostaje polecenie ponownie; w międzyczasie nie próbuje się oddania sterowania, bo nie mogłoby
    dotrzeć. Dla przekaźników to odstępstwo od zasady „utrata łączności oddaje sterowanie”
    (2026-09-25).
  - Jego własny zgłoszony stan potwierdza przekaźnik, a nie to, że kocioł grzeje — wyjątek od
    zasady „odczyt zwrotny z zapisywanej encji niczego nie potwierdza”. Encja z `assumed_state`
    niczego nie potwierdza. Stan jest sprawdzany co 5 min (tymczasowe), a polecenie wysyłane
    ponownie tylko przy niezgodności; przekaźnik, który nie raportuje stanu, dostaje ślepe
    powtórzenia — swoje polecenie, włączenie albo wyłączenie, co odstęp powtarzania — i jest
    pokazany jako „sterowany bez potwierdzenia”; ten, który raportuje stan i może mieć czasomierz
    wyłączenia, ma „włączony” odnawiane, a „wyłączony” nigdy nie powtarzane. Przy
    zadeklarowanej długości czasomierza „włączony” jest odnawiany co min(czasomierz ÷ 2, odstęp powtarzania), a wyłączenie w ciągu 60 s od
    całkowitej wielokrotności czasomierza, najwyżej 3×, liczone od „włączony”, które rozpoczęło
    okres włączenia, albo od ostatniego odnowienia, jest upływem czasomierza: odpowiada się na nie
    „włączony” i nie liczy się go; każde inne wyłączenie to zmiana widziana na przekaźniku, według
    odpowiedzi C i N poniżej (decyzja 6 z `docs/en/development/plans/plan-0.2.3.md`).
    Przy „nie wiem” wyłączenie co najmniej jeden odstęp powtarzania po „włączony”, które rozpoczęło
    okres włączenia, też jest odpowiadane „włączony”, ale liczone jako restart, którego przekaźnik
    nie zgłosił (odpowiedź N): czwarty w ciągu 24 h sprawia, że wtyczka ustępuje (tymczasowe;
    Z4-02). Wyłączenia powtarzające się w tym samym czasie od początku okresu włączenia, 9 min lub
    więcej (10 min, z dopuszczeniem pomiaru krótszego najwyżej o minutę) — w granicach 60 s albo
    całkowita wielokrotność do 3× — to własny czasomierz przekaźnika: odpowiada się na nie, nie
    liczy się ich już, a zgłoszenie z ostrzeżeniem prosi użytkownika o zadeklarowanie go; krótsze
    regularne wyłączenia nigdy nie są brane za niego, bo każde ponownie uruchamiałoby kocioł: liczą
    się do odpowiedzi N, czwarte w ciągu 24 h sprawia, że wtyczka ustępuje (raz stan spoczynku,
    zatrzaśnięte), a zgłoszenie naprawy zatrzasku na poziomie błędu mówi, że przekaźnik wyłączał się
    sam mniej więcej co N min, i każe ustawić jego czasomierz na co najmniej 30 min albo go wyłączyć
    (decyzja użytkownika z 2026-10-03); okres włączenia liczy się od „włączony”, który go
    rozpoczął — wtyczki albo późniejszego własnego przełączenia przekaźnika z wyłączonego na
    włączony, jak pokazał Home Assistant; powrót ze stanu „niedostępny” albo „nieznany” nie jest
    takim przełączeniem i go nie przesuwa (tymczasowe; Z4R-02, Z4R2-01). Po rozpoznaniu własny
    czasomierz przekaźnika jest odnawiany jak zadeklarowany, „włączony” co min(jego długość ÷ 2,
    odstęp powtarzania); jego długość i porównane z nią wyłączenia z danego dnia są zapisywane razem
    z przekaźnikiem, więc ani restart, ani zapis opcji, ani utrata łączności nie powodują ich
    zapomnienia, a wyłączenie w takim wieku okresu włączenia, który wtyczka widziała od początku,
    nigdy nie liczy się do odpowiedzi N (wyłączenie po wyłączeniu i włączeniu zasilania,
    nieplanowanym restarcie albo przeładowaniu liczy się raz, Z4R3-04); są usuwane, gdy zmieni się
    odpowiedź o przekaźniku albo o jego czasomierzu. Ostrzeżenie mówi, że automatyka wyłączająca
    przekaźnik tak długo po „włączony” („maksymalny czas pracy”) wygląda tak samo (Z4R2-02,
    Z4R2-05).
  - Zmiany widziane na przekaźniku podlegają tabeli z §7 (wiersze R1–R9): przekaźnik znaleziony w
    innym stanie po utracie zasilania albo łączności, ze śladem awarii, dostaje polecenie ponownie
    (utracone polecenie), a 3 takie w ciągu 24 h wywołują ostrzeżenie informacyjne „polecenia
    utracone”; nigdy nie prowadzą do ustąpienia wtyczki. Przekaźnik znaleziony z powrotem w
    zadeklarowanym stanie po zaniku zasilania, bez śladu (wiersz R2a), też dostaje polecenie
    ponownie i jest restartem, który się liczy: 3 w ciągu 24 h wywołują ostrzeżenie informacyjne,
    a czwarty w ciągu 24 h liczy się jako inny sterownik. Gdy stan po
    zaniku zasilania jest zadeklarowany jako „ostatni” albo „nie wiem”, zmiana przy zachowanej
    dostępności jest w ten sam sposób możliwym restartem, do 3 razy w ciągu 24 h. W przeciwnym
    razie zmiana na inny stan przy zachowanej dostępności — automatyka, człowiek, jego własny
    przycisk — liczy się jako inny sterownik: jest zapisywana raz ponownie, potem wtyczka ustępuje,
    nigdy nie walcząc (odpowiedzi C, D, N).
  - Przekaźnik, który raportuje stan i w tej sesji pokazał polecenie wtyczki, a potem nie pokazuje go
    przez 3 kolejne kontrole (około 15 min; tymczasowe), przestał przyjmować polecenia:
    zgłoszenie naprawy na poziomie błędu; gdy poleceniem jest „wyłączony”, sterowanie jest też
    blokowane, a przekaźnik oddany, tak jak robi to odpowiedź O, a powiadomienie mówi, że kocioł
    może dalej grzać; gdy jest nim „włączony”, zgłoszenie mówi, że dom nie jest ogrzewany, a
    polecenie jest wysyłane ponownie przy każdej kontroli. Przekaźnik, który pokazuje polecenie, a
    potem wraca, to zmiana widziana na przekaźniku, jak wyżej (decyzja 6 z
    `docs/en/development/plans/plan-0.2.3.md`).
  - Przy oddaniu sterowania przekaźnik przechodzi do stanu spoczynku wybranego przez użytkownika:
    domyślnie „wyłączony”, „włączony” tylko wtedy, gdy użytkownik go wybrał, z tekstem o ryzyku;
    pojawia się powiadomienie, gdy „wyłączony” zostawia dom bez ogrzewania, podczas gdy jakaś strefa
    prosi o ciepło. Ustąpienie ustawia przekaźnik raz w stan
    spoczynku, a potem zostawia go w spokoju (odpowiedź L); nic nie przywraca sterowania
    samo, ani dla przekaźników, ani inaczej. Poza tym oddanie sterowania nigdy nie włącza przekaźnika.
  - Planowy restart Home Assistanta: stan spoczynku przy zatrzymaniu, potem od razu przywrócone
    ostatnie polecenie przy starcie.
  - Opcjonalny dowód, że kocioł grzeje — temperatura rury zasilającej, moc elektryczna kotła, licznik
    gazu — jest tylko informacją, oceniany w ciągu 30 min po „włączony” (tymczasowe); bez niego
    status mówi „sterowany bez potwierdzenia, że kocioł grzeje”.
  - Przejście z VT (I12.8): kocioł centralny VT zostaje i nadal decyduje, kiedy grzać; tam, gdzie
    jego polecenia przełączają dziś przekaźnik kotła, wybiera się ten przekaźnik we wtyczce, a
    polecenia VT kieruje na pomocnika. Dopóki przełączają coś innego niż pomocnika, sterowanie jest
    zablokowane, a zgłoszenie w Naprawach podaje, co przełączają. Nic nie jest wstępnie wypełniane
    z ustawień VT: wstępne wypełnianie przekaźnika, opóźnienia, odstępu powtarzania i progów oraz
    czekanie na restart VT (decyzje 7 i 9 z `docs/en/development/plans/plan-0.2.3.md`) zniknęły
    w I12.8.
  - Teksty konfiguracji podają fakty, bez porad dotyczących okablowania (I8 C4): jeśli Home
    Assistant się zatrzyma, przekaźnik zostaje taki, jaki był, i można go przełączyć ręcznie w jego
    własnej aplikacji albo na jego stronie; przekaźnik w zasilaniu kotła odcina też wybieg pompy i
    ochronę przed mrozem; zaciski termostatu pokojowego mogą mieć napięcie sieciowe; przekaźnik
    Zigbee może wyglądać na dostępny jeszcze długo po awarii; własny czasomierz wyłączenia
    przekaźnika, odnawiany każdym „włączony”, jest ustawiany dopiero po starcie sterowania — czy
    czasomierz Shelly uruchamia się od nowa przy powtórzonym „włączony”, nie jest udokumentowane.
- Sterowanie obsługuje dowolną liczbę obiegów zasilanych prosto z kotła, a obok nich obiegi za
  stałym zaworem, sterowane przez inną automatykę albo za zaworem mieszającym prowadzonym przez
  wtyczkę, i najwyżej jeden obieg, który miesza sam kocioł (drugi obieg grzewczy kotła: OpenTherm
  CH2, EMS-ESP HC2 do HC4), w sumie do czterech obiegów (I8, decyzja F6; I28; W32). Obieg
  mieszany przez kocioł ustawia się tylko przez ESPHome i przez EMS-ESP bez jednostki sterującej
  kotła (niżej); każde inne połączenie jest odrzucane, z powodem w Stanie sterowania, a monitor
  działa dalej. Woda kotła to najwyższa woda spośród grup, które wzywają (zasada producentów —
  Siemens LMS14 §6.12.5, Kromschröder E8, Wolf MM, Viessmann). Grupa to obieg albo pokoje z
  podłogówką, które dzielą obieg z grzejnikami i mają własną wodę. Każda grupa ma jeden z trzech
  wyborów wody: krzywą główną, własną krzywą albo stałą temperaturę. Potrzeba obiegu sterowanego
  przez inną automatykę jest dokładna, gdy nie ma on mieszacza, i bierze się wyższą z niej i z
  wybranej wody. Za mieszaczem, stałym zaworem albo własnym mieszaniem kotła woda kotła to woda
  grupy plus zapas (niżej). Stały zawór bez własnej wody nie ustala dolnej granicy, stoi otwarty,
  dopóki woda jest równa jego nastawie lub niższa (decyzja użytkownika z 2026-10-14: mieszacz
  albo zawór nie musi mieszać cały czas).
- **Czyja woda ogranicza dom:** najwyższa woda każdego obiegu zasilanego prosto albo sterowanego
  przez inną automatykę bez mieszacza ogranicza wodę kotła dla całego domu (70 °C tam, gdzie
  pusta), a obowiązuje najniższa z nich, razem z maksimum kotła. Obieg za stałym zaworem,
  mieszaczem albo własnym mieszaniem kotła jest przez nie chroniony, a jego alarm „za gorąco” o
  tym informuje (odpowiedzi użytkownika z 2026-10-12). Obieg za zaworem mieszającym prowadzonym
  przez wtyczkę chroni jego własne maksimum, które ogranicza jego wodę i jego zawór, oraz
  bezpieczeństwo jego zaworu (niżej). Kilka obiegów zasilanych prosto i obieg sterowany przez
  inną automatykę najpierw potrzebują odpowiedzi o wodzie każdego (zgłoszenie „Podaj, jaką wodę
  dostają obiegi grzewcze”): dopóki jej nie ma, sterowanie zostaje wyłączone przy pierwszych, a
  przy drugim działa jak dotąd.
- **Kto wzywa** (W32, R1): pokój wzywa, gdy VT mówi, że wzywa o ciepło. Pokój z zaworem
  regulowanym i akcją „grzanie” też się liczy, dla wody i w tym, co pokazane, nie dla startu
  kotła; chłodzenie nigdy. Taki pokój, poza trybami „auto” i heat_cool, wzywa tylko wtedy, gdy
  udział, który daje mu VT, jest powyżej 0 (W61): to zasada samego VT 14, stosowana na każdym VT
  i przy wszystkich opcjach wyłączonych. Otwarty zawór przy udziale 0 to nie wezwanie; nieznany
  udział niczego nie zmienia. Pokój, o którym VT
  nic nie podaje, nie liczy się; po 10 minutach nazywa go zgłoszenie. Niedostępna głowica nie
  wzywa. Pokój zostawiony na zewnątrz kotła celowo nigdy nie wzywa; jego zawór i tak liczy się do
  limitu otwartych zaworów (§7), bo woda tam płynie. Pokój na dwóch obiegach wzywa
  dla obu. Pokój, którego zawór wtyczka tylko trzyma otwarty dla pompy (W9, §7), nie wzywa i nie prosi
  o wodę, a limit liczy jego otwarty zawór jak zero.
- **Trzymanie wody** (W32, R5): grupa zachowuje roszczenie przez 15 minut po ostatnim wezwaniu
  albo przez jeden cykl VT swojego najwolniejszego pokoju, gdy to dłużej (właściciel, 2026-12-24,
  po symulatorze; zastępuje 30 minut albo dwa cykle). Woda opada dopiero, gdy wyższe roszczenie
  wygaśnie, w tempie rampy albo własnym tempie spadku, jeśli je ustawiono (niżej). Rośnie też w
  tempie rampy, z wyjątkiem chwili, gdy zaczyna wołać nowa grupa (W55): nastawa idzie wtedy od
  razu do 2 K poniżej wody tej grupy (jej potrzeby, z zapasem), a resztę robi rampa. Grupa jest
  nowa, gdy woła i nie jest zapamiętana: zapamiętuje się ją od pierwszego wezwania, aż przestanie
  wołać i nie będzie trzymana, a pamięć jest odświeżana przy każdym kroku, który zleca nastawę.
  Nigdy w dół: nowa grupa, która potrzebuje chłodniejszej wody, niczego nie zmienia. Wszystkie
  limity obowiązują najpierw. Liczy się tylko grupa, która rości sobie prawo do wody kotła:
  obieg innej automatyki, na którego wodę jeszcze nie odpowiedziano, wzrost jego potrzeby, zmiana
  krzywej, temperatury zewnętrznej lub korekty oraz zdjęty limit idą w tempie rampy. Obok obiegu za
  zaworem mieszającym, który prowadzi wtyczka, dołączająca grupa idzie od razu w górę tylko wtedy,
  gdy ten zawór może nadążyć w tym samym kroku (W58, niżej); inaczej rośnie w tempie rampy: w
  najgorszym przypadku na stanowisku skok o 16 K, za którym zawór nie szedł, utrzymywał wodę
  zmieszaną ponad najwyższą wodą tego obiegu + 2 K do 120 s, a zabezpieczenie zaworu by go zamknęło. Po przerwie zaczyna od
  własnej wody wzywającej grupy, bez rampy. Gdy nikt nie wzywa, woda czeka na krzywej głównej albo na
  najwyższej własnej wodzie plus zapas, gdy żadna grupa nie ma krzywej głównej. Roszczenie
  trzymane nigdy nie zapala palnika. „Zatrzymane”, własna usterka kotła, trzymające odcięcie
  zewnętrzne, wstrzymujący limit otwartych zaworów (§7; nie wtedy, gdy tylko siłownik przekaźnika
  jeszcze się otwiera), wyłączone sterowanie i oddanie kończą każde roszczenie. Najkrótsza przerwa
  nie: jest częścią zwykłego startu, więc żaden zawór mieszający nie zamyka się i nie otwiera dla niej.
- **Własne tempo spadku** (W55, decyzja właściciela z 2026-12-26): pole „Rampa krzywej
  podłogówki”, od 0,1 do 10 K na minutę, jedna wartość dla wszystkich obiegów, bez wartości
  domyślnej. Puste: spadek idzie w tempie rampy. Rampa rządzi też innymi rzeczami, więc ten spadek
  ma własne ustawienie. Spadek zaczyna się, gdy grupa, która potrzebowała cieplejszej wody niż
  cel, przestaje wołać i nie jest już trzymana, a nastawa jest powyżej celu. Idzie własnym
  tempem do celu chwili, cokolwiek go przesuwa, i kończy się, gdy cel jest osiągnięty, na
  początku przerwy, przy limicie działającym od razu, przy usterce, oddaniu albo nowej sesji.
  Wszystko inne spada w tempie rampy: krzywa, korekta, potrzeba, obieg bez grupy, zawór
  zamknięty dla bezpieczeństwa, gdy trwa jego trzymanie, ostatnie 2 K wzrostu i spadek już
  idący w tempie rampy, gdy odchodzi chłodniejsza grupa. Pole jest pokazane, i czytane przez
  sterowanie, tylko tam, gdzie grupa obok głównej krzywej ma własną wodę: obieg albo jego pokoje
  z podłogówką, zawór mieszający prowadzony przez wtyczkę, obieg innej automatyki z odpowiedzią;
  nie na przekaźniku i nie dla samego drugiego obiegu ESPHome. Gdzie jest pokazane, zapisana
  wartość spoza granic wyłącza sterowanie ze zgłoszeniem; gdzie ukryte, zapisana wartość jest
  zachowana i nieczytana. Za wysokie może sprawić, że kocioł będzie taktował (założenie: żaden
  bieg przez dni nie sprawdzał szybszego spadku); za niskie dłużej utrzymuje zbyt ciepłą wodę.
- **Zapas** (W32, R3): pole „Zapas wody kotła”, od 0 do 20 K co 0,5 K, doliczane raz do wody
  obiegu za mieszaczem. Zaczyna od 5 K za mieszaczem z silnikiem i mieszaczem innej automatyki
  oraz od 10 K za stałym zaworem termostatycznym (właściciel, 2026-12-24; zastępuje stałe 5 K z
  2026-12-09). Woda kotła nigdy nie przekracza granic wyżej. Gdy granica jest niższa niż najwyższa
  woda obiegu mieszanego plus jego zapas, zgłoszenie ostrzega, że w najzimniejsze dni temu
  obiegowi może zabraknąć.
- **Obieg za zaworem mieszającym prowadzonym przez wtyczkę** (I28, decyzje właściciela z
  2026-12-09; każda wartość sprawdzona w literaturze tego samego dnia, [literatura](literature.md),
  „Obieg za zaworem mieszającym”). Przykład właściciela: przy 0 °C na zewnątrz grzejniki dostają
  45 °C, a podłoga 30 °C; kocioł daje wodę, której potrzebuje najcieplejszy proszący obieg, a
  zawór miesza podłodze wodę w dół do jej własnej.
  - **Jego woda:** jedna stała temperatura (20–70 °C) albo własna krzywa — nachylenie (0,2–4,0;
    na start to, które dają jego pokoje: 0,5, gdy wszystkie mają podłogówkę, w przeciwnym razie
    1,2) i przesunięcie (od −15 do +15 K, na start 0), oba ustawiane na stronie Smart Boiler jak
    krzywej głównej (I14.12; decyzja właściciela z 2026-12-10), w kształcie i z wygięciem krzywej
    głównej — od jednej efektywnej temperatury zewnętrznej domu (§7).
    Potrzebuje swojej najwyższej temperatury wody i nigdy jej nie przekracza. Bez temperatury
    zewnętrznej jego krzywa bierze punkt obliczeniowy, −15 °C, jak krzywa główna. Nachylenie na
    start jest zapisywane raz, przy pierwszym zapisie, który zna pokoje obiegu, także jedynego, i
    potem nigdy nie idzie za pokojami. Gdy obieg z własną
    krzywą, tego albo innego typu, zaczynałby od nachylenia podłogówki, a ma nachylenie powyżej
    0,6, jego formularz raz ostrzega o tym nachyleniu i niczego nie zmienia (właściciel,
    2026-12-30).
  - **Jego napęd**, jeden z dwóch (odpowiedź właściciela 1). **A — regulator, który przyjmuje
    temperaturę zadaną** (`number`, `input_number` albo temperatura encji `climate`): wtyczka
    zapisuje wodę obiegu w jednostce encji, w jej granicach i z jej krokiem, nigdy powyżej
    maksimum obiegu. Zapisuje zmianę co najmniej 0,5 K (albo kroku encji, gdy jest większy),
    zwykłe zapisy najwyżej raz na minutę, utrzymywaną wartość ponownie co 5 minut, a zapis
    bezpieczeństwa od razu. Zaworem kieruje regulator. **B — zawór, który przyjmuje położenie**,
    0–100 % (`number` w % albo `valve` z położeniem): pętlę zaworu według wody zmieszanej prowadzi
    wtyczka — przyrostowa pętla proporcjonalno-całkująca co 30 s, 2,5 % na K, czas całkowania
    240 s, strefa nieczułości ±0,5 K; na krok otwiera najwyżej o 5 %, zamyka najwyżej o 20 % i nie
    zapisuje ruchu poniżej 1 %. Reguluje, dopóki obieg rości do wody kotła, zamyka się, gdy to
    roszczenie wygaśnie, stoi w miejscu, gdy kocioł ma polecenie nie grzać, a każde nowe wezwanie
    zaczyna od zamkniętego. **C**, siłownik trójpunktowy na dwóch przełącznikach, nie jest
    zbudowany (odpowiedź 1). Pompa obiegu zostaje po stronie instalacji (odpowiedź 2).
  - **Jego zawór, gdy woda kotła rośnie od razu** (W58, decyzja właściciela z 2026-12-26): gdy
    dołącza grupa i podnosi nastawę o 3 K lub więcej, zawór, który przyjmuje położenie, w tym
    samym kroku przymyka się do położenia dla cieplejszej wody. Wylicza się je ze zmierzonej wody
    kotła, nowej nastawy i wody obiegu, z powrotem przyjętym 5 K poniżej wody obiegu. Nigdy nie
    jest szersze niż dotychczasowe. Zawór stoi w nim przez 2 minuty polecenia grzania, potem pętla
    idzie dalej. Przez następne 10 minut otwiera szybciej, dopóki woda zmieszana jest o ponad 1 K
    za chłodna, a woda kotła już przyszła. Mniejszy wzrost też idzie od razu, a pętla pracuje jak
    zwykle.
    Rampa zostaje, gdy choć jeden taki zawór w domu nie może nadążyć: napęd A; c.w.u. teraz albo w
    ostatnich 2 minutach; brak świeżego odczytu wody kotła; odczyt nie niżej niż 1 K pod nową
    nastawą albo o ponad 1 K chłodniejszy niż woda zmieszana; zawór niedostępny, z nieudanym
    ostatnim zapisem, zamknięty dla bezpieczeństwa albo jeszcze w swoich 2 minutach; zawór obiegu,
    który nie rości do wody, zamknięty krócej niż 240 s. Bezpieczeństwo niżej działa cały czas, a
    własny ogranicznik podłogi jest nadal potrzebny.
  - **Jego zawór, gdy grzeje się c.w.u., i woda o wiele za ciepła** (W58, decyzja właściciela z
    2026-12-29; tylko napęd B; reguły działają tylko tam, gdzie c.w.u. ma priorytet, oprócz
    ostatniej). Gdy grzeje się c.w.u. albo grzała w ostatnich 2 minutach, zawór tylko się przymyka i
    stoi nie szerzej niż położenie szeroko otwartego zaworu dla zmierzonej wody kotła (cel obiegu,
    powrót przyjęty 5 K poniżej, potęga 0,6 dla krzywej zaworu). Ciepłej wodzie wierzy się przez 20
    minut i 2 ogona; potem, dopóki sygnał trwa, zawór może się otworzyć do 1,5 raza tej granicy, a
    po 2 godzinach jest wolny. Gdy może się już otwierać, czas całkowania pętli to 48 s, jak po
    wzroście, od 22. minuty długiej c.w.u. i przez 10 minut po każdej c.w.u. Z c.w.u. lub bez niej
    woda zmieszana o ponad 3 K powyżej celu (mniej, gdy najwyższa woda jest blisko celu) zamyka
    zawór o część jego położenia, najwyżej o 10 % na krok. Bez odczytu wody kotła zawór się nie
    rusza, chyba że zamyka go zabezpieczenie. `rule` w Stanie sterowania
    mówi, która z sześciu reguł trzyma zawór. Wartości i to, które z nich opierają się tylko na
    symulacji, są w tabeli własnych wartości wtyczki (niżej); **żaden producent nie ustawia zaworu
    według wody kotła**, a żaden zmierzony dom nie potwierdza tych reguł.
  - **Jego wezwanie i roszczenie:** obieg wzywa, gdy wzywa któryś z jego pokoi (decyzja VT dla
    każdego pokoju). Rości do wody kotła, dopóki wzywa, i przez trzymanie wody wyżej (decyzja
    właściciela „woda się nie huśta”). Zawór obiegu i tak idzie za własną wodą obiegu. Gdy roszczą
    tylko obiegi z własną wodą, woda to ich najwyższa woda plus zapas (powód `mixing_only`), bez
    korekty. Obowiązują reguły grup wyżej.
  - **Zapas:** pole wyżej, ponad wodę obiegu mieszanego (na start 5 K: odpowiedź właściciela 3 z
    2026-12-09, najczęstsza wartość fabryczna producentów). Gdy granica wody kotła — maksimum
    kotła albo obiegu prosto z kotła — jest niższa niż najwyższa woda obiegu mieszanego plus
    zapas, zgłoszenie ostrzega, że w najzimniejsze dni temu obiegowi może zabraknąć (Wolf MM:
    maksimum kotła co najmniej maksimum obiegu mieszanego plus jego zapas).
  - **Jego bezpieczeństwo, dla obu napędów** (I28.4): czujnik wody zmieszanej to własny czujnik
    zasilania obiegu, za zaworem — nigdy zasilanie kotła. Czyta się go jak każdy czujnik wody (°F
    przeliczane, wartość spoza −20 do 110 °C nieznana) i ocenia według limitu wieku zasilania
    kotła. Woda zmieszana powyżej maksimum obiegu o 2 K przez 60 s zamyka zawór (B: od razu 0 %;
    A: najniższa wartość encji, 10 °C, gdy encja jej nie podaje) i włącza alarm „woda zmieszana za
    gorąca”, aż woda wróci do maksimum lub niżej. Wciąż tak gorąca 180 s po zamknięciu — jeden
    czas przebiegu zaworu, 120 s, i te 60 s —, zawór się nie zamyka: woda kotła zostaje od razu
    ograniczona do maksimum tego obiegu, z alarmem „zawór mieszający się nie zamyka”, aż woda
    zmieszana wróci do niego lub niżej (Wolf blokuje kocioł, gdy jego mieszacz się nie zamyka).
    Utracony czujnik — nieznany, niedostępny, nie liczba, poza zakresem albo starszy niż limit
    wieku — zamyka zawór od razu, z alarmem „utracony czujnik wody zmieszanej”. Obieg zamknięty
    dla bezpieczeństwa o nic nie rości. Alarmy informują i włączają się tylko wtedy, gdy
    sterowanie trzyma kocioł; sterowanie kotłem trwa dalej.
    Napęd, który nie może zamknąć zaworu, trzyma wodę kotła na maksimum obiegu tak samo, bez
    czekania 180 s. A: najniższa temperatura regulatora jest powyżej maksimum obiegu, więc nie da
    się tam ustawić temperatury równej maksimum ani niższej. Woda jest trzymana od razu, gdy woda
    zmieszana jest za gorąca. Jest trzymana też, gdy zniknie jej czujnik, a regulator pokazuje
    cel powyżej maksimum albo nigdy żadnego nie pokazał. Najniższa wartość regulatora jest nadal
    zapisywana, gdy pokazuje wyższy cel, nigdy gdy pokazuje niższy: zamknięcie nigdy nie
    otwiera zaworu. Zgłoszenie naprawy wskazuje regulator, gdy zakres jest błędny od minuty, a
    sterowanie jest włączone. Po za gorącej wodzie trzymanie kończy się, gdy woda jest na
    maksimum lub niżej, a regulator pokazuje cel na maksimum lub niżej; utracony czujnik go nie
    kończy, cokolwiek pokazuje regulator (woda była za gorąca przy tym celu). Po utraconym czujniku
    kończy się, gdy regulator pokaże taki cel albo gdy czujnik wróci, a woda jest na maksimum
    lub niżej. B (W60): zamknięcie dla bezpieczeństwa wysyła 0 %,
    cokolwiek zapisano ostatnio, i ponawia je co 60 s, dopóki trwa; nieudane idzie, gdy zawór
    wróci, także wtedy, gdy jego obieg niczego już nie rości. Przy utraconym czujniku woda jest
    trzymana tak samo, gdy przez 180 s zamknięcia nie udało się wysłać albo ostatnie podane
    położenie zaworu było powyżej 5 %. Zawór niedostępny zachowuje ostatnie znane położenie; ten,
    który nigdy żadnego nie podał, nie liczy się jako otwarty, a gdy ostatnio zapisano
    0 %, nieudane zamknięcie samo nie zaczyna trzymania. Trzymanie kończy się, gdy zamknięcie poszło, a zawór
    podaje 5 % lub mniej, albo gdy czujnik wróci. Zawór, który ktoś otworzy, gdy jego obieg niczego
    nie rości, zostaje tak, dopóki woda zmieszana nie będzie za gorąca albo nie zniknie jej czujnik.
  - **Własny ogranicznik bezpieczeństwa podłogi jest wymagany:** EN 1264-4 wymaga przy każdej
    podłodze grzanej wodą urządzenia bezpieczeństwa niezależnego od sterowania, działającego też
    bez prądu, które odcina podłodze ciepło; producenci stawiają go jako warunek. Obieg z pokojem
    z podłogówką nie jest sterowany, dopóki użytkownik nie potwierdzi, że go zamontowano (blokada
    `mixing_floor_limiter_not_confirmed`). Nic z bezpieczeństwa wtyczki go nie zastępuje. Dla
    podłogi formularz proponuje 45 °C jako najwyższą wodę, granicę asfaltu lanego; jastrychy
    cementowe i anhydrytowe pozwalają na 55 °C (DIN 18560-2 z EN 1264-4). Powyżej 55 °C formularz
    raz prosi o potwierdzenie, jak dla podłogi bez mieszacza (I22.18).
  - **Blokady** (formularz odrzuca to samo): `mixing_incomplete` — brak ustawienia: najwyższej
    temperatury wody, wody obiegu, stałej temperatury, czujnika wody zmieszanej, napędu albo jego
    encji; `mixing_entity_in_two_roles` — czujnik albo encja napędu w innej roli: drugie pole, inny
    obieg, sygnał kotła, encja, w której pisze lub którą czyta sterowanie, pokój albo urządzenie
    pokoju; `mixing_on_relay` — przekaźnik nie ustala temperatury wody;
    `mixing_floor_limiter_not_confirmed`. Formularz odrzuca też encję temperatury zadanej, która
    nie przyjmie wody obiegu, i encję zaworu, która nie przyjmie położenia od 0 do 100 %.
  - **Nic nowego w okresie rozpoznania**; zamknięcie dla bezpieczeństwa idzie zawsze, gdy napęd
    trzyma zawór. Nieudany zapis jest ponawiany w następnym kroku i pokazywany (`drive_failed`);
    nigdy nie zatrzymuje sterowania kotłem.
  - **Oddanie**, przy każdym wyjściu, a przy zatrzymaniu Home Assistanta przed oddaniem kotła:
    A przywraca temperaturę zadaną zastaną przed sterowaniem, nigdy powyżej maksimum obiegu
    i w zakresie regulatora (regulator, którego najniższa wartość jest powyżej maksimum, dostaje
    swoją najniższą, gdy pokazuje wyższy cel, a inaczej nic); B zostawia zawór zamknięty —
    podłoga bez ciepła zamiast za gorącej. Napęd, który trzyma swoją encję, jest zapisywany ze
    stanem sterowania, więc po restarcie oddawane jest to, co wziął poprzedni przebieg;
    zastany cel jest zapisywany z limitem do maksimum obiegu. Encja regulatora albo zaworu o
    zmienionej nazwie jest śledzona, także w ustawieniach.
    Nieudane oddanie jest ponawiane, jak w kotle. Jedyny wyjątek: wtyczka już nie steruje
    zaworem — odeszły z ustawień jego obieg, jego encja albo sterowanie, wtyczkę usunięto lub
    wyłączono, jej uruchomienie nie udało się na stałe albo ustawień nie da się odczytać —, a
    ostatni przebieg wciąż go trzymał. Bez zgłoszenia, gdy tę encję steruje teraz inny obieg przy
    włączonym sterowaniu. Z dwóch pól napędu obiegu liczy się tylko to, którego używa jego napęd.
    Nie jest wtedy ponawiane:
    zgłoszenie naprawy dla encji, trwałe i z możliwością potwierdzenia, mówi, co ustawić ręcznie —
    temperaturę regulatora sprzed sterowania, gdy jest znana, albo „zamknij zawór” —, a wtyczka
    nic już tam nie zapisuje. Podana temperatura nigdy nie jest wyższa niż maksimum obiegu
    zapisane razem z zapisem; gdy go albo temperatury nie da się odczytać, jak w zapisie
    wcześniejszej wersji, zgłoszenie mówi, że nie jest znana. Zapis zostaje, dopóki jest
    zgłoszenie, a każde uruchomienie zgłasza go znowu: zgłoszenie utracone przez awarię wraca,
    zignorowane zostaje zignorowane. Zapis znika po potwierdzeniu przez użytkownika albo gdy obieg
    przejmie zawór z powrotem, także przy późniejszym uruchomieniu. Zgłoszenie potwierdzone,
    gdy wtyczka jest wyłączona, wraca raz przy następnym uruchomieniu. Nie wstrzymuje oddania
    kotła.
  - Co widzi użytkownik (I28.5): atrybut `mixing_circuits` Stanu sterowania (woda każdego obiegu,
    woda zmieszana, co napęd ostatnio zapisał i co pokazuje encja, stan napędu i przyczyna
    zamknięcia dla bezpieczeństwa), trzy alarmy, wpisy dziennika o zapisanej wodzie (zmiany o 1 K
    lub więcej) i o zamknięciach zaworu dla bezpieczeństwa, diagnostyka i narzędzia asystentów AI.

### Topologia bramki

Sposób ustawienia bramki decyduje o tym, co wtyczka może robić i do czego prowadzi oddanie
sterowania. Inne bramki mają podobne warianty (DIYLess i ESPHome jako master albo przelotowo;
EMS-ESP z regulatorem albo bez). F3 ustaliło, że ani trybu OTGW, ani podłączonego termostatu nie da
się wiarygodnie odczytać przez Home Assistant (tryb jest odczytywany tylko wtedy, gdy bramka się
łączy; nie ma encji obecności).

| Tryb bramki | Termostat | Kto steruje kotłem | Co wtyczka może robić | Oddanie sterowania prowadzi do |
|---|---|---|---|---|
| monitor | fizyczny | termostat; bramka tylko słucha | tylko monitorowanie | — |
| gateway | termostat OpenTherm | termostat; bramka może nadpisać jego wartości | nastawa zasilania (nadpisanie `CS`) albo, później, tryb jak termostat (nadpisanie temperatury pokojowej i nastawy termostatu) | nadpisania zdjęte — termostat przejmuje, grzanie trwa |
| gateway | styk włącz/wyłącz albo „nie wiem” | styk, przez bramkę | tylko monitorowanie — sterowanie zablokowane (decyzja 1) | — |
| gateway | brak | bramka działa jako master | nastawa zasilania; później tryb jak termostat (wstrzykiwany przez `AA`), jeśli kocioł grzeje na własnej regulacji bez `CS` | nadpisania zdjęte — grzanie się zatrzymuje |
| monitor | brak | nikt | nic | — |
| — | wirtualny — sterownik po stronie HA (np. DIYLess albo ESPHome jako master) | ten sterownik | przez jego encje: nastawa zasilania, jeśli ją udostępnia, później wartości trybu jak termostat, jeśli ma własny regulator | sposób wybrany przez użytkownika dla jego encji |
| — | przekaźnik (klasa 3), opcjonalnie stary termostat równolegle | wtyczka, przez przekaźnik | tylko włączanie i wyłączanie grzania | zadeklarowany stan spoczynku: „wyłączony” — grzanie się zatrzymuje, chyba że grzeje stary termostat równolegle; „włączony” — kocioł grzeje według własnego pokrętła albo termostatu |

- Topologia jest częścią konfiguracji, deklarowaną przez użytkownika w pozycji „Interfejs kotła”
  (F3: nie da się jej odczytać przez Home Assistant; I8 D2), która oferuje tylko te topologie,
  przez które ścieżka zapisu połączenia może sterować — sterownik po stronie Home Assistanta
  (ESPHome, EMS-ESP) jest wirtualny bez pytania — i pokazuje się ponownie razem z pytaniem o
  zaciski termostatu tam, gdzie topologia bramki je ma.
- W każdej topologii po oddaniu sterowania albo gdy Home Assistant nie działa, woda podlega
  własnemu maksimum kotła lub termostatu ściennego, a nie maksimum obiegu wtyczki: niemieszana
  pętla ogrzewania podłogowego opiera się wtedy tylko na tym maksimum, więc jest ono ustawiane także
  tam (§5, bezpieczne oddanie sterowania). Maksimum obiegu wtyczki niczego nie odcina; teksty
  niemieszanej podłogi mówią to, podają granice powierzchni z EN 1264 — 29 °C, 35 °C przy
  krawędziach, 33 °C w łazienkach — i zasilanie typowej podłogi około 54 °C przy tej granicy
  (Uponor), i doradzają osobny ogranicznik temperatury na zasilaniu podłogi, jak wymagają
  producenci (decyzja właściciela z 2026-11-30; same teksty, [literatura](literature.md)).
  Podłoga za zaworem mieszającym prowadzonym przez wtyczkę opiera się wtedy na tym, co zostawiło
  oddanie — na własnej temperaturze zadanej i granicach regulatora (A) albo na zamkniętym zaworze
  (B) — oraz na własnym ograniczniku bezpieczeństwa, którego wymaga sterowanie (I28).
- Obie topologie bramki — z termostatem i samodzielna — pytają, co jest podłączone do zacisków
  termostatu bramki: termostat OpenTherm, styk włącz/wyłącz, nic albo „nie wiem” (decyzja 1).
  Sterowanie jest zablokowane dla styku włącz/wyłącz i dla „nie wiem”: bramka utrzymuje `CH=0`
  mimo `CS=0` i wygaśnięcia nadpisania, więc po awarii w stanie „wyłączone” termostat włącz/wyłącz
  nie mógłby ogrzać domu. Monitor działa jak dotąd. Odpowiedź sprzeczna z topologią — termostat
  OpenTherm przy topologii samodzielnej, nic przy topologii z termostatem — jest odrzucana w
  formularzu z podpowiedzią, by wybrać drugą topologię. Wpis bramki utworzony przed 0.2.2, bez tej
  odpowiedzi, ma sterowanie zatrzymane, z powiadomieniem z prośbą o nią (odpowiedź K). „Wyłączone”
  jako niska `CS` z pozostawieniem `CH`, dla takich instalacji, czeka na użytkownika w K4
  (decyzja 11).
- Tryby sterowania, na które topologia nie pozwala, są niedostępne, z pokazaną przyczyną.
- Oddanie sterowania zatrzymuje zapotrzebowanie wtyczki na grzanie. Bez termostatu grzanie stoi,
  dopóki wtyczka albo użytkownik czegoś nie zrobi; kreator konfiguracji mówi o tym ryzyku, a po
  oddaniu sterowania w pracy samodzielnej stan „Sterowanie” mówi, że ochrona przed mrozem
  opiera się teraz na własnej ochronie kotła, jeśli ją ma; alarm „oddane przy mrozie” włącza się,
  gdy pokój pokazuje poniżej 5 °C, i gaśnie przy 7 °C albo powyżej (S-57; tymczasowe). Utrata łączności z kotłem nie jest wyjątkiem: w każdej topologii
  bramki wywołuje alarm i sterowanie jest oddawane — w pracy samodzielnej grzanie się zatrzymuje
  (decyzja użytkownika z 2026-09-25). Wyjątkiem jest przekaźnik: alarm, bez oddania sterowania (§5,
  klasa 3). Innym wyjątkiem jest zapis ustawień, przy którym sterowanie trzyma kocioł (§7): bez oddania, a
  jeśli nowe uruchomienie nie wróci w czasie wygasania, samodzielna bramka przestaje grzać.
- Wtyczka nigdy sama nie zmienia trybu bramki; bramka zapamiętuje swój tryb na stałe (F3).
  Oddanie sterowania OTGW to bezpieczne oddanie sterowania: `CS` na najniższą temperaturę wody,
  `CH=1`, potem `CS=0`.
- **Termostat ścienny na bramce** nie jest synchronizowany w 0.2.2. Teksty formularza mówią, że gdy
  wtyczka steruje, ustawienie grzania termostatu ściennego i jego przycisk wyłączenia nic nie robią
  (jego ustawienia c.w.u. nadal działają), a po oddaniu sterowania albo awarii Home Assistanta
  grzeje według własnego ustawienia i programu. Wtyczka pokazuje temperaturę, jaką termostat
  ścienny utrzymywałby po oddaniu sterowania, z opcjonalnego sygnału „nastawa termostatu
  przewodowego”, i ostrzega, gdy ta wartość jest nieznana albo niższa niż 18 °C — najniższa
  temperatura w domu w sezonie grzewczym według WHO (WHO Housing and health guidelines, 2018;
  decyzja właściciela z 2026-11-30).
  Strefa VT zbudowana na własnej encji termostatu bramki jest odrzucana: wołałaby o ciepło,
  ilekroć pali się płomień. Synchronizacja, z VT jako nadrzędnym i domyślnie wyłączona, pojawi się
  w późniejszym wydaniu.
- Bez termostatu awaria HA dłuższa niż około minuty zatrzymuje grzanie: `CS` wygasa (F3); kreator
  konfiguracji i stan „Sterowanie” o tym mówią.
- Emulowany termostat OpenTherm wewnątrz wtyczki zostaje na później (§9).

### Topologia

Kocioł → obiegi → strefy. Jeden kocioł na instancję HA, w jednym wpisie; model danych od początku
obejmuje kilka obiegów.

### Obiegi i krzywe

Ogrzewanie podłogowe i grzejniki potrzebują różnych krzywych. Każdy obieg ma własną krzywą i limity
oraz przyjmuje typy odbiorników ciepła swoich stref (S-33); palnik jest wspólny.

| Sterowanie obiegiem | Przykład | Co robi wtyczka |
|---|---|---|
| Niemieszany, wspólny | grzejniki i ogrzewanie podłogowe na jednej pętli, bez zaworu mieszającego | jedna krzywa dla pętli, ograniczona przez najbardziej wrażliwy odbiornik ciepła (maksymalne zasilanie ogrzewania podłogowego) |
| Sterowany przez kocioł | drugi obieg ESPHome, moduł mieszający EMS-ESP bez jednostki sterującej (OpenTherm CH2 na bramce jest odrzucony: jej firmware wysyła 8 °C) | najwyżej jeden obieg; jego własna woda (krzywa główna, własna krzywa albo stała) jako nastawa zapisywana i odczytywana zwrotnie; zasilanie kotła = woda najwyższej grupy + zapas (na EMS-ESP dolicza go wtyczka; niepotwierdzone na prawdziwym module); oddawany sam, najniższa woda, potem zwolnienie (§5) |
| Sterowany przez inną automatykę (mieszacz, pompa) | zewnętrzny sterownik mieszacza, mieszacz sterowany przez HA, osobny regulator pogodowy | grzeje, dopóki jego encja „obieg prosi o ciepło” jest włączona albo prosi któraś z jego stref — encja, której nie da się odczytać, o nic nie prosi, a stan sterowania mówi dlaczego; przy włączonym limicie otwartych zaworów jego żądanie czeka na zawory pokoi, chyba że prosi przez encję i ma zaznaczone „Ma własną drogę dla wody” (§7); gdy prosi, utrzymuje wodę kotła na poziomie jego potrzeby lub wyżej (najpierw odczyt encji, w przeciwnym razie wpisana wartość), nic nie jest dodawane — potrzeba dotyczy odbiornika gorętszego niż krzywa, niezależnie od pogody (grzejnik nadmuchowy, nagrzewnica wentylacji, zasobnik), a nie podłogi za mieszaczem, przed czym formularz ostrzega raz (2026-10-14); nigdy nie steruje mieszaczem ani pompą (I8, decyzje F3, F6) — dla mieszacza, którym ma sterować wtyczka, ostatni wiersz (I28) |
| Bierny, stały | termostatyczny zawór mieszający | zadeklarowana stała temperatura, która mówi jego strefom, jaką wodę dostają; bez dolnej granicy zasilania kotła — obowiązuje krzywa, a zawór stoi otwarty przy swojej nastawie lub niżej (2026-10-14, zamiast nastawy + 5 K z S-42) |
| Za zaworem mieszającym prowadzonym przez wtyczkę (I28) | podłogówka za zaworem mieszającym z siłownikiem: regulator mieszacza, który przyjmuje temperaturę zadaną, albo zawór, który przyjmuje położenie | własna woda — stała temperatura albo własna krzywa —, nigdy powyżej jego maksimum; zapisywana do regulatora (A) albo utrzymywana własną pętlą wtyczki według wody zmieszanej (B); dopóki rości do wody, woda kotła to co najmniej jego woda + 5 K, a ustala ją najwyższe roszczenie; zawór zamykany dla bezpieczeństwa, gdy woda zmieszana jest za gorąca albo zginie jej czujnik; wymagany własny ogranicznik bezpieczeństwa podłogi (§5, „Obieg za zaworem mieszającym prowadzonym przez wtyczkę”) |

- Pokoje należą do VT (I12.11): to termostaty, które VT przekazuje i oznacza jako „używane przez
  kocioł centralny”. Przy jednym obiegu każdy pokój jest w nim; przy kilku każdy obieg wymienia
  pokoje, które zasila. Wybór strefy krytycznej odbywa się osobno dla każdego obiegu. Strefa zasilana przez dwa obiegi — grzejnik na jednym, pętla podłogowa na
  drugim — jest w każdym z nich przez własne urządzenia (I8.8b, I8.8c): obserwowana i liczona raz,
  jej ciepło dostępne przez któryś z nich; w obiegu sterowanym przez inną automatykę prosi o ciepło
  zawsze, gdy chce grzać — `vtherm_api` nie mówi, które z jej urządzeń VT ma włączone (I12.7), więc
  przyjmuje się stronę cieplejszą.
- Ochrona przed krótkimi cyklami i c.w.u. działają na kocioł (wspólny palnik);
  strojenie krzywej i sezonowe dostrojenie działają dla każdego obiegu osobno.
- Kondensacja zależy od łącznego powrotu wszystkich obiegów.

### Algorytmy stref — dowolne

- Rdzeń używa tylko danych VT, przez `vtherm_api` (I12.7): cyklu pracy i otwarcia zaworu, które
  podaje hak mocy VT, temperatury pokojowej względem celu i tego, czy urządzenie działa. Jeden
  wyjątek: zawory i przekaźniki pokoi to własne urządzenia użytkownika, które VT wskazuje
  w `entry_infos`; ich stan jest czytany z Home Assistanta, dla alarmu braku przepływu i,
  gdy użytkownik je wybrał, dla limitu otwartych zaworów (W61, §7) i dla ostatnich zaworów trzymanych
  otwartych (W9, §7). Tam jest czytany dla sterowania: od otwarć zależy, czy grzanie może ruszyć
  i który zawór jest trzymany. Wtyczka nic do tych urządzeń nie zapisuje, z jednym wyjątkiem: do
  zaworu, który trzyma otwarty dla pompy, zapisuje zamknięcie, o które prosił VT (§9). Czujnik zewnętrzny, który wskazuje VT, jest czytany tak samo,
  tylko dla ostrzeżenia, że VT nic nowego z niego nie dostaje, nigdy dla sterowania.
- Wtyczka nie czyta niczego ze SmartPI ani z Auto-TPI i nie wstrzymuje nauki żadnej strefy (I12.9,
  decyzja użytkownika z 2026-11-25: wstrzymywanie algorytmu strefy należy do użytkownika). Przy
  ustawionym sterowaniu jeden czujnik binarny, **Nie daje ciepła**, jest włączony, gdy jakiś
  pokój woła, a kocioł nie daje mu ciepła — kocioł centralny VT nie wzywa ciepła, ciepła woda
  z priorytetem, usterka kotła, trzymające odcięcie zewnętrzne, gdy VT woła, limit otwartych
  zaworów, który wstrzymuje, gdy pokój woła albo prosi (W61; `valves_too_closed`, `small_rooms_wait`, gdy
  pokoje oznaczone jako za małe na samodzielne grzanie czekają na inne (W66), a przy zablokowaniu
  `valves_not_known`), najkrótsza przerwa po grzaniu (W4; `least_pause`, także w jej
  ostatnich chwilach i przez opóźnienie VT zaraz po niej), albo wtyczka nie może ręczyć za ciepło (oddała kocioł, sterowanie zablokowane, inny sterownik, decyzja VT
  nieznana) — z powodem; jest wyłączony tylko wtedy, gdy wtyczka wie, że żaden pokój nie woła,
  cokolwiek robi kocioł (pokój, którego zawór jest tylko trzymany otwarty dla pompy, W9, nie woła),
  a niedostępny, gdy sterowanie jest wyłączone; gdy sterowanie czeka na
  dane albo przy samych blokadach startu, zachowuje ostatnią wartość. Jeszcze jeden powód,
  `boiler_pause` (W64, decyzje właściciela z 2026-12-30): sterowanie grzeje, pokój woła, a kocioł
  sam robi przerwę w wezwaniu do grzania, ze stojącą pompą — palnik i pompa wiadomo wyłączone przez
  minutę, ciepła woda wiadomo wyłączona, a sygnałowi pompy można wierzyć (widziany włączony po
  spalaniu, czyli dobieg pompy). Jest za jednym przełącznikiem dla całego kotła, **Licz przerwy,
  które kocioł robi sam**, domyślnie wyłączonym (zaawansowane, **Ogrzewanie**), bo w pokojach, w
  których SmartPI jest starszy niż 1.2.1 albo nie ma czujnika wody, ten sam sygnał może zrobić
  pokoje zimniejszymi, a przy buforze lub sprzęgle hydraulicznym czujnik mógłby mówić nieprawdę;
  wtyczka nie czyta ustawień SmartPI i nie zgłasza naprawy w sprawie przełącznika. Po włączeniu
  czujnik ma atrybut `boiler_pauses`, `waiting_for_pump` albo `counted`. Tylko informuje: nic nie
  jest przez to zapisywane do kotła i nic w sterowaniu tego nie czyta.
  Opóźnienie włączenia VT nie jest takim czasem — czujnik jest wtedy wyłączony: jest częścią
  każdego startu, a SmartPI 1.0 nie
  startuje impulsu kalibracji o godzinach, w których dwa poprzednie dni miały przerwę (I21.3,
  decyzja właściciela z 2026-12-08). Tak samo jest, gdy przed startem tylko siłownik przekaźnika
  jeszcze się otwiera: czujnik zachowuje swoją wartość. Ale opóźnienie VT zaraz po wstrzymaniu przez
  samą wtyczkę, przez limit otwartych zaworów, odcięcie zewnętrzne albo najkrótszą przerwę, należy do tej samej przerwy
  w cieple: czujnik zostaje wtedy włączony, aż przyjdzie ciepło (W61). Użytkownik wybiera go w wejściu „heating unavailable” SmartPI
  1.0 albo używa w automatyzacji (instrukcja podaje ją dla SmartPI 0.6.x, do usunięcia na 1.0, oraz
  własny szablon użytkownika dla trybu tylko monitorowania). Instrukcja zaleca opcję „Hot-water
  heating” SmartPI 1.0 z zasilaniem obiegu jako czujnikiem wody (I21, decyzja właściciela z
  2026-12-08): SmartPI przelicza wtedy swoje polecenie przez moc grzejnika przy zmierzonej wodzie,
  więc zmiany wody przez wtyczkę nie wyglądają dla niego jak zmiany w pomieszczeniu. „Lepszy sygnał” SmartPI
  skreślił użytkownik 2026-10-12 (§9).
- Dla każdej strefy wtyczka ocenia **ciepło dostępne** (przed 0.2.2 nazywane „ciepła woda
  dostępna”, P-61), pokazywane w diagnostyce — ciepło kotła dociera do strefy: tak, dopóki płomień się pali, a temperatura
  zasilania jest wyraźnie powyżej powrotu (powyżej pokoju, z szerszym marginesem, tylko tam, gdzie
  powrót nie jest znany: woda obiegu mieszanego wraca przez jego własne mieszanie, a instalacja może
  nie mieć przypisanego powrotu); nie, gdy płomień jest zgaszony albo c.w.u. jest aktywne na kotle,
  w którym c.w.u. ma priorytet; nieznane, gdy przypisany płomień, temperatura zasilania albo to, z
  czym się ją porównuje, jest nieznane lub nieświeże. Bez sygnału płomienia decyduje sama woda (I8,
  decyzja C1). Dane o wodzie dla algorytmów stref zbudowane w I9 (atrybut `smart_boiler` na
  termostatach VT i właściwości menedżera funkcji) usunięto w I12.9: nikt ich nie czytał. Żadna
  encja wtyczki nie należy do strefy, a strefa to nic więcej niż jej termostat,
  jej obieg i jej typ odbiornika ciepła: encje dla poszczególnych
  stref, moc i wykładnik odbiornika ciepła stref, „blisko temperatury pokojowej” z monitora (I8.1d)
  i współczynnik mocy odbiornika ciepła (I8.2) zostały usunięte
  (`docs/en/development/plans/plan-i8-boiler-forms.md`).
- C.w.u. liczy się jako ciepło, którego brakuje pokojom — **Nie daje ciepła** włączony, z powodem
  „ciepła woda” — tylko tam, gdzie ma priorytet (I6, decyzja 8), i tylko gdy grzanie jest potrzebne.
- Domyślnie temperatura wody zmienia się stopniowo, w górę i w dół (rampa, §7). Producenci
  ograniczają tylko wzrost nastawy zasilania, przeciw trzaskom w rurach (Siemens RVL482), szczytom
  obciążenia po obniżeniu nocnym (Danfoss ECL) i nadmiernej reakcji mocy palnika (Weil-McLain
  NURO); żaden nie podaje powodu, dla którego spadek miałby być natychmiastowy. Jedyna znaleziona
  wartość domyślna producenta, Siemens QAA73.110, jest włączona i wynosi 5 K na minutę, dla
  wzrostu ([literatura](literature.md)). Także spadek to
  wybór wtyczki (decyzja właściciela z 2026-11-30), z jej symulacji: 1,27 razy więcej startów niż
  własna regulacja kotła z rampą w obie strony wobec 1,46 razy tylko przy wzroście (korekta
  komfortu włączona, dobowe wahanie przy −5 °C; zmierzone przy 30-sekundowym przytrzymaniu
  „wyłącz” VT z I12.23, przed 2 minutami z I17.1).

### Tryb jak termostat (później)

Postanowione przez użytkownika 2026-10-10 (`docs/en/development/plans/plan-i8-boiler-forms.md` G;
źródła: `research/2026-10-10-room-values-mode-sources.md`). Ukryte w opcjach, dopóki nie działa:
wpis, który wcześniej wybrał „tylko temperaturę pokojową”, jest odczytywany jako tylko monitorowanie
(I8.4a, wersja podrzędna 14), co właśnie robił.

- Włączanie i wyłączanie grzania podąża za decyzją VT, jak w innych trybach; nigdy nie jest to
  porównanie temperatur.
- Liczą się tylko strefy, które teraz proszą o ciepło. Wygrywa ta, której brakuje najwięcej; jej cel
  to najwyższy ze znanych — nastawa VT albo nastawa opublikowana przez SmartPI. Strefa zmienia się tylko przy wyraźnej różnicy, a od razu, gdy przestaje prosić.
- Dopóki strefa prosi, kocioł widzi co najmniej minimalny niedobór — jego własna regulacja nigdy nie
  zatrzymuje grzania pokoju, który VT nadal grzeje (wartość tymczasowa).
- Dwa rodzaje, do wyboru przez użytkownika według urządzenia: „temperatura i nastawa” (dwie encje
  albo OpenTherm ID 24 / 16 przez wbudowaną obsługę) albo „różnica” (jedna encja).
- Zaokrąglanie do 0.1 °C albo do kroku encji docelowej: niedobór w górę, temperatura w dół,
  nastawa ich suma — nigdy brak niedoboru, gdy strefa prosi.
- Zabezpieczenia: w realnych granicach temperatury pokojowej; wysyłane tylko przy zmianie i nie za
  często; czyszczone — nigdy zamrożone na ostatniej wartości — gdy brak ważnej strefy i przy oddaniu
  sterowania. Te wartości uwzględnia tylko kocioł z włączonym wpływem temperatury pokojowej, a
  wtedy zmienia razem z nimi swoją temperaturę zasilania — dlatego są strzeżone. To, co przyjmują
  ESPHome OpenTherm i EMS-ESP, jest sprawdzane przed planowaniem.

## 6. Dane i ich źródła

| Grupa | Przykłady |
|---|---|
| Specyfikacja kotła | połączenie, źródło ciepła, typ (jednofunkcyjny z zasobnikiem c.w.u. lub bez, combi, combi z zasobnikiem), priorytet c.w.u., moc min/maks, zakres modulacji, maksymalna nastawa c.o., kondensacja, granice ciśnienia wody, zużycie gazu min/maks |
| Ustawienia kotła (menu instalatora; później, §9 — S-60) | histereza c.o., czas ochrony przed krótkimi cyklami, wybieg pompy, próg letni, wbudowana krzywa |
| Instalacja | obiegi, typ obiegu (I8 F2: „sterowany przez inną automatykę” nazywał się wcześniej „mieszany przez osobny sterownik”), krzywa dla każdego obiegu, typy odbiorników ciepła, najwyższa temperatura wody każdego obiegu (dawne maksimum krzywej zostało w niej połączone), zawór mieszający, obejście |
| Budynek (cały dom, w kW; do statystyk — I8 E2) | straty ciepła i próg grzania, od I14.11 tylko mierzone: niczego się nie wpisuje (do statystyk: nie włącza żadnego grzania) |

- Każdy parametr ma źródło i pewność, a jego źródło jest pokazane: domyślne dla klasy → wpisane
  przez użytkownika → zmierzone → nauczone. Wpis użytkownika zawsze wygrywa ze zmierzonymi i
  nauczonymi wartościami; nauka („zastosuj”, później) zmienia wartość tylko w pasmie wokół niego
  (zasada 13, S-58). Niezgodność między wartościami zadeklarowanymi a zmierzonymi jest wynikiem
  diagnostycznym.
- Pole pokazuje się tylko tam, gdzie może działać, a już ustawiona wartość zostaje, gdy pole jest
  ukryte (I8 A3, E1, E4): maksymalna moc kotła i znaczenie modulacji — z sygnałem modulacji; jego
  zużycie gazu na godzinę przy minimalnej i maksymalnej mocy (m³/h, kg/h dla LPG, z danych
  technicznych w instrukcji) — z nim i bez licznika gazu; granice ciśnienia — z czujnikiem
  ciśnienia; obejście — z pompą albo sygnałem aktywnego grzania; najwyższa nastawa grzania — poza
  przekaźnikiem; granice spalin — dla kotła kondensacyjnego z czujnikiem spalin, a pozostałe oceny
  monitora mają wartości w kodzie (I14.14). Zapisana wartość, której opcje nie przyjmują, jest
  pokazywana, żeby ją poprawić.
- Zwykli użytkownicy odpowiadają na to, czego potrzebuje ich instalacja; zaawansowani mogą wypełnić
  każde pole (§4). Wpis ręczny zawsze wygrywa; dane kotła odczytane z integracji tylko
  podpowiadają i czekają na potwierdzenie.
- Straty ciepła budynku i próg grzania są tylko mierzone (I14.11, uwaga 8 właściciela): mierzą je
  zapisane dni grzewcze; dopóki się nie liczą, kryterium obciążenia w werdykcie mówi, że
  obciążenie jest nieznane, a stopniodni liczą się od domyślnego progu (15 °C). Obciążenie
  projektowe, projektowa temperatura zewnętrzna i wpisywany próg zniknęły razem z sekcją Budynek w
  I14.11; powierzchnia podłogi, izolacja i masa cieplna w I8 B5. Szacunek z rachunków za gaz
  przyjdzie później.
- Od trzeciego dnia grzania monitor pokazuje też wstępne straty ciepła i to, dokąd wskazują dni dla
  progu, każde z dokładnością i z postępem pomiaru (źródło `early`). Są pokazywane tylko:
  sterowanie nie czyta żadnej wartości budynku, a diagnoza, stopniodni, szacunek z mocy i
  podpowiedź odcięcia zewnętrznego czekają na wartość, która się liczy. Wyzerowanie zmierzonej
  wartości można cofnąć przez rok; zerować i cofać mogą tylko administratorzy i automatyzacje, a
  dziennik zapisuje każde z tych działań.
- Model budynku to cały dom w kW — obciążenie kotła. Nie powiela modeli pokoju z algorytmów stref.
- Sygnały kotła wybiera się w jednym kroku (I8 D3–D7), w tym odczyty zwrotne sterowania: nastawa,
  którą otrzymał kocioł, to sygnał „nastawa c.o.”, wymagany do sterowania temperaturą wody, a
  włączanie i wyłączanie grzania w takiej postaci, w jakiej dostaje je kocioł, ma własne pole,
  o które pytamy tylko tam; krok sterowania już o nie nie pyta. Przekaźnik pyta najpierw „Czy
  odczytujesz kocioł także przez inną integrację?” — domyślnie Nie, Tak tam, gdzie taki sygnał jest
  już przypisany: Nie oferuje to, co odczytuje instalacja z przekaźnikiem — płomień, zasilanie,
  powrót, moc elektryczną kotła, licznik gazu, czujnik zewnętrzny i pogodę — a pozostałe sygnały
  kotła przypisane wcześniej są usuwane przy zapisie; Tak oferuje każdy sygnał. Temperatura
  zewnętrzna pochodzi z dowolnego czujnika zewnętrznego (własnego kotła, stacji pogodowej albo
  innego). Nastawa i temperatura pokojowa termostatu podłączonego do kotła albo do jego interfejsu
  są zapisywane na potrzeby oceny, dla każdego połączenia poza przekaźnikiem, przy którym kocioł
  nie jest odczytywany przez nic innego. Limit wieku należy tylko do przypisanego sygnału i znika
  razem z nim; przy przekaźniku limity oceniają monitor oraz, w sterowaniu, płomień dla przytrzymań
  i temperaturę zewnętrzną dla odcięcia — sterowanie przełącza przekaźnik według jego własnego
  stanu.

## 7. Funkcje według etapów

Ta tabela mówi, w którym wydaniu stoi dziś każdy etap; wydania są w „Planie rozwoju”
w README i w `docs/en/development/plans/plan-0.3.md`, „Releases after 0.2.5”.

| Etap | Wydanie |
|---|---|
| Monitor | 0.2 (wydane); 0.5 dodaje każdy sygnał, który daje kocioł, pokazany i oceniony; 0.6 dodaje, skąd biorą się starty |
| Doradca | później, w kolejności ustalanej przy planowaniu |
| Krzywa (strategia A) | 0.2 (wydane) |
| Ochrona przed częstymi startami | 0.4 dodaje limit otwartych zaworów (W61, §7) i najkrótszą przerwę po grzaniu, każde ze stałymi liczbami ustawianymi przez użytkownika, domyślnie wyłączone (właściciel, 2026-12-28; planowany razem z nimi najkrótszy czas pracy odpadł 2027-01-01, §11); 0.6 liczy, ile zaoszczędziłaby reszta, i tylko obserwuje; działanie tej reszty dopiero po decyzji właściciela |
| Strojenie krzywej (strategia B) | później, w kolejności ustalanej przy planowaniu (uczenie po stronie wody) |
| Prognoza | później, po uczeniu po stronie wody |
| C.w.u. | 0.2 (wydane); przykładowe automatyzacje „grzej wodę teraz” doszły w 0.2.5 |

Co daje każdy etap:

| Etap | Co daje | Steruje kotłem |
|---|---|---|
| **Monitor** | starty na godzinę, czas palenia, udział kondensacji, gaz na stopniodzień, stan łączności; alarmy — informacyjne, z reakcją w postaci oddania sterowania tylko tam, gdzie pozwala na nią decyzja 7 (§7); **wczesne ostrzeżenie** (spaliny, zapłony, ciśnienie, histereza); **długie palenie bez ocieplania** — płomień pali się 3 h (6 h w pokoju z ogrzewaniem podłogowym), a temperatura w pokojach nie rośnie: woda za chłodna dla pokoi, którym brakuje ciepła, kocioł na granicy swojej mocy (ostrzeżenie), woda za gorąca (`docs/en/development/plans/plan-g11-comfort.md` E); **raport wyjaśniający zmiany** (pogoda / c.w.u. / ustawienia); kontrola czujnika zewnętrznego; wykrywanie c.w.u.; **zapis prognozy** (FC0); **kontrola sygnałów** — które opcjonalne sygnały są obecne i świeże | nie |
| **Doradca** | podpowiedzi dotyczące krzywej i ochrony przed częstymi startami, z uzasadnieniem i przyciskiem „zastosuj” | nie |
| **Krzywa (strategia A)** | temperatura wody obok włącz/wyłącz VT, zamiast automatyzacji użytkownika; krzywa dla każdego obiegu; efektywna temperatura zewnętrzna; rampa; podtrzymanie; czujnik „nie daje ciepła” dla algorytmów stref (tylko pod sterowaniem) | tak |
| **Ochrona przed częstymi startami** (do rozstrzygnięcia wobec zasad 12 i 14, decyzja 13) | praca cyklami przy małym obciążeniu, limit startów na godzinę; planowanie według prognozy (FC2: przed nami łagodne godziny → długie cykle od początku) jest odłożone i nie ma wydania | tak |
| **Strojenie krzywej (strategia B)** | pasmo strojenia Niskie / Średnie / Wysokie / Własne (domyślnie 3 / 8 / 15 %); ręczne / półautomatyczne / automatyczne; **sezonowe dostrajanie** — każdego dnia trochę niżej, dopóki pokoje trzymają komfort; dla każdego obiegu | tak |
| **Prognoza** | **wyprzedzanie dla wolnych odbiorników ciepła** — podnieść wodę wcześniej przed mrozem, obniżyć ją wcześniej przed ciepłym lub słonecznym dniem (FC3); czas wyprzedzenia uczony dla każdego obiegu | tak |
| **C.w.u.** (opcjonalnie) | pokazana tak, jak robi to kocioł; „grzej wodę teraz” jako prośba, na którą reagują automatyzacje użytkownika (I22); bez harmonogramu | tak |

**We wszystkich etapach**

- **Nauka po stronie wody:** z historii HA, gdy obejmuje sezon grzewczy, potem na żywo; zmiana
  ograniczona na dobę.
- **Obce ciepło** (kominek, piec, grzejnik elektryczny) obsługują VT i SmartPI: wtyczka go nie
  wykrywa (I8.1c, decyzja użytkownika z 2026-10-10). Pokój, który
  ono ogrzewa, nie prosi o ciepło.
- **C.w.u.** jest wykrywane na każdym etapie; pod sterowaniem, z priorytetem, włącza „nie daje
  ciepła”, gdy grzanie jest potrzebne (§5).
- **Strona „Smart Boiler”** (I10, `docs/en/development/plans/plan-i10-boiler-page.md`) pokazuje, co
  wtyczka wie i decyduje, na każdym etapie, i nic poza tym: przegląd (stan i to, czy sterowanie jest
  włączone, z drogą do ustawień, kafelki, schemat instalacji z obiegami biorącymi ciepło, krzywa z
  „gdzie jesteśmy”, ostatnie 24 h do odtworzenia), Palnik, Zużycie, Analizy (w trzech podzakładkach:
  starty palnika dzień po dniu i godzina po godzinie, sygnatura energetyczna i restarty interfejsu z
  nieudanymi zapłonami i zanikami płomienia kotła), Dziennik (co wtyczka zdecydowała i dlaczego, 14
  dni) oraz Stan i alarmy;
  części przeglądu są też kartami. Każde prawo, które pokazuje, jest własnym prawem wtyczki,
  przysłanym do strony — strona nie trzyma jego kopii. Zmiany z niej (liczby, które stroją
  sterowanie — nachylenie i przesunięcie krzywej, a na poziomie zaawansowanym rampa i odstęp
  decyzji, o które nie pyta żaden formularz ustawień (I14.12, decyzje 1 i 8 właściciela) —,
  zapomnienie zmierzonej wartości budynku) idą przez własne ustawienia i przyciski wtyczki, tylko
  dla administratora, po potwierdzeniu; każda liczba ma jedną kontrolkę i krótki tekst o tym, co
  robi i czym ryzykuje, a nachylenie i przesunięcie są rysowane na krzywej przed zapisem. Ustawienia
  zostawiają fakty o instalacji i granice, które ją chronią. Dwa progi VT, wybrane w ustawieniach,
  są pokazane na kafelku i zmieniane tam przez własne `number.set_value` Home Assistanta; wtyczka
  nigdy ich nie czyta. Sterowanie przełącza się w ustawieniach, dokąd strona prowadzi administratora
  (I11). Tam, gdzie jest zainstalowany własny panel VT, VTherm Dashboard, wtyczka pokazuje się też w
  nim, bez żadnych ustawień (`docs/en/development/plans/plan-vd-vtherm-dashboard.md`): alarmy i
  ostrzeżenia, kocioł teraz obok rysunku instalacji, krzywa grzewcza (tylko tam, gdzie
  sterowanie ustawia wodę) oraz ostatnie 24 h na jego Overview, widoki
  strony i ustawienia we własnej zakładce oraz widżet na każdym termostacie VT. Widżety tylko
  pokazują; strony i ustawienia zapisują tak jak strona i okno ustawień, przez te same sprawdzenia.
- **Asystenci AI (MCP)** (`docs/en/development/plans/plan-m-mcp.md`): dziewięć narzędzi w zestawie
  **Assist** Home Assistanta — stan kotła, alarmy, dziennik, palnik i diagnoza, liczby z
  zakładki Analizy, krzywa grzewcza, pomieszczenia tak, jak widzi je kocioł, ciepła woda oraz obowiązujące ustawienia (I22.20; encja
  nazwana tylko wtedy, gdy jest udostępniona, temat główny i węzeł MQTT nigdy wartością) — dla
  serwera MCP Home Assistanta albo
  agenta rozmowy z modelem językowym. Tylko czytają: żadne nie zmienia kotła, sterowania,
  ustawienia ani ciepłej wody. Są dostępne, gdy któraś encja wtyczki jest udostępniona asystentom
  głosowym; narzędzie pomieszczeń mówi tylko o pomieszczeniach, których termostat VT jest
  udostępniony. To, co narzędzie odpowie, trafia do wybranego przez użytkownika dostawcy AI.
- **Ciepła woda** należy do kotła (I14.20, decyzja właściciela z 2026-11-30): kocioł grzeje ją
  według własnej zadanej i własnej histerezy załączania. Wtyczka nigdy nie zapisuje niczego do
  ciepłej wody: „grzej wodę teraz” to prośba (niżej); nigdy nie zapisuje zadanej ani włączania
  ciepłej wody i nie ma harmonogramu. Tam, gdzie kocioł grzeje ciepłą
  wodę, użytkownik może wskazać, każde opcjonalnie: temperaturę ciepłej wody (OpenTherm ID 26),
  zadaną potwierdzoną przez kocioł (ID 56), ciepłą wodę włączoną przez mastera oraz histerezę
  załączania kotła, której nie przenosi żaden ID OpenTherm („histereza załączania” w EMS-ESP); a
  także własne elementy sterujące: encję, która zmienia zadaną (liczba, pole liczbowe,
  podgrzewacz wody albo klimat, nigdy encja VT) i włączanie ciepłej wody (przełącznik, lista wyboru albo pomocnik włącz/wyłącz).
  Kafelek ciepłej wody na stronie pokazuje temperaturę,
  potwierdzoną zadaną, zakres kotła, to, czy kocioł grzeje teraz wodę, ostatnie ładowanie i
  dzisiejsze — przy zasobniku z priorytetem czas, w którym pokoje stały —, a bez histerezy kotła tę,
  którą pokazują ostatnie ładowania (ich mediana, w przybliżeniu, od trzech ładowań, tylko przy
  zasobniku). Mówi wprost, gdy ciepła woda jest wyłączona w kotle lub w bramce, bez zgłoszenia do
  naprawy: ludzie wyłączają ją celowo. Administrator używa własnych elementów sterujących
  użytkownika ze strony akcjami samego Home Assistanta, w granicach samej encji, tak jak zrobiłaby
  to karta pulpitu; po zmianie kafelek czeka na potwierdzoną zadaną kotła, a po dwóch minutach mówi
  „kocioł nie potwierdził”. Gdy formularza zadanej nie widać, kafelek mówi dlaczego: nie wskazano
  encji, encja jest niedostępna albo nie podaje zakresu.
- **„Grzej wodę teraz” jako prośba** (I22, decyzje właściciela z 2026-12-08). OpenTherm nie ma
  polecenia „ładuj teraz”, a każdy interfejs kotła robi to po swojemu; bramka trzyma każdy zapis w
  pamięci, która się zużywa. Dlatego naciśnięcie tylko prosi: włącza się czujnik binarny wtyczki
  „Ciepła woda: prośba o grzanie teraz”, a reaguje na niego własna automatyzacja użytkownika —
  zadana podniesiona przez encję użytkownika (przykłady przewodnika dla każdego interfejsu), własne
  polecenie interfejsu tam, gdzie naprawdę ładuje na wywołanie, skrypt.
  Naciśnięcie — kafelek strony, przycisk wtyczki albo akcja `vtherm_smart_boiler.heat_hot_water_now`,
  która nie przyjmuje żadnego pola; osoba potrzebuje administratora — jest odrzucane, z powodem,
  gdy typ kotła nie grzeje ciepłej wody, prośba jest włączona albo kocioł już ładuje („ciepła woda
  aktywna” włączona, w granicach swojej reguły 2 godzin). Wtyczka sama gasi prośbę, więc nigdy nie
  zostaje włączona: gdy „ciepła woda aktywna” się włączy (ładowanie ruszyło) albo po 5 minutach
  (bez ładowania, gdy sygnał pokazuje wyłączenie, nie wiadomo bez sygnału), liczonych na zegarze
  monotonicznym Home Assistanta; zatrzymanie kończy ją jako przerwaną, a po restarcie wraca
  wyłączona. Każdy koniec wysyła raz zdarzenie, także koniec znaleziony przy starcie po awarii, więc
  przywracaniu użytkownika wystarcza jeden wyzwalacz (I25.1). Kafelek pokazuje „prośba o”,
  „grzeje od”, „bez ładowania w ciągu 5 minut” albo powód odmowy; dziennik zapisuje każdą prośbę i jej wynik. Wtyczka niczego przy tym nie zapisuje do
  kotła. Wbudowane uruchomienie z I14.21 (od 0.2.3-beta.3 do 0.2.3-beta.6), które podnosiło zadaną o
  histerezę załączania + 1 K przez encję użytkownika i ją przywracało, zniknęło, tak samo jak pole
  skryptu lub przycisku „grzej teraz” użytkownika (decyzje 2 i 3): pierwszy start nowej wersji
  zapisuje raz zadaną, którą wciąż jest winien magazyn starego uruchomienia, sprawdzaną z
  potwierdzoną zadaną, a gdy to się nie uda, zgłoszenie podaje wartość.

**Podstawa sterowania — od pierwszego wydania ze sterowaniem**

**Brakujące dane** (zasada użytkownika z 2026-09-26/27). Większość instalacji dostarcza tylko część
danych wejściowych; każda funkcja działa z tym, co ma.

- Funkcja, której brakuje danych wejściowych albo które są nieznane lub niedostępne, jest pokazana
  jako nieaktywna i w przetłumaczonym tekście podaje, czego jej brakuje.
- Brak danych sam nigdy nie wyłącza grzania i sam nigdy nie blokuje kotła — z wyjątkiem danych
  łączności z kotłem: gdy nie są świeże, nic się nie zapisuje (zasada 12, wyjątek 5). Odcięcie
  zewnętrzne trzyma tę regułę: bez bieżącego odczytu temperatury zewnętrznej po godzinie krzywej
  albo ze źródła milczącego 6 godzin puszcza, a grzanie idzie za VT (wyjątek 6). Limit otwartych
  zaworów łamie tę regułę celowo i tylko tam, gdzie włączył go użytkownik: zawór, którego nie da się
  odczytać, liczy się jako zamknięty, a grzanie jest zablokowane tak długo, jak długo to trwa
  (wyjątek 8). Zapisana najkrótsza przerwa, której nie da się użyć, to nie taki przypadek:
  wyłącza przerwę, a sterowanie działa (wyjątek 9).
- Ustawienie, którego formularz wymaga przed startem sterowania, może zostawić sterowanie
  niedostępne: zaciski termostatu (decyzja 1), nadający się do użycia włącznik grzania (decyzja 11),
  zaznaczenie przekaźnika „osobny styk” (odpowiedź G) oraz, dla wpisu bramki zrobionego przed 0.2.2,
  odpowiedź o jej zaciskach termostatu (odpowiedź K: sterowanie pozostaje zatrzymane, z komunikatem
  z prośbą o tę odpowiedź). Działa wtedy monitor, a kocioł zostaje przy własnym sterowaniu lub
  termostacie — to nie jest wyłączenie grzania z powodu braku danych.
- Gdy dana wejściowa znika, kiedy wtyczka steruje, funkcja, która jej używa, staje się nieaktywna,
  a sterowanie trwa z tym, co zostało; na przykład pokój, którego termometr jest niedostępny,
  przestaje oceniać krzywą, a jego wezwanie nadal się liczy.
- Jedna encja przypisana do dwóch sygnałów: zatrzymuje ją pierwszy sygnał, a późniejszy odpada
  (nieaktywny, z podaną nazwą); sterowanie dostaje blokadę, a formularz tego odmawia — nigdy błąd,
  który zatrzymuje wpis, dzięki czemu monitor i należne oddanie sterowania działają dalej.
- Trzy wymienione wyjątki od zasady 12 zatrzymują grzanie przy braku danych: utrata łączności
  z kotłem (oddanie sterowania po 5 min, które w układzie samodzielnym zatrzymuje grzanie;
  przekaźnik dostaje alarm i nie oddaje sterowania); każda strefa VT wciąż nieznana po okresie
  karencji albo decyzja VT nieznana (pomocnik ani włączony, ani wyłączony), gdy nie ma
  działającego termostatu (niżej); oraz, tylko gdy użytkownik włączył limit otwartych zaworów,
  zablokowanie grzania przez ten limit.
- Instalacja, która nie daje żadnego potwierdzenia — ani sygnałów kotła, ani własnego zgłaszanego
  stanu przekaźnika — dostaje tylko monitor. Wyjątkiem jest przekaźnik, który nie zgłasza własnego
  stanu: jest sterowany ślepymi powtórzeniami i pokazany jako „sterowany bez potwierdzenia”.

Jak sterowanie podejmuje decyzje (zasada 12):

- Grzanie włącza się i wyłącza według decyzji VT przy każdym kroku sterowania (10 s) i od razu,
  gdy pomocnik się zmieni: włącza od razu, wyłącza, gdy „wyłącz” VT trwa przez czas
  przytrzymania (I12.23, I17.1, I26.2; niżej). Gdy „wyłącz” VT jest przytrzymywane, stan
  sterowania pokazuje powód `vt_off_held`, nie `demand`: VT już nie prosi, a wtyczka trzyma
  (W46). Długość zostaje w `vt_off_hold_s`. Powód nazywa przytrzymanie; nie decyduje o tym, co
  jest zapisywane. Odstęp decyzji (opcja, domyślnie 5 min) dotyczy tylko temperatury wody.
- **Przytrzymania nie zapalają palnika, gdy płomień jest znany** (I26.1, decyzja właściciela z
  2026-12-09): „wyłącz” VT jest przytrzymywane, a opóźnienie włączenia VT podtrzymywane, tylko
  gdy płynie ciepło — płomień pali się bez ciepłej wody (S-24). Płomień zgaszony albo ciepła woda włączona
  przy „wyłącz” VT albo w kroku, w którym widać odliczanie VT: nic nie jest przytrzymywane,
  decyzja VT działa od razu. Zgaśnięcie płomienia albo start ciepłej wody w czasie przytrzymania
  kończy je w tym kroku. Płomień nieznany (nie wybrano sygnału, niedostępny, nieświeży ponad swój
  limit wieku): oba przytrzymania działają według czasu — „wyłącz” VT przez przytrzymanie
  obowiązujące (domyślnie 120 s), przytrzymanie przez opóźnienie VT przez opóźnienie VT i 30 s,
  najwyżej 630 s — i dalej idzie tylko ścieżka przekaźnika, więc przy przekaźniku przytrzymanie
  może znów zapalić palnik (zasada 12). Tak samo po poleceniu, które zachowuje okres
  rozpoznania. Gdy płomień jest znany, przytrzymanie tylko pozwala trwać paleniu, które już trwa.
- **Długość przytrzymania z danych instalacji** (I26.2, decyzja właściciela z 2026-12-09;
  wartości tymczasowe). Próbki: każde „wyłącz” VT (pomocnik wł. → wył.) z ostatnich 7 dni,
  przy którym płynęło ciepło; jego powrót to następne „włącz” pomocnika minus opóźnienie
  włączenia VT z jego ustawień (0, gdy go nie ma), nie mniej niż 0 — chwila, gdy pokoje znów
  zawołały. Powrót w ciągu 180 s się liczy; późniejszy albo żaden to prawdziwe zatrzymanie.
  „Wyłącz”, przy którym stan pomocnika, płomień albo ciepła woda nie były znane, nie jest próbką.
  Mniej niż 20 próbek albo nieznane opóźnienie VT (powrotów nie da się wtedy odróżnić od
  odliczania samego VT): wartość domyślna, 120 s. Powroty w co najmniej 1 na 3 próbki: 80.
  percentyl powrotów, zaokrąglony w górę do 10 s, w granicach 30–180 s. Rzadziej: bez
  przytrzymania (0 s), gdy VT ma opóźnienie włączenia, 30 s, gdy go nie ma. Wyliczane przy starcie i raz na dobę; zmienia się najwyżej
  o 30 s na dobę w stronę nowej wartości, na początku od domyślnej. Pokazywane w Stanie
  sterowania (`vt_off_hold_s`; `vt_off_hold_source`: `default`, `learned`, `minimum`, `none`),
  w diagnostyce (próbki, powroty i ich udział), przez narzędzie **Ustawienia** asystentów AI
  wśród wartości, które wtyczka wylicza, i w dzienniku, gdy się zmienia. „Wyłącz”, które wtyczka
  zrobiła sama, wstrzymując grzanie (limit otwartych zaworów, odcięcie zewnętrzne, najkrótsza przerwa), nie jest próbką:
  także takie, które przyszło w ciągu 10 s po początku wstrzymania wtyczki. Gdy wstrzymanie zaczyna
  się po „wyłącz” VT i trzyma z dala ciepło, którego ktoś chce, jego początek liczy się jako powrót
  dopiero po co najmniej 30 s, w których wtyczka ani nie grzała, ani nie trzymała z dala chcianego
  ciepła; wstrzymanie, które zaczyna się, gdy kończy się palenie, nie jest żadnym (W61). Podtrzymanie przez
  opóźnienie włączenia VT zachowuje własną granicę (niżej).
- **Przez opóźnienie włączenia VT** (I23, decyzja właściciela z 2026-12-08): gdy poprzedni krok
  grzał — „włącz” z decyzji o grzaniu, przytrzymane „wyłącz” VT albo polecenie, które okres
  rozpoznania zachowuje po starcie — a zdarzenie VT mówi, że odlicza ono opóźnienie, z wyłączonym
  pomocnikiem, grzanie trwa, aż VT włączy pomocnika: najwyżej tyle, co opóźnienie VT z jego
  ustawień (najwyżej 600 s, zakres samego VT) i 30 s od ogłoszenia odliczania przez VT (wartość
  tymczasowa). Przytrzymanie „wyłącz” VT kończy się tylko przejściem w to podtrzymanie, nigdy
  w „wyłącz”, gdy VT już odlicza: przerwa na przełomie cyklu — „wyłącz” VT bez wołającego pokoju,
  a potem odliczanie, gdy pokoje znów zawołają — nie ma kroku, w którym palnik mógłby zgasnąć. Gdy
  się skończy, „wyłącz” VT działa ze zwykłym przytrzymaniem, liczonym od początku „wyłącz”. Na
  końcu okresu rozpoznania po starcie „grzej”, które ten okres zachował, liczy się jak „włącz” VT:
  „wyłącz” VT jest wtedy przytrzymywane od końca okresu, a jeśli VT w tym czasie ogłosi
  odliczanie — przechodzi w podtrzymanie przez nie (decyzja właściciela z 2026-12-08); nie na końcu
  okresu, który zaczęło przeładowanie VT. Nic
  nie jest podtrzymywane wbrew „Stopped”, własnej usterce kotła, odcięciu zewnętrznemu, limitowi
  otwartych zaworów, najkrótszej przerwie (każde od razu kończy to podtrzymanie i przytrzymanie
  „wyłącz” VT), wyłączeniu
  sterowania, oddaniu
  kotła, nieznanej decyzji VT ani opóźnieniu VT, gdy wtyczka nie grzała (najpierw otwierają się
  zawory); przy opóźnieniu VT równym 0 albo nieznanym nic nie jest podtrzymywane. Stan sterowania
  pokazuje powód `activation_delay_held` (nigdy obok `vt_off_held`), **Wezwanie do grzania**
  zostaje włączone, a dziennik to
  odnotowuje.
- **O tym, czy grzać, decyduje VT** (I12, decyzja użytkownika z 2026-11-25). Kocioł centralny VT,
  ustawiony w VT z własnymi progami (wołające urządzenia, łączna moc) i opóźnieniem włączenia,
  przełącza pomocnika (`input_boolean`), którego tworzy się samodzielnie i wybiera we wtyczce;
  wtyczka idzie za stanem pomocnika i zdarzeniem kotła centralnego VT. Sterowanie jest zablokowane
  bez pomocnika, dopóki kocioł centralny VT nie jest ustawiony (zaznaczony, z oboma poleceniami),
  i dopóki jego polecenia przełączają coś innego niż pomocnika — kotłem sterowałyby wtedy dwa
  sterowniki; zgłoszenie w Naprawach podaje, co przełączają, i wskazuje ścieżkę przez przekaźnik
  jako wyjście. Wtyczka liczy wołające pokoje — do pokazania i do powodu wezwania „pokoje wołają,
  kocioł centralny VT nie”: pokój woła, gdy VT mówi, że jedno z jego urządzeń działa; gdy VT nie
  podaje stanu urządzenia, według zasady samego VT — zawór choć trochę otwarty, a bez zaworu cykl
  pracy powyżej 0; pokój, którego zaworem steruje VT, tylko przy udziale powyżej 0 (§5, „Kto
  wzywa”). Pomocnik wyłączony przez własne „bez ciepła” wtyczki (niżej) nigdy nie jest pokazany jako
  „kocioł centralny VT nie”: powodem jest wtedy wstrzymanie przez wtyczkę. Własne zapotrzebowanie wtyczki — progi liczby, urządzeń, mocy i otwarcia, z ich
  sprawdzeniami i alarmem „kryterium zapotrzebowania nie ma danych” — zniknęło w I12.8; wpis, który
  miał któryś z nich ustawiony, dostaje zgłoszenie z tymi wartościami, do ustawienia w VT.
- Pokój liczy się tylko wtedy, gdy jego stan jest znany: termostat, którego VT nie przekazał
  wtyczce albo nie uruchomił — przed pierwszym `refresh_state` VT w menedżerze wtyczki — jest
  nieznany, także po okresie rozpoznania, nigdy „bez zapotrzebowania” (decyzja 1
  z `docs/en/development/plans/plan-0.2.3.md`). Uruchomiony pokój, którego tryb to „off”, nie woła
  (S-34). Zrzut mocy wyłącza jego urządzenia, więc nie woła. Pokój w trybie „auto” lub heat_cool
  woła tylko wtedy, gdy mówi tak jego akcja; gdy akcja nie jest znana — według jego zaworu albo
  wypełnienia.
- **Okres rozpoznania** (decyzja 3): po starcie Home Assistanta albo przeładowaniu VT, aż każdy
  pokój się zgłosi — VT uruchomił jego termostat i go przekazał — najwyżej 10 min; do tego czasu
  pokoje to te, które wtyczka znała (jej magazyn pokoi). W tym czasie nie zapada żadna nowa
  decyzja, poza dwiema, które wyłączają zachowane „grzej” do końca okresu: przy własnej usterce
  kotła i, gdy limit otwartych zaworów jest włączony, od chwili, gdy on wstrzymuje (niżej). Jeśli wtyczka sterowała kotłem przed restartem — także po czystym restarcie, który oddał
  sterowanie — jej ostatnie polecenie jest zachowane albo od razu przywrócone, razem
  z podtrzymaniami, gdy zapamiętane życzenie to „sterowanie włączone”, nie trzyma się żaden
  zatrzask ani błąd wewnętrzny, opcje sterowania są takie same jak te, z którymi przejęto
  sterowanie, i nie trzyma się żadna inna blokada; dopóki cel zapisu i łączność z kotłem nie są
  dostępne, nic się nie zapisuje, a przywrócenie czeka, i łączność, która jeszcze się nie
  zgłosiła, nigdy nie zamienia przywrócenia w oddanie sterowania. Gdy któryś warunek zawodzi,
  najpierw następuje należne oddanie sterowania; tam, gdzie sterowanie nie trzymało kotła, wtyczka
  czeka. Utracony lub uszkodzony magazyn danych: wtyczka zakłada, że sterowała, i najpierw oddaje
  sterowanie (odpowiedź K).
- **Okres karencji:** pokój, który staje się nieznany, gdy VT działa, zachowuje swoją ostatnią
  odpowiedź przez 10 min; potem odpada i decydują pokoje znane (to zmienia N3 z 2026-09-25). Pokój
  wciąż nieznany, gdy kończy się okres rozpoznania, nie ma ostatniej odpowiedzi i odpada od razu.
  Temperatura pokoju ocenia krzywą — długie palenie i strefę krytyczną — tylko wtedy, gdy można jej ufać (I12, decyzja 8): nie wtedy, gdy VT prowadzi ten
  termostat w trybie bezpieczeństwa (zdarzenie bezpieczeństwa VT), gdy jego termometr wskazany
  w ustawieniach VT jest niedostępny lub nieznany, ani zanim VT zmierzy pokój po starcie wtyczki.
  Jego wezwanie nadal liczy się tak, jak pokazuje je VT; **Stan sterowania** go wymienia, a alarm
  się nie pojawia (alarm o strefie nieznanej albo bez czujnika, S-35, zniknął w I12.10). Nierealna
  temperatura pokojowa jest nieznana; jedna reguła wiarygodności obsługuje każdy odczyt pokoju, od
  −30 do 45 °C (S-06; tymczasowo).
- **Każdy pokój nieznany** po tym czasie albo decyzja VT nieznana (pomocnik ani włączony, ani
  wyłączony): nic nie prosi o ciepło (decyzja 3). Gdy jest **działający termostat**, kocioł jest
  mu oddany albo własnemu sterowaniu kotła. Działający termostat to: bramka z termostatem OpenTherm
  zadeklarowanym na jej zaciskach; ścieżka encji z zaznaczeniem „kocioł ma własny regulator
  pokojowy” (na przykład regulator pokojowy EMS na magistrali); albo ścieżka przekaźnika z tym
  zaznaczeniem i stanem spoczynku „on” (przekaźnik jest stykiem wezwania do grzania kotła). Nic
  innego się nie liczy: nie przekaźnik spoczywający w „on” bez zaznaczenia, nie zaznaczenie ze
  stanem spoczynku „off”, nie wartość oddania sterowania określona jako „wznawia się własne
  sterowanie urządzenia” bez zaznaczenia. Zaznaczenie nie jest oferowane przy bramce (odpowiedzi F,
  M). Bez działającego termostatu wtyczka nie grzeje — jej zwykłe „wyłączone”, dla przekaźnika
  przekaźnik wyłączony, nigdy jego stan spoczynku — bez oddania sterowania; obieg prowadzony
  przez inną automatykę, który prosi o ciepło, nadal grzeje (siódmy wyjątek od zasady 12).
  Tak czy inaczej
  pojawia się alarm — „żadna strefa nie jest znana” albo „decyzja VT nieznana” — i zgłoszenie
  naprawy, także przy samym monitorze — błąd tam, gdzie grzanie się zatrzymuje, ostrzeżenie po
  oddaniu sterowania albo przy samym monitorze — a sterowanie wznawia się samo, gdy pokój albo
  pomocnik znów odpowie (po oddaniu sterowania: tymczasowo). To zastępuje „grzej według
  krzywej, gdy żadna strefa nie jest znana”, bez względu na temperaturę zewnętrzną.
- Tryb centralny VT (Auto, Stopped, Heat only, Cool only, Frost protection) działa przez VT: VT
  stosuje go do termostatów, które za nim idą, a jego kocioł centralny decyduje według tego, o co
  proszą. „Stopped” to nie oddanie sterowania (decyzja użytkownika z 2026-09-25): sterowanie trwa,
  a gdy nic nie woła, VT trzyma pomocnika wyłączonego, więc grzanie pozostaje wyłączone — nic wtedy
  nie grzeje przeciw mrozowi, bo ochrona przed mrozem należy do VT (I12.10). Wtyczka sama nie czyta
  trybu centralnego VT; czyta przez `vtherm_api` powód wyłączenia każdego pokoju, a gdy VT trzyma
  każdy pokój wyłączony przez tryb centralny („Stopped”), wykonuje „wyłącz” VT od razu, bez
  przytrzymania przeznaczonego na granice cykli VT (decyzja właściciela z 2026-12-07).
- Lato i zima pochodzą z VT. Gdy strefy VT są wyłączone, nic nie woła i kocioł nie grzeje.
  Dodatkowo odcięcie zewnętrzne wstrzymuje centralne ogrzewanie powyżej temperatury na zewnątrz
  (zasada 12, wyjątek 6; decyzje właściciela z 2026-12-18): przełącznik oparty na bieżącej
  temperaturze zewnętrznej, w ciągu doby, a nie sezonowy przełącznik z prognozy (FC1, §9, zostaje
  skreślone). Monitor trzyma próg grzewczy budynku, do liczenia stopniodni.
- **Odcięcie zewnętrzne** (W33). Opcja jest w „Trybie sterowania” na obu poziomach
  szczegółowości, ukryta przy samym monitorowaniu; domyślnie włączona przy 20 °C z pasmem 1 K.
  Próg 10–30 °C co 0,5; pasmo 0,5–3 K; punkt powrotu, czyli próg minus pasmo, nigdy poniżej
  9 °C. Porównuje skuteczną temperaturę zewnętrzną krzywej (niższą z bieżącego odczytu i jego
  średniej). Gdy wstrzymuje, wezwanie VT — także przeciwmrozowe — nie daje ciepła: sterowanie
  zapisuje to, co zapisuje „wyłączone” VT, ciepła woda nie jest ruszana, a obieg prowadzony przez
  inną automatykę nadal grzeje. Wstrzymanie zaczyna się powyżej progu, a kończy przy progu
  pomniejszonym o pasmo albo niżej; pomiędzy stan zostaje. Brak danych: utracony czujnik trzyma
  ostatnią wartość przez godzinę krzywej, potem odcięcie puszcza albo decyduje encja pogody, gdy
  ją wybrano (od razu, dopóki sterowanie trzyma czujnik pominięty jako zawieszony albo zbyt
  ciepły, także po restarcie);
  źródło dostępne, ale milczące przez 6 godzin, jest puszczane; brak bieżącego odczytu to brak
  wstrzymania, nigdy średnia dobowa. Zapisana wartość, której nie da się użyć, wyłącza
  odcięcie, sterowanie działa, a zgłoszenie naprawy ją nazywa. Samo odcięcie niczego nie zapisuje:
  po restarcie wstrzymuje ponownie po okresie rozpoznania. Ustalenie, że czujnik jest pominięty,
  należy do sterowania i jest zapisane z jego stanem. Widać je jako status `outdoor_cutoff`
  (`off`, `holding`, `below`, `no_live_reading`, `invalid`) z czasem, progiem i pasmem, jako
  czujnik binarny „Odcięcie zewnętrzne”, w dzienniku (początek i koniec) i na stronie. Analizy
  monitora (postoje, starty, przerwy) pomijają jego okresy, a dopasowanie strat ciepła budynku
  pomija całe doby, w których wstrzymywało, gdy VT wołał. Auto-TPI VT niczego się nie uczy, gdy
  kocioł centralny VT jest wyłączony. Od VT 14 wtyczka mówi VT, że wstrzymuje grzanie, więc ten
  kocioł się wyłącza i nic nie uczy się z cykli bez ciepła (W61, niżej); gdy odcięcie puści, VT od
  nowa odczekuje swoje opóźnienie włączenia. Starszemu VT nie da się tego powiedzieć: jego kocioł
  zostaje przy odcięciu włączony, a Auto-TPI może uczyć się z takich cykli; mówi o tym przewodnik
  użytkownika.
- **Limit otwartych zaworów** (W61, zgoda właściciela z 2027-01-01; zasada 12, wyjątek 8). Opcja
  „Start dopiero przy otwartych zaworach” jest w „Trybie sterowania” na obu poziomach szczegółowości,
  ukryta przy samym monitorowaniu. To wybór jednej z dwóch odpowiedzi: „Nie, tylko alarm”, ustawiona
  na początku, nie rusza grzania i tylko alarm braku przepływu mówi o wodzie bez drogi;
  „Tak, blokada i alarm” włącza obok niego ten limit. Ostrzeżenie przychodzi przy obu odpowiedziach,
  tam, gdzie pozwalają na to jego sygnały, a formularz mówi, gdzie przyjść nie może. Wybór jest
  pokazany tylko tam, gdzie VT pyta wtyczki o swój kocioł (od VT 14); przy starszym VT ostrzeżenie
  działa samo. Już zapisany limit zostaje pokazany i działa dalej, więc powrót do starszego VT
  nie zabiera ochrony. Nie da się go wybrać, gdy żaden pokój nie umie podać otwarcia ani gdy VT nie
  przekazał jeszcze pokoi, jak przy pierwszej konfiguracji. Działa tak samo na ścieżce wody i na
  przekaźniku, i tylko wtedy, gdy wtyczka steruje kotłem.
  - *Suma.* Każdy zawór liczy się według własnego otwarcia, w procentach: dwa zawory po 20 % to 40.
    Zawór otwarty na 5 % lub mniej albo nie szerzej niż w położeniu, w którym VT zostawia go po
    zamknięciu, liczy się jako 0. Urządzenie wskazane przez dwa pokoje liczy się raz. Przekaźnik liczy
    się jako 100, gdy jest włączony przez czas otwierania swojego siłownika, a jako 0 od razu po
    wyłączeniu. Ten czas to dłuższy z dwóch: własne pole wtyczki i opóźnienie włączenia kotła w VT,
    najwyżej 5 minut z niego. Zawór, którego nie da się odczytać, od razu liczy się
    jako 0. Za zaworem mieszającym, który prowadzi wtyczka, pokoje liczą się jako 0, dopóki ten zawór
    jest zamknięty dla bezpieczeństwa, a do startu liczą się, gdy któryś z nich woła.
  - *Start i stop.* Grzanie rusza tylko przy sumie równej liczbie startu lub wyższej, także po
    zatrzymaniu z sumą pomiędzy obiema liczbami. Gdy już działa, trwa aż do liczby stopu, razem
    z ponownymi zapłonami samego kotła; poniżej niej przez cały czas czekania grzanie się wyłącza.
    Liczba startu musi być co najmniej o 10 wyższa od liczby stopu.
  - *Każdy zawór zamknięty.* Gdy każde urządzenie jest odczytane i każde jest zamknięte przez 3 minuty
    bez przerwy, grzanie wyłącza się wtedy, także gdy ustawiony czas czekania jest dłuższy: blokada
    nigdy więc nie przychodzi później niż ostrzeżenie. Włączony przekaźnik i zawór trzymany otwarty
    dla pompy to droga dla wody. Gdy jakiegoś urządzenia nie da się odczytać, gdy pokój żadnego nie
    wskazuje albo nigdy nie mówi o swoim otwarciu oraz przy zaznaczonym obejściu lub sprzęgle
    hydraulicznym, liczy się tylko ustawiony czas czekania.
  - *Przekaźnik, który jeszcze się otwiera.* Gdy brakuje tylko czasu otwierania siłownika, to zwykły
    start, a nie wstrzymanie: powód to `valves_opening`, a ten czas biegnie razem z opóźnieniem VT.
  - *Obieg prowadzony przez inną automatykę*, który prosi przez encję, może mieć zaznaczone „Ma własną
    drogę dla wody”: jego żądanie omija wtedy limit, dla zasobnika, którego zawór jest otwarty, gdy on
    prosi. Opcjonalna encja „Jego droga jest otwarta” przepuszcza je tylko wtedy, gdy jest włączona
    albo otwarta. Encja, której nie da się odczytać, blokuje grzanie tak jak nieodczytany zawór,
    a alarm wymienia obieg. Bez zaznaczenia zasobnik zostaje zimny, dopóki zawory pokoi są zamknięte,
    przez całe lato; przy błędnym zaznaczeniu kocioł grzeje na zamknięty zawór. Obieg, który prosi
    tylko przez swoje pokoje, czeka razem z nimi.
  - *Po starcie.* To, czego jeszcze nie odczytano, liczy się jako 0, więc nic nowego na tym nie rusza.
    „Grzej” zachowane sprzed startu trwa, a jego czas czekania zaczyna się, gdy odczytano każde
    urządzenie, najpóźniej po 10 minutach. Gdy VT się przeładowuje, urządzenia, które wskazał
    ostatnio, są czytane dalej. Palenie zachowane dla obiegu z własną drogą (zasobnika) nie jest
    paleniem dla pokoi: trwa, dopóki ten obieg prosi, a gdy jego żądania jeszcze nie da się
    odczytać, najwyżej 10 minut. Za zaworem mieszającym, który prowadzi wtyczka, gdy VT nie podaje
    żadnego z pokoi obiegu, droga obiegu liczy się jako otwarta tylko przez 10 minut, potem jako
    zamknięta: pokój z martwym urządzeniem nigdy nie zostaje uruchomiony i trzymałby kocioł bez końca.
  - *Pokoje za małe na samodzielne grzanie* (W66). Lista użytkownika, na początku pusta, oferowana razem
    z blokadą. Są na niej pokoje, które podają otwarcie i nie są poza kotłem celowo; formularz odrzuca
    listę, która nie zostawia żadnego innego takiego pokoju.
    - *Ograniczenie.* Otwarcia oznaczonych pokoi razem liczą się najwyżej tyle, ile otwarcia pozostałych
      pokoi razem, a cała suma wynosi 0, gdy otwarty jest oznaczony pokój, a żaden z pozostałych.
      Grzejnik poza kotłem celowo dodaje swoje otwarcie jak przedtem, ale nie jest pokojem, na który się
      czeka; urządzenie wskazane przez pokój oznaczony i nieoznaczony liczy się jako należące do
      nieoznaczonego. Dotyczy to startu i palenia. Przy starcie 50 i stopie 25 pozostałe pokoje
      potrzebują 25, żeby ruszyć, i 12,5, żeby grzać dalej. Gdy otwarte są tylko oznaczone pokoje, nic
      nie rusza, a palenie trwa przez czas czekania i staje. Otwarty zawór oznaczonego pokoju to droga
      dla wody, więc 3 minuty z „każdy zawór zamknięty” nie biegną.
    - *Powód.* `small_rooms_wait`, gdy grzanie wstrzymują same oznaczenia: gdy każdy włączony przekaźnik
      policzyć w pełni, bez nich suma osiągnęłaby liczbę startu, a z nimi nie. Inaczej jest to
      `valves_too_closed`. Zablokowanie jest tylko tam, gdzie byłoby i bez oznaczeń.
    - *Kiedy żadne oznaczenie się nie liczy.* Gdy nie został żaden nieoznaczony pokój, który podaje
      otwarcie (taki, którego VT nie uruchomił albo który jest w VT wyłączony jako encja, liczy się jako
      obecny tylko przez 10 minut po starcie wtyczki); i gdy przyczyna zablokowania jest w reszcie domu: nieoznaczony pokój prosi, a jego
      otwarcia nie da się odczytać albo nigdy go nie podaje, albo nie da się odczytać drogi obiegu.
      Włączony przekaźnik oznaczonego pokoju nadal pozwala wtedy domowi grzać.
    - *Blisko zamarzania* (W67; `core/near_freezing.py`). Zakładka „Pokoje i limity”, zaraz po „Trybie
      sterowania”, w obu przepływach, pokazywana tam, gdzie sterowanie jest dostępne, a blokada zapisana,
      ma dwie listy pól wyboru, po jednym przy każdym pokoju, według jego nazwy: pokoje za małe na
      samodzielne grzanie (na początku żaden) i „Nie respektuj limitów poniżej 7 °C”, **na początku
      wszystkie pokoje**; zapisywane są pokoje niezaznaczone (`valve_guard_frost_kept`), więc pokój,
      który VT przekaże później, zdejmuje limity. Pokój jest blisko zamarzania od odczytu poniżej 7 °C, aż
      do odczytu 9 °C lub więcej, równo znaczy równo. Każde z tych dwóch mówi tylko prawdziwy odczyt:
      świeży, od −30 do 45 °C i zaufany, albo zmierzony przez VT mniej niż godzinę temu. Bez niego to, co
      było znane, zostaje na godzinę, potem pokój nie jest blisko zamarzania: termometr, którego nie ma,
      nigdy nie zdejmuje limitów na długo. Taki, który się zawiesił ze starą wartością, jest brany za
      dobry, dopóki VT go za taki uważa.
      Pokój zdejmuje limity, gdy jest blisko zamarzania, prosi o ciepło, nie jest celowo poza kotłem,
      nie ma go na liście tych, które limity zachowują, a jego własna droga nie jest na pewno zamknięta:
      woda przez nią przechodzi (zawór mieszający zamknięty dla bezpieczeństwa jej nie daje), a któryś jego
      zawór jest otwarty ponad 5 %, albo nie da się go odczytać, albo jego przekaźnik jest włączony i jeszcze
      się otwiera. Wystarczy jeden pokój. Gdy zdejmuje, żadne oznaczenie się nie liczy, nic się nie
      blokuje, palenie trwa bez obu czasów oczekiwania, a przed startem stan to `free` albo `opening`.
      Kończy się od razu, gdy ostatni pokój przestanie: palenie nie jest wtedy ucinane, trzyma je suma
      poniżej sumy stopu po czasie oczekiwania. Alarm blokady kończy się z blokadą, także gdy VT nie woła.
      To tylko przepuszcza wezwanie i nigdy nie uruchamia grzania: wezwanie VT albo Zone Boiler Demand
      jest nadal potrzebne, a wtyczka nie chroni przed zamarznięciem. Zostają: najkrótsza przerwa, odcięcie
      zewnętrzne, tryb VT „Zatrzymany”, usterka kotła, zawór mieszający zamknięty dla bezpieczeństwa,
      alarm braku przepływu i zgłoszenia o zaworze, którego nie da się odczytać. Gdy każdy zawór jest na
      pewno zamknięty, kocioł nie rusza. 7 °C to domyślny preset mrozu w VT; pokój na nim nigdy nie dojdzie
      do 9 °C i zdejmowałby limity przy każdym wezwaniu, więc należy go odznaczyć. Nic z tego nie jest
      zapisywane: obserwacja żyje tylko w pamięci. Mówią o tym karta „Otwarte zawory” na stronie, atrybut
      `limits_lifted_by` czujnika „Grzanie wstrzymane”, diagnostyka i narzędzia asystentów.
    - *Co się nie zmienia.* Alarm braku przepływu, zawory trzymane otwarte dla pompy (W9) i to, co jest
      zapisywane do kotła.
    - *Zapisane wartości.* Lista, której nie da się użyć, nic nie oznacza, wpis, który nie jest
      identyfikatorem encji, jest pomijany, a dziennik systemowy to mówi: sam limit działa dalej.
  - *Kolejność.* Najpierw własna usterka kotła, potem najkrótsza przerwa (niżej), obieg z własną
    drogą, limit, odcięcie zewnętrzne, a decyzja VT na końcu; liczy się ona jako „wyłącz”, gdy wołają
    już tylko trzymane zawory (W9, niżej). Gdy wstrzymują dwa naraz, pokazany jest powód wyższego, a grzanie wraca,
    gdy nie wstrzymuje żaden. Wstrzymanie jest pokazanym powodem tylko wtedy, gdy ktoś chce ciepła;
    zablokowanie jest wymieniane zawsze.
  - *Co o tym mówi.* **Stan sterowania** i **Wezwanie do grzania** z powodami `valves_too_closed`,
    `small_rooms_wait` (oznaczone pokoje czekają na inne), `valves_not_known` (zablokowanie) i `valves_opening`; „Nie daje ciepła” (§5); czujnik binarny
    „Grzanie wstrzymane” (niżej); alarm „Grzanie zablokowane: nie da się odczytać zaworu” ze
    zgłoszeniem naprawy i zdarzeniem `vtherm_smart_boiler_valve_lock` na początku i na końcu (`type`
    `start` albo `end`, pokoje, zawory i obiegi, suma i limit); ostrzeżenie o zaworze lub przekaźniku,
    którego nie da się odczytać od 10 minut, i drugie o pokojach, które czekają od godziny, nigdy o oznaczonym; karta
    „Otwarte zawory” na stronie, dziennik (początek wstrzymania, zmiana jego przyczyny, koniec)
    i narzędzia asystentów AI. Suma jest pokazywana zaokrąglona w dół, więc nigdy nie wygląda na
    wystarczającą, gdy grzanie czeka. Gdy oznaczone pokoje czekają na inne, strona i dziennik nie podają
    liczb, bo „razem 0 %” obok włączonego przekaźnika by dziwiło; dziennik mówi o takim wstrzymaniu po 30
    minutach, a nie po 2; a długie czekanie oznaczonego pokoju nie daje ostrzeżenia, bo wtyczka steruje
    kotłem, a nie ogrzewaniem pokoi. Gdy i bez oznaczeń otwarte jest za mało, a także przy zablokowaniu, pokazywana suma liczy oznaczone pokoje w pełni, żeby
    otwarty zawór nie stał obok „0 %”; sterowanie działa według sumy ograniczonej. Przy oznaczonym pokoju
    strona mówi, że uruchamia kocioł „tylko z innymi (Twoje oznaczenie)”, a zgłoszenia, że pokój nigdy sam
    nie wezwie kotła, dla niego nie ma: tego właśnie chciał użytkownik. Start po czekaniu oznaczonego
    pokoju jest opisany tym, co go wywołało, a nie jako zwolnienie przez limit.
  - *Pokoje, których głowice nigdy nie podają otwarcia* (zwykła głowica termostatyczna): taki pokój,
    gdy woła sam, jest zawsze zablokowany. Formularz wymienia te pokoje, a zgłoszenie ma dla nich
    osobne słowa.
  - *Gdzie powrót do samego alarmu nie pomaga:* przy zaworze, który reguluje sam VT. VT nie wzywa dla niego
    ciepła, dopóki nie może go odczytać, cokolwiek robi wtyczka. Zgłoszenie to mówi.
- **„Grzanie wstrzymane”** (W61): czujnik binarny dla każdego, kto chce wiedzieć, dlaczego wtyczka
  wstrzymuje ciepło: dla automatyzacji użytkownika tak samo jak dla każdej innej wtyczki (właściciel,
  2027-01-01: jeden ogólny sposób, a nie zrobiony pod Zone Boiler Demand). Jest wszędzie tam, gdzie
  sterowanie jest ustawione, a wyłączony, gdy żadne wstrzymanie nie jest włączone. Jego kody, tak jak
  kody **Wezwania do grzania** i **Nie daje ciepła**, to interfejs: żaden nie zmienia nazwy ani
  znaczenia, mogą dojść nowe. `vtherm_api` nie ma miejsca na powód: VT słyszy tylko „nie”.
  Jest włączony, gdy sama wtyczka nie dałaby pokojom ciepła, gdyby VT wezwał, bez względu na to, czy VT
  teraz woła; w ciepłym domu z zamkniętymi zaworami jest więc zwykle włączony. `reason` to
  `valves_too_closed`, `small_rooms_wait`, `valves_not_known`, `least_pause`, `outdoor_cutoff` albo `only_held_valves`
  (wołają już tylko trzymane pokoje); `may_start` mówi, czy wezwanie VT dałoby teraz ciepło; przy
  włączonym limicie jego liczby podają `start_above`, `stop_below`, `openings_sum` (oznaczone pokoje
  z ich ograniczeniem, a przy `valves_too_closed` i `valves_not_known` w pełni) i `openings_not_known` (ilu zaworów nie
  da się odczytać); `limits_lifted_by` wymienia encje klimatu pokoi blisko zamarzania, które zdejmują
  limity (pusta, gdy żaden, brak, gdy nie wiadomo). Jest wyłączony, gdy nic nie jest wstrzymane, także przy wyłączonym albo oddanym sterowaniu; a niedostępny, nigdy wyłączony, gdy wtyczka nie wie:
  przed pierwszym krokiem sterowania, po kroku, który się nie udał, i gdy sterowanie czeka na dane.
- **VT dowiaduje się, gdy wtyczka wstrzymuje grzanie** (W61). Od wersji 14 VT pyta jedną wtyczkę, czy
  jego kocioł centralny może grzać. Wtyczka zajmuje to miejsce, gdy sterowanie jest ustawione, limit
  otwartych zaworów, odcięcie zewnętrzne albo najkrótsza przerwa jest włączone (odcięcie jest
  domyślnie) lub wtyczka może trzymać zawór otwarty dla pompy (W9; nie obok obejścia), a Zone Boiler
  Demand nie jest skonfigurowany. Odpowiada „nie”, gdy „Grzanie wstrzymane” jest włączone;
  w innym razie zostawia decyzję własnym progom VT. W najkrótszej przerwie odpowiada „nie” aż do chwili o jedno opóźnienie włączenia VT przed jej końcem, żeby
  czekanie VT i przerwa skończyły się razem; „Grzanie wstrzymane” się wtedy wyłącza, a ciepło dalej
  czeka do końca przerwy (`may_start` zostaje fałszem). Nigdy nie odpowiada „tak”, bo VT posłuchałby tego nawet
  przy „Stopped”. Po „nie” VT wyłącza pomocnika, więc Auto-TPI pomija takie cykle; cykl z ciepłem
  przez część czasu nadal jest liczony do nauki jak cały. VT przyjmuje jedną taką wtyczkę naraz:
  późniejszej odmawia, a tam, gdzie skonfigurowano Zone Boiler Demand, miejsce należy do niego. Nic,
  co chroni kocioł, nie opiera się na tej odpowiedzi: wtyczka wstrzymuje kocioł sama, kogokolwiek
  pyta VT.
- **Co robią ze wstrzymaniem analizy** (W61). Czas, w którym wtyczka nie dawała chcianego ciepła, nie
  jest ani postojem kotła, ani jego taktowaniem, ani przerwą w wezwaniu, ani czekaniem pokoju, który
  sam nie może wezwać. Palenie zakończone przez wstrzymanie nie jest nieudanym zapłonem i nic nie mówi
  o własnej histerezie kotła. Start zaraz po wstrzymaniu trwającym 2 minuty lub dłużej jest liczony
  jako start po zwolnieniu przez limit otwartych zaworów. Przerwy obiegu, który przechodzi przez
  limit (własna droga), w czasie wstrzymania nie są liczone dla pokoi: kocioł grzeje wtedy dla tego
  obiegu. Najkrótsza przerwa (W4) nigdy nie liczy się jako to, co zakończyło palenie: palenie,
  przerwa po nim i strata ciepła są czytane jak bez niej, a ciepło chciane w jej czasie liczy się jako
  wezwanie, więc nie jest to postój kotła. Wezwanie, które w niej wraca, jest powrotem wezwania VT w
  tej chwili; prośba obiegu innej automatyki nim nie jest. Start zaraz po niej ma własną nazwę „po najkrótszej przerwie”, chyba że poprzednie
  palenie zakończył limit otwartych zaworów albo limit trwał dalej po przerwie: wtedy start należy do
  limitu (z podpowiedzią, gdy to większość startów: ciepło jest znów chciane, gdy tylko przerwa
  minie, więc warto spojrzeć na progi i opóźnienie VT). Dziennik nie opisuje przerw: może ich być
  kilkadziesiąt na dobę. Czas, w którym wołają już tylko trzymane zawory (W9), nie wstrzymuje żadnego
  chcianego ciepła, więc liczy się jako postój kotła: nikt wtedy nie czeka na ciepło.
- **Najkrótsza przerwa po grzaniu** (W4, zgoda właściciela z 2027-01-01; zasada 12, wyjątek 9).
  Opcja jest w „Trybie sterowania” na poziomie zaawansowanym, domyślnie wyłączona, po polach
  limitu; z nią długość, 3 do 10 minut co 1, 5 po włączeniu. Widoczna tam, gdzie VT pyta decydenta
  (od VT 14) albo gdzie jedna jest zapisana; zapisana działa dalej i można ją wyłączyć.
  Odmowa: długość poza 3 do 10 albo brak liczby.
  - *Od czego liczy.* Od kroku, w którym wtyczka wyłącza grzanie, z jakiegokolwiek powodu poza
    oddaniem sterowania; grzanie to każde ciepło, o które prosi się kocioł, także obieg innej
    automatyki albo sam drugi obieg. Zmiana tego, kto jest ogrzewany, bez kroku bez ciepła między
    nimi, nie jest zatrzymaniem. Chwila jest zapisana z ostatnim poleceniem i oddana po restarcie,
    tylko w swojej reszcie; wyłączenie i włączenie sterowania w przerwie zostawia jej resztę — ale
    nie tam, gdzie Home Assistant uruchamia się ponownie przy wyłączonym sterowaniu: kocioł był
    wtedy oddany.
    Chwila z przyszłości (zegar cofnięty) liczy się od teraz: nigdy dłużej, niż ustawiono.
  - *Co wstrzymuje.* Każde proszące, także wezwania przeciwmrozowe i zaznaczone obiegi, na obu
    drogach. Ciepła woda nie jest wstrzymana, a przerwa liczy się pod nią. Roszczenia pokoi do wody
    zostają, więc żaden zawór mieszający nie zamyka się dla niej. Nigdy nie zatrzymuje palenia:
    gdzie grzanie trwa, nic nie wstrzymuje, a „grzej” zachowane po restarcie trwa. Limit otwartych
    zaworów jest oceniany obok jak zawsze; gdy trzymają oba, pokazany jest powód przerwy, poza tym
    jednym krokiem, w którym limit kończy palenie: on podaje limit.
  - *Co o tym mówi.* Powód `least_pause` w **Stanie sterowania**, **Wezwaniu do grzania**, **Nie
    daje ciepła** i „Grzaniu wstrzymanym”; koniec przerwy w stanie (`pause_until`); w diagnostyce
    i narzędziach asystentów AI to samo: `on`, `problem`, `minutes`, `waits`, `ends_at`. Zapisana
    wartość, której nie da się użyć, daje zgłoszenie „Ustawienia najkrótszej przerwy nie nadają się
    do użytku”.
- **Ostatnie zawory trzymane otwarte dla pompy** (W9, zgoda właściciela z 2027-01-01; §9 i zasada 12,
  wyjątek 10). Po paleniu większość kotłów zostawia pompę włączoną jeszcze przez kilka minut. Gdy VT
  zamknął do tego czasu wszystkie zawory, pompa tłoczy na zamknięte zawory. Opcja „Trzymaj ostatnie
  zawory otwarte do zatrzymania pompy” odkłada zamknięcie ostatnich otwartych zaworów do chwili, gdy
  pompa stanie. Jest w „Trybie sterowania” na poziomie zaawansowanym, domyślnie wyłączona. Pewnym
  rozwiązaniem nadal jest obejście albo sprzęgło hydrauliczne.
  - *Gdzie jest oferowana.* Tylko tam, gdzie może działać: VT 14 lub nowszy, niezaznaczone obejście ani
    sprzęgło hydrauliczne i pokój z odpowiednim zaworem. Włączona zostaje widoczna z VT 14, żeby dało
    się ją wyłączyć tam, gdzie nic nie robi. Gdy jest ukryta, zapisana wartość zostaje i nic nie robi.
    Nie da się jej włączyć, gdy VT nie przekazał żadnego pokoju, jak przy pierwszej konfiguracji albo
    podczas przeładowania VT. Formularz mówi, gdzie nie działa nigdy lub działa rzadko: obejście, brak
    sygnału płomienia, brak pasującego pokoju, wybór „Nie, tylko alarm” i pokoje, które pomija.
  - *Które zawory.* Zawór, który VT sam reguluje w procentach (termostat „over climate” z bezpośrednim
    sterowaniem zaworu), w pokoju, którego każdy obieg jest zasilany prosto z kotła albo za zaworem
    o jednym stałym ustawieniu. Nie: przekaźniki, termostaty „over valve”, głowice, które regulują się
    same, pokój za zaworem mieszającym prowadzonym przez wtyczkę, na drugim obiegu mieszanym przez
    kocioł albo na obiegu prowadzonym przez inną automatykę, pokój zostawiony na zewnątrz kotła celowo
    i zawór, który wskazują dwa termostaty.
  - *Kiedy się zaczyna.* VT prosi o zamknięcie zaworu z powodu regulacji, a nie z innego; wtyczka
    widziała, że od ostatniego startu VT ten zawór otworzył; zawór jest otwarty; wtyczka steruje;
    i trwa palenie dla pokoi albo wybieg pompy po nim. Przy „Nie, tylko alarm” każdy inny zawór musi
    być zamknięty i żaden inny pokój nie może wołać: to ostatni zawór. Obok pokoju, którego stan nie
    jest znany, nic nie jest wtedy trzymane. Przy włączonym limicie otwartych zaworów zawór jest
    trzymany, gdy pozostałe, razem z już trzymanymi, nie sięgają bez niego sumy stopu, także obok
    nieznanego pokoju: sam limit liczy trzymany zawór jako zero i kończy grzanie najpóźniej po swoim
    czekaniu.
  - *Co robi.* Zawór zostaje dokładnie tak, jak stoi. Wtyczka najpierw zapisuje notatkę o tym, o co
    prosił VT, a potem odpowiada mu, że przejmuje zamknięcie; gdy notatki nie da się zapisać
    w 2 sekundy, VT zamyka jak zwykle.
  - *Kiedy nigdy nie trzyma i kończy od razu.* Sterowanie wyłączone, oddane albo zablokowane; usterka
    kotła; „Stopped” w VT; ciepła woda; trzymające odcięcie zewnętrzne; nieznane i pompa, i płomień,
    i przekaźnik; pokój nie w trybie grzania, z otwartym oknem albo wyłączony przez zrzut mocy w VT;
    jego temperatura niewiarygodna albo nastawa nieznana; pokój cieplejszy o ponad 1 K od swojej
    najwyższej nastawy z ostatnich 30 minut; kocioł grzejący dla innych.
  - *Kiedy się kończy.* Przy pierwszym z tych: pompa odczytana jako wyłączona przez 60 sekund po końcu
    grzania; bez sygnału pompy, któremu można wierzyć, 5 minut od późniejszego z dwóch: zatrzymania
    przez wtyczkę i zgaśnięcia płomienia; inne zawory są dość otwarte; najpóźniej 20 minut po końcu
    grzania. Gdy VT znów otwiera zawór, trzymanie kończy się od razu: zawór należy do VT.
  - *Zamknięcie.* Wtyczka zapisuje położenie zamknięte, o które prosił VT, a do encji zamykania zaworu,
    gdy ją ma, wartość odwrotną. Odczytuje zawór po minucie i zapisuje jeszcze raz 1, 2, 5 i 10 minut
    po pierwszym zapisie, a potem co 30 minut, aż zawór da się odczytać jako zamknięty albo VT go
    ruszy. Notatka przetrwa restart: następny start zamyka to, co zostało, chyba że VT chce już tego
    zaworu otwartego. Przy zatrzymaniu lub wyładowaniu wtyczka jeszcze raz zapisuje zamknięcie każdego
    trzymanego zaworu. Od 10 minut po pierwszym zapisie zawór nie liczy się już jako trzymany: wymienia
    go alarm, a wtyczka próbuje dalej.
  - *Kiedy wtyczka puszcza zawór bez zamknięcia.* VT już go nie reguluje, bo termostat zmieniono w tym
    czasie na przekaźnik, własną regulację głowicy albo inny zawór; albo zaworu od 10 minut nie ma
    w Home Assistancie. Wtyczka nigdy nie pisze do zaworu, którego VT nie reguluje. Gdy odczyt nie mówi,
    że zawór jest zamknięty, wymienia go zgłoszenie naprawy, chyba że prowadzi go już inny termostat.
  - *Kocioł nie pali dla trzymanych zaworów.* Trzymany pokój o nic nie woła i nie prosi o wodę. Gdy
    żaden inny pokój nie woła, wezwanie VT liczy się jako jego „wyłącz” (zasada 12, wyjątek 10).
  - *Cena.* Trzymany pokój dostaje trochę ostatniego ciepła: w symulatorze najwyżej o 0,02 K więcej
    w najwyższej temperaturze dnia, przy tym samym zużyciu ciepła i najwyżej jednym starcie na dobę
    więcej. Wcześniejsza próba tych zasad, na większej liczbie rodzajów domów, dała w trzymanym pokoju
    0,37 K i w najgorszym razie 2,5 startu na dobę więcej.
  - *Co to daje*, w tym samym symulatorze, w minutach na dobę pracy pompy na zamknięte zawory: przy
    wszystkich zaworach w procentach średnio 4 do 6, a najwyżej 17, spadło do 0, niezależnie od wyboru
    w limicie. W domu mieszanym z przekaźnikami pomaga tylko częściowo: przy włączonym limicie średnio
    z 3,1 do 1,5 albo z 14,4 do 11,1, zależnie od tego, jak wołają pokoje, a najgorsza doba z 47 do 36.
    To symulacja, nie obietnica dla żadnego domu.
  - *Co o tym mówi.* Czujnik binarny „Zawór trzymany otwarty”, z pokojami, zaworami i chwilą początku,
    włączony, aż zawór da się odczytać jako zamknięty albo zajmie się nim alarm; wybrany
    jako encja „disturbance” w SmartPI sprawia, że SmartPI nie uczy się z tego ciepła. Powód
    `only_held_valves` w **Stanie sterowania**, **Wezwaniu do grzania** i „Grzaniu wstrzymanym”; alarm
    „Trzymany zawór się nie zamknął”, 10 minut po pierwszym zapisie, ze zgłoszeniem naprawy;
    zgłoszenie o poleceniu, które przyszło późno i mogło zamknąć zawór otwarty już przez VT, oraz
    takie, które zostaje także po usunięciu wtyczki, o zaworze, który mógł zostać otwarty: puszczonym
    bez zamknięcia (wyżej), po zatrzymaniu wtyczki na dobre albo gdy nie działa sterowanie, które
    podniosłoby alarm. To ostatnie zgłoszenie użytkownik może zamknąć; znika samo, gdy 2 minuty później
    zawór czyta się jako zamknięty albo gdy wtyczka zobaczy, że się zamknął lub poruszył. Mówią o tym
    też strona, dziennik (jeden początek na pokój i jeden koniec z przyczyną, najwyżej 24 pary na dobę),
    diagnostyka i narzędzia asystentów AI.
  - *Co dotąd sprawdzono:* w symulatorze i na kodzie VT 14.0.0-beta1, wydania wstępnego, nie na
    prawdziwych zaworach.
- **Ochrona przed mrozem należy do VT** (I12, decyzja 4): preset ochrony przed mrozem VT na
  termostacie albo tryb centralny VT „Frost protection” sprawia, że zimny pokój woła; kocioł
  centralny VT włącza pomocnika, a wtyczka grzeje jak przy każdym wezwaniu. Własna ochrona przed
  mrozem wtyczki (decyzja 4 z 2026-09-26/27) — jej limit i próg zakończenia, obserwowane strefy,
  odpowiedź przy strefie „zamyka się, gdy VT ją wyłącza” i zgłoszenie o zamkniętym pokoju —
  zniknęła w I12.10, z jednorazowym ostrzeżeniem tam, gdzie sterowanie było ustawione. Gdy
  sterowanie nie trzyma kotła i nic innego nie grzeje, alarm „oddane przy mrozie” nadal mówi
  o pokoju poniżej 5 °C (S-57). Powyżej progu odcięcia zewnętrznego wezwania przeciwmrozowe VT
  są wstrzymane jak każde inne. Tak samo, gdy wstrzymuje limit otwartych zaworów, a przy
  zablokowaniu bez limitu czasu (zasada 12, wyjątek 8), poza pokojem blisko zamarzania, który zdejmuje
  limity; gdy pokój jest wtedy bliski zamarznięcia i ich nie zdejmuje, poniżej 5 °C i aż do 7 °C, mówi
  o tym zgłoszenie naprawy.
- **Opóźnienie włączenia VT należy do VT** (I12.8): kocioł centralny VT odczekuje je, zanim włączy
  pomocnika; wtyczka nie odmierza go, ale tam, gdzie grzała, podtrzymuje grzanie przez to
  czekanie, najwyżej przez opóźnienie VT i 30 s (wyżej). Gdy VT czeka — jego zdarzenie tak
  mówi, a pomocnik jest jeszcze wyłączony — „wyłączone” ma powód `activation_delay` i czas końca
  opóźnienia. Opóźnienie, które wtyczka przenosiła z VT (decyzja 5), zniknęło w I12.8. Z W61 wynikają
  dwie rzeczy: to opóźnienie, najwyżej 5 minut z niego, gdy jest dłuższe niż własne pole wtyczki, jest
  też czasem otwierania, według którego limit otwartych zaworów liczy przekaźnik; a po wstrzymaniu, o którym VT się
  dowiedział, VT odczekuje je od nowa.
- Temperatura wody idzie za krzywą według efektywnej temperatury zewnętrznej, w granicach limitów,
  i zmienia się w tempie rampy, w K na minutę, przy każdym kroku. Rampa jest pomijana dla
  limitów instalacji — najwyższej temperatury wody, obiegu, kotła —, gdy ostatnia nastawa jest
  powyżej limitu (nastawa idzie wtedy od razu do limitu), dla pierwszej nastawy sesji i gdy
  rampy nie ustawiono, nie dla opadającej krzywej (S-23; utrzymane decyzją właściciela z
  2026-11-30, wybór wtyczki z jej symulacji, [literatura](literature.md)). Dwie rzeczy różnią się
  od rampy (W55): grupa, która zaczyna wołać i potrzebuje cieplejszej wody, dostaje ją od razu,
  do 2 K poniżej swojej wody, a spadek po takiej grupie ma własne tempo, gdy ustawiono pole
  „Rampa krzywej podłogówki” (§5, „Trzymanie wody”).
- **Efektywna temperatura zewnętrzna** to niższa z bieżącej i jej średniej ruchomej, więc za
  nagłym mrozem idzie od razu, a za ociepleniem tylko powoli. To **jedna wartość dla całego
  domu**, którą czyta każda krzywa — krzywa główna i krzywa każdego obiegu mieszanego (I28.2,
  decyzja właściciela z 2026-12-09 po literaturze). Producenci tłumią temperaturę zewnętrzną raz,
  jako cechę budynku, nigdy według obiegu ani rodzaju odbiornika ciepła: Siemens RVS46 (linia
  6110, domyślnie 15 h, „10–20 hours … most types of buildings”) i LMS14, Viessmann Vitotronic
  200-H (kodowanie 90, 21,3 h, w grupie ogólnej), Buderus RC310 („Dämpfung” według rodzaju
  budynku, jedno ustawienie dla instalacji, zmiany działają domyślnie w ciągu trzech godzin);
  Siemens Synco ma ją dla każdego obiegu, ale jako wartość budynku. Obieg różni się własną krzywą,
  maksimum i zaworem. Stała czasowa średniej to 3 h; 12 h, gdy którykolwiek pokój domu, w
  dowolnym obiegu, ma ogrzewanie podłogowe, odczytany z pokoi przekazanych przez VT (I13.8,
  I28.2; tymczasowo). Betonowe podłogi czynią budynek powolnym (Kull i in. 2020), a 12 h to
  odczytanie przez wtyczkę 10–20 h Siemensa we własnej formie. Producenci mieszają temperaturę
  bieżącą i przefiltrowaną pół na pół, tak samo w górę i w dół; niższa z dwóch to własny
  ostrożny wybór wtyczki, nigdy zimniejsza woda niż przy takim mieszaniu z tym samym filtrem.
  Przed I28 12 h obowiązywało tylko wtedy, gdy pokój z podłogówką był w obiegu samej krzywej.
  Druga strona: po krótkim ochłodzeniu wśród łagodnych dni średnia z 12 h wciąż pamięta
  łagodne dni, więc woda szybciej wraca do tej dla bieżącej temperatury — nigdy poniżej niej.
  Wtyczka nie zapisuje masy budynku (usunięta w I8, decyzja B5), więc ciężki dom z grzejnikami
  zostaje przy 3 h, a jedna podłoga w łazience przełącza cały dom na 12 h — stronę z większą
  ilością ciepła. Utrzymanie ostatniej wartości po utracie odczytów jest osobne, 1 h (decyzja
  właściciela z 2026-11-30; wcześniej 3 h, decyzja 9): żaden producent nie trzyma odczytu przez
  godziny ([literatura](literature.md), Bezpieczeństwo).
- **Najniższa temperatura wody** (decyzja 2; klucz `hard_min`) ogranicza krzywą od dołu, 10–75 °C
  (50 °C do 2026-11-30: instrukcja kotła standardowego może żądać więcej), ustawiana przez
  użytkownika jak ustawienie krzywej. Jej wartość domyślna zależy od technologii kotła, o którą
  panel trybu pyta kocioł spalający paliwo (decyzja właściciela z 2026-11-30;
  `core.limits.LowestWaterRule`): kondensacyjny 20 °C (VRC 470 Vaillanta ma domyślnie 15 °C);
  niskotemperaturowy 40 °C, górna granica 35–40 °C z dyrektywy UE 92/42; standardowy bez
  wartości — formularz pyta o wartość z jego instrukcji (ASHRAE Guideline 36: 68 °C dla instalacji
  bez kondensacji); kocioł, który niczego nie spala, 20 °C. Jest zapisywana z technologią, dla
  której ją wpisano (`hard_min_for`): kocioł niskotemperaturowy albo standardowy pracuje tylko na
  wartości wpisanej dla niego, inaczej sterowanie jest zablokowane (`lowest_water_from_manual`) —
  zapisana wartość nigdy nie jest obniżana ani usuwana. Wpis zapisany jako „nie kondensuje”
  przed tym pytaniem nie ma technologii: jego sterowanie temperaturą wody czeka
  (`boiler_technology_not_answered`), a naprawa z formularzem (`boiler_technology_missing`) pyta
  o rodzaj — niskotemperaturowy albo standardowy — i najniższą wodę z instrukcji, bez wartości
  domyślnej; monitorowanie działa dalej, przekaźnik nie jest wstrzymywany, a wpis kotła
  kondensacyjnego zostaje bez zmian (decyzja właściciela z 2026-11-30; bez migracji —
  `changed_defaults.py` nie zna „braku nowej wartości domyślnej”, więc osobna blokada i
  naprawa). Jej tekst
  wymienia oba ryzyka: za niska — kocioł w łagodną pogodę raz po raz sam się wyłącza, a w kotle
  niekondensacyjnym spaliny skraplają się w przewodzie spalinowym (wartość weź z jego instrukcji);
  za wysoka — woda cieplejsza, niż potrzebują pokoje. Wtyczka tylko podpowiada: monitor
  ocenia palenia według przedziałów 2 K nastawy wody na ich początku, z ostatnich 28 dni (do 180,
  gdy wodę ustawia wtyczka, a przedziałowi brakuje paleń; po zmianie najniższej wody liczą się
  tylko dni rozpoczęte od zmiany, w każdym przedziale, więc dowody zbierają się od nowa), i
  pokazuje dowody oraz podpowiedzianą wartość — jeden krok 2 K, górną granicę ocenianego
  przedziału, trzymaną poniżej górnych limitów i nigdy powyżej 50 °C (tymczasowo) — którą wpisuje użytkownik. Gdy każdy przedział widziany
  dość często jest w większości krótki, nie proponuje nic (`short_everywhere`): nic z widzianego
  nie mówi, że cieplejsza woda by pomogła. Szacunek „około” z minimalnej mocy kotła — własna woda
  krzywej, z jej przesunięciem, przy temperaturze zewnętrznej, przy której dom potrzebuje tej mocy
  (przecięcie z diagnozy) — jest pokazany obok tylko wtedy, gdy istnieją minimalna moc, obie
  wartości budynku, które się liczą, i krzywa, nigdy dla kotła niekondensacyjnego (Q3.4;
  tymczasowo). Obowiązuje tylko wtedy, gdy krzywa po prostu utrzymuje ciepło w pokojach przy
  otwartych zaworach, więc tak jest opisany i nigdy nie staje się podpowiedzią. Nic nie zmienia się samo;
  „zastosuj” pojawi się w późniejszym wydaniu. Tam, gdzie temperaturę wody ustala własna krzywa kotła, wtyczka tylko
  podpowiada, w słowach dobranych do urządzenia, które ją ustala, nigdy jako równoległe przesunięcie
  tej krzywej; brak podpowiedzi, gdy sterowanie w samodzielnej instalacji jest oddane.
- **Maksimum obiegu** ogranicza nastawę; kocioł może ją przekroczyć, i mówi o tym tekst opcji.
  Alarm informacyjny pojawia się, gdy zmierzona temperatura zasilania przez pewien czas utrzymuje
  się powyżej temperatury alarmowej; obie wartości to ustawienia użytkownika na poziomie
  zaawansowanym, wstępnie wypełnione maksimum obiegu + 5 K i 10 min (decyzja 10). Potrzebuje
  odczytu temperatury zasilania oraz obiegu z maksimum; bez nich jest nieaktywny. W obiegu
  zasilanym prosto z kotła i mierzonym zasilaniem kotła nie jest oceniany, gdy pracuje c.w.u.
  z priorytetem, a jego czas zaczyna się od nowa po niej: obieg nie dostaje wtedy nic z tej wody
  (decyzja użytkownika z 2026-10-12); gdy nie
  wiadomo, czy c.w.u. pracuje, czas jest liczony, więc prawdziwe przegrzanie nie zostanie pominięte.
- Temperatura zewnętrzna pochodzi z czujnika zewnętrznego, a gdy go nie ma — z encji pogody;
  czujnik, który utknął, jest zastępowany w ten sam sposób, z alarmem, a czujnik odbiegający od
  encji pogody ustępuje jej tylko wtedy, gdy encja pogody pokazuje zimniej — zimniejsza wartość
  prosi o więcej ciepła, które zawory ograniczają — oraz, bez odczytu pogody, tam, gdzie kontrola
  widziała, że czujnik pokazuje cieplej (decyzja 12). Czujnika nie przywraca sam późniejszy
  werdykt: sterowanie trzyma go pominiętego, dopóki nie ma dowodu, że jest dobry. Zawieszony
  zostaje pominięty, dopóki jego odczyt nie oddali się o 0,1 K lub więcej od wartości, przy której
  stanął (pasmo, które historia zapisuje jako zmianę), bez względu na encję pogody; na bramce
  OpenTherm odczyt równy dokładnie 0 nie jest takim dowodem (bramka pokazuje 0 po resecie), dowodem
  jest dopiero następna inna wartość. Pokazujący
  cieplej zostaje pominięty, gdy encja pogody nie daje odczytu, dopóki sprawdzenie zrobione przy
  świeżym odczycie pogody nie uzna go za dobry albo zimniejszy; przy odczycie pogody używana jest
  niższa z dwóch wartości, jak wyżej. Bez odczytu pogody nadal się liczy, dopóki pokazuje zimniej
  niż zastępnik (trzymana wartość albo średnia), który jest trzymany osobno: gdy czujnik pokaże
  cieplej, wraca zastępnik, a źródłem pozostaje źródło zastępnika. Zawieszony nie jest używany
  nigdy. Brak, nieznany lub nieudany wynik sprawdzenia nie kończy
  żadnego z nich. Restart i przeładowanie zachowują ustalenie; inna encja czujnika zewnętrznego
  je kasuje, tak samo usunięcie encji pogody; zmieniona encja pogody kasuje tylko ten „cieplejszy”,
  bo oceniono go względem starej encji. Gdy nie ma żadnego z nich, ostatnia
  efektywna temperatura zewnętrzna obowiązuje przez 1 h (decyzja właściciela z 2026-11-30, z
  instrukcji producentów: uszkodzenie czujnika przewodowego przełącza od razu, wartość z magistrali
  jest uznawana za utraconą po 5–60 min); potem (jak w EAC 5 firmy Stiebel Eltron; odpowiedź
  właściciela z I14.11) zastępuje ją średnia ważona czasem z odczytów temperatury zewnętrznej
  zapisanych przez wtyczkę w ciągu 24 h kończących się na ostatnim dobrym odczycie, trzymana,
  dopóki odczytów nie ma; gdy te odczyty pokrywają mniej niż 6 h doby — woda z krzywej przy
  −15 °C, z przesunięciem (bez pola) — punkt projektowy, tak jak przyjmują go Buderus i Remeha;
  większość producentów przyjmuje 0 °C, co w dzień z −15 °C zostawia nieznany dom w okolicy 10 °C.
  Zawsze w granicach limitów, w tym maksimum obiegu. Gdy czujnik jest pominięty, ta średnia opiera
  się wyłącznie na zapisanych odczytach encji pogody, nie czujnika. Gdy obu brakuje od 15 min
  (w ramach 5–60 min urządzeń na magistrali), a sterowanie działa, zgłoszenie naprawy
  (ostrzeżenie) mówi, za czym idzie woda — za ostatnim odczytem i do kiedy, za średnią albo za
  wartością na mroźny dzień — z tekstem zmieniającym się ze źródłem, a gdy czujnik jest pominięty,
  mówi o tym i podaje powód; znika, gdy odczyt wróci albo czujnikowi znów można ufać. Alarm
  „Sterowanie: czujnik zewnętrzny pominięty” jest włączony, gdy sterowanie trzyma czujnik
  pominięty jako zawieszony albo pokazujący za ciepło (atrybuty `reason` i `since` mówią który i
  od kiedy), a nie dla
  czujnika pokazującego zimniej niż encja pogody, który jest używany; ten przypadek nadal pokazuje
  ukryty „Problem z czujnikiem zewnętrznym”. Atrybut `outdoor_source` stanu sterowania podaje
  źródło — `sensor`, `weather`, `held`, `average_24h` albo `cold_day`.
- **Korekta komfortu jest niedostępna** (decyzja właściciela z 2026-12-08): ograniczona nauka
  ponad krzywą z zasady 13, z obniżeniem pod krzywą. Jej kod jest nieaktywny za przełącznikiem
  `COMFORT_CORRECTION_OFFERED` w `control_config.py`. Nie spełnia swoich celów i może zostać
  usunięta albo zastąpiona; zdecyduje osobna analiza.
- **Pokój poniżej nastawy i okna.** Strefa liczy się jako taka, której brakuje ciepła, względem
  nastawy VT, bez względu na algorytm — w regule długotrwałej i w strefie krytycznej (pasmo
  +0.5 K dla fazy nauki SmartPI z G11 C usunięto w I12.9). Oknami zajmuje się VT (I8.1b): strefa, którą VT
  wyłącza lub obniża z powodu okna, już nie prosi o ciepło i nie wygląda na taką, której brakuje
  ciepła; wtyczka nie ma własnej obsługi okien, która dotykałaby ogrzewania. Okna tylko czyta — z tego, że VT trzyma strefę wyłączoną, z automatycznego wykrywania VT i z czujnika okna, który VT nazywa — by pominąć pokój w ocenie długiego palenia i wstrzymać jej „wodę za chłodną” (I16.1).
- **Krzywa grzewcza przez nachylenie i przesunięcie** (I14.11; uwagi 14, 16, 17 właściciela, po
  przeglądzie krzywych producentów kotłów w I14.10), zmieniana na stronie Smart Boiler (I14.12). Od stałej temperatury odniesienia 20 °C:
  woda = 20 °C + przesunięcie + 35 K × nachylenie × ((20 °C − temperatura zewnętrzna) / 35 K)^(1/1,2)
  poniżej 20 °C na zewnątrz, 20 °C + przesunięcie powyżej — nachylenie to średni przyrost na
  stopień aż do −15 °C. Nachylenie 0,2–4,0, domyślnie 0,5, gdy każdy pokój krzywej ma
  podłogówkę, a w innych przypadkach 1,2 (I14.12, decyzja właściciela z 2026-11-30: zwykłe
  wartości startowe producentów), zapisane raz przy pierwszym zapisie sekcji sterowania albo przy
  aktualizacji (wersja pomocnicza 29) — nigdy liczone później, więc zmiana pokoi nie przesuwa
  wody; przesunięcie od −15 do +15 K (0). Wygięcie to jedna stała w rdzeniu, 1,2 — stałe, łagodne wygięcie pomiędzy
  podłogówką 1,1 a grzejnikami 1,3, więc nie decydują o nim odbiorniki (odpowiedź 1b
  właściciela, decyzja 2, 2026-11-29) — bez pola. Nie pyta się o temperaturę pokojową — Auto, Ręczna i pokoje pomijane przez Auto
  (G11 D) zniknęły — a pokoje już nie wyginają krzywej. Krzywa powyżej najwyższej temperatury
  wody jest na niej ucinana, jak krzywą kotła ucina jego własny limit; najniższa temperatura wody
  musi zostać poniżej krzywej przy −15 °C. Wpis po aktualizacji dostaje nachylenie i
  przesunięcie dopasowane do starej krzywej, z wykładnikiem wpisanym albo takim, jaki dawały
  pokoje. Nowa krzywa nigdy nie jest zimniejsza od starej od jej punktu projektowego w dół do
  −25 °C albo do 10 K poniżej punktu projektowego, jeśli to zimniej — szkodzi za mało wody
  w najzimniejsze dni, odrobina więcej nie (ustalenie F26 z J4, 2026-11-30) — a w tych granicach
  największa różnica w zakresie grzania (od punktu projektowego do 15 °C na zewnątrz) jest
  najmniejsza, na jaką pozwalają kroki nachylenia 0,01 i przesunięcia 0,1 K. Dla krzywych
  o zwykłym kształcie (punkt projektowy −15 lub −20 °C; proste 35–70 °C, podłogówka 30–45 °C,
  grzejniki 45–75 °C, konwektory 50–75 °C) to najwyżej 1,6 K dla prostych krzywych (1,0), 0,4 K
  dla podłogówki (1,1) i grzejników (1,3) oraz 0,65 K dla konwektorów (1,4). Powyżej 15 °C na
  zewnątrz, gdy ciepła potrzeba mało, różnica może być większa.
- **„Wyłączone”** idzie przez włącznik grzania (wbudowana obsługa OTGW: `CH=0`, trzymane, z `CS`
  co najmniej 8 °C; przekaźnik: przekaźnik wyłączony). Sterowanie bez działającego włącznika grzania
  jest zablokowane, a takie instalacje dostają monitor, tak jak w alternatywie decyzji 1 (niskie `CS`
  z `CH` zostawionym w spokoju). Badanie z 2026-09-27 nie znalazło kotła, w którym niska nastawa
  przy włączonym c.o. zatrzymuje pompę c.o. (Q3.2); blokadę zdejmuje tylko użytkownik, przy K4,
  cokolwiek wykaże badanie (decyzja 11, odpowiedź K). Kocioł, który od początku sesji ignoruje
  „grzanie wyłączone” albo „grzanie włączone” (decyzja 4 z
  `docs/en/development/plans/plan-0.2.3.md`), jest traktowany tak samo: sterowanie jest zablokowane,
  a kocioł oddany, z alarmem, a blokada podaje powód, dopóki użytkownik nie wyłączy i nie włączy
  sterowania po naprawieniu usterki (odpowiedź O).
- **Brak oznak, że kocioł grzeje** (ścieżki sterowania temperaturą wody; decyzja 2 z `docs/en/development/plans/plan-0.2.3.md`):
  blokada awaryjna, panel ustawiony na lato lub usterka gazu sprawiają, że każdy odczyt zwrotny
  potwierdza wartości wtyczki. Gdy grzanie jest zlecone, strefa woła i przez 30 min z rzędu
  (tymczasowo) płomień jest znany jako wyłączony — albo, gdy płomień nie jest znany, temperatura
  zasilania nie wzrosła o 5 K — a temperatura zasilania, o ile jest znana, pozostaje poniżej nastawy
  wtyczki, pojawia się alarm informacyjny „brak oznak, że kocioł grzeje” i ostrzegawcze zgłoszenie
  naprawy. Nigdy nie następuje oddanie sterowania: sterowanie zapisuje wartości dalej. Oba zostają,
  dopóki nie pojawi się oznaka ciepła poza poborem c.w.u. — płomień włączony, temperatura zasilania
  wyższa o 5 K albo, gdy płomień nie jest znany, zasilanie na poziomie nastawy wtyczki — albo dopóki
  sterowanie nie zostanie wyłączone. Odliczanie zaczyna się od nowa, gdy tylko któryś warunek
  przestaje być spełniony, i po poborze c.w.u.; gdy nie jest znany ani płomień, ani temperatura
  zasilania, nic nie jest oceniane. Ścieżka z przekaźnikiem ma własny dowód ciepła (§5).
- **Ograniczenie modulacji** (I13.7) zostało usunięte (I14.3, decyzja właściciela z 2026-11-29):
  moc kotła należy do kotła — dopasowuje ją instalator w kotle — a ograniczenie ustawiane z Home
  Assistanta nie dało zysku. Teraz ograniczenie zostawione przez wcześniejszą wersję
  (0.2.3-beta.1) nie jest już zdejmowane i nic się w tej sprawie nie zapisuje do kotła. Gdy
  zapisane dane wtyczki wciąż mówią, że ograniczenie może obowiązywać, trwała naprawa mówi o tym
  raz, gdy dane są odczytane przy starcie, zostaje, dopóki jej nie zignorujesz, i podaje, jak
  zdjąć je ręcznie: w OpenTherm Gateway wyczyść nadpisanie, w innych
  urządzeniach ustaw maksymalną modulację z powrotem na własną wartość; tam, gdzie wartości
  urządzenia wygasają same, naprawy nie ma.
- **Ochrona kotła** opiera się na własnej logice kotła. Dwa opcjonalne sygnały przyjmują czujniki
  binarne, które wskazuje użytkownik: „własna usterka kotła: niskie ciśnienie wody” (poziom prosty)
  i „inna usterka, o której kocioł mówi, że go zatrzymuje” (poziom zaawansowany) — w `opentherm_gw`
  to czujnik kotła „Low water pressure” i jego inne czujniki usterek, w ESPHome jego czujniki
  binarne usterek, w EMS-ESP żaden standardowy (kody serwisowe zależne od modelu) (Q3.9). W OTGW taka
  flaga liczy się tylko wtedy, gdy włączone jest „Fault indication” kotła — trzeci opcjonalny sygnał,
  który wskazuje użytkownik, domyślnie żaden — bo bramka odczytuje szczegóły usterki raz przy każdej
  nowej usterce i nigdy więcej po jej ustąpieniu; bez tego sygnału flaga usterki z bramki niczego nie
  zatrzymuje, a funkcja podaje, czego jej brakuje (tymczasowo). Gdy któryś z nich przez 5 min
  (tymczasowo) pokazuje znane „włączone”, sterowanie wysyła swoje zwykłe „wyłączone”
  bez oddania sterowania i bez zatrzasku, a grzeje znowu samo w kroku, w którym
  każda wskazana usterka pokazuje „wyłączone”, „nieznane” lub „niedostępne” (nieznana usterka liczy
  się jako brak usterki). Bez wskazanej usterki niskie ciśnienie wywołuje tylko powiadomienie „dolej
  wody”, przy progu, który użytkownik bierze z instrukcji kotła — domyślnie żadnego. Zepsuty lub
  milczący czujnik ciśnienia nigdy nie zatrzymuje grzania. Ostrzeżenie i alarm wysokiego ciśnienia
  też nie mają wartości domyślnej: użytkownik wpisuje je poniżej ciśnienia, na jakie ustawiony jest
  zawór bezpieczeństwa, odczytanego na samym zaworze (w Europie często 3 bar, w Ameryce Północnej
  około 2.1 bar), tak jak mówi tekst przy polu (decyzja 13 z
  `docs/en/development/plans/plan-0.2.3.md`). Wysokie ciśnienie i gorące spaliny tylko informują,
  powiadomieniem, które mówi, co zrobić: odczytaj ciśnienie, na jakie ustawiony jest zawór
  bezpieczeństwa; wypuszczaj wodę tylko przy wyłączonym i wystudzonym ogrzewaniu. Gdy jest dość
  danych, ostrzeżenie przychodzi wcześniej — „ciśnienie ciągle spada — grozi nieszczelność” —
  oceniane z uwzględnieniem temperatury wody, bo ogrzewanie wody zmienia ciśnienie, i tylko
  w spokojnych chwilach, przy zgaszonym płomieniu; gdy znany jest sygnał pompy albo tryb c.o.
  kotła, chwile ze stojącą i z pracującą pompą nigdy nie są ze sobą porównywane, bo tłoczenie
  pompy podnosi odczyt (I31.10).

Stałe zabezpieczenia (zasada 11) przy każdym zapisie — nastawa zasilania, włączanie i wyłączanie
c.o., wartości trybu działającego jak termostat (później) i przekaźnik:

- Żadnego zapisu bez świeżych danych wejściowych — danych, których używa decyzja: przy sterowaniu
  temperaturą wody musi być znany płomień i temperatura zasilania; przy przekaźniku sam przekaźnik
  (§5, klasa 3). Jedna reguła świeżości obsługuje monitor i sterowanie: sygnał jest świeży, dopóki
  jego encja jest dostępna i — jeśli ma limit wieku — dopóki jego ostatni raport mieści się w
  limicie; każdy sygnał ma własny limit, także płomień, a encja pogody ma limit własny. Stały odczyt
  nie jest odczytem nieświeżym — wiele źródeł melduje tylko zmiany — więc limit nigdy nie jest
  zakładany (I6, decyzja 9; tymczasowo): jest to limit użytkownika (0: brak) albo, gdy pole
  zostanie puste, limit, na który źródło zasłuży, gdy co najmniej cztery razy w trakcie działania
  zobaczymy, że powtarza niezmienioną wartość (raport, w którym od poprzedniego nic się nie zmieniło,
  według jego własnego czasu zmiany) — pięciokrotność mediany jego odstępu między sygnałami życia i
  co najmniej dwukrotność drugiego największego odstępu (I13.2),
  od 10 do 30 min dla sygnałów kotła, których wiek czyta sterowanie, ochrona kotła, prośba o ciepłą wodę
  albo alarm, od 10 min do 12 h dla pozostałych — tylko pokazywanych, jak liczniki nieudanych
  zapłonów i zaników płomienia kotła, więc licznik, który automatyzacja czyta co godzinę, nie jest
  nieświeży między odczytami (decyzja właściciela z 2026-12-06) —, od 3 do 12 h dla pogody; źródło,
  które melduje tylko zmiany, nigdy takiego limitu nie zdobywa, więc źródło, które zawiesza się bez przejścia w stan
  „niedostępne”, nie zostanie wykryte, i opis opcji tak mówi. W firmware OTGW przez MQTT i w EMS-ESP
  wtyczka nasłuchuje własnych powtórzeń MQTT urządzenia (tylko odczyt) i uznaje je za raporty
  sygnałów, bo Home Assistant zapisuje encję MQTT tylko przy zmianie — wiadomość tylko wtedy, gdy
  niesie wartość sygnału: nigdy pustą, a w danych kotła EMS-ESP w JSON tylko taką z własnym polem
  sygnału (I19.4), więc wartość, która zamarzła w wiadomościach bez tego pola, staje się nieświeża.
  Łączność z bramką jest częścią
  świeżości (jej encje stają się niedostępne); ciche zerwanie MQTT firmware OTGW jest widoczne przez
  jego temat dostępności w ciągu około 90 s, a zerwane połączenie między jego ESP a PIC nie jest w
  Home Assistant widoczne w ogóle — mówi o tym tekst opcji (Q3.6). Zero z wartości spoza regularnego
  odpytywania bramki liczy się jako nieznane, a granice wracają do bezpiecznych wartości domyślnych
  (0.2 nie czyta takich wartości).
- Utrata łączności z kotłem — płomień lub temperatura zasilania nieświeże przez 5 min w ciągu
  ostatnich 10 min, więc łączność świeża w jednym kroku z pięciu nadal jest utracona — zatrzymuje
  każdy zapis; alarm „utracona łączność z kotłem” pojawia się zawsze, gdy sterowanie jest
  włączone, a łączność utracona, niezależnie od tego, co pokazują blokady lub zatrzask, i następuje
  oddanie sterowania: przy termostacie przejmuje je termostat; przy pracy samodzielnej grzanie się
  zatrzymuje. Sterowanie wznawia się, gdy łączność jest świeża przez 60 s bez przerwy, a gdy utrata
  zaczęła się w ciągu 1 h od poprzedniej — przez 10 min (tymczasowo). Przekaźnik poza zasięgiem
  wywołuje zamiast tego własny alarm po 5 min, bez oddania sterowania
  (§5, klasa 3). Awaria czujnika temperatury zewnętrznej nie jest utratą łączności: prowadzi do
  nastawy awaryjnej, nigdy do zerowego grzania.
- Każda wartość mieści się w twardych limitach — najniższej i najwyższej temperaturze wody — z
  dwoma wyjątkami, które mają własne kontrole: „wyłączone” — tam, gdzie ścieżka może je zapisać jako
  niską nastawę (zablokowane przez decyzję 11 z `docs/en/development/plans/plan-0.2.2.md`, chyba że
  K4 zdejmie blokadę, z wyjątkiem własnej nastawy 0 w EMS-ESP, I6; gdzie indziej „wyłączone” to
  włącznik grzania albo przekaźnik) — niska nastawa co najmniej 1 K poniżej najniższej temperatury
  wody (P-43) i w zakresie celu zapisu; w OTGW `CS` nigdy nie jest zapisywane poniżej 8 °C jako
  nastawa, bo niższe wartości nie wygasają (`CS=0` przy oddaniu sterowania kasuje nadpisanie i nie
  jest nastawą, S-59) — oraz wartość oddania sterowania (§5, bezpieczne oddanie sterowania).
  „Wyłączone” jest odrzucane w granicach 0.5 K od wartości oddania sterowania zadeklarowanej jako
  „urządzenie wraca do własnego sterowania” (S-49). Wartości trybu działającego jak termostat (później)
  pozostają w rozsądnych granicach temperatury pokojowej.
- **Ciepła woda nigdy nie jest zapisywana** (I22, decyzje właściciela z 2026-12-08; wyjątek z
  I14.21 cofnięty): bramka może trzymać zadaną ciepłej wody w pamięci, która zużywa się przy
  zapisach — OTGW zapisuje każde nowe `SW=` w EEPROM —, więc „grzej wodę teraz” tylko prosi własną
  automatyzację użytkownika (§7). Jedyny zapis, jaki został, to jednorazowe przywrócenie przy
  pierwszym starcie zadanej, którą usunięte wbudowane „grzej teraz” zostawiło podniesioną, przez
  własną encję użytkownika i tylko wtedy, gdy wciąż pokazuje podniesienie; gdy zapisu nie zostało,
  zgłoszenie podaje wartość. Zezwolenie na ciepłą wodę (`HW=`) nigdy nie jest wysyłane.
- Nic nie jest zapisywane w pamięci trwałej kotła: sterowanie zapisuje tylko do celów zadeklarowanych
  jako wygasające (powtarzane co 30 s) lub trzymane (urządzenie zachowuje wartość; wtyczka wysyła ją
  przy zmianie, po powrocie urządzenia i co 5 min, bez wymagania echa — tymczasowo — co zastępuje
  „zapis tylko przy zmianie”). Cel nastawy zadeklarowany jako zapisywany na stałe albo o nieznanym
  typie zapisu utrzymuje sterowanie wyłączone, z pokazaną przyczyną; tak zadeklarowany włącznik
  grzania nie jest używany (decyzja użytkownika z 2026-09-25), a bez użytecznego włącznika grzania
  sterowanie jest zablokowane (decyzja 11). `CH=` w OTGW jest trzymane: PIC trzyma je do `CH=1` lub
  do resetu; wtyczka wysyła je znowu przy każdym podtrzymaniu `CS` (30 s; tymczasowo), bo żyje
  ono w pamięci PIC, nie kotła, a niezauważony reset PIC w przeciwnym razie zgubiłby „wyłączone”
  nawet na 5 min tam, gdzie nie wskazano odczytu zwrotnego grzania. Ryzyka „trzymanego” (S-12):
  parametr, który kocioł zachowuje w swojej pamięci (na przykład `heatingtemp` w EMS-ESP), ale
  zadeklarowany jako trzymany, jest zapisywany przy każdej zmianie i co 5 min — około 288 zapisów na
  dobę; ostatnie trzymane polecenie, także „wyłączone”, zostaje, gdy Home Assistant nie działa.
  Nie ma wyjątku: zadana ciepłej wody, jedyny wyjątek przyznany 2026-11-29 (I14.18, który nie
  trafił do żadnego wydania), nie jest już zapisywana przez wtyczkę (I14.20, 2026-11-30) — kocioł
  trzyma własną, a zmiana zrobiona ze strony Smart Boiler jest własną akcją użytkownika na jego
  własnej encji.
- W środku temperatury są w °C, a różnice w K. Wszystko, co użytkownik widzi i wpisuje, jest w
  jednostce Home Assistanta, °C albo °F — także różnice, nigdy K (I14.13, decyzja 3 właściciela):
  formularze pokazują wartości, granice i kroki w tej jednostce (całe °F tam, gdzie °C ma połówki
  albo całe stopnie, dziesiąte tam, gdzie ma dziesiąte; granice wewnątrz własnych wtyczki) i
  zapisują °C, a wartość zostawiona tak, jak pokazana, zostaje dokładnie; strona Smart Boiler, karty i
  każdy komunikat (każdy stopień w tekście to symbol zastępczy) jej używają; czujniki temperatury
  zostają w °C ze swoją klasą urządzenia, więc przelicza je Home Assistant; atrybuty z temperaturą
  albo różnicą i jednostki na kelwin (stopniodni, straty, gaz na stopniodzień) idą za jednostką
  Home Assistanta, tak jak jego encje klimatu i pogody; diagnostyka zostaje w °C i to mówi.
  Przełączenie jednostki Home Assistanta nie zmienia niczego zapisanego ani niczego w sterowaniu.
  Wartość trafia do encji w
  jej własnej jednostce (°C, °F lub K), zaokrąglona do kroku encji w granicach limitów i
  porównywana po zaokrągleniu; jej zakres jest sprawdzany w tej samej jednostce; encja w jakiejkolwiek
  innej jednostce albo encja nastawy z krokiem większym niż 1 K utrzymuje sterowanie wyłączone.
- Strażnik częstości zapisu chroniący przed zapętleniem: zapis powtórzony w tym samym kroku
  sterowania czeka na następny.
- Każdy zapis jest odczytywany zwrotnie; polecenie, które kocioł ignoruje, jest zgłaszane i nigdy nie
  uznaje się go za wykonane. Pokazywany stan to wartość potwierdzona przez kocioł albo nieznana —
  nigdy żądana. Włączenie i wyłączenie grzania jest potwierdzone tam, gdzie urządzenie je zgłasza, a
  tam, gdzie nie — oznaczone jako niepotwierdzone. Odczyt zwrotny wzięty z samej zapisywanej encji
  niczego nie potwierdza i jest oznaczony jako niepotwierdzony — z wyjątkiem własnego zgłaszanego
  stanu przekaźnika, który potwierdza przekaźnik (nie to, że kocioł grzeje). Encja z `assumed_state`
  albo bez raportu niezależnego od wtyczki jest „niepotwierdzona” i tak mówi (S-09). Cel w stanie
  `unknown` jest zapisywany i liczy się dopiero po odczycie zwrotnym (S-28). Odczyt zwrotny OTGW
  potwierdza bramka: `TSet` pokazuje to, co bramka wysyła, a nie to, co kocioł przyjął.
- **Zmiany widoczne w odczycie zwrotnym** (decyzja 6, odpowiedzi C, D, E, H, L, N, O) dzielą się na
  cztery klasy; wtyczka nigdy nie walczy z innym sterownikiem. Tabela poniżej mówi, która jest która.
- Każde wyjście — wyładowanie, przeładowanie, błąd, utrata danych, alarm ustawiony na oddanie
  sterowania, awaria własnego monitora wtyczki trwająca 5 min (odpowiedź I), ustąpienie — zatrzymuje
  każdą pętlę sterowania poza własnym ponawianiem oddania sterowania i wykonuje bezpieczne oddanie
  sterowania (§5), kasując każde nadpisanie. Jedno wyjście nie oddaje nic: zapis ustawień, gdy
  sterowanie grzeje przez nastawę, która sama wygasa w ciągu minuty (bramka OpenTherm, której
  nastawa jest zapisywana jako wygasająca, a zwolnieniem jest oddanie sterowania —
  samodzielna, z niczym na zaciskach termostatu, albo z termostatem OpenTherm; albo wybrana encja, także EMS-ESP, z wygasającą nastawą, limitem czasu
  jako oddaniem sterowania, bez przełącznika grzania albo z wygasającym, i z limitem czasu jednej
  minuty), a zapisane ustawienia zostawiają
  sterowanie włączone, ścieżka zapisu i połączenie są te same i nie ma zaległego oddania. Stare
  uruchomienie zapisuje ostatnie podtrzymanie i się zatrzymuje; nowe przejmuje sterowanie w czasie
  wygasania. Dziennik pokazuje „Sterowanie trzymało kocioł przez zapis ustawień (bez oddania)”,
  potem „Sterowanie trzyma kocioł”. Jeśli nowe uruchomienie nie wróci na czas, własne sterowanie
  kotła wraca w czasie wygasania; przy samodzielnej bramce grzanie się zatrzymuje. W każdym innym
  przypadku sterowanie jest oddawane jak wyżej: ESPHome, encja trzymana albo niezadeklarowana jako
  wygasająca, przekaźnik, trzymany zawór mieszający, zapis wyłączający sterowanie albo zmieniający
  ścieżkę zapisu lub połączenie, zaległe oddanie, przeładowanie ze strony integracji w Home
  Assistancie, wyłączenie, usunięcie i restart samego Home Assistanta. Kontrole, dzięki którym
  sterowanie może wrócić samo, działają dalej tam, gdzie wyjście na to pozwala: własny monitor wtyczki (odpowiedź I) i utrata
  łączności z kotłem.
- **Sesja** to jeden odcinek sterowania, od włączenia sterowania do jego wyłączenia; przycisk
  „Przywróć sterowanie” w naprawie zaczyna nową. Restart lub przeładowanie też zaczyna nową sesję, także zapis ustawień,
  przy którym sterowanie trzyma kocioł: to, co sesja trzyma, zaczyna się od nowa, a stan sterowania — życzenie, zatrzaski, zaległe oddanie
  sterowania, ostatnie polecenie przywrócone w okresie rozpoznania — zostaje zachowany
  (`docs/en/development/plans/plan-0.2.2.md`, Terms).
- Zapis oddający sterowanie nie jest decyzją sterowania: nie wstrzymuje go żaden strażnik — ani
  świeżość, ani strażnik częstości zapisu — a jego wartość (np. `CS=0`) nie podlega twardym limitom
  poza tymi z §5. Oczekujące oddanie sterowania jest zapamiętane, pokazywane i ponawiane co minutę,
  aż zostanie potwierdzone (§5 dla celu, który przejmuje inny sterownik; zawór mieszający, którym
  wtyczka już nie steruje, jest zgłaszany jednym zgłoszeniem naprawy, trwałym do
  potwierdzenia, i nie jest ponawiany), i
  przetrwa restarty oraz zmiany opcji: zmiana, która by je usunęła, jest odrzucana albo jednostka,
  która tylko oddaje sterowanie, ponawia je dalej, ze zgłoszeniem naprawy. Nieudana konfiguracja
  najpierw wysyła zaległe oddanie sterowania, a jeśli jest ono jeszcze zaległe, gdy konfiguracja się
  poddaje, zgłasza to trwałym zgłoszeniem. Tam, gdzie oddanie sterowania zatrzymuje grzanie — według
  opcji, które da się odczytać, lub tych, z którymi sterowanie zostało przejęte — a zapamiętane
  życzenie to „sterowanie włączone”, nieudana konfiguracja od razu podnosi też trwałe zgłoszenie
  naprawy na poziomie błędu: wtyczka nie wystartowała, a dom nie jest ogrzewany (decyzja 12 z
  `docs/en/development/plans/plan-0.2.3.md`).
- **Stan sterowania** — znacznik „steruje”, zaległe oddanie sterowania i opcje, z którymi sterowanie
  zostało przejęte, zatrzaski, życzenie użytkownika (włączone lub wyłączone), ostatnie polecenie dane
  kotłu — jest zapisywany natychmiast i niepodzielnie
  (atomowo), a odczytywany ostrożnie. Utrata, uszkodzenie lub nieczytelność zapisu stanu dla wpisu,
  który wcześniej działał, oznacza „sterował”: najpierw pełne oddanie sterowania (odpowiedź K). Po
  restarcie bez czystego zatrzymania oddanie sterowania czeka do wznowienia sterowania; po każdym
  restarcie sterowanie wraca w takim stanie, w jakim zostawił je użytkownik, z zapamiętanego
  życzenia (I11: przywraca je start wtyczki; wyłączona encja przełącznika z odpowiedzi K odeszła
  razem z przełącznikiem).
- Stan sterowania i jego przełączanie działają, cokolwiek innego jest zepsute: dostępność stanu
  idzie za jednostką sterowania, nie za monitorem. Jeśli własny monitor wtyczki zawodzi przez 5 min, sterowanie zostaje
  oddane i wznawia się samo, gdy monitor znów działa, z informacyjną uwagą (odpowiedź I).
- Sterowanie tylko ze znanym oddaniem sterowania i, przy sterowaniu nastawą, ze źródłem potwierdzonej
  nastawy.
- W trybie działającym jak termostat (później) wartości trafiają do kotła tylko od strefy, która woła o
  grzanie i ma prawidłowe odczyty; bez takiej strefy są kasowane, a własne sterowanie kotła działa
  dalej.
- Bit zezwolenia na c.w.u. zostaje taki, jaki był, zanim wtyczka przejęła sterowanie.

Cztery klasy zmiany widocznej w odczycie zwrotnym:

- **Utracone polecenie** — odczyt zwrotny wrócił do stanu sprzed wtyczki (stan wyjściowy: pierwszy
  znany odczyt zwrotny, który nie jest wartością wtyczki; przy termostacie OpenTherm jego własne
  żądanie, gdy wskazano na nie pole opcjonalne) i w ciągu poprzednich 5 min jest ślad awarii: cel,
  jego odczyt zwrotny lub inna encja tego samego urządzenia była `unavailable`, `unknown` lub jej
  brakowało, albo bramka lub urządzenie zrestartowały się — w `opentherm_gw` i ESPHome restart widać
  po tym, że encje przechodzą w `unavailable`; w MQTT firmware OTGW i w EMS-ESP szybki restart może
  nie pokazać nic poza zrestartowanym czasem pracy (uptime), który wtyczka czyta tylko tam, gdzie
  użytkownik wskaże opcjonalny wskaźnik restartu (Q3.7; tymczasowo). Reset PIC w czasie ruchu na
  magistrali i odpowiedź Data-Invalid na ID 1 nie zostawiają żadnego śladu. Pojedynczy taki powrót
  do stanu wyjściowego bez śladu to też utracone polecenie. Wtyczka wysyła polecenie od razu
  ponownie — oba cele jako jedna utrata — bez alarmu; 3 utraty w ciągu 24 h wywołują alarm
  informacyjny „utracone polecenia”, nigdy wstrzymania. Drugi powrót bez śladu w ciągu 60 min,
  którego żadne wysłanie nie tłumaczy, liczy się jako inny sterownik; wysłanie tłumaczy powrót, gdy
  powrót nastąpił, zanim ostatnie wysłanie wtyczki zostało odczytane zwrotnie jako jej wartość, albo
  w ciągu 120 s od wysłania nowej wartości (odpowiedź E) — nie tłumaczy go ten jeden ponowny zapis,
  nawet gdy niesie nową wartość: powrót po nim jest następną zmianą i wtyczka ustępuje (decyzja
  użytkownika z 2026-10-13).
- **Ignorowane od początku** — kocioł nigdy nie przyjmuje wartości: nigdy nie odczytano jej zwrotnie
  jako wartości wtyczki przez dłużej niż 120 s po każdym z pierwszych 3 wysłań w sesji (tymczasowo). Wtyczka przestaje ją wysyłać do końca sesji i zgłasza alarm „Sterowanie: kocioł ignoruje
  polecenie”; drugi cel działa dalej; bez blokady i zatrzasku, poza wyjątkami poniżej
  (odpowiedź O; sesja po ustąpieniu, w „Inny sterownik”); próba jest
  ponawiana w następnej sesji. Tam, gdzie oddanie sterowania zatrzymuje grzanie — przy pracy
  samodzielnej wartość zadeklarowana jako „grzanie się zatrzymuje” — dom nie jest wtedy ogrzewany i
  mówi o tym zgłoszenie naprawy na poziomie błędu; próba jest ponawiana w następnej sesji (Z4-11).
  Powrót do stanu wyjściowego bez śladu po każdym wysłaniu od początku sesji zostaje w tej klasie.
  Wyjątek (odpowiedź O): gdy „wyłączone” z włącznika grzania — albo „wyłączone” zapisane jako sama
  nastawa, jak 0 w EMS-ESP — jest ignorowane od początku, sterowanie
  jest blokowane i od razu następuje oddanie sterowania kotłem, z alarmem, a blokada podaje
  przyczynę, dopóki użytkownik po naprawie nie wyłączy i nie włączy sterowania; przy przekaźniku
  powiadomienie mówi, że kocioł może dalej grzać. Jego „włączone” ignorowane od początku jest
  traktowane tak samo (decyzja 4 z `docs/en/development/plans/plan-0.2.3.md`): sterowanie
  zablokowane, sterowanie kotłem oddane i powiadomienie na poziomie błędu, że kocioł nie przyjmuje
  grzania; blokada zostaje, dopóki użytkownik nie wyłączy i nie włączy sterowania.
- **Przycięte** — jedna niższa wartość, w granicach 0.5 K, cokolwiek wtyczka wyśle (przy co najmniej
  2 wysłanych wartościach różniących się co najmniej o 1 K): przyjęta jako własny limit kotła, tylko
  informacja; wtyczka wysyła dalej swoją wartość i nigdy nie uczy się przycięcia jako limitu
  (tymczasowo). Przycięcia nastawy, która się nie zmienia, nie da się odróżnić od innego
  sterownika (znane ograniczenie).
- **Inny sterownik** — wartość trzymana przez 2 kroki, która nie jest żadną z wartości wtyczki, jej
  poprzednią (dopóki jest wyłączona z oceny, patrz niżej), stanem wyjściowym, własnym żądaniem
  termostatu ani przycięciem: wtyczka zapisuje ponownie raz (zapamiętane na ten dzień, przez czysty
  restart i przez wyłączenie i włączenie sterowania); druga zmiana w ciągu 24 h albo ponowny zapis
  nieodczytany zwrotnie w ciągu 120 s sprawia, że wtyczka ustępuje — pełne bezpieczne oddanie
  sterowania każdego celu, przekaźnik ustawiony raz w stan spoczynku i potem zostawiony w spokoju
  (odpowiedzi H, L) — z powiadomieniem i zatrzaskiem, zapamiętanym mimo przeładowań i restartów,
  dopóki użytkownik nie przywróci sterowania. Nic nie przywraca sterowania samo, choćby inny
  sterownik milczał bardzo długo (właściciel, 2026-12-25; zastępuje to opcjonalny samoczynny powrót
  z decyzji 6 i 10 z `docs/en/development/plans/plan-0.2.3.md`, a opcje są usuwane przy
  aktualizacji). Użytkownik przywraca sterowanie przyciskiem problemu w Naprawach — oknem
  „Przywróć sterowanie”, które robi to samo co wyłączenie i włączenie sterowania, w jednym kroku
  pod blokadą jednostki, bez zapisywania „wyłączone” po drodze — albo wyłączając i włączając
  sterowanie. Jedyny ponowny zapis i dzienne próby zostają, więc sterownik, który nadal pisze,
  sprawia, że sterowanie znów ustępuje przy pierwszej ocenianej zmianie. Także ten, który tylko
  trzyma jakąś wartość: gdy ustąpienie wykryto na własnym odczycie zwrotnym nastawy, sesja
  zaczęta przyciskiem albo wyłączeniem i włączeniem bierze nastawę „ignorowaną od początku” za
  inny sterownik — także własną cieplejszą najniższą wodę kotła, której nie da się od niego
  odróżnić. Nie dotyczy to odczytu niższego niż każda wysłana wartość i innego niż trzymana przy
  ustąpieniu: może to być własny limit kotła i tylko informuje. Restart albo przeładowanie
  zaczyna zwykłą sesję. Wszystkie blokady,
  świeżość, limity i decyzja VT oceniają pierwszy krok po nim: przycisk nigdy nie wymusza grzania.
  Dopóki trwa jakakolwiek inna blokada, przycisk niczego nie zmienia i mówi o tym, a problem zostaje.
  Przycisk jest przy jedynym problemie zatrzasku, dla każdej przyczyny: wszędzie, gdzie ten
  dokument mówi, że zatrzask kończy wyłączenie i włączenie sterowania, kończy go też przycisk.
  Reakcja „informacja” dla innego sterownika już nie istnieje.

Poprzednia wartość wtyczki jest wyłączona z oceny — późne echo albo urządzenie, które ją trzyma —
dopóki nowa wartość wtyczki nie zostanie odczytana zwrotnie przez jej własne echo: raport co
najmniej tak nowy jak wysłanie, który nie może jeszcze być echem wcześniejszego wysłania tej samej
wartości (wartość wysłana pomiędzy nie została od tamtej pory odczytana zwrotnie, a tamto
wcześniejsze wysłanie było mniej niż 5 min temu); nieświeży raport nigdy się nie liczy (Z4R3-01).
Dla celu o dwóch wartościach (włącznik grzania, przełącznik sterowania zewnętrznego) tylko do tej
chwili albo do 5 min (300 s) po wysłaniu, zależnie od tego, co nastąpi wcześniej, łącznie z
wartością sprzed wtyczki (decyzja użytkownika z 2026-10-03). Te 5 minut zaczyna się od nowa przy
każdej wysłanej zmianie (nie przy podtrzymaniach, 30-sekundowym `CH=` w OTGW ani ponowieniach), więc
włącznik grzania ma też test zacięcia (KD-01, tymczasowo): gdy jego odczyt zwrotny nie zmienił
się, a wtyczka wysłała drugi stan co najmniej dwa razy — każde wysłanie liczy się dopiero wtedy, gdy
przez trzy razy najdłuższe z ostatnich dziesięciu opóźnień echa plus 30 s (od ostatniego startu Home
Assistanta) nie zostało pokazane, przy czym to opóźnienie jest brane pod uwagę od momentu, gdy
widziano trzy echa (KDF-01) — a pierwsze z nich było 5 min temu lub dawniej, odczyt zwrotny jest
oceniany według tych klas bez względu na wyłączenie z oceny: zacięty przełącznik albo automatyka
przywracająca go tam, gdzie żaden krok tego nie widzi, jest oceniany w ciągu około 5–11 min od
pierwszego zignorowanego polecenia przy cyklach VT do 10 min (dłuższe: około cyklu plus minuta).
Odczyt zwrotny z odpytywania uczy się długiego opóźnienia, więc jego krótkie impulsy nigdy się nie
liczą; odpytywanie zsynchronizowane z cyklem VT (jego odstęp jest dzielnikiem lub wielokrotnością
cyklu) nadal może na stałe próbkować te same fazy i wyglądać na zacięte, impulsy krótsze niż około
minuta nigdy się nie liczą, a przełącznik zacięty, zanim widziano trzy echa, zostaje przy oknie 5
min (znane ograniczenia). Potem odczyt zwrotny w poprzednim stanie jest oceniany według tych klas:
powrót do stanu wyjściowego — według zasad powrotu (odpowiedź E); w przeciwnym razie inny
sterownik. Echo dwuwartościowe albo odczyt zwrotny z odpytywania wolniejszy niż 5 min też jest
oceniany — pole odczytu zwrotnego grzania prosi o taki, który zgłasza zmianę w ciągu około minuty:
wolniejszy opóźnia zauważenie zmiany, a wolniejszy niż 5 min może sprawić, że wtyczka ustąpi
niesłusznie (znane ograniczenie). Polecenie grzania utracone bez żadnego śladu awarii jest więc
wysyłane ponownie po najwyżej 5 min; utracone ze śladem — od razu. Nastawa zachowuje wyłączenie z
oceny — własny limit kotła jest oceniany jako przycięcie, na wolny odczyt zwrotny się czeka.
Nastawa, której nowa wartość nie została odczytana zwrotnie przez 5 min, gdy odczyt zwrotny jest
znany i pokazuje inną wartość, wywołuje „brak potwierdzenia” i zgłoszenie naprawy (ostrzeżenie;
błąd tam, gdzie oddanie sterowania zatrzymuje grzanie), które mówi, że kocioł nie pokazuje wartości
wtyczki i co sprawdzić; oba znikają, gdy wartość zostanie odczytana zwrotnie albo sterowanie
zostanie wyłączone, i nigdy same nie sprawiają, że wtyczka ustępuje (Z4-01, Z4R-01, Z4R2-03).

Dwa przypadki odczytu zwrotnego nastawy są oceniane własnymi regułami (W32, R6.2 i R6.4;
właściciel, 2026-12-24):

- **Odczytane 0** (bramka albo moduł niczego nie zgłasza, albo reset). Nie jest oceniane, dopóki
  nie potrwa 2 minut, czyli tyle, ile zapis potrzebuje, by się pokazać. Do tego czasu nie zużywa
  dobowego ponownego zapisu ani liczenia do oddania sterowania. W drugim kroku wtyczka wysyła
  jeszcze raz nastawę i włączenie grzania, bo zrestartowana bramka też pokazuje 0. 0, które trwa 2
  minuty, i czwarte osobne 0 w ciągu godziny są oceniane jak każdy powrót. (Dla krótkiego 0 reguła
  „drugi powrót bez śladu w ciągu 60 min to inny sterownik” czeka na czwarty.) Bez reguły czwartego
  0 automatyzacja zapisująca 0 co minutę nigdy nie byłaby zauważona.
- **Cieplejsza wartość, niż prosiła wtyczka** (kocioł z własną najniższą wodą, od 10 do 40 °C,
  pokazywaną jako nastawa, jak chłodno by nie prosić). Zanim taka wartość zostanie oceniona jako
  inny sterownik, robi się jedną próbę, tylko tam, gdzie odczyt zwrotny jest własnym raportem
  kotła (EMS-ESP; wybrana encja), nigdy na OTGW ani ESPHome, których odczyt powtarza własną
  wartość wtyczki. Wtyczka prosi raz o odczyt plus 2 °C, nigdy powyżej najwyższej dozwolonej wody,
  i od 2 minut, nie dłużej niż 5, patrzy na nastawę, którą zgłasza kocioł. Gdy kocioł idzie za
  prośbą, wtyczka prosi znów o własną wartość: jeśli pokazuje się wcześniejsza, to jest
  najniższa woda kotła (zgłoszenie każe podnieść „Najniższą temperaturę wody” do niej albo obniżyć
  własną krzywą kotła), sterowanie działa dalej, a przyjęty odczyt może się przesunąć najwyżej o
  2 °C na godzinę, z najwyżej trzema próbami na dobę. Gdy kocioł nie idzie za prośbą i pokazuje
  inną wartość, trzyma ją inny sterownik: sterowanie ustępuje jak przy każdej innej trzymanej
  wartości. Kocioł, który trzyma własną krzywą, gdy wtyczka wysyła „wyłącz”, jest zapewne nadal
  brany za inny sterownik i kończy sterowanie. Odczytu powyżej najwyższej dozwolonej wody nigdy
  się nie przyjmuje.

| Przypadek | Co pokazuje odczyt zwrotny | Klasa | Reakcja |
|---|---|---|---|
| Po awarii (urządzenie, bramka lub broker niedostępne; restart ESP, PIC lub EMS-ESP; przeładowanie `opentherm_gw`) | z powrotem w stanie wyjściowym, ze śladem | utracone polecenie | wysłane ponownie od razu; „utracone polecenia” przy 3 w ciągu 24 h |
| Trzymany cel po powrocie z niedostępności | jego przywrócona lub początkowa wartość albo nieznane | utracone polecenie | każda trzymana wartość wysłana ponownie od razu; wartość, z którą wrócił, nie jest oceniana |
| Odświeżanie trzymanych wartości | niewymagane | — | wysyłane co 5 min, bez wymagania echa; to nie jest ponowny zapis |
| Pojedynczy powrót bez śladu | z powrotem w stanie wyjściowym | utracone polecenie | jak po awarii |
| Drugi powrót bez śladu w ciągu 60 min, którego żadne wysłanie nie tłumaczy | z powrotem w stanie wyjściowym | inny sterownik | jedyny ponowny zapis dnia; następna zmiana w ciągu 24 h → ustąpienie |
| Odrzucane od początku | nigdy wartość wtyczki przez dłużej niż 120 s po każdym z pierwszych 3 wysłań | ignorowane od początku | nie wysyłane ponownie w tej sesji; informacja; nastawa w sesji przywróconej po ustąpieniu innemu sterownikowi: nadal ten sterownik (niżej); „wyłączone” lub „włączone” z włącznika grzania oraz „wyłączone” zapisane jako sama nastawa (0 w EMS-ESP): zablokowane i oddane (odpowiedź O; decyzja 4 z 0.2.3) |
| Ta sama niższa wartość, cokolwiek zostanie wysłane | przycięcie | przycięte | informacja; wtyczka zostaje przy własnej wartości |
| Obca wartość, także gdy wartość wtyczki ciągle się zmienia albo po nieznanym odczycie zwrotnym w chwili wysłania | inna stała wartość przez 2 kroki | inny sterownik | jeden ponowny zapis; druga zmiana w ciągu 24 h → ustąpienie |
| Nastawa odczytana jako 0 | 0 krócej niż 2 minuty | — | nie jest oceniana; nastawa i włączenie wysłane jeszcze raz w drugim kroku; 0 przez 2 minuty albo czwarte osobne 0 w ciągu godziny jest oceniane jak powrót wyżej |
| Cieplejsza wartość, niż prosiła wtyczka | odczyt zostaje powyżej prośby | jedna próba | jedna próba (wyżej): najniższa woda kotła albo inny sterownik |
| Różnica tylko w jednym kroku | — | — | nie jest oceniana, dopóki nie utrzyma się przez 2 kroki; ale powrót do wartości sprzed wtyczki jest oceniany w pierwszym kroku, według wierszy wyżej |
| Odczyt zwrotny nieznany lub niedostępny w czasie zapisu | nieznane | — | nic nie jest oceniane; „brak potwierdzenia” po 5 min; nigdy samo oddanie sterowania |
| Oddanie sterowania wbrew innemu sterownikowi | jego wartość trzymana przez 2 ponowienia (3, gdy nie wiadomo, czy pracuje c.w.u.; nic nie jest oceniane w czasie poboru c.w.u. ani przez 2 min po nim) albo cel dwuwartościowy zmieniony po odczytaniu zwrotnym stanu oddania | — | liczy się jako oddane; bez ponawiania |
| Niepotwierdzone zwolnienie trzymanej wartości | najniższa temperatura wody | — | alarm od razu; zwolnienie ponawiane co minutę |
| Przełącznik sterowania zewnętrznego wyłączony, gdy był dostępny | wyłączone, bez śladu | inny sterownik | ustąpienie od razu, bez ponownego zapisu |
| Przełącznik sterowania zewnętrznego wyłączony po restarcie urządzenia | wyłączone, po niedostępnym lub nieznanym | utracone polecenie | włączony ponownie |
| Przełącznik sterowania zewnętrznego, którego po włączeniu przez wtyczkę nigdy nie widziano jako włączonego | wyłączone | jak w dwóch wierszach wyżej | oceniany 5 min po włączeniu, jak w dwóch wierszach wyżej (Z4R2-03, K4.3) |
| Pobór c.w.u. | echo stanu kotła wyłącza się | — | nie jest oceniane w czasie poboru ani przez 2 min po nim |
| Własne wygaśnięcie wtyczki (cisza dłuższa niż 60 s), także wygasającego przełącznika sterowania zewnętrznego | inna wartość | — | wysłane ponownie; to nie jest zmiana z zewnątrz |
| Zmiany, których żaden odczyt zwrotny nie widzi (panel kotła, blokada awaryjna, aplikacja producenta) | nic | — | to nie jest zmiana z zewnątrz; widać je przez „brak oznak, że kocioł grzeje” (wyżej; decyzja 2 z 0.2.3); usterka zgłaszana przez kocioł zatrzymuje grzanie (ochrona kotła) |
| Okres rozpoznania | cokolwiek | — | ostatnie polecenie przywrócone według decyzji 3; odczyt zwrotny, który jeszcze go nie pokazuje, nie jest liczony |
| Kocioł centralny VT przełącza coś innego niż pomocnika | — | — | blokada (dwa sterowniki, I12.8), nigdy zmiana z zewnątrz |
| R1: przekaźnik poza zasięgiem | niedostępny, nieznany lub brak | — | nic nie jest zapisywane, gdy jest niedostępny lub go brak; „przekaźnik poza zasięgiem” po 5 min; bez oddania sterowania |
| R2: przekaźnik wraca w innym stanie po utracie zasilania lub łączności | inny stan, ze śladem | utracone polecenie | polecenie ponownie; „utracone polecenia” przy 3 w ciągu 24 h |
| R2a: przekaźnik znaleziony w zadeklarowanym stanie po odcięciu zasilania bez śladu (albo, gdy zadeklarowano „ostatni” lub „nie wiem”, zmieniony, gdy był dostępny) | ten stan | utracone polecenie do 3 razy w ciągu 24 h; czwarty raz: inny sterownik | polecenie ponownie; ostrzeżenie informacyjne przy 3; czwarty raz ustąpienie od razu |
| R3: przekaźnik przełączony, gdy cały czas był dostępny | inny stan, bez śladu | inny sterownik | jeden ponowny zapis; druga zmiana w ciągu 24 h → ustąpienie do stanu spoczynku, potem zostawiony w spokoju |
| R4: okresowa kontrola wykrywa niezgodność | nie ten stan, który zlecono | według śladu, jak R2, R2a lub R3 | jak R2, R2a lub R3 |
| R5: własny zegar wyłączenia przekaźnika | wyłączony po upływie jego czasu | — | znowu „włączone”, nie liczone, gdy jest to wygaśnięcie zadeklarowanego zegara — w granicach 60 s od całkowitej wielokrotności jego długości, najwyżej 3×, licząc od „włączone” danego okresu włączenia lub od ostatniego odnowienia; każde inne wyłączenie to R2a lub R3 (decyzja 6 z 0.2.3); przy zegarze „nie wiem” liczone jako restart do odpowiedzi N (Z4-02), chyba że powtarza się w tym samym wieku okresu włączenia, wynoszącym 9 min lub więcej (10 min, z tolerancją minuty), co jest własnym zegarem przekaźnika (Z4R-02); krótszy regularny nadal się liczy, a zgłoszenie o zatrzasku podaje jego długość (K4.2) |
| R6: przekaźnik, który nie zgłasza stanu | nic | — | ślepe powtórzenia; „sterowany bez potwierdzenia”; ręczna zmiana jest cofana przy następnym powtórzeniu |
| R7: przekaźnik nigdy nie przyjmuje polecenia | nigdy zlecony stan przez dłużej niż 120 s po każdym z pierwszych 3 wysłań | ignorowane od początku | nie zapisywane ponownie w tej sesji; zgłoszenie na poziomie alarmu; jego „wyłączone” lub „włączone” ignorowane: sterowanie zablokowane, a przekaźnik oddany (odpowiedź O; decyzja 4 z 0.2.3) |
| R7a: przekaźnik, który w trakcie sesji przestaje przyjmować polecenie | stan inny niż zlecony w 3 kolejnych kontrolach (około 15 min), a zleconego polecenia nie pokazał od chwili wysłania — polecenie, które już pokazuje, gdy od tamtej pory się nie przełączył, niczego nie kończy (przekaźnik zacięty przy krótkich impulsach VT; użytkownik, 2026-10-13) | przestał przyjmować polecenia | zgłoszenie na poziomie błędu; jego „wyłączone” nieprzyjęte: sterowanie zablokowane, a przekaźnik oddany (decyzja 6 z 0.2.3) |
| R8: oddanie sterowania przekaźnikiem | stan spoczynku | — | zrobione po odczycie zwrotnym; przy ustąpieniu zapisane raz i potem zostawione w spokoju |
| R9: planowany restart | — | — | stan spoczynku przy zatrzymaniu; ostatnie polecenie przywrócone od razu przy starcie |

Jak sterowanie wznawia się po zatrzymaniu:

| Przyczyna | Sterowanie wraca |
|---|---|
| Alarm ustawiony na oddanie sterowania (decyzja 7) | gdy użytkownik potwierdzi „Przywróć sterowanie” w problemie albo wyłączy i włączy sterowanie — zatrzask: przetrwa restart, pokazuje swoją przyczynę w jednym zgłoszeniu naprawy i sam nigdy nie wygasa |
| Inny sterownik (ustąpienie) | gdy użytkownik potwierdzi „Przywróć sterowanie” w problemie albo wyłączy i włączy sterowanie; nigdy samo |
| Przekaźnik znaleziony w zadeklarowanym stanie po zaniku zasilania (albo, przy „ostatni” lub „nie wiem”, zmieniony, gdy był dostępny) | ponowne wysłanie polecenia (odpowiedź D); czwarty taki przypadek w ciągu 24 h to inny sterownik: zatrzask ustąpienia do wyłączenia i włączenia (odpowiedź N) |
| Błąd wewnętrzny | przy każdej zmianie życzenia użytkownika (wyłączenie albo włączenie sterowania); zatrzask przetrwa restart |
| „Wyłączone” lub „włączone” dla włącznika grzania zignorowane od początku, albo przekaźnik, który przestaje przyjmować „wyłączone” | blokada, dopóki użytkownik nie przywróci sterowania (przycisk problemu albo wyłączenie i włączenie; odpowiedź O; decyzje 4 i 6 z 0.2.3) |
| Każde inne polecenie zignorowane od początku | przy następnej sesji |
| Utrata łączności z kotłem | samo, gdy dane są świeże przez 60 s (10 min, gdy utrata zaczęła się w ciągu 1 h od poprzedniej) |
| Przekaźnik poza zasięgiem | ponowne wysłanie polecenia, gdy wróci |
| Własna usterka kotła | samo, w kroku, w którym każda zmapowana usterka pokazuje wyłączone, nieznane lub niedostępne |
| Wszystkie strefy nieznane | samo, gdy któraś strefa znów odpowie |
| Awaria własnego monitora wtyczki | samo, gdy znów działa, z notatką informacyjną (odpowiedź I) |
| Limit otwartych zaworów wstrzymuje grzanie | samo, gdy zawory są razem dość otwarte |
| Najkrótsza przerwa po grzaniu | sama, gdy minie; od razu, gdy użytkownik ją wyłączy |
| Zablokowanie przez ten limit: nie da się odczytać zaworu | samo, gdy da się go odczytać, a suma wystarcza, gdy inne zawory są dość otwarte albo gdy żaden taki pokój nie prosi; albo gdy użytkownik wróci w zgłoszeniu do samego alarmu; nigdy dlatego, że minął czas |
| Wołają już tylko zawory trzymane otwarte dla pompy (W9) | samo, gdy zawoła inny pokój albo gdy trzymanie się skończy, a VT wzywa |
| Alarm z reakcją oddania sterowania, już aktywny w chwili włączenia sterowania | blokuje sterowanie od razu; mówi o tym tekst odmowy |
| Blokada — brakujące ustawienie, kocioł centralny VT nieustawiony albo przełączający coś innego niż pomocnika, uruchamianie się Home Assistanta | samo, gdy blokada zniknie |

W trybie na wzór termostatu (później) kocioł działa według własnej regulacji: opcje krzywej, rampy,
ochrony przed krótkimi cyklami i limitu zasilania nie obowiązują; stałe zabezpieczenia obowiązują.

Które alarmy mogą oddać sterowanie (decyzja 7):

- Zawsze: błąd wewnętrzny; utrata łączności z kotłem po 5 min (przekaźnik: alarm, bez oddania
  sterowania); inny sterownik (ustąpienie); awaria własnego monitora wtyczki przez 5 min, a
  sterowanie wraca samo, gdy monitor znów działa (odpowiedź I); „wyłączone” lub „włączone” dla
  włącznika grzania zignorowane od początku sesji, albo przekaźnik, który w niej przestaje
  przyjmować „wyłączone”, z blokadą, dopóki użytkownik nie wyłączy i nie włączy sterowania
  (odpowiedź O; decyzje 4 i 6 z
  `docs/en/development/plans/plan-0.2.3.md`).
- Opcjonalnie, domyślnie informacja: kocioł ignorujący jakikolwiek inny zapis — oferowane tylko
  tam, gdzie przejmuje sterowanie termostat lub własne sterowanie kotła, nigdy na ścieżce
  przekaźnika.
- Każdy inny alarm informuje. Zatrzymanie grzania przy usterce kotła podlega własnej logice kotła
  (ochrona kotła, wyżej); wysokie ciśnienie i gorące spaliny dają powiadomienie z informacją, co
  zrobić. Alarm „Grzanie zablokowane: nie da się odczytać zaworu” też informuje: grzanie wstrzymuje
  limit otwartych zaworów, który wybrał użytkownik, bez oddania sterowania. Tak samo alarm
  braku przepływu i „Trzymany zawór się nie zamknął” (W9): żadne nie rusza grzania.
- Liczy się tylko znany odczyt na poziomie alarmu, utrzymany przez 5 min; wartości nieznane nigdy.
  Alarm, którego wejście jest nieznane lub nie da się go ocenić, trzyma swój stan przez 60 min,
  potem pokazuje „nieznane”. Powiadomienie zamyka się po 60 min z powrotem w normalnym zakresie
  (tymczasowe).
- Alarm z reakcją oddania sterowania, który jest już aktywny w chwili włączenia sterowania,
  blokuje sterowanie od razu, a tekst odmowy o tym mówi.
- Dozwolone reakcje to lista dozwolonych w kodzie: nowy alarm domyślnie informuje, a zapisana
  reakcja, która nie jest już dozwolona, jest unieszkodliwiana. Każde oddanie sterowania
  spowodowane przez alarm tworzy zgłoszenie naprawy, a każdy zatrzask, z jakiejkolwiek przyczyny,
  jedno zgłoszenie zatrzasku wpisu, z nazwaną przyczyną — na poziomie alarmu, gdy skutkiem oddania
  sterowania jest „ogrzewanie staje”, w innym razie na poziomie ostrzeżenia.
- **Powiadomienie** to zgłoszenie naprawy Home Assistanta, które wtyczka sama tworzy (bez
  wywołania usługi), z przetłumaczonym tekstem, który mówi, co się stało i co zrobić; zamyka się
  samo, gdy jego warunek ustąpi. **Alarm** to encja alarmu wtyczki, na poziomach ostrzeżenie i
  alarm; „informacja” to alarm, który nigdy nie zmienia sterowania.

Opcje, każda z ostrożną wartością domyślną i opisem ryzyka (temperatury w °C, różnice w K, tak
jak zapisane; pokazywane w jednostce Home Assistanta, I14.13):

- Pomocnik przełączany przez kocioł centralny VT (**Połączenie z Versatile Thermostat**), wymagany do
  sterowania (I12.8). Kiedy grzać — progi VT i jego opóźnienie włączenia — ustawia się w kotle
  centralnym VT, nie we wtyczce.
- Rampa krzywej podłogówki (W55; opcjonalna, bez wartości domyślnej, od 0,1 do 10 K na minutę, w
  pozycji „Temperatura wody z kotła”, tylko tam, gdzie grupa obok głównej krzywej ma własną
  wodę): jak szybko woda spada, gdy cieplejszy obieg przestaje wołać. Puste: rampa. Za wysokie
  może sprawić, że kocioł będzie taktował; za niskie dłużej utrzymuje zbyt ciepłą wodę.
- Rampa: jak szybko może się zmieniać temperatura wody, w górę i w dół, w K na minutę, przeciw
  nagłym skokom mocy palnika i hałasowi w rurach (zaawansowane, na stronie Smart Boiler, I14.12).
- Odstęp decyzji dla temperatury wody (zaawansowane, na stronie Smart Boiler, I14.12).
- Dwa progi VT, opcjonalne, w **Połączeniu z Versatile Thermostat**: własne encje `number` VT, podpowiadane
  z rejestru encji Home Assistanta, tylko dla kafelka strony Smart Boiler (I14.12).
- Najniższa temperatura wody (decyzja 2), najwyższa temperatura wody, maksimum obiegu oraz jego
  temperatura i czas alarmu (decyzja 10) i, później, granice trybu na wzór termostatu. Limity
  wtyczki obowiązują tylko wtedy, gdy ona steruje; po oddaniu sterowania lub po awarii Home
  Assistanta obowiązuje własne maksimum kotła lub termostatu ściennego (§5, bezpieczne oddanie
  sterowania). Strażnik częstości zapisu i ponawianie oddania sterowania są stałe, nie są
  opcjami.
- Typ zapisu każdego wybranego celu zapisu — encja nastawy, włącznik grzania i włącznik sterowania
  zewnętrznego deklarują go każdy osobno: **wygasający** — nadpisanie powtarzane co 30 s, aby nie
  wygasło (ryzyko, jeśli encja jest w rzeczywistości zapisywana w pamięci kotła: każde
  powtórzenie ją zużywa, około 2900 zapisów dziennie); **trzymany** — urządzenie zachowuje
  wartość; wysyłany przy zmianie, po powrocie urządzenia i co 5 min (ryzyka: patrz „Nic nie jest
  zapisywane w trwałej pamięci kotła” wyżej); **zapisywany na stałe** albo **nieznany**
  (domyślnie) — nie jest zapisywany: dla celu nastawy sterowanie zostaje wyłączone, a włącznik
  grzania jest nieużywany, co blokuje sterowanie (decyzja 11). Wbudowany OTGW powtarza `CS` co
  30 s; jego `CH=` jest trzymany i wysyłany z każdym podtrzymaniem `CS`.
- Odczyt zwrotny włączenia i wyłączenia grzania: domyślnie brak — włączenie i wyłączenie grzania
  jest wtedy pokazywane jako niepotwierdzone (ryzyko: przełączenie go przez inny sterownik
  przejdzie niezauważone). Przy „bramka z termostatem” opcjonalne pole „żądana nastawa sterowania
  termostatu OpenTherm” pozwala odróżnić zgubione polecenie od innego sterownika; nie można go
  użyć jako odczytu zwrotnego nastawy.
- Limit wieku dla każdego zmapowanego sygnału (świeżość; idzie razem z sygnałem), także dla encji
  pogody: domyślnie pusty —
  automatyczny, ustalany po zaobserwowaniu, że źródło powtarza niezmienioną wartość; 0 oznacza
  brak (ryzyko: bez limitu zamrożone źródło nie zostanie wykryte; z limitem krótszym niż odstęp
  raportowania źródła sterowanie zatrzymuje się przy niezmiennej pogodzie).
- Nachylenie i przesunięcie krzywej grzewczej, na obu poziomach, na stronie Smart Boiler (I14.12):
  nachylenie 1,2 albo 0,5, gdy każdy pokój krzywej ma podłogówkę; przesunięcie 0.
- Reakcje, na które pozwala decyzja 7.
- Dwa sygnały usterki kotła, „Fault indication” bramki, próg „dolej wody” oraz ostrzeżenie i alarm
  wysokiego ciśnienia (domyślnie brak).
- Co jest podłączone do zacisków termostatu bramki (decyzja 1).
- „Kocioł ma własny regulator pokojowy” (domyślnie wyłączone), tylko na ścieżkach encji i
  przekaźnika; na ścieżce przekaźnika liczy się tylko ze stanem spoczynku „włączony”
  (odpowiedzi F, M).
- Ustawienia przekaźnika (§5 klasa 3): zaznaczenie „osobny styk”, jego stan po zaniku zasilania,
  jego zegar wyłączenia, czy zgłasza swój stan, odstęp powtarzania, stan spoczynku i opcjonalny
  dowód, że kocioł grzeje.
- Najkrótsza przerwa po grzaniu (domyślnie wyłączona) i jej długość, 3 do 10 minut (5 po
  włączeniu).
- Ostatnie zawory trzymane otwarte, „Trzymaj ostatnie zawory otwarte do zatrzymania pompy” (domyślnie
  wyłączone; ryzyko: §9).
- Limit otwartych zaworów, „Start dopiero przy otwartych zaworach”: „Nie, tylko alarm” (na początku)
  albo „Tak, blokada i alarm”, z sumą
  potrzebną do startu, sumą, poniżej której grzanie staje, czasem otwierania siłownika przekaźnika
  (pytanie tylko tam, gdzie pokój ma przekaźnik; opóźnienie włączenia w VT, najwyżej 5 minut
  z niego, gdy jest dłuższe) i czekaniem przed zatrzymaniem; z zakładką „Pokoje i limity” z pokojami za małymi na samodzielne
  grzanie (na początku żaden) i opcją „Nie respektuj limitów poniżej 7 °C” (na początku włączona dla każdego pokoju);
  oraz, przy obiegu prowadzonym przez inną
  automatykę, który prosi przez encję, „Ma własną drogę dla wody” i „Jego droga jest otwarta”
  (ryzyko: wyżej oraz zasada 12, wyjątek 8).
- Alarm braku przepływu, gdy wszystkie drogi dla wody są zamknięte, a pompa pracuje: po
  3 minutach palenia bez przerwy, po 5 minutach od zgaśnięcia płomienia albo gdy płomień nigdy nie był
  znany, a najpóźniej po 8 minutach całego odcinka. Palenie trwające 3 minuty lub dłużej, które
  właśnie się skończyło, jest zgłaszane od razu. Zwykły wybieg pompy do 5 minut nie ostrzega, dłuższy
  ostrzega. Wymaga sygnału pracy pompy lub aktywnego c.o.; wyłączone podczas c.w.u., przy kotle, który
  grzeje ciepłą wodę, a nie ma jej sygnału, gdy zadeklarowano obejście lub sprzęgło hydrauliczne, oraz
  gdy prosi obieg innej automatyki zaznaczony jako mający własną drogę dla wody, a jego droga nie jest
  odczytana jako zamknięta. Zawór liczy się według własnego otwarcia, pokój na przekaźniku według przekaźnika.
  Pokój, którego nie da się odczytać, nie rozstrzyga: ostrzeżenie kasuje inny, otwarty pokój, a gdy
  żaden nie jest otwarty, trzyma ono swój stan przez godzinę. Głowica, która nie podaje otwarcia,
  zostawia ostrzeżenie nieaktywne. Tylko informuje; wstrzymanie także grzania to wybór limitu, wyżej.

Wartości domyślne opcji bezpieczeństwa i dlaczego (każdą sprawdzamy ponownie na danych
prawdziwych kotłów):

| Opcja | Domyślnie | Dlaczego |
|---|---|---|
| Sterowanie | wyłączone; można włączyć od pierwszego dnia; diagnoza kotła po 7 dniach danych | sterowanie jest dobrowolne; nie rusza niczego poza twardymi granicami, więc czekanie niczego nie chroni — dopóki nie jest włączone, kocioł działa jak dotąd (decyzja użytkownika z 2026-10-08) |
| Krzywa grzewcza | nachylenie 1,2, 0,5 gdy każdy pokój krzywej ma podłogówkę; przesunięcie 0 — zapisane raz, przy pierwszym zapisie sekcji sterowania (I14.12) | zwykłe wartości startowe producentów kotłów (około 1,0–1,5 grzejniki, 0,3–0,5 podłogówka); zła krzywa niedogrzewa lub marnuje gaz, a maksima obiegu i kotła jak zawsze ograniczają wodę (decyzja właściciela z 2026-11-30) |
| Typ odbiornika ciepła | grzejnik — chyba że obieg wymienia strefę jako podłogową lub z konwektorami (I8 F2) | podłogówka potrzebuje własnej najwyższej temperatury wody; strefa, której nie ma na liście, jest traktowana jak grzejnik |
| Najniższa / najwyższa temperatura wody | według technologii kotła: kondensacyjny 20 °C, niskotemperaturowy 40 °C, standardowy bez wartości — pytamy o wartość z instrukcji, do tego czasu sterowanie jest zablokowane (decyzja właściciela z 2026-11-30) / 70 °C tam, gdzie obieg żadnej nie podaje (jego najwyższa temperatura wody, z włączonym dawnym maksimum krzywej — I8 F2) | najniższa ogranicza krzywą od dołu — gdy jest za niska, kocioł co chwilę sam się zatrzymuje w łagodną pogodę, a kocioł, który nie kondensuje, ma skropliny w kominie; gdy jest za wysoka, woda jest cieplejsza, niż potrzebują pokoje (decyzja 2). Kondensacyjny: VRC 470 Vaillanta ma domyślnie 15 °C (20 °C to wybór wtyczki, trochę cieplej); niskotemperaturowy: dyrektywa UE 92/42, art. 2, pracuje stale przy 35–40 °C — górna granica; standardowy: ASHRAE Guideline 36 przyjmuje 68 °C jako najniższe zasilanie instalacji bez kondensacji, a instrukcje się różnią, więc wtyczka nic nie zakłada ([literatura](literature.md)); 70 °C obejmuje typowe punkty projektowe grzejników i mieści się poniżej maksimum kotłów |
| Rampa | 1 K na minutę, w górę i w dół | producenci dostarczają rampę wyłączoną i ograniczają tylko wzrost: Siemens RVL482 1–600 K/h przeciw trzaskom w rurach, Danfoss ECL przeciw szczytom obciążenia po obniżeniu nocnym, Weil-McLain NURO 0,1–2 °F/s przeciw nadmiernej reakcji mocy palnika; 1 K/min mieści się w zakresie Siemensa i jest blisko największego wzrostu z ASHRAE Guideline 36, 3,9 K na 5-minutowy krok; jedyna znaleziona wartość domyślna producenta to Siemens QAA73.110, włączona, 5 K/min, tylko dla wzrostu (s. 16, 49), a grupa, która zaczyna wołać, dostaje wodę od razu, do 2 K poniżej swojej (W55). Także spadek: wybór wtyczki — żaden producent nie podaje powodu, by był natychmiastowy, a symulator zmierzył 1,27 razy więcej startów niż własna regulacja kotła w obie strony wobec 1,46 razy tylko przy wzroście, przy 30-sekundowym przytrzymaniu „wyłącz” VT sprzed I17.1 (decyzja właściciela z 2026-11-30) |
| Odstęp decyzji | 5 min | domyślny cykl VT |
| Typ zapisu wybranego celu | nieznany — sterowanie zostaje wyłączone, dopóki użytkownik nie zadeklaruje typu wygasający lub trzymany | wtyczka sama nie rozpozna typu, a zły domysł zużywa pamięć kotła |
| Nastawa „wyłączone” | 10 °C — używana tylko bez włącznika grzania, co decyzja 11 blokuje; z włącznikiem „wyłączone” to wyłączony włącznik, a nastawa zostaje przy wartości z krzywej (OTGW: `CH=0`, `CS` z krzywej, nigdy poniżej 8 °C) (Z4-07) | daleko poniżej każdej wartości grzania; sama niska nastawa to nie „wyłączone” (decyzja 11) |
| Wartość oddania sterowania (encja) | brak — wpisywana razem ze swoim skutkiem | 0 może oznaczać „brak ciepła” w jednym urządzeniu, a „własne sterowanie” w innym |
| Limit czasu urządzenia przy oddaniu sterowania przez limit czasu | 1 min (1–60), własny limit urządzenia wpisuje użytkownik | zwolnienie jest oceniane dopiero po jego wykonaniu, a „oddanie sterowania nie powiodło się” po 3 min od niego; dłuższy rzeczywisty limit czasu daje fałszywy alarm, który znika, gdy zwolnienie się pokaże (decyzja 5 z `docs/en/development/plans/plan-0.2.3.md`; tymczasowe) |
| Nastawa awaryjna | bez żadnego odczytu ostatnia efektywna temperatura zewnętrzna przez 1 h, potem średnia z zapisanych odczytów ostatniej doby (przy pominiętym czujniku — tylko encji pogody), trzymana; przy mniej niż 6 h zapisu woda z krzywej przy −15 °C (decyzja właściciela z 2026-11-30, I14.11; bez pola) | nigdy zero ciepła; zawory chronią pokoje przed przegrzaniem. Godzina: żaden producent nie trzyma odczytu przez godziny — uszkodzenie przewodowe przełącza od razu (Viessmann, Danfoss ECL, tekmar, Siemens RVL470), wartość z magistrali jest tracona po 5–60 min (Theben EU 1 KNX); średnia z doby: Stiebel Eltron EAC 5; −15 °C: punkt projektowy, jak przyjmują go Buderus Logamatic 4321 i Remeha Tzerra, gdy większość producentów przyjmuje 0 °C ([literatura](literature.md)) |
| Pomocnik VT | żaden — użytkownik wybiera pomocnika przełączanego przez kocioł centralny VT; sterowanie na niego czeka | wtyczka idzie za decyzją VT i nigdy jej nie zgaduje (I12.8) |
| Trzymaj ostatnie zawory otwarte do zatrzymania pompy | wyłączone | wtyczka sama zamyka wtedy zawór pokoju, a awaria w trakcie trzymania może zostawić go otwartym (§9); dom z obejściem albo sprzęgłem hydraulicznym tego nie potrzebuje |
| Start dopiero przy otwartych zaworach | Nie, tylko alarm | zablokowanie grzania może zostawić dom zimny, także w mróz tam, gdzie pokój nie zdejmuje limitów (W67), więc blokadę wybiera tylko użytkownik, który o tym wie (zasada 12, wyjątek 8); dom z obejściem albo sprzęgłem hydraulicznym go nie potrzebuje, i formularz to mówi |
| Start od sumy / Stop poniżej sumy | 50 % (20–100 %) / 25 % (od 5 % do liczby startu minus 10); krok 5 | w symulatorze ta para zakończyła prawie całe palenie na prawie zamknięte zawory; żaden producent ani publikacja nie podaje takiej liczby, bo żadne źródło nie przelicza procentów na litry; powyżej 100 % pokój wołający sam nigdy nie uruchomiłby kotła. Za wysoko: pokój wołający sam czeka długo albo bez końca; za nisko: mała ochrona. Tymczasowe |
| Czas otwierania siłownika przekaźnika | 3 min (0–10 min) | siłowniki termiczne otwierają się w 3–4 minuty, a sterowniki podłogówki czekają zwykle 3 (Danfoss TWA-A, Salus PL07, Rehau). Za krótko: kocioł startuje na zawory jeszcze zamknięte; za długo: krótkie wezwania nigdy się nie liczą. Tymczasowe |
| Czekanie przed zatrzymaniem | 10 min, gdy w chwili włączania limitu jakiś pokój ma przekaźnik, w innym razie 2 min (1–15 min); najwyżej 3 min, gdy każdy zawór jest odczytany i zamknięty | przy przekaźnikach krótsze czekanie dawało w symulatorze znacznie więcej startów; długie pozwala kotłowi grzać jeszcze tyle czasu po zamknięciu ostatniego zaworu. Tymczasowe |
| Pokoje za małe na samodzielne grzanie | żaden | oznaczony pokój czeka na inne, w łagodne dni godzinami, a gdy są wyłączone, nie dostaje ciepła; tylko użytkownik wie, który pokój rzadko woła sam |
| Nie respektuj limitów poniżej 7 °C (przełącznik dla każdego pokoju) | włączone dla każdego pokoju, druga opcja włączona od początku, obok odcięcia zewnętrznego (zasada 11) | tylko przepuszcza wezwanie, które VT albo Zone Boiler Demand już wysyła, od spadku poniżej 7 °C aż do 9 °C, gdy pokój prosi o ciepło, a jego własny zawór nie jest na pewno zamknięty; kocioł może wtedy pracować gorąco i często startować, a między około 5 a 22 % nie przychodzi żaden alarm. Ochrona przed mrozem zostaje przy VT. Pokoje stale zimne albo na ochronie przed mrozem należy odznaczyć |
| Ma własną drogę dla wody | niezaznaczone | wtyczka nie widzi zaworu takiego obiegu; błędne zaznaczenie grzeje na zamknięty zawór |
| Korekta komfortu — niedostępna (nieaktywna) | wyłączona, cokolwiek zapisano, bez pola; domyślny limit 3 K (0,5–10 K), zachowany tak, jak zapisany | niedostępna (decyzja właściciela z 2026-12-08, §7) |
| Reakcja alarmu | informacja; oddania sterowania z decyzji 7 zawsze | inny sterownik zapisuje wartości — nigdy z nim nie walczymy; wtyczka zatrzymuje grzanie tylko tam, gdzie sam kocioł się zatrzymuje |
| Alarm maksimum obiegu | maksimum obiegu + 5 K, przez 10 min (informacja); na obiegu zasilanym prosto z kotła c.w.u. z priorytetem nie jest liczona | kocioł może przekroczyć maksimum; użytkownik to widzi (decyzja 10); c.w.u. nie dociera do tego obiegu (2026-10-12) |
| Obieg za zaworem mieszającym prowadzonym przez wtyczkę (I28) | jego woda według własnej krzywej, nachylenie z jego pokoi (0,5, gdy wszystkie mają podłogówkę, w przeciwnym razie 1,2, jak I14.12) i przesunięcie 0 (stała temperatura nie ma wartości domyślnej: jest pytana); napęd A, regulator, który przyjmuje temperaturę zadaną; najwyższa temperatura wody wymagana, dla podłogi proponowane 45 °C; ogranicznik bezpieczeństwa podłogi niepotwierdzony — sterowanie na niego czeka | 0,5 to zwykły start producentów dla podłogówki, a krzywa idzie za pogodą, czego jedna stała wartość nie umie; A zostawia własną pętlę i bezpieczeństwo zaworu jego regulatorowi; granicę podłogi ocenia użytkownik, a 45 °C asfaltu lanego to najniższa granica jastrychu (DIN 18560-2 z EN 1264-4); EN 1264-4 wymaga ogranicznika |
| Próg „dolej wody” | brak | wartość pochodzi z instrukcji kotła; zła wartość domyślna niczego nie zatrzyma, ale wprowadzi w błąd |
| Ostrzeżenie / alarm wysokiego ciśnienia | brak — wpisywane poniżej wartości znamionowej zaworu bezpieczeństwa, odczytanej z zaworu | wartości się różnią (często 3 bar w Europie, około 2.1 bar w Ameryce Północnej): domyślne 2.8 bar nigdy nie zadziałałoby poniżej zaworu 2.1 bar (decyzja 13 z `docs/en/development/plans/plan-0.2.3.md`) |
| Ostrzeżenie / alarm spalin | 90 / 100 °C przy kotle kondensacyjnym — dla ostrzeżenia lepiej temperatura spalin z danych technicznych kotła przy pełnej mocy i wodzie 80/60 °C + 5 K (mówi o tym opis pola); brak przy niekondensacyjnym | spaliny sprawnego kotła kondensacyjnego dochodzą do 77–86 °C przy pełnej mocy i wodzie 80/60 °C (dane techniczne Vaillant ecoTEC plus), więc dawne 85 °C ostrzegało przy sprawnym kotle; plastikowe przewody spalinowe mają klasę T120 (EN 14471), a ogranicznik spalin producenta zadziała przy 110 °C (Wolf): alarm przy 100 °C dalej ostrzega na czas; kocioł niekondensacyjny ma znacznie gorętsze spaliny (decyzja właściciela z 2026-11-30; 5 K to margines z przeglądu, badanie z 2026-11-30). Wpis sprzed zmiany: zapisane 85 °C, dawna wartość domyślna, przechodzi na 90 °C; wartość ustawiona przez użytkownika zostaje, a naprawialne zgłoszenie raz prosi o jej sprawdzenie (`changed_defaults.py`) |
| Czas blokady taktowania kotła (zaawansowane, **Kocioł**) | brak — alarm startów powyżej 12 w godzinie | odczytany w menu instalatora kotła; z nim alarm idzie za kotłem, 60 ÷ (ten czas + 2 min) startów na godzinę, nigdy powyżej 12 — 3 min w większości kotłów daje 12, 7 min Wolfa 6,7, 20 min Vaillanta 2,7 (instrukcje producentów); czas dłuższy niż w kotle daje fałszywe alarmy (decyzja właściciela z 2026-11-30) |
| Licz przerwy, które kocioł robi sam (zaawansowane, **Ogrzewanie**) | wyłączone | „Nie daje ciepła” włączony w przerwach kotła pomaga tylko SmartPI 1.2.1 lub nowszemu z ogrzewaniem wodnym i czujnikiem wody; gdzie indziej może zrobić pokoje zimniejszymi, a przy buforze lub sprzęgle hydraulicznym może mówić nieprawdę; wtyczka nie widzi algorytmu pokoi, więc decyduje ten, kto zna dom (właściciel, 2026-12-30) |
| Próby zapłonu kotła przed blokadą (zaawansowane, **Kocioł**, z licznikiem zapłonów) | brak — alarm liczników przy wzroście o 3 w ciągu doby | odczytane w instrukcji: 5 w kotłach Ideal, Worcester, Baxi i Remeha, 3 według ANSI Z21.13; z nimi alarm pojawia się przy próbach jednej blokady; za duża liczba przepuszcza blokadę bez zgłoszenia (decyzja właściciela z 2026-11-30) |
| Sygnały usterki kotła | brak | użytkownik mapuje własną usterkę kotła tam, gdzie pokazuje ją integracja |
| Zaciski termostatu (bramka) | brak — wymagane; „nie wiem” blokuje sterowanie | styk włącz/wyłącz nie mógłby ogrzać domu po awarii, gdy jest w stanie „wyłączone” (decyzja 1) |
| „Kocioł ma własny regulator pokojowy” | nie zaznaczone | bez tego brak odpowiedzi od VT oznacza brak grzania i alarm, nigdy domysł (odpowiedzi F, M) |
| Stan spoczynku przekaźnika | wyłączony | przekaźnik pozostawiony „włączony” grzeje bez regulacji pokojowej; powiadomienie mówi, kiedy „wyłączony” zostawia dom bez ogrzewania |
| Ustawienia przekaźnika | „nie wiem” — jego raport stanu jest traktowany jak „nie” | ostrożny odczyt każdej niewiadomej: ślepe powtórzenia, „może włączony” po zaniku zasilania, „może mieć zegar” |
| Odstęp powtarzania przekaźnika | 300 s (10–300 s) | odnawia przekaźnik, który może sam się wyłączyć, bez zalewania go poleceniami |
| Zaznaczenie „osobny styk” przekaźnika | nie zaznaczone — sterowanie nie startuje bez niego | ustawienie zapisane w pamięci kotła zużywałoby się przy każdym przełączeniu (odpowiedź G) |
| Przywrócenie sterowania po ustąpieniu | tylko przez użytkownika (przycisk problemu albo wyłączenie i włączenie) | inny sterownik może nadal działać; użytkownik najpierw sprawdza. Do tego czasu termostat podłączony przewodem grzeje sam, a przy samodzielnej bramce nikt nie prosi kotła o ciepło |
| Limit wieku świeżości | automatyczny: brak, dopóki źródło cztery razy nie powtórzy niezmienionej wartości, potem 5 × jego rytm i co najmniej 2 × jego drugi największy odstęp (I13.2), 10–30 min (sygnał tylko pokazywany, jak liczniki zapłonów kotła, 10 min–12 h; pogoda 3–12 h) (tymczasowe) | wiele źródeł raportuje tylko przy zmianie; założony limit na takim źródle zatrzymałby sterowanie przy niezmiennej pogodzie |

Stałe wartości (S-37) — nie są opcjami. Każdy wiersz jest albo postanowiony (podana jest jego
decyzja lub data), albo tymczasowy; wiersz, który nie podaje żadnej decyzji — „istniejące”,
„powód do potwierdzenia” lub sam powód — jest tymczasowy. „Powód do potwierdzenia” oznacza
wartość, której powód nie jest jeszcze zapisany; każdą tymczasową wartość sprawdzamy ponownie na
danych prawdziwych kotłów.

Sprawdzone z literaturą 2026-11-26 ([literatura](literature.md); krok I13): zgodne — kształt krzywej
i wykładnik grzejników 1,3, „pełne otwarcie” od 95 %, wodę ustawia najbardziej wymagający obieg,
limit obiegu, utrata łączności z kotłem po 5 min w ciągu 10 i jej powrót, nastawa powtarzana co
30 s tam, gdzie nadpisanie wygasa, histereza alarmów, nastawa awaryjna w punkcie projektowym
krzywej, rada o cyklu VT co najmniej 10 min. Wartości umowne, a nie progi szkodliwości podane w
literaturze: starty na godzinę (6 dla ostrzeżenia, 12 dla alarmu), krótkie palenie poniżej 10 minut,
10 paleń krótszych niż minuta na dobę dla niestabilnego zapłonu. Wykładnik podłogówki 1,1 dotyczy
powierzchni podłogi; po stronie wody to około 1,0 (Olesen 2007): różnica jest poniżej 1 K.

Sprawdzone ponownie dla werdyktu sterowania, od I15.3 diagnozy kotła, 2026-11-30 (decyzja
właściciela: „aktualizujemy zgodnie z publikacjami”; [literatura](literature.md), „Diagnoza
kotła”): jej progi startów i 10-minutowe krótkie palenie opierają się teraz na amerykańskiej normie badań;
udział krótkich paleń ustąpił paliwu traconemu na startach; obciążenie poniżej mocy minimalnej
kotła stało się informacją; kondensacja jest oceniana według paliwa; diagnoza z mniej niż 21 dni z
ogrzewaniem jest wstępna. Własny wybór wtyczki, szukany i nieznaleziony w źródłach: okno 28 dni,
reguła 3 z 4 i 60 % widzianego sezonu. Sprawdzenia zależne od pogody są ważone w pasmach temperatury
zewnętrznej do sezonu odniesienia.

Sprawdzone dla I28 2026-12-09, przed budową (zasada właściciela: o wartościach decyduje
literatura; [literatura](literature.md), „Obieg za zaworem mieszającym”). Zgodne: zapas na
mieszanie 5 K, najwyższe roszczenie ustalające wodę kotła, wzrost wody od razu, zawór zamknięty,
gdy jego obieg o nic nie rości i gdy zginie jego czujnik, zapisy temperatury zadanej co 0,5 K i
najwyżej raz na minutę, zawór zostawiony zamknięty przy oddaniu. Zmienione przez literaturę: jedna
średnia zewnętrzna dla całego domu, nie po jednej dla każdej krzywej; własny ogranicznik
bezpieczeństwa podłogi wymagany, a nie tylko doradzany; drugi stopień dla zaworu, który się nie
zamyka; oddanie napędu A ograniczone do maksimum obiegu; 45 °C proponowane dla podłogi; pętla
zaworu nie wolniejsza niż kilka minut. Własny wybór wtyczki, nieznaleziony w żadnej publikacji:
trzymanie roszczenia (wtedy 30 minut, od W32 15 minut albo jeden cykl), granice kroków zaworu, 2 K przez 60 s.

| Wartość | Gdzie | Dlaczego |
|---|---|---|
| Częste starty: alarm powyżej 12 startów w godzinie — gdy podano czas blokady taktowania kotła, powyżej 60 ÷ (ten czas + 2 min), nigdy powyżej 12; ostrzeżenie powyżej 6 na godzinę przez 3 h | `core/alarms.py` | 12: górna granica przy 3-minutowej blokadzie taktowania, którą ustawia większość producentów (Bosch, Buderus, Worcester Bosch, Baxi, Navien), przy paleniach po 2 minuty; 5 min w Weishaupt, 7 w Wolf, 20 w Vaillant (instrukcje producentów); nigdy powyżej 12, bo krótszy czas nie czyni więcej startów w porządku (zasada 14); 6 na godzinę przez 3 h: wartość umowna — projektowa wartość TPI kotłów gazowych (BRE 2017; EST 2010) i amerykańska reguła branżowa. Decyzja właściciela z 2026-11-30. Progi nie mają pola (I14.14); czas blokady taktowania to opcjonalny fakt o kotle |
| Niestabilny zapłon: 3 lub więcej paleń na ogrzewanie krótszych niż minuta w jednym wezwaniu do grzania — w ciągu 15 min od pierwszego, gdy wezwanie nie jest znane — bez paleń na ciepłą wodę; gdy wskazano liczniki kotła nieudanych startów (OpenTherm ID 113) albo za słabego sygnału płomienia (ID 114), zamiast tego: alarm przy wzroście o 3 lub więcej na którymkolwiek w ciągu doby — próby jednej blokady albo własna liczba prób kotła, gdy ją podano — i ostrzeżenie przy wzroście w 2 lub więcej z ostatnich 7 dni | `core/alarms.py` | kotły blokują się po 3 do 5 nieudanych próbach (instrukcje Ideal, Worcester, Baxi, Remeha; 3, potem godzina blokady, według ANSI Z21.13); kocioł zapisał 4 blokady w 7 tygodni, zanim opóźniony zapłon rozerwał mu przewód spalinowy (Technical Safety BC 2021); kocioł dwufunkcyjny pali kilka sekund przy krótkim poborze z kranu (GASTEC 2009). Słabe dowody dla reguły paleń: żadne badanie nie wskazuje paleń krótszych niż minuta jako objawu złego zapłonu; 15 min to wybór wtyczki. Decyzja właściciela z 2026-11-30. Bez pola od I14.14; liczba prób to opcjonalny fakt o kotle |
| Ostrzeżenie o zabrudzeniu: spaliny minus powrót w ustabilizowanych paleniach na ogrzewanie, ostatnia doba wobec dni 4–8 wcześniej, porównane w paśmie 10 punktów modulacji najlepiej pokrytym w obu oknach — wzrost o ponad 5 K; gdy modulacja nie jest znana, wszystkie próbki, ponad 10 K | `core/alarms.py` | temperaturę spalin śledzi się przy stałej mocy palnika (DOE Steam Tip Sheet #7); sama moc zmienia różnicę spaliny minus powrót o 10–23 K (dane techniczne Vaillant ecoTEC plus). Decyzja właściciela z 2026-11-30; 5 K tymczasowo; szerokość pasma to wybór wtyczki — w 10 punktach moc zmienia różnicę najwyżej o około 2,3 K |
| Zatrzymanie: postój kotła — płomień zgaszony, gdy nic nie prosi o ciepło (wezwanie VT wyłączone albo nastawa CO nie cieplejsza niż nastawa najcieplejszego grzejącego pokoju) dłużej niż jeden okres regulacji pokoi: najdłuższy z najdłuższego cyklu VT, 10 min i czasu blokady taktowania kotła, jeśli jest podany. Płomień zgaszony przy trwającym wezwaniu nigdy nie jest zatrzymaniem; przy nieznanym wezwaniu wtyczka nie ocenia. Długa przerwa przy trwającym wezwaniu nie ma własnej nazwy: przy wodzie dużo za zimnej kocioł czeka, aż jego woda ostygnie, zanim zapali się znowu, więc sama długość tego nie rozstrzyga | `core/stops.py` | kocioł taktuje — włącza się i wyłącza — gdy obciążenie jest poniżej jego mocy minimalnej (DESNZ, HEM-VAL-05, 2023, s. 4), a jego własne funkcje kończą palenie „before the heating demand has been satisfied” (Bennett, Elwell, Oreszczyn, 2019, s. 15), więc płomień zgaszony przy wezwaniu to nie postój. Regulacja pokoi (TPI) zmienia czasy włączenia i wyłączenia „within a constant cycle period” (BRE, 2017, s. 15), 6 cykli na godzinę dla gazu, okres 10 min (BRE, 2017, s. 34; karta katalogowa Honeywell DT90, s. 6): gdy któryś pokój prosi o choć trochę ciepła, przerwa w wezwaniu jest krótsza niż jeden okres. Kotły blokują palnik po każdym wyłączeniu grzania (Bennett i in., 2019, s. 4), Vaillant domyślnie na 20 min, 2–60 (instrukcja ecoTEC plus, §10.1). Żadne źródło nie definiuje zatrzymania ani jego czasu: wyprowadzone z okresu TPI, wybór właściciela z 2026-12-06, K4. Żadne źródło nie odróżnia długiej przerwy przy wezwaniu od ciepła nieodebranego: decyzja właściciela z 2026-12-06 |
| Pokoje wciąż wołają: pokój niedogrzany od 0,5 K poniżej nastawy albo przy pełnym zapotrzebowaniu w VT (95 % otwarcia), przez całe 6 h bez postoju kotła (zatrzymania, wiersz wyżej) | `core/stops.py` | 0,5 K: regulatory pokoi wahają się bardziej — strefa nieczułości termostatu 0,5–1 °C (EST 2010), histereza zaworu grzejnikowego do 1 K (EN 215), 0,9–1,8 K liczone w EN 15316-2 (Seifert i in. 2015); decyzja właściciela z 2026-11-30. 6 h: wybór wtyczki, tymczasowo — żadne źródło nie podaje czasu (szukano: tabele dogrzewania EN 12831, płatne; optymalny start Siemens i Honeywell, bez limitu; FAQ Heatmiser, 3 h dla większości domów; EST 2010; BBRI 2022) |
| Krótkie palenie: poniżej 10 minut | `core/metrics.py` | czas pracy kotła w amerykańskiej normie badań, 9,7 min przy średnim obciążeniu sezonu (ASHRAE 103, NISTIR 6913 s. 7); TPI potrzebuje co najmniej 10 min (GASTEC dla EST 2010 s. 63). Pokazywane obok paliwa traconego na startach, już nie jako osobny problem (2026-11-30). Bez pola od I14.14 |
| Powrót dla kondensacji: 55 °C dla gazu ziemnego albo nieznanego paliwa, 51 °C dla LPG, 47 °C dla oleju opałowego | `core/metrics.py` | punkt rosy wody w spalinach: 55,6 / 51,4 / 47,0 °C bez nadmiaru powietrza (Bosch); 130 / 125 / 115 °F, 54,4 / 51,7 / 46,1 °C (Arena 2013); około 55 °C dla gazu (BEIS 2022 s. 15). Nieznane paliwo dostaje próg gazu, ostrożny: udział kotła na LPG wychodzi z nim zawyżony, nigdy zaniżony — LPG jest osobnym źródłem ciepła od 2026-11-30, a wpis z odpowiedzią „gaz” zostaje przy 55 °C; kocioł elektryczny niczego nie spala i jest zapisany jako niekondensacyjny, więc nic nie jest oceniane; pętle podłogówki niczego tu nie zmieniają — punkt rosy dotyczy spalin, a oceniany powrót jest powrotem kotła, ze wszystkich obiegów razem. Bez pola od I14.14 |
| Diagnoza kotła: najpierw 7 dni danych, potem ostatnie 28 dni z danymi, ze sterowaniem i bez (I15.3); wstępna, dopóki nie ma w nich 21 dni z ogrzewaniem | `config.py`, `core/diagnosis.py` | 7: tydzień pogody; 21: rządowa ślepa próba mierników strat ciepła (7 dni rozrzut ±33 %, 21 dni 15–28 %, TEST 2022 s. 92) i trzy tygodnie IEA EBC Annex 71 (2026-11-30); 28: wybór wtyczki, cztery tygodnie — żadna publikacja nie podaje okna (szukano: ASHRAE Guideline 14, IPMVP, TEST, przewodnik SMETER, Landry i inni 2016, Annex 71), tymczasowo. Kryteria zależne od pogody są ważone w pasmach temperatury zewnętrznej do sezonu odniesienia (następny wiersz). Bez pola od I14.14 |
| Pasma temperatury zewnętrznej diagnozy: 5 K, każde palenie na c.o. w paśmie temperatury zewnętrznej z chwili jego startu; każde pasmo ważone godzinami, jakie ma w nim sezon odniesienia — przeciętny sezon Ecodesign, dopóki zachowane dni nie sięgają 52 tygodni wstecz, potem własny rok domu do 15 °C — pasmo poza nim liczone jak jego najbliższy skraj; pasma bez grzania pominięte, ich część sezonu pokazana jako jeszcze niewidziana; tak ważone są starty, paliwo tracone na startach, udział kondensacji, średni powrót i obciążenie; pewny od 60 % wagi sezonu | `core/season.py`, `core/daily.py` | decyzja właściciela z 2026-11-30: badania terenowe oceniają sezon albo ważą według pasm temperatury zewnętrznej (Landry i inni 2016: pasma co 5 °F ważone godzinami typowego roku; Butcher 2004: sezon według stopniogodzin); przeciętny sezon: rozp. 811/2013, załącznik VII, tabela 12, 4 910 godzin od −10 do +15 °C; 5 K: pasma temperatury zewnętrznej, których monitor już używa; 60 %: wybór wtyczki — żadna publikacja nie podaje, jaką część sezonu diagnoza musi zobaczyć (szukano: ASHRAE Guideline 14, IPMVP, TEST, przewodnik SMETER, Landry i inni 2016, Annex 71) — mniej więcej dwa środkowe pasma, 0–9 °C, 65 % przeciętnego sezonu |
| Niestabilny zapłon: więcej niż 10 paleń krótszych niż minuta w ciągu doby, bez paleń na ciepłą wodę; gdy wskazano liczniki kotła nieudanych startów (OpenTherm ID 113) albo za słabego sygnału płomienia (ID 114) — ponad 2 na którymkolwiek w ciągu doby | `core/alarms.py` | krótki pobór z kranu w kotle dwufunkcyjnym nie gasi płomienia; liczniki kotła są jego własnym dowodem, oceniane po przyroście, a wyzerowanie nic nie liczy; 2 na dobę tymczasowo (nie znaleziono progu szkodliwości). Bez pola od I14.14 |
| Starty diagnozy na godzinę z grzaniem: mało do 1,5, częste powyżej 3, pomiędzy informacja | `core/diagnosis.py` | ASHRAE 103: kocioł najwyżej 2 cykle na godzinę, 1,4 przy średnim obciążeniu sezonu (NISTIR 6913 s. 4, 7), średnio 1,3 (DOE 1997); 3 to 1,5 maksimum testu i mniej niż mediana z brytyjskich domów, około 4 (Bennett i inni 2019) — 2026-11-30 |
| Paliwo tracone na startach: 3,2 s pełnej mocy wejściowej kotła na start, wobec palenia i jego 17 s rozpalania — palenie liczone w udziale palnika w najwyższej mocy kotła, gdy znane są modulacja i obie moce, w innym razie jak przy pełnej mocy, co daje niższą liczbę; problem od 1 % | `core/metrics.py`, `core/diagnosis.py` | model badania terenowego EST/GASTEC (2009, załącznik B s. 89, tabela 3 s. 18; dla obiegu 80/60, więc raczej zawyżony); 1 %, średnie palenie około 5 min przy pełnej mocy: wybór wtyczki z tego, co daje lepsza regulacja (Olson i Schoenbauer 2018 s. 8: 1,9 %; klasy regulacji 1–4 %, BRE 2017 s. 26). Zastąpiło „ponad połowę paleń krótszych niż 10 min”, czego żadna publikacja nie podaje (2026-11-30) |
| Kondensacja: mało poniżej 50 % czasu palenia na c.o.; dobra od 90 % dla gazu ziemnego albo nieznanego paliwa, 85 % dla LPG, 75 % dla oleju; pomiędzy — informacja; obok średni powrót w czasie paleń na c.o. i próg powrotu dla kondensacji | `core/diagnosis.py` | 50 %: powrót poniżej punktu rosy „przez większą część roku” (BEIS 2022 s. 15); cele około 6 punktów poniżej tego, co osiągnęła kompensacja pogodowa — 96 / 90 / 80 % (Butcher 2004) — i poniżej 96 % zoptymalizowanych instalacji (Arena 2012); średni powrót, bo według niego SAP 10.2 ocenia sprawność kotła (tabele D1–D3) — 2026-11-30 |
| Obciążenie poniżej mocy minimalnej kotła: często od 30 % czasu grzania — informacja, problem, gdy najniższa moc kotła to połowa obciążenia projektowego lub więcej albo kocioł szybko taktuje (częste starty albo 1 % tracony na startach); od 10 do 30 % informacja; rzadko poniżej 10 %; oceniane z temperatur zewnętrznych wszystkich zachowanych dni, ważone w pasmach do sezonu odniesienia; pokazane z temperaturą zewnętrzną, powyżej której dom potrzebuje mniej niż ta moc, samą mocą i średnim paleniem | `core/diagnosis.py`, `core/daily.py` | 30 %: moc minimalna około 0,3 obciążenia projektowego w referencyjnych sezonach Ecodesign (rozp. 811/2013, 813/2013, wyliczone), tam, gdzie źródła widzą początek problemu; 0,5: stosunek mocy do obciążenia powyżej 3 przy modulacji 1:6, gdzie przewymiarowanie kosztuje 6–9 % (Bennett i Elwell 2020); szybkie taktowanie: HEM-VAL-05, którego duże straty przyszły właśnie z nim; 10 %: około 0,15 obciążenia projektowego (wyliczone); wszystkie zachowane dni, bo jeden miesiąc może różnić się od sezonu dwukrotnie — 2026-11-30 |
| Krok sterowania 10 s | `const.py` | grzanie od razu podąża za decyzją VT |
| Podtrzymanie 30 s | `control_config.py` | OTGW potrzebuje `CS` co najmniej raz na minutę |
| Najniższe `CS` OTGW 8 °C | `transport/writers.py` | poniżej 8 °C nadpisanie nigdy nie wygasa |
| Limit czasu potwierdzenia 120 s; tolerancja 0.5 K — także strefa nieczułości dla małych zmian krzywej, co ogranicza liczbę startów (symulacja: x1.20 przy +8 °C z nią, x1.36 bez niej); granica, przy której woda jest trzymana (najniższa lub najwyższa temperatura wody, maksimum lub potrzeba obiegu, maksimum kotła), jest zapisywana dokładnie, gdy rampa ją osiągnie, powyżej 0.05 K (F14, J4 z 2026-10-14) | `core/guards.py`, `core/loop.py` | tymczasowe (powód do potwierdzenia) |
| Odstęp zapisu co najmniej 5 s | `core/guards.py` | jeden zapis na krok |
| Własne wygaśnięcie wtyczki po 60 s ciszy | `core/guards.py` | nadpisanie OTGW wygasa po około minucie |
| Okno ponownego zapisu 24 h | `core/guards.py` | postanowione 2026-09-25 |
| Ponowienie oddania sterowania co 60 s | `control.py` | istniejące |
| Utrata łączności: 5 min nieświeże w ciągu 10 min; powrót po 60 s świeżych, po 10 min po drugiej utracie w ciągu godziny (I13.2) | `core/controller.py` | 5 min postanowione 2026-09-25; okno i powrót tymczasowe |
| „Wyłącz” VT wykonywane, gdy trwa przez czas przytrzymania (następny wiersz); „włącz” od razu (I12.23, I17.1); od razu, gdy VT trzyma każdy pokój wyłączony przez tryb centralny, „Stopped”; to przytrzymanie i podtrzymanie przez opóźnienie włączenia VT tylko wtedy, gdy płynie ciepło — płomień pali się bez ciepłej wody —, według czasu, gdy płomień nie jest znany (I26.1) | `core/controller.py` | tymczasowo: samo przytrzymanie — decyzja użytkownika z 2026-11-28, według literatury; 2 minuty — decyzja właściciela z 2026-12-03, po J4 na `qas` 9924a54 — przy 15-minutowym cyklu VT 75 wyłączeń VT trwało 30 s lub dłużej, a 67 z nich zgasiło palnik po 30-sekundowym przytrzymaniu, 59 z tych w ciągu 2 minut; termoelektryczne siłowniki zaworów w pokojach i tak zamykają się 2–4 minuty; „Stopped” od razu — decyzja właściciela z 2026-12-07, po pytaniu z J4 na `qas` e31cbda: to nie granica cyklu; tylko gdy płynie ciepło — decyzja właściciela z 2026-12-09: wezwanie trwające kilka sekund, które skończyło się, zanim palnik się zapalił, było przytrzymane aż do startu |
| Długość przytrzymania z danych instalacji (I26.2): domyślnie 120 s, przy mniej niż 20 próbkach albo nieznanym opóźnieniu włączenia VT; próbki — każde „wyłącz” VT z ostatnich 7 dni, przy którym płynęło ciepło, jego powrót to następne „włącz” pomocnika minus opóźnienie VT, liczony w ciągu 180 s; powroty w co najmniej 1 na 3 próbki: ich 80. percentyl, zaokrąglony w górę do 10 s, w granicach 30–180 s; rzadziej: 0 s, gdy VT ma opóźnienie włączenia, 30 s, gdy go nie ma; wyliczane przy starcie i raz na dobę, zmienia się najwyżej o 30 s na dobę; „wyłącz” w ciągu 10 s po początku własnego wstrzymania wtyczki jest jej własnym (`HOLD_BEFORE_S`), a wstrzymanie po „wyłącz” VT liczy się jako powrót dopiero po 30 s, w których wtyczka ani nie grzała, ani nie trzymała z dala chcianego ciepła (`QUIET_LEAST_S`) | `core/off_hold.py`, `core/history.py`, `control.py` | decyzja właściciela z 2026-12-09: przytrzymanie opłaca się tylko tam, gdzie pokoje znów wołają w jego czasie, a gdy opóźnienie włączenia VT jest tak długie jak przytrzymanie, nie mogą, więc jedna długość nie pasuje do każdej instalacji. 120 s — dotychczasowe przytrzymanie (I17.1); 1 z 3 próbek: decyzja właściciela z 2026-12-09; 20 próbek, 7 dni, 180 s, 30 s, 80. percentyl, 10 s i 30 s na dobę — wybór wtyczki, tymczasowo; 10 s i 30 s własnych wstrzymań wtyczki (W61): wybór wtyczki, tymczasowo, drugie po to, by wstrzymanie zaczynające się, gdy kończy się palenie, nie było brane za ponowne wołanie pokoi |
| Grzanie, które wtyczka dała, trwa, gdy VT odlicza opóźnienie włączenia, a przytrzymanie „wyłącz” VT kończy się tylko przejściem w to podtrzymanie: do „włącz” VT, najwyżej tyle, co opóźnienie VT z jego ustawień — nie więcej niż 600 s — i 30 s od ogłoszenia odliczania przez VT; przy opóźnieniu 0 albo nieznanym nic nie jest podtrzymywane (I23), ani gdy nie płynie ciepło (I26.1) | `core/controller.py` | samo podtrzymanie — decyzja właściciela z 2026-12-08, po tym, jak ponowne uruchomienie Home Assistant w czasie grzania dało jeden dodatkowy start palnika: VT odlicza opóźnienie przy każdym włączeniu, więc przerwa między dwoma wezwaniami nigdy nie jest krótsza od opóźnienia, a 2-minutowe przytrzymanie prawie nigdy jej nie obejmowało; opóźnienie pozwala wolnym zaworom otworzyć się przed startem kotła, a gdy kocioł grzeje, czekanie nic nie daje. 30 s — wybór wtyczki, tymczasowo: pętla zdarzeń Home Assistant, w której działa licznik VT i jego polecenie, opóźnia się pod obciążeniem, najbardziej przy starcie, a wtyczka widzi „włącz” VT w swoim następnym kroku; to ćwierć zwykłego 120-sekundowego opóźnienia i najwięcej grzania, jakie podtrzymanie dodaje, gdy VT na końcu opóźnienia nie grzeje — do VT 12.0.0 VT postanawia tak na jego końcu; 12.1.0 kasuje opóźnienie, gdy pokoje przestają wołać, bez słowa do wtyczki, i zaczyna nowe, ogłoszone od nowa, gdy znów wołają. 600 s — zakres opóźnienia w samym VT (VT 12.0.0 i 12.1.1 `config_schema.py`) |
| Utrzymanie temperatury zewnętrznej 1 h; potem średnia z ostatnich 24 h zapisu, od 6 h zapisu; stała czasowa temperatury zewnętrznej 3 h, 12 h, gdy którykolwiek pokój domu ma ogrzewanie podłogowe — jedna wartość dla domu, którą czyta każda krzywa (I13.8, I28.2) | `core/curve.py`, `control_config.py` (`house_emitters`) | utrzymanie: decyzja właściciela z 2026-11-30 — żaden producent nie trzyma odczytu przez godziny (Viessmann, Danfoss ECL, tekmar, Siemens RVL470 przełączają od razu; Theben EU 1 KNX uznaje wartość z magistrali za utraconą po 5–60 min); średnia: odpowiedź właściciela z I14.11, jak w EAC 5 firmy Stiebel Eltron, który zapisuje wartość dobową; jedna wartość dla domu: producenci tłumią raz, dla budynku, nigdy według odbiornika ciepła (Siemens RVS46 linia 6110 i LMS14, Viessmann Vitotronic 200-H kodowanie 90, Buderus RC310 „Dämpfung”; I28.2, 2026-12-09); stałe czasowe: tymczasowe (3 h: domyślne ustawienie Buderus RC310 działa „w ciągu trzech godzin”, jedyne odniesienie producenta, Open after 0.2.2, #27; 12 h: betonowe podłogi czynią budynek powolnym, Kull i in. 2020, a stałe czasowe budynku u producentów to 10–20 h dla większości budynków, Siemens RVS46 i LMS14, domyślnie 15–21 h — 12 h w dolnej części, bo dłuższa średnia dłużej trzyma wodę wyżej podczas ocieplenia) |
| Rampa działa w obie strony: spadek wody w jej tempie, tak jak wzrost (spadek po cieplejszej grupie w tempie „Rampy krzywej podłogówki”, gdy ją ustawiono, W55); pomijana dla limitów instalacji — do limitu tylko tam, gdzie ostatnia nastawa jest powyżej niego —, dla pierwszej nastawy sesji i gdy rampy nie ustawiono (S-23) | `core/controller.py` | wybór wtyczki (decyzja właściciela z 2026-11-30): producenci ograniczają tylko wzrost — Siemens RVL482 przeciw trzaskom, Danfoss ECL przeciw szczytom obciążenia, Weil-McLain NURO przeciw nadmiernej reakcji mocy palnika — i żaden nie podaje powodu, by spadek był natychmiastowy; symulator zmierzył 1,27 razy więcej startów niż własna regulacja kotła z rampą w obie strony wobec 1,46 razy tylko przy wzroście (korekta komfortu włączona, dobowe wahanie przy −5 °C; przy 30-sekundowym przytrzymaniu „wyłącz” VT sprzed I17.1) |
| Zawieszony czujnik: jedna wartość trzymana 12 h, gdy pogoda zmienia się o 3 K lub więcej — wartość pogody trzymana krócej niż 1 min od zmiany czujnika jest pomijana (F32, decyzja właściciela z 2026-12-07: zmiana obu w tej samej chwili to nie ruch pogody); odchylenie 6 K na przestrzeni co najmniej 2 h nakładających się danych | `core/signal_check.py` | tymczasowe (powód do potwierdzenia) |
| Zamienione zasilanie i powrót, ostrzeżenie (I19.11): powrót o ponad 5 K wyższy od zasilania przez ponad 1 h paleń grzewczych ostatniej doby, bez zasilania o ponad 5 K wyższego w tym czasie; pierwsze 10 min palenia, ciepła woda i 2 min po niej nie są oceniane | `core/plausibility.py` | 5 K: więcej niż dwa czujniki kotła po ±2 °C (Bennett, Elwell, Oreszczyn 2019; Buderus: ±3 % przy 25 °C); 2 min: czas ciszy wtyczki po poborze; 10 min: jej 3 min do ustalonego palenia grzewczego, poszerzone dla kotła z dużą ilością wody; 1 h: sześć razy tyle. Własny wybór wtyczki, po ostrożnej stronie |
| Czujnik wewnętrzny wybrany jako zewnętrzny, ostrzeżenie (I19.11): przez dobę znaną w 90 % czujnik zewnętrzny w granicach 3 K od średniej pokoi i nie niżej niż 15,5 °C przez 95 % czasu, gdy dom prosił o ciepło 6 h — albo, przy encji pogody znanej równie długo, jej średnia o ponad 6 K inna | `core/plausibility.py` | 3 K: temperatury projektowe ogrzewanych pokoi po 2 K w obie strony od środka ich zakresu (IES VE, tabela 12) plus termometry; 15,5 °C: podstawa brytyjskich stopniodni, powyżej której ogrzewanie nie jest potrzebne (Carbon Trust CTG004); 95 %: wietrzenie 5–10 min dwa lub trzy razy dziennie (Umweltbundesamt); 90 %: udział wtyczki dla użytecznego okresu; 6 K: jej odchylenie od pogody (wyżej); 6 h: ćwierć doby, wybór wtyczki |
| Korekta komfortu — niedostępna (nieaktywna): jej limit domyślnie 3 K; najszybciej 30 min na K; 3 h na krawędzi; 1 K powyżej zatrzymuje wzrost; zaspokojona poniżej 70 %; brakuje 0.3 K, po 2 cyklach VT i 60 min; 1 K na 4 cykle najwolniejszego pokoju; nieznany cykl liczy się jako 15 min; najwyżej 3 K na dobę; obniżenie najwyżej 3 K, najszybciej 2 h na K, 3 K na dobę; skrajna pogoda poniżej projektowej temperatury zewnętrznej albo szybciej niż 2 K na godzinę | `core/controller.py`, `core/comfort_rules.py` | niedostępna (decyzja właściciela z 2026-12-08, §7) |
| Długie palenie bez nagrzewania: przebieg 3 h, przerwy płomienia do 30 min zachowane; pokój, który rośnie o mniej niż 0.2 K, się nie nagrzewa; woda doszła do nastawy, gdy zasilanie choć raz w ostatnich 30 min jest najwyżej 1 K poniżej niej albo powyżej, czy palnik gaśnie, czy nie (F15 z J4: kocioł na minimum ponad zbyt niską nastawą; uwaga użytkownika z 2026-11-22: własna histereza i opóźnienia kotła); 90 % to wysoka modulacja, przy granicy mocy z płomieniem przez cały czas; każdy pokój o 0.3 K ponad nastawą przez 1 h to woda za ciepła; średnie z 30 min | `core/long_run.py` | przerwy postanowione w K4 (użytkownik, 2026-11-17, F10 z J4: kocioł taktujący na minimum przy niedogrzanych pokojach to ten sam przypadek); reszta tymczasowa (G11 E) |
| Odczyty spełniają próg z dokładnością 0.005 K: przyrost 0.2 K od 19.0 do 19.2 to 0.2, niedobór 0.3 K, jak odczytany, to 0.3 | `core/readings.py` | I16.1: odczyty idą co 0.1 K, czego binarna liczba zmiennoprzecinkowa nie utrzyma (19.2 − 19.0 to 0.19999…); połowa z 0.01 K jest daleko ponad zaokrągleniem i pod każdym prawdziwym krokiem. Własny wybór wtyczki. Pokój dokładnie 0.3 K pod nastawą jest więc nadal niedogrzany, nie „z powrotem” |
| Długie palenie bez nagrzewania, poprawione (I16.1): przebieg kończy zgaszenie płomienia, gdy nic nie prosi o ciepło (centralny kocioł VT nie wzywa albo nastawa CO nie jest cieplejsza niż najcieplejsza nastawa pokoju), bez względu na długość; przebiegi liczy się raz; próbki z czasu ładowania zasobnika albo gdy nastawa nie prosi o ciepło są pomijane; pokój z podniesioną nastawą jest pomijany, aż ją osiągnie albo minie jego okno | `core/long_run.py` | decyzje właściciela z 2026-12-01 (`docs/en/development/plans/plan-i16-long-burn.md`, 1), z analizy trzech przebiegów jego instalacji, które były zaokrągleniem, oknem sąsiada i powolną podłogą. Własny wybór wtyczki |
| Długie palenie: pokój z ogrzewaniem podłogowym ocenia się w oknie 6 h, pokój z grzejnikiem w 3 h | `core/long_run.py` | własny wybór wtyczki, tymczasowy: podłoga odpowiada wolno (źródła I13.8: 1,9 do 94 h, Kull i in. 2017). Dłuższe okno, nie tempo: odczyty idą co 0.1 K, zbyt zgrubnie, by czytać tempo z kilku godzin |
| „Woda za chłodna” wymaga więcej niż jednego pokoju niedogrzanego i nienagrzewającego się albo ponad połowy ocenianych pokoi; jeden pokój sam to „jeden pokój się nie nagrzewa” (powód `room_not_warming`): sprawdź jego grzejnik, zawór albo okno | `core/long_run.py` | decyzja 3 właściciela z 2026-12-01. „Ponad połowa”: udział, który trzyma `core.controller._most_short`; własny wybór wtyczki |
| Okno otwarte dłużej niż 10 min w którymkolwiek ocenianym pokoju wstrzymuje „wodę za chłodną”; krótkie wietrzenie nie | `core/long_run.py` | porada Umweltbundesamt o wietrzeniu: około 5 min przy zimnej pogodzie, 5–10 min w sypialni, kuchni i łazience ([literatura](literature.md), „Wietrzenie i okna”). Odczytanie jej przez wtyczkę: ponad najdłuższe to już nie zwykłe wietrzenie |
| Po zamknięciu okna pokój jest pomijany, a pauza trwa, aż wróci blisko dawnej temperatury — najwyżej 1 h dla pokoju z grzejnikiem, 6 h dla pokoju z ogrzewaniem podłogowym | `core/long_run.py` | podłoga odpowiada wolno: wychłodzony pokój nad tradycyjną wylewką osiągnął 22 °C po około 4,6 h przy wodzie 35 °C i po około 2 h przy 55 °C (Klemke i in. 2016, rys. 4), a 6 h obejmuje oba przypadki; podłogi z wbudowanymi rurami potrzebują 1–9 h, by osiągnąć 95 % swojej odpowiedzi (Ning i in. 2017) — [literatura](literature.md), „Wietrzenie i okna”. Wartość w tym zakresie to własny wybór wtyczki. „Z powrotem” to mniej niż 0.3 K pod nią |
| Pokój, któremu zabrakło ciepła, gdy okno innego pokoju jest otwarte albo trwa jego wstrzymanie, dostaje znacznik „może okno sąsiada” i nie liczy się do „wody za chłodnej”, aż to wstrzymanie się skończy | `core/long_run.py` | decyzja 2 właściciela z 2026-12-01: wtyczka nie wie, które pokoje na które wpływają. Własny wybór wtyczki |
| Jedna przyczyna na długie palenie (I20.3): wskazana przyczyna trwa do końca przebiegu; inna zastępuje ją dopiero, gdy reguła znajduje ją bez przerwy przez 30 min — licznik rusza od nowa, ilekroć wskazana przyczyna wraca; pierwsza przyczyna przebiegu jest wskazywana od razu, a gdy reguła nic nie znajduje albo przebieg się kończy, przyczyna kończy się od razu (żadne źródło nie podaje zwłoki przed końcem alarmu) | `core/long_run.py` | ASHRAE Guideline 36, dodatek y, §5.21.11: stan usterki musi trwać domyślnie 30 min, zanim zostanie zgłoszony, „by tłumić fałszywe alarmy”; Siemens, white paper o ISA-18.2 (2021), s. 8: opóźnienie wyłączenia zamienia migający alarm w jeden ([literatura](literature.md)) |
| Termometr pokoju milczy, gdy ostatni pomiar w VT jest starszy niż opóźnienie bezpieczeństwa tego termostatu w VT, 60 min, jeśli nie jest ustawione (I19.5); uzasadnienie długiego palenia wskazuje go z wiekiem pomiaru i nic poza tym się nie zmienia (I20.7) | `core/quiet_thermometer.py` | żadna publikacja nie podaje czasu, po którym czujnik w pokoju o stałej temperaturze jest podejrzany: własne ustawienie użytkownika w VT, a gdy go nie ma, domyślne VT (VT 10.6.5 `config_schema.py`) |
| Częste starty według wyzwalacza: start to „VT wezwał”, gdy wezwanie VT przyszło najwyżej 5 min przed płomieniem, „po ciepłej wodzie”, gdy ciepła woda pracowała najwyżej 5 min przed nim, „zapalił się znów”, gdy wezwanie trwało przez całą przerwę — gdy sterowanie działało i grzało, „wyłącz” VT krótsze niż domyślne przytrzymanie, 2 min, nie przerywa wezwania (I17.1); przy podanym czasie antytaktowania kotła ten czas + 2 min, nigdy poniżej 5 min; przy wezwaniu pokoi dodaje się opóźnienie aktywacji VT | `core/starts.py` | 5 min: własny wybór wtyczki — kocioł po spalaniu odczekuje czas antytaktowania (3 min u większości producentów, liczba z alarmu), a potem potrzebuje zapisu sterowania, przedmuchu wentylatora i zapłonu (2 min). VT czeka swoje opóźnienie aktywacji, zanim przełączy pomocnika (VT 10.6.5 `feature_central_boiler_manager.py` 255–256). Tymczasowe |
| Przyczyna częstych startów: wezwanie krótsze niż 10 min jest krótkie (krótkie palenie monitora); „kilka pokoi” to 1 lub 2; wyzwalacz z ponad połową startów dominuje | `core/starts.py` | 10 min: krótkie palenie monitora, którego źródło podają wiersze diagnozy wyżej. „Jeden lub kilka” pokoi to słowa właściciela (decyzja 5 z 2026-12-01); 2 i „ponad połowa” to własny wybór wtyczki |
| Strefy, które same nie wezwą kotła: odpowiedź każdej strefy („tak”, „od X %”, „powyżej X %”, „nigdy”) z dwóch progów VT, jej mocy i urządzeń; pełne zapotrzebowanie to 95 % otwarcia; czekanie to jej czas przy pełnym zapotrzebowaniu, gdy pomocnik VT jest wyłączony, w ciągu 24 h i 7 dni | `core/zone_call.py` | własna reguła VT 10.6.5 (`feature_central_boiler_manager.py` 234, 514–538; `sensor.py`; `feature_power_manager.py`): wzywa, gdy liczba aktywnych urządzeń osiąga próg urządzeń albo suma mocy osiąga próg mocy, każde porównanie z `>=`, próg 0 to wyłączony. 95 % to jedno znaczenie pełnego zapotrzebowania we wtyczce (`core/readings.py`). Tylko informacja |
| Co zachowuje „dlaczego”: najwyżej 20 faktów, 24 pokoje, 24 starty, 8 faktów w wierszu, teksty do 64 znaków, na 100 najnowszych wpisach dziennika; biorą się tylko w chwili zdarzenia | `core/why.py`, `core/journal.py` | własny wybór wtyczki: najwyżej około 4 KB na wpis, więc magazyn dziennika pozostaje mały w każdym domu |
| Skąd te analizy czytają dane VT | `vtherm_link.py` | obciążenie każdej strefy z `entry_infos` jej termostatu (moc urządzenia i jednostka, sterowane encje, typ, tryb automatycznej regulacji, minimalne opóźnienie aktywacji, opóźnienie aktywacji centralnego kotła); dwa progi VT z encji `number`, które użytkownik wskazuje (I14.12) — jedyny wyjątek od „dane VT tylko przez `vtherm_api`” (właściciel, 2026-12-01), dla analiz i porad, nigdy dla sterowania; czujnik okna z Home Assistanta, jako własne urządzenie użytkownika. `vtherm_api` 0.13.1 nie ma ani progów, ani stanu okna |
| Strefa pobiera ciepło przy otwarciu powyżej 5 %, nasycona przy 95 % — dla nauki, alarmów i historii; to, czy strefa woła, wynika zamiast tego z reguły VT (powyżej 0, 2026-10-14) | `core/readings.py` | istniejące |
| Ciepło dostępne: zasilanie 2 K powyżej powrotu albo 3 K powyżej temperatury pokoju, gdy nie ma powrotu; histereza 1 K | `core/heat.py` | tymczasowe (I8, decyzja C1) |
| Wiarygodny odczyt pokoju od −30 do 45 °C, jedna reguła dla każdego odczytu pokoju | `core/limits.py` | węższy zakres ukryłby zimny pokój przed alarmem „oddane przy mrozie” i strefą krytyczną (S-06; tymczasowe) |
| Alarm braku przepływu po 3 min palenia bez przerwy (`LOW_FLOW_BURNING_S`), 5 min od zgaśnięcia płomienia albo gdy płomień nigdy nie był znany (`LOW_FLOW_HOLD_S`), najpóźniej po 8 min całego odcinka (`LOW_FLOW_LONGEST_S`); raz dane, trwa do końca odcinka | `core/alarms.py`, `core/water_path.py` | postanowione (właściciel, 2027-01-01; wcześniej 5 min, a 10 przy zgaszonym płomieniu): 3 min, bo własne przytrzymanie „wyłącz” VT trwa we wtyczce najwyżej 3 min, a siłownik termiczny zamyka się około 3; 5 min, najczęstszy wybieg pompy u producentów (Vaillant, Worcester, Buderus); 8 min, jedno i drugie razem, żeby płomień, który gaśnie i wraca, nie odkładał ostrzeżenia bez końca. W próbie na 24 symulowanych domach 0,1 ostrzeżenia na dobę podczas palenia i 0,6 przy zgaszonym płomieniu; czyta własne otwarcie każdego zaworu i stan każdego przekaźnika |
| Najkrótsza przerwa po grzaniu: 3 do 10 minut, 5 po włączeniu; domyślnie wyłączona | `core/least_times.py` | wybór wtyczki, tymczasowy: własne czekanie większości producentów po paleniu to fabrycznie 2,5 do 5 minut ([literatura](literature.md)); góra pozwala klimakonwektorom, które stygną w parę minut, pozostać znośnymi; żadna liczba zaoszczędzonych startów nie jest obiecywana |
| Limit otwartych zaworów: zawór otwarty na 5 % lub mniej liczy się jako zamknięty; z opóźnienia włączenia w VT jako czas otwierania siłownika liczy się najwyżej 5 min; formularz doradza przy przekaźnikach czekanie co najmniej tego czasu + 7 min, od 10 do 15 min; po starcie czekanie przed zatrzymaniem zaczyna się, gdy odczytano każde urządzenie, najpóźniej po 10 min; gdy każde urządzenie jest odczytane i zamknięte bez przerwy, wstrzymuje po 3 min, jeśli ustawiony czas czekania jest dłuższy (`SHUT_HOLD_S`) | `core/valve_guard.py` | W61, własne wtyczki, tymczasowe: 3 min jak w alarmie braku przepływu, żeby blokada nigdy nie przychodziła później niż ono; 5 % to granica ostrzeżenia o małym przepływie — żadne źródło jej nie podaje, a użytkownicy widzieli zawory, które nie przepuszczają wody aż do 11–22 %; 5 min to mniej więcej najdłuższy znaleziony czas otwierania; 7 min to tyle, ile zostawiają między nimi wartości początkowe (10 i 3); 10 min jak w okresie rozpoznania |
| Alarm o zablokowaniu po 2 min zablokowania, nie wcześniej niż 10 min po starcie; kasowany po 2 min, w których da się odczytać wszystko, co wymienia, albo po 10 min bez zablokowania; ostrzeżenie o utraconym odczycie otwarcia po 10 min; to o wstrzymanych pokojach po 1 h bez ciepła, gdy brakuje 1 K lub więcej albo temperatura jest niewiarygodna | `core/valve_watch.py` | W61, własne wtyczki, tymczasowe: głowica lub przekaźnik, które znikają i wracają w każdym cyklu, dają jeden alarm, a nie jeden na cykl |
| Blisko zamarzania: pokój zdejmuje limity od odczytu poniżej 7 °C (`FROST_BELOW`) do odczytu 9 °C lub więcej (`FROST_RELEASE`); bez prawdziwego odczytu to, co było znane, zostaje na 1 h (`UNKNOWN_HOLD_S`), potem pokój nie jest blisko zamarzania; zawór na 5 % lub mniej liczy się jako zamknięty (`SHUT_PCT`) | `core/near_freezing.py`, `core/alarms.py`, `core/valve_guard.py` | W67, wszystkie tymczasowe: 7 °C to wybór właściciela (2027-01-01), bo tyle ma domyślnie preset mrozu w VT; 9 °C sprawia, że limity nie włączają się i nie wyłączają z ostatnią cyfrą termometru; godzina jest własna wtyczki, jak gdzie indziej przy utraconym odczycie |
| Pokoje za małe na samodzielne grzanie: samo ograniczenie, a dziennik mówi o ich wstrzymaniu po 30 min (`SMALL_ROOMS_TOLD_S`) | `core/small_rooms.py`, `core/journal.py` | W66, tymczasowe, własne wtyczki: oznaczony przekaźnik woła i przestaje w każdym cyklu VT i zapełniłby dziennik |
| Opóźnienie włączenia VT należy do tej samej przerwy w cieple, gdy zaczyna się do 60 s po końcu wstrzymania | `control.py` (`HOLD_BRIDGE_S`) | W61, własne wtyczki, tymczasowe |
| Wstrzymanie w analizach: dzień, w którym chciane ciepło było wstrzymane łącznie ponad 6 h, nie wchodzi do dopasowania strat ciepła; palenie liczy się jako zakończone przez wstrzymanie, które zaczęło się w jego trakcie najwyżej 2 min przed zgaśnięciem płomienia albo do 10 s po nim; start należy do wstrzymania trwającego 2 min lub dłużej; dziennik podaje wstrzymanie po 2 min, najwyżej 24 na dobę | `core/building.py`, `core/history.py`, `core/starts.py`, `core/journal.py` | W61, własne wtyczki, tymczasowe: pominięcie każdego dnia z krótkim wstrzymaniem nie zostawiłoby żadnego dopasowania |
| Zawór trzymany otwarty dla pompy (W9), koniec: pompa odczytana jako wyłączona przez 60 s (`PUMP_OFF_S`); bez wiarygodnego sygnału pompy 5 min (`OVERRUN_UNKNOWN_S`) od późniejszego z dwóch: zatrzymania przez wtyczkę i zgaśnięcia płomienia; najpóźniej 20 min po końcu grzania (`AFTER_HEATING_S`); pokój cieplejszy o ponad 1 K (`WARM_K`) od swojej najwyższej nastawy z ostatnich 30 min (`SETPOINT_KEPT_S`); sterowanie milczące przez 60 s (`SILENT_S`) | `core/valve_hold.py`, `valve_writer.py` | własne wtyczki, tymczasowe (K4): 5 min to najczęstszy wybieg pompy u producentów; 20 min to więcej niż najdłuższy znaleziony wybieg, około 15 min (ATAG, relacja użytkownika; [literatura](literature.md)) |
| Zamknięcie trzymanego zaworu: VT dostaje czas o 2 min dłuższy niż trzymanie (`CLOSE_S`); odczyt po 60 s (`READ_BACK_S`); ponowny zapis 1, 2, 5 i 10 min po pierwszym (`CLOSE_AGAIN_S`), potem co 30 min (`CLOSE_EVERY_S`); zamknięty w granicach kroku zaworu albo 2 punktów (`TOLERANCE_PCT`); alarm 10 min po pierwszym zapisie (`STUCK_S`); zawór, którego nie ma już w Home Assistancie, przestaje być pilnowany po 10 min (`GONE_S`); zawór zgłoszony jako być może otwarty jest odczytywany jeszcze raz po 2 min (`LOOK_AGAIN_S`) | `core/valve_hold.py`, `valve_writer.py` | własne wtyczki, tymczasowe (K4): zawór radiowy może nie odebrać polecenia, a do zaworu, który nigdy nie odpowiada, nie pisze się bez przerwy |
| Trzymany zawór po awarii: brak udziału z VT liczy się jako „chce go zamkniętego” po dłuższym z dwóch: 5 min (`SHARE_WAIT_S`) i cyklu pokoju, najwyżej 4 h (`CYCLE_MAX_S`), plus minuta (`CYCLE_MARGIN_S`) | `core/valve_hold.py` | własne wtyczki, tymczasowe (K4): VT podaje udział na początku każdego cyklu |
| Własne czasy modułu, który zapisuje zawory: krok co 10 s (`TICK`); notatka zapisana w 2 s, inaczej zamyka VT (`STORE_S`); jeden zapis najwyżej 8 s (`WRITE_S`), mniej niż 10 s, które czeka VT; wszystkie zamknięcia przy zatrzymaniu w 5 s (`STOP_S`); magazyn zapisywany 1 s po zmianie (`SAVE_S`) | `valve_writer.py` | własne wtyczki, tymczasowe (K4) |
| Okres rozpoznania najwyżej 10 min; karencja 10 min | `core/zone_watch.py` | postanowione (decyzja 3) |
| Przekaźnik poza zasięgiem 5 min | sterowanie | postanowione |
| Okno cofnięcia bez śladu 60 min; wysłanie wyjaśnia cofnięcie w ciągu 120 s od nowej wartości, jedyny ponowny zapis nigdy | strażnik zapisu | postanowione (odpowiedź E; ponowny zapis, 2026-10-13) |
| Przekaźnik w zadeklarowanym stanie po zaniku zasilania: ostrzeżenie przy 3 w ciągu 24 h, czwarty powoduje ustąpienie | sterowanie | postanowione (odpowiedzi D, N) |
| Awaria własnego monitora wtyczki: oddanie sterowania po 5 min | sterowanie | postanowione (odpowiedź I) |
| „Wyłączone” co najmniej 1 K poniżej najniższej temperatury wody; odrzucane w granicach 0.5 K od wartości oddania sterowania „własne sterowanie” | limity | postanowione (P-43, S-49) |
| Kontrola przekaźnika 5 min; ślepe powtórzenia co odstęp powtarzania; wygaśnięcie zadeklarowanego zegara w ciągu 60 s od jego pełnej wielokrotności, najwyżej 3×, odnowienie co min(zegar ÷ 2, odstęp powtarzania); przekaźnik, który przestaje przyjmować polecenia: 3 kontrole z rzędu (około 15 min) | `core/relay.py` (decyzja 6 z 0.2.3) | tymczasowe |
| Trzymane wartości wysyłane ponownie co 5 min; `CH=` OTGW z każdym podtrzymaniem `CS` (30 s) | sterowanie | tymczasowe; `CH=` żyje w pamięci PIC, a reset PIC bez śladu inaczej zgubiłby „wyłączone” nawet na 5 min |
| „Polecenia zgubione” przy 3 w ciągu 24 h, czyszczone po 24 h bez zgubienia; okno śladu 5 min | strażnik zapisu | tymczasowe |
| Różnica oceniana po 2 krokach (20 s) | strażnik zapisu | tymczasowe |
| Zignorowane od początku: nigdy niepokazywane przez ponad 120 s po każdym z pierwszych 3 wysłań | strażnik zapisu | tymczasowe |
| Obcięte: jedna niższa wartość w granicach 0.5 K przy co najmniej 2 wysłanych wartościach oddalonych od siebie o co najmniej 1 K | strażnik zapisu | tymczasowe |
| „Brak potwierdzenia” po 5 min | strażnik zapisu | tymczasowe |
| Echo stanu kotła nieoceniane w ciągu 2 min od poboru | strażnik zapisu | tymczasowe |
| Oddanie sterowania przejęte przez inny sterownik po 2 ponowieniach (3, gdy nie wiadomo, czy pracuje c.w.u.) | oddanie sterowania | tymczasowe |
| Poziom alarmu liczy się po utrzymaniu 5 min; powiadomienie zamyka się po 60 min w zakresie; nieznane wejście trzymane 60 min, potem nieznane | alarmy | tymczasowe |
| Usterka kotła zatrzymuje grzanie po 5 min trwania | sterowanie | tymczasowe |
| Ostrzeżenie o termostacie ściennym poniżej 18 °C | monitor | najniższa temperatura w domu w sezonie grzewczym według WHO (WHO Housing and health guidelines 2018, rozdz. 4); decyzja właściciela z 2026-11-30 |
| Oddanie sterowania przez limit czasu zwolnione w granicach 0.5 K od wartości bazowej, albo oddalone o 0.5 K zarówno od ostatniej wartości wtyczki, jak i od najniższej; „oddanie sterowania nie powiodło się” 3 min po limicie czasu urządzenia (podawanym w formularzu) | oddanie sterowania | tymczasowe (S-20; decyzja 5 z `docs/en/development/plans/plan-0.2.3.md`) |
| Okno dowodu grzania przekaźnika 30 min po „włączony” | sterowanie | dłuższe niż częsta 20-minutowa blokada ponownego startu; tymczasowe |
| „Brak oznak, że kocioł grzeje” na ścieżkach temperatury wody: 30 min trwania poleconego grzania, gdy strefa woła, a płomień jest znany jako zgaszony (albo, gdy nieznany, bez wzrostu zasilania o 5 K) | sterowanie (decyzja 2 z 0.2.3) | dłuższe niż częsta 20-minutowa blokada ponownego startu, jak okno przekaźnika; tymczasowe |
| „W porządku” tylko przy co najmniej 3 z 4 zrobionych sprawdzeniach (2 z 3 dla kotła niekondensacyjnego) | diagnoza kotła | tymczasowe (S-32): wybór wtyczki — żadna publikacja tego nie podaje (szukano: ASHRAE Guideline 14, IPMVP, TEST, przewodnik SMETER, Landry i inni 2016, Annex 71) |
| „Oddane przy mrozie” poniżej 5 °C, kasowane przy 7 °C — wartości, które opcje mrozu miały domyślnie, stałe od I12.10 | `core/limits.py` | tymczasowe (S-57) |
| Sugestia najniższej temperatury wody: jeden krok 2 K, górna granica ocenianego przedziału, poniżej górnych limitów | monitor | tymczasowe |
| Kryterium startów J4: w ciągu 24 h przy +8 °C i przy −5 °C, każde z dobowym wahaniem temperatury zewnętrznej ±3 K, co najwyżej tyle startów na godzinę, ile daje własna regulacja kotła, × 1.10, albo co najwyżej 6 startów na godzinę przy medianie palenia co najmniej 10 min, przy czym średnia temperatura każdego pokoju jest co najwyżej o 0.3 K niższa od jego średniej przy tej regulacji (równy komfort); przy domyślnym 5-minutowym cyklu TPI w VT test z wahaniem zostaje ścisłym xfail, przy cyklu 15 min przechodzi | akceptacja | postanowione w K4 (użytkownik, 2026-11-17): badania mierzą taktowanie wprost — 6 cykli na godzinę dla kotłów gazowych, palenia krótsze niż 10 min (S-15; decyzja 8 z `docs/en/development/plans/plan-0.2.3.md`) |
| Strefy VT włączane i wyłączane (over_switch) w cyklach krótszych niż 10 min dla gazu (i każdego innego albo niepodanego źródła), 20 min dla oleju, wymieniane w ostrzeżeniu, gdy sterowanie jest skonfigurowane (`zone_cycle_short`), które podsuwa minimalny czas włączenia w VT co najmniej 60 s dla gazu, 240 s dla oleju | `core/metrics.py`, `coordinator.py` | postanowione w K4 (użytkownik, 2026-11-17): każda przerwa między ich impulsami zatrzymuje palnik; według paliwa od decyzji właściciela z 2026-11-30: Honeywell DT90 (s. 6) daje kotłom gazowym 6 cykli na godzinę z minimum 1 min pracy i postoju, olejowym 3 na godzinę z 4 min; BRE 2017 przyjmuje 6 na godzinę dla gazu; własne blokady ponownego startu kotłów to domyślnie 7 min (Wolf), 10 (Bosch, Buderus) i 20 (Vaillant) ([literatura](literature.md)) |
| Czekanie na spóźniony raport: 60 s przy starcie; przy zatrzymaniu całe oddanie sterowania w 15 s, każdy zapis ograniczony do 3 s, czekanie na odczyt zwrotny min(10 s, pozostały czas) | oddanie sterowania | Home Assistant daje wszystkim zadaniom zamknięcia razem 20 s (Q3.3); OTGW przez MQTT swojego firmware'u pokazało oddanie 3,1–5,2 s od początku zatrzymania, więc 5 s nie wystarczyło przy 3 z 7 zatrzymań Home Assistanta (2026-12-13); urządzenie ESPHome raportuje w około 60 s od startu, do około 74 s bez mDNS — 90 s to alternatywa (Q3.5); tymczasowe |
| Ostatnie polecenie zapisane od razu przy zmianie o 1.0 K | stan sterowania (V3) | tymczasowe (powód do potwierdzenia) |
| Okno zwolnienia OTGW 60 s | oddanie sterowania (V4) | tymczasowe (powód do potwierdzenia) |
| Alarm zwolnienia trzymanego po 10 s; przejęcie przez inny sterownik po 2 sprawdzeniach w odstępie 60 s (3 w ciągu 120 s, gdy nieznana jest c.w.u., żadnego w ciągu 120 s od poboru) | oddanie sterowania (V5) | tymczasowe (powód do potwierdzenia) |
| Awaria monitora: 300 s w ciągu 600 s; sterowanie wraca po 60 s bez nieudanego odświeżenia | sterowanie (V6) | 300 s postanowione (odpowiedź I); reszta tymczasowa |
| Zgłoszenie „blokada zatrzymała grzanie” po 60 s | sterowanie (V7) | tymczasowe (powód do potwierdzenia) |
| Wspólne cofnięcie obu celów w ciągu 20 s liczone jako jedno zgubienie; próba ze śladem nie jest liczona do „zignorowane od początku” | strażnik zapisu (X1) | tymczasowe (powód do potwierdzenia) |
| Histereza alarmu obiegu 1 K; jego czas 1–120 min | sterowanie (X4) | tymczasowe (powód do potwierdzenia) |
| Projektowa temperatura zasilania co najmniej temperatura pokoju + 5 K; projektowa temperatura zewnętrzna co najwyżej temperatura pokoju − 10 K | formularz (X5) | tymczasowe (powód do potwierdzenia) |
| Dowody dla sugestii: 28 dni, a do 180, gdy wodę ustawia wtyczka, a przedziałowi brakuje paleń, przy czym w każdym przedziale liczą się tylko dni rozpoczęte od ostatniej zmiany najniższej wody; 20 paleń na przedział; udział 0.5; przedziały 2 K od 10 do 90 °C; otwarcie 50 %; jeden krok 2 K; 2 K poniżej górnych limitów; zgłoszenie dotyczące termostatu ściennego po 30 min; dolny próg migracji 25 °C | monitor (X6, W53) | tymczasowe (powód do potwierdzenia) |
| Wstępne wartości budynku: od 3 dni grzania, próg ważony wokół 15 °C z 2,5 K (2 K wokół progu, który się liczy), rozrzut zaczynający jako 4 dni po 15 %, korelacja 0,5, dopóki 10 dni nie pozwoli jej ocenić, zakres nigdy poniżej ±15 %, żadnej wartości przy ±100 % lub szerzej; wyzerowanie do cofnięcia przez rok | `core/building.py` (W34) | właściciel, 2026-12-25: wartości mają się pokazywać znacznie wcześniej, z dokładnością. Loga (2004) dla 15 ± 2,5 K (granice ogrzewania od 10 do 18,3 °C), Smertinas i in. (2025) dla ważenia tego, co wiadomo z góry; sprawdzone na `sim/house_days.py`. Tymczasowe |
| Tolerancja zegara przekaźnika 60 s; wzrost zasilania o 5 K jako dowód grzania; 20 zapamiętanych kontekstów | sterowanie (X8) | tymczasowe (powód do potwierdzenia) |
| Utrzymanie alarmów 5 min; nieznane wejście trzymane 1 h; 50 % znanego płomienia; limit − 2; 2 K; rozpiętość nachylenia 10 K; 0.05 bar/K; 40 °C; 0.1 bar; próbka ciśnienia co 10 min, pobierana po 10 min bez płomienia | `core/alarms.py` (Y1) | tymczasowe (powód do potwierdzenia) |
| Wnioskowanie o c.w.u. 0.35–0.65; 12 h; 6 h; 10 min; 1 h | monitor (Y2) | tymczasowe (powód do potwierdzenia) |
| Model budynku: 8 K; 12 K; 2 K; 3 z 4; 2 z 3; odczyty temperatury zewnętrznej w granicach −30…+30 °C | monitor (Y3) | tymczasowe (powód do potwierdzenia) |
| Zmierzone straty używane dopiero od 21 dni grzewczych | `core/building.py` | postanowione w K4 (użytkownik, 2026-11-17): opublikowane metody potrzebują około 3 tygodni danych z sezonu grzewczego (IEA EBC Annex 71; SMETER) |
| Zmierzone straty pokazywane z zakresem 95 % z dopasowania, poszerzonym na dni następujące po sobie (autokorelacja reszt z dnia na dzień, efektywna liczba dni), nigdy węższym niż ±15 %, trzymanym na ±100 %; powyżej ±50 % pokazywane, ale nieużywane; próg grzania z punktu zmiany, który pokazują dni, gdy po obu stronach progu w użyciu leży co najmniej tydzień dni | `core/building.py`, `core/regression.py` | I13.4 (użytkownik, 2026-11-26): ±15 % to tyle, ile osiągają najlepsze opublikowane metody (Annex 71); powiązane reszty dzienne dają zbyt wąskie zakresy (IEA EBC Annex 58); modele z punktem zmiany (Meng, Mourshed, Wei 2018). ±50 % i tydzień po każdej stronie: tymczasowe. Na `sim/house_days.py` zakres objął prawdziwe straty w 186 ze 194 zimowych miesięcy |
| Gaz na stopniodzień z tygodnia pokazywany od 14 K·d, z pasmem 95 % z rozrzutu linii sygnatury (rozrzut tygodnia z powiązaniem dni z dnia na dzień) | `core/weekly.py` | I13.5 (użytkownik, 2026-11-26): 14 K·d to 7 dni po 2 K poniżej progu, czyli tolerancja samego progu (2 K); rozrzut za Phillips i Wilson 2024. Tymczasowe |
| Prośba o ciepłą wodę gaśnie po 5 min bez ładowania, na zegarze monotonicznym Home Assistanta; odrzucana, gdy „ciepła woda aktywna” jest włączona w granicach swojej reguły 2 godzin | `core/hot_water_request.py` | właściciel (2026-12-08): 5 minut na start ładowania, prośbę gasi wtyczka, więc nigdy nie zostaje włączona. Tymczasowe |
| Co wciąż jest winne usunięte wbudowane „grzej teraz”: zapisane z powrotem raz, gdy encja wciąż pokazuje podniesienie, zgodność w granicach 0,5 K, potwierdzenie w ciągu 2 min; bez zapisu, gdy stare uruchomienie wykorzystało 3 próby; zgłoszenie po 5 min niedostępności encji | `core/heat_now_return.py`, `heat_now_return.py` | I22.4 (właściciel, 2026-12-08): własne wartości starego uruchomienia (I14.21: 0,5 K i 2 min z kafelka, 3 próby to limit właściciela z 2026-11-30), więc podniesiona zadana nigdy nie zostaje, a nic nie jest zapisywane dwa razy. Tymczasowe |
| Pokoje, które nigdy same nie wezwą kotła, wymienione w zgłoszeniu, gdy któryś czekał 3 h przy pełnym zapotrzebowaniu w ostatnich 7 dniach, bez opóźnienia aktywacji VT, przy obu znanych progach VT | `core/zone_call.py` | I22.17 (właściciel, 2026-12-08): zgłoszenie prowadzi do obniżenia progu w VT, co daje więcej startów, więc czeka na wzorzec — czekanie dłuższe niż jeden zimny poranek —, a nie na jedno zdarzenie. Tymczasowe |
| Najwyższa woda niezmieszanej podłogi powyżej 55 °C potwierdzana raz, potwierdzenie zapisane przy obiegu dla tej wartości — od I28 także podłogi za zaworem mieszającym prowadzonym przez wtyczkę | `config_flow.py` | I22.18 (właściciel, 2026-12-08): 29 °C powierzchni podłogi w pomieszczeniach mieszkalnych z EN 1264, które typowa podłoga przekracza przy zasilaniu powyżej około 54 °C (Uponor; [literatura](literature.md)); podłogę ocenia użytkownik, a limit wtyczki niczego nie odcina |
| Roszczenie obiegu mieszanego: woda kotła co najmniej jego woda + zapas (na start 5 K za mieszaczem z silnikiem, 10 K za stałym zaworem; pole od 0 do 20 K, ponad jego wodę, nie ponad maksimum); woda kotła to najwyższa woda grup, które wzywają | `core/mixing.py` (`EXCESS_FIRST_K`), `core/water.py` | odpowiedź właściciela 3 (2026-12-09), najczęstsza wartość fabryczna producentów: Siemens RVS46 linia 830 i Brötje ISR-Plus 5 K, Buderus Logamatic 4321 „Anhebung Kessel” i RC310 „Mischeranhebung” 5 K, Kromschröder E8 „KURVENABST” 5 K; Viessmann 8 K, Wolf MM 10 K, Weishaupt 2 K, Vaillant 0 K. Najwyższe żądanie: Siemens LMS14 §6.12.5, Kromschröder E8 s. 17, Wolf MM s. 28, Viessmann s. 46 ([literatura](literature.md)) |
| Roszczenie grupy trzymane 15 min po ostatnim wezwaniu albo jeden cykl VT jej najwolniejszego pokoju, gdy to dłużej; opada, gdy roszczenie wygaśnie, w tempie rampy albo własnym tempie spadku; wzrost w tempie rampy, z wyjątkiem grupy, która zaczyna wołać i ustawia wodę od razu na 2 K poniżej swojej (W55; obok zaworu mieszającego, który prowadzi wtyczka, tylko gdy ten zawór może nadążyć, W58); nowy start od własnej wody wzywającej grupy, bez rampy | `core/water.py` (`HOLD_S`, `HOLD_CYCLES`) | decyzja właściciela z 2026-12-09 („woda się nie huśta”), zmieniona 2026-12-24 z 30 min albo dwóch cykli po próbie w symulatorze (`plan-w32-water-by-callers.md`, Q3); własny wybór wtyczki, tymczasowo: żaden producent nie trzyma żądania obiegu tak długo — ich obiegi proszą bez przerwy, a pokój z TPI wzywa tylko w części „wł.” każdego cyklu; opóźnienie wyłączenia dłuższe niż okres sygnału (Siemens 2021, Adnan 2013) oraz opóźnienie wyłączenia i powolne obniżanie instalacji (ASHRAE Guideline 36, Addendum y, §5.21.2 i §5.21.4.1); 30 min obejmuje dwa cykle po 10–15 min (BRE 2017, Honeywell DT90) |
| Sprawdzenie zapasu: zgłoszenie, gdy granica wody kotła jest niższa niż najwyższa woda obiegu mieszanego + jego zapas | `control_config.py` (`mixing_margin_short`) | Wolf MM s. 29: maksimum kotła co najmniej maksimum obiegu mieszanego, jego zapas i różnica załączania palnika (HG08 ≥ MI02 + MI03 + HG01) |
| Woda zmieszana za gorąca: powyżej maksimum obiegu o 2 K przez 60 s zamyka zawór, aż woda wróci do maksimum lub niżej | `core/mixing.py` (`OVERHEAT_K`, `OVERHEAT_S`) | z planu, zachowane po literaturze (tymczasowo): między odcięciem ESBE na samym maksimum (90C) a alarmem Danfossa po 10 min (ECL, A230); czujnik klasy B mierzy z dokładnością około ±0,5 K przy 40 °C (IEC 60751), więc 2 K to nie błąd czujnika; ponowne otwarcie przy maksimum, jak u ESBE |
| Zawór się nie zamyka: wciąż powyżej maksimum + 2 K 180 s po zamknięciu — czas przebiegu zaworu 120 s i te 60 s — ogranicza wodę kotła do maksimum tego obiegu | `core/mixing.py` (`VALVE_RUN_S`, `STUCK_S`) | Wolf MM: kocioł blokowany, gdy otworzy się ogranicznik podłogi, bo mieszacz, który się nie zamyka, to awaria, na którą jest ogranicznik; 120 s to domyślny czas przebiegu u producentów (Siemens RVS46 linia 834, Buderus RC310, ESBE 90C); tymczasowo |
| Utracony czujnik wody zmieszanej — nieznany, niedostępny, nie liczba, poza −20 do 110 °C albo starszy niż limit wieku zasilania kotła — zamyka zawór od razu; napęd, który nie może zamknąć, trzyma wodę kotła na maksimum | `core/mixing.py`, `mixing_drive.py` | Danfoss ECL (A230) s. 25, 28, kody Viessmanna 40, 44, 48, 4C („Mischer wird zugefahren”), tekmar 354 zamykają zawór; Buderus MM100 ustawia stałe położenie, licząc na wymagany ogranicznik — wtyczka nie może liczyć, że jest, więc zamyka |
| A, temperatura zadana przy zamkniętym zaworze: najniższa wartość encji, 10 °C, gdy encja jej nie podaje | `core/mixing.py` (`CLOSED_TARGET_C`) | temperatura wody, którą nie grzeje żadna podłoga ani grzejnik; tymczasowo |
| A, zapisy: zmiana co najmniej 0,5 K albo kroku encji, gdy większy; najwyżej raz na minutę; utrzymywana wartość ponownie co 5 min; zapis bezpieczeństwa od razu | `core/mixing.py` (`TARGET_STEP_K`, `TARGET_INTERVAL_S`, `TARGET_REFRESH_S`) | regulatory nie reagują na mniej (strefa nieczułości Danfoss ECL 3 K, Wolf MM 1 K); ESPHome zapisuje flash najwyżej raz na minutę; utrzymywane zapisy wtyczki co 5 min (`core/guards.py`); tymczasowo |
| B, pętla: co 30 s; 2,5 % na K; czas całkowania 240 s; strefa nieczułości ±0,5 K | `core/mixing.py` (`VALVE_INTERVAL_S`, `VALVE_KP`, `VALVE_TI_S`, `VALVE_DEADBAND_K`) | Siemens RVL470 Xp 32 K (około 3 % na K) i Tn 120 s, Danfoss ECL Tn 50 s, zgrubna ocena SIMC 2,5–5 % na K (Skogestad 2003); 240 s, dwa razy tyle co u Siemensa, strona ostrożna — pętla mieszania jest szybka (rura i siłownik), powolność podłogi należy do jej krzywej; Wolf MM nie reaguje poniżej 1 K; tymczasowo |
| B, kroki: otwieranie najwyżej o 5 %, zamykanie najwyżej o 20 %, ruch poniżej 1 % nie jest zapisywany; pętla przyrostowa w 0–100 %, nic nie jest całkowane przy ograniczeniu; krok liczy najwyżej minutę; każde nowe wezwanie od zamkniętego | `core/mixing.py` (`VALVE_OPEN_STEP_PCT`, `VALVE_CLOSE_STEP_PCT`, `VALVE_MIN_CHANGE_PCT`, `VALVE_MAX_DT_S`) | otwieranie to kierunek ryzykowny, więc zamykanie idzie szybciej, jak w domyślnych ustawieniach Kromschröder Lago; forma przyrostowa przeciw nasyceniu całki (Åström i Hägglund 2006; Caparroz i in. 2026); granice to własny wybór wtyczki, sprawdzany w symulatorze (I28.6); tymczasowo |
| B, zamknięcie dla bezpieczeństwa: 0 % wysyłane, cokolwiek zapisano ostatnio, i ponawiane co 60 s, dopóki trwa; ostatnie podane położenie powyżej 5 % liczy się jako otwarte, a po 180 s przy utraconym czujniku trzyma wodę kotła na maksimum obiegu | `core/mixing.py` (`CLOSE_REPEAT_S`, `VALVE_OPEN_READ_PCT`, `STUCK_S`) | własny wybór wtyczki (W60, właściciel, 2026-12-26): zawór mógł zostać otwarty od ostatniego zapisu; wiele zaworów po zamknięciu podaje od jednego do trzech procent (założenie); tymczasowo |
| B, gdy nastawa idzie od razu w górę: od wzrostu o 3 K położenie dla nowej wody, trzymane przez 120 s polecenia grzania; powrót 5 K poniżej wody obiegu, żadna woda nie liczona poniżej wody obiegu + 1 K, odczyt kotła liczony najwyżej 3 K powyżej starej nastawy; skok tylko z tym odczytem o ponad 1 K poniżej nowej nastawy i najwyżej 1 K poniżej wody zmieszanej; potem czas całkowania 48 s przez 10 min, dopóki wodzie zmieszanej brakuje ponad 1 K | `core/mixing.py` (`X_MIN_RISE_K`, `X_HOLD_S`, `X_RETURN_BELOW_K`, `X_WATER_ABOVE_K`, `X_FLOW_RISE_K`, `X_FLOW_MARGIN_K`, `REOPEN_S`, `REOPEN_TI_S`, `REOPEN_SHORT_K`, `IDLE_CLOSED_S`) | własny wybór wtyczki, z jej symulacji losowych domów (`plan-w55-water-rise.md`, W58), nie z domu z pomiarami; tymczasowo |
| B, zawór wstrzymany, gdy grzeje się c.w.u. (W58): tylko się przymyka, przez 20 min c.w.u. i 2 min ogona (`HOT_WATER_BELIEVED_S`, `HOT_WATER_TAIL_S`), i stoi nie szerzej niż `100 × (6 / (przepływ − cel + 5))^0,6` procent dla zmierzonej wody kotła (powrót 5 K poniżej celu, liczone 1 K powyżej niego, potęga 0,6: `WATER_SHARE_POWER`), gdy woda jest o ponad 5 K powyżej nastawy (`HOT_WATER_RISE_K`); potem, dopóki sygnał trwa, do 1,5 raza tej granicy (`HOT_WATER_WIDER`); wolny po 2 h c.w.u. bez przerwy dłuższej niż 2 min (`HOT_WATER_MOST_S`); szybsze otwieranie (48 s) od 22. minuty i przez 10 min po każdej c.w.u. | `core/mixing.py`, `control.py` (`_dhw_run_since`) | własny wybór wtyczki, **tylko z jej symulacji losowych domów, żadnego prawdziwego domu nie mierzono**: granica, **mnożnik 1,5** (sprawdzony tylko wobec 1, żadne źródło nie podaje mnożnika), **szybsze otwieranie od 22. minuty** (właściciel zdecydował o 10 minutach po c.w.u.; reszta opiera się na symulacji) i 5 K. W symulacji zabezpieczenie zamykało zawór po c.w.u. w 23–34 % domów; z regułami w większości przypadków w żadnym, a w najgorszym w 13,8 % (najwyższa woda równa celowi, zasobnik na 90 min). Z odczytów producentów: zawór w c.w.u. tylko się przymyka (Viessmann, Sorel, TECH, Buderus); prawo mieszania (Shinskey; GRDF Cegibat 2015 opisuje zawór, który przy c.w.u. otwiera się tylko częściowo); ciepłej wodzie wierzy się przez ograniczony czas (Honeywell 20 min, Danfoss 35, Siemens, Vaillant i Burnham 60) — ale przy ich limicie sam kocioł przechodzi na ogrzewanie, nasz nie, więc to granica sprawia, że 20 min jest bezpieczne; potęga 0,6 to zawór jednego producenta (ESBE VRG130, odczytana z wykresu). Żaden producent nie ustawia zaworu według zmierzonej wody kotła ([literatura](literature.md)); tymczasowo |
| B, zamykanie współmiernie do nadmiaru (W58): od 3 K powyżej celu (`CLOSE_IN_PROPORTION_K`; mniej, gdy najwyższa woda jest blisko), zamknięcie o `położenie × (5 / (5 + nadmiar))^0,6`, najwyżej o 10 punktów na krok (`CLOSE_IN_PROPORTION_STEP_PCT`), z c.w.u. lub bez niej | `core/mixing.py` | własny wybór wtyczki, z jej symulacji: kocioł zapalony 15–60 min za późno zamykał dla bezpieczeństwa w 4,0 % domów zamiast 18,0; krok 10 %, nie 20 % (otwarty projekt Ctrl zamyka około 5 % na 30 s; literatura o regulacji ostrzega przed powtarzaniem całej korekty, zanim czujnik pokaże poprzednią); zamykanie szybsze niż otwieranie jest w sprzedaży (Kromschröder Lago, Danfoss); **krok rosnący z położeniem jest tylko nasz**, żadne źródło go nie podaje. Tymczasowo |
| Podłoga za zaworem mieszającym prowadzonym przez wtyczkę: proponowane 45 °C jako jej najwyższa woda; pole podaje 55 °C dla jastrychów cementowych i anhydrytowych | `config_flow.py` (`MIXING_FLOOR_MAX_C`, `SCREED_MAX_C`) | DIN 18560-2 z EN 1264-4: strefa elementów grzejnych najwyżej 45 °C w asfalcie lanym, 55 °C w jastrychach cementowych i anhydrytowych (Baunetz Wissen, źródło wtórne); domyślne ustawienia producentów dla podłogi 45 °C (ESBE 90C), 48 °C (Buderus RC310), 50 °C (Wolf MM) |
| Podłoga za zaworem mieszającym prowadzonym przez wtyczkę: sterowanie zablokowane, dopóki jej własny ogranicznik bezpieczeństwa nie zostanie potwierdzony | `control_config.py` (`mixing_floor_limiter_not_confirmed`) | EN 1264-4:2021 §4.2.2.5.1 (czytana w projekcie końcowym): urządzenie bezpieczeństwa niezależne od sterowania, działające bez prądu, odcina podłodze ciepło; Buderus MM100, Viessmann, Wolf MM i ESBE 90C go wymagają |
| Woda obiegu mieszanego w dzienniku od pierwszej wartości, potem przy każdej zmianie o 1 K lub więcej | `core/journal.py` (`MIXING_STEP_K`) | jak wpisy nastawy wody (1 K); tymczasowo |
| Restart interfejsu kotła: zmiany wskaźnika restartu w ciągu 10 min to jeden restart; płomień zgaszony od 5 min przed do 1 min po nim to ten restart; trzymanych 200 chwil | `core/interface_restart.py` | I22.19 (właściciel, 2026-12-08): wybór wtyczki, żeby licznik, który się cofa, albo czujnik, który ciągle się zmienia, był jednym restartem i żeby liczyło się zarówno własne zatrzymanie urządzenia, jak i spóźnione zgłoszenie kotła. Tymczasowe |
| Kontrola ciepłej wody: 28 dni, rozrzut temperatury zewnętrznej 8 K, nachylenie o 3 poszerzone błędy standardowe i 3 % średniej na K | `core/dhw_check.py` | I13.5: ciepła woda mniej więcej stała przez rok (Phillips i Wilson 2024); zimniejsza woda z sieci tłumaczy 1–1,5 % na K, 3 % to dwa razy tyle. Tymczasowe |
| Liczba restartów interfejsu kotła, dla użytkownika: zmiana wskaźnika liczy się raz, gdy od ostatniej policzonej minęło 10 min lub więcej; trzymane 8 dni i 200 chwil, pokazywane 24 h i 7 dni | `core/interface_restart.py` | W29: wybór wtyczki, obok 10 min dziennika, które przesuwają się z każdą zmianą, żeby bramka restartująca się co 6 minut nie była jednym restartem. Tylko informacja. Tymczasowe |
| Ostrzeżenie o czujniku zewnętrznym VT: połowa opóźnienia bezpieczeństwa VT, gdy czujnika nie ma, a pokój prosi o co najmniej minimum bezpieczeństwa VT; po opóźnieniu, gdy VT ograniczył pokój (od razu, gdy czujnika nie ma od połowy opóźnienia); po 1,5 raza opóźnienia, gdy czujnik nadal się odczytuje | `core/vt_safety.py` | W21: żadna publikacja nie podaje udziału. Połowa domyślnych 60 min VT to 30 min, tyle, ile czeka ASHRAE Guideline 36 przed alarmem (§5.21.11); 1,5 raza uspokaja usługę pogody, która odświeża się co 55 do 64 minut. Tymczasowe |
| Dryf histerezy w ciągu tygodni: mediany dzienne z ostatnich 7 dni wobec dni 21–42 wcześniej; 5 przerw na dzień, 4 i 10 dni; 3 K albo dwa razy odporny rozrzut bazy | `core/alarms.py` | I13.5: środki okien 28 dni od siebie, więc 1 K na tydzień daje 4 K; żadne źródło o kotłach domowych nie podaje granic (ogólna praktyka kart kontrolnych). Tymczasowe |
| Trend ciśnienia: chwile ze stojącą pompą — według jej sygnału, a bez niego trybu c.o. kotła — przez 10 min wcześniej, tak jak płomień, porównywane osobno od chwil z pracującą pompą; najpierw te ze stojącą, z pracującą, gdy tamtych jest za mało (pompa chodząca cały sezon); okno ostatnie rośnie z 24 h do 48 h, potem 72 h, aż ma 15 próbek, nigdy nie wchodząc w okres bazowy, który ma ich 20 | `core/alarms.py` (`MIN_RECENT_PRESSURE`, `PRESSURE_RECENT_HOURS`) | I31.10 (historia prawdziwego kotła, 2026-12-13): tłoczenie pompy podnosiło odczyt o około 0,45 bar, a zmieszane ze spokojnymi chwilami dawało ujemne nachylenie; na 291 godzinach trend miał ocenę w 288 zamiast 158, bez ostrzeżenia; przy 10 próbkach fałszywie ostrzegał przez 45 godzin. Tymczasowe |
| Dryf histerezy nie dotyczy, gdy palenia kończą się z wezwaniem: co najmniej 10 paleń zakończonych z nim, a palnik gaśnie sam w trakcie wezwania — wezwanie trwa jeszcze 60 s po zgaśnięciu płomienia — w nie więcej niż 20 % paleń, w których było wezwanie | `core/alarms.py` (`burns_follow_call`) | I31.10 (prawdziwy kocioł pod sterowaniem, 2026-12-13): 1 palenie na 20 kończyło się samo, nigdy 10 przerw na dobę — dryf zostałby nieznany na zawsze. Tymczasowe |
| Palenia krótsze niż 3 minuty pokazywane obok paliwa traconego na startach | `core/metrics.py` | I13.5: koszt sprawności taktowania leży poniżej 3 minut (Bennett i inni 2019, za Orr i inni 2009) — 1,5 % straty przy 3 minutach w badaniu terenowym EST/GASTEC (2009, tabela 3) |
| „Reszta” zmiany z dnia na dzień w granicach 15 % dnia poprzedniego pokazywana jako normalna zmienność | `core/report.py` | K4 (użytkownik, 2026-11-17): dzienne liczby to głównie szum i bezwładność cieplna; 15 % tymczasowe — brak opublikowanej liczby, regresja z 0.4 da rozrzut własny domu |
| Limit czasu wywołania prognozy 30 s | prognozy (Y4) | tymczasowe (powód do potwierdzenia) |
| Alarmy startów i zapłonu nieznane, gdy ostatnia analiza jest starsza niż 15 min; zapis ostatniego przebiegu co 10 min | monitor (Y2) | tymczasowe (powód do potwierdzenia) |
| Czekanie 60 s na odtworzenie życzenia (od I11 przywraca je start wtyczki) | sterowanie (V3) | tymczasowe (powód do potwierdzenia) |
| Limit czasu zapisu 10 s; krok sterowania liczy najwyżej 60 s | sterowanie | tymczasowe (powód do potwierdzenia) |
| Próg „dolej wody” przyjmowany w granicach 0.1–2.0 bar | opcje (Y1) | tymczasowe (powód do potwierdzenia) |
| Najstarszy VT 10.6.5, porównywany jako 10.6.4 — tak podaje jego manifest (testowany jest najnowszy, 13.0.2) | `vtherm_link.py` | postanowione 2026-11-25 (I12.6); podnoszone, gdy potrzebna jest zmiana w VT |
| Uruchomiony termostat, którego VT nie przekazał w ciągu 15 min: zgłoszenie naprawy „przeładuj VT” | `feature_manager.py` | tymczasowe (powód do potwierdzenia) |
| Dzień się liczy, gdy 90 % jest znane; jego stopniodni wymagają 80 % | monitor (Y2) | tymczasowe (powód do potwierdzenia) |
| Sugestia najniższej temperatury wody nigdy powyżej 50 °C | monitor (X6) | tymczasowe (powód do potwierdzenia) |
| Sterowanie czeka na odczyt zwrotny bramki: zgłoszenie naprawy po 5 min, na poziomie błędu tam, gdzie oddanie sterowania zatrzymuje grzanie | sterowanie (Z4-10) | tymczasowe |
| Polecenie zignorowane od początku tam, gdzie oddanie sterowania zatrzymuje grzanie: zgłoszenie naprawy na poziomie błędu | sterowanie (Z4-11) | decyzja 6 zachowana (bez oddania sterowania, bez blokady) |
| Niezadeklarowany zegar przekaźnika: wyłączenia w ciągu 60 s od tego samego czasu trwania włączenia albo od jego całkowitej wielokrotności do 3×, przy zegarze 9 min lub dłuższym (10 min minus tolerancja 60 s); po rozpoznaniu odnawiany co min(długość ÷ 2, odstęp powtarzania), jego długość i wyłączenia zapisane | sterowanie (Z4R-02, Z4R2-01, Z4R2-05) | dolna granica 10 min — decyzja użytkownika z 2026-10-03, jej tolerancja 60 s — KD-02; reszta tymczasowa |
| Najkrótszy zegar przekaźnika: 10 min zadeklarowane, rozpoznawane od 9 min (dozwolony pomiar krótszy o minutę, KD-02) — krótszy zadeklarowany jest odrzucany przez formularz, a gdy jest zapisany, czytany jako „nie wiem”; krótsze regularne wyłączenia są liczone, czwarte w ciągu 24 h to ustąpienie ze zgłoszeniem nazywającym ich długość | przekaźnik, opcje, sterowanie (K4.2) | decyzja użytkownika z 2026-10-03 |
| Nastawa niepokazana: „brak potwierdzenia” i zgłoszenie naprawy po 5 min znanego odczytu zwrotnego pokazującego inną wartość; na poziomie błędu tam, gdzie oddanie sterowania zatrzymuje grzanie | strażnik zapisu, sterowanie (Z4R2-03) | tymczasowe |
| Poprzedni stan celu dwustanowego — włączenie i wyłączenie grzania, włącznik sterowania zewnętrznego niewidziany jako włączony — zwolniony z oceny najwyżej 300 s po wysłaniu, łącznie z wartością sprzed wtyczki; nowa wartość potwierdzana odczytem zwrotnym tylko przez własne echo (raport co najmniej tak nowy jak wysłanie, który nie może być echem wcześniejszego wysłania) | strażnik zapisu, sterowanie (Z4R2-03, Z4R3-01) | decyzja użytkownika z 2026-10-03 |
| Włączenie i wyłączenie grzania zacięte: oceniane, gdy jego odczyt zwrotny nie zmienił się, podczas gdy drugi stan wysłano co najmniej dwa razy, każdy niepokazany przez 3 × najdłuższe z ostatnich 10 opóźnień echa (uznawane od 3 ech) + 30 s, pierwszy 5 min temu lub wcześniej | strażnik zapisu (KD-01, KDF-01) | tymczasowe |

Kroki z `docs/en/development/plans/plan-0.2.2.md`, które budują te wartości, zapisują ich powody;
wartość, której krok potrzebuje poza tą tabelą, jest dodawana z „powód do potwierdzenia w K4”, jako diff do zgody.
### Plan prac nad prognozą

| Krok | Użycie prognozy | Etap | Wydanie |
|---|---|---|---|
| FC0 | zapisywanie migawek prognozy od pierwszego dnia | Monitor | 0.1 |
| FC1 | ~~przełączanie lato/zima na podstawie prognozy na kilka dni~~ — skreślone przez użytkownika 2026-10-10: lato i zima zostają po stronie VT | — | — |
| FC2 | planowanie przeciwdziałania cyklowaniu na łagodne godziny z wyprzedzeniem — odłożone (właściciel, 2026-12-15); trzeba by je rozstrzygnąć wobec zasady 12 i decyzji 13 | Przeciwdziałanie cyklowaniu | brak |
| FC3 | wyprzedzanie dla wolnych grzejników (podłogówka) | Prognoza | później, po temperaturze wody i obiegach (`docs/en/development/plans/plan-0.3.md`) |
| FC4 | korekta krzywej o wiatr i słońce | później | później |

FC0 jest pierwszy, bo rejestrator nie przechowuje prognoz: HA udostępnia je tylko przez usługę
`weather.get_forecasts`, a nie jako atrybuty encji (sprawdzone 2026-09-24). Wtyczka sama zapisuje
migawki, żeby mierzyć błąd prognozy dla każdego horyzontu i uczyć się czasu wyprzedzenia — FC3 bez
nich nie ma z czego się uczyć. Prognozy są czytane z encji pogody HA; sama wtyczka nigdy nie łączy
się z internetem.

Źródło: dowolna encja pogody HA, którą wybierze użytkownik. Prognoza godzinowa włącza FC3 (i FC2, jeśli
kiedyś wróci); źródło z samą prognozą dzienną wyłącza je i pokazuje widoczny powód.

## 8. Istniejące rozwiązania — co z nich bierzemy

### SAT (Smart Autotune Thermostat)

Tylko pomysły — napisane od nowa. Żaden kod SAT nie jest kopiowany, więc licencja GPL-3.0 SAT nie
dotyczy tej wtyczki.

| Pomysł | Moduł SAT | Gdzie tutaj |
|---|---|---|
| Cykl pracy wyliczany z przeregulowania: `(requested − reference) / (actual flow − reference)` | `pwm.py` | Przeciwdziałanie cyklowaniu |
| Budżet startów na godzinę zamiast stałej przerwy | `pwm.py` | Przeciwdziałanie cyklowaniu (do rozstrzygnięcia wobec zasady 12, decyzja 13) |
| Filtrowanie próbek do nauki (stabilna modulacja, zasilanie blisko nastawy, brak pracy w cyklach) | `minimum_setpoint.py` | Nauka po stronie wody |
| Temperatura powrotu jako korekta minimalnej nastawy | `minimum_setpoint.py` | Dostrajanie krzywej (kondensacja) |
| Ograniczone poprawki parametrów ze średnią z ostatnich optimów | `heating_curve.py` | Dostrajanie krzywej |
| Świeży odczyt zasilania zaraz po zapisie nastawy | `mqtt/opentherm.py` | Później (§9, S-60) |
| Procedura kalibracji przeregulowania | `overshoot_protection.py` | Później (§9, S-60) |
| Szacunek zużycia gazu na podstawie modulacji | — | Monitor |

**Nie bierzemy:** jego regulatora pokojowego, jego stałych (np. minimalnego czasu palenia około
trzech minut), plików producentów (S-59). Wtyczka nie ma najkrótszego czasu palenia żadnej długości:
żeby podtrzymać palenie, musiałaby wymuszać grzanie, wezwanie VT i zawory pokoi, wbrew własnej
automatyce kotła (właściciel, 2027-01-01; §11).

**Gdzie robimy to lepiej:** sterowanie oddane przy wyładowaniu wtyczki, sprawdzenie łączności przed
zapisem, jawne podtrzymanie — SAT wysyła nastawę tylko wtedy, gdy działa jego pętla.

### Google Nest

| Funkcja Nest | Tutaj | Etap |
|---|---|---|
| Długie palenie przy niskiej temperaturze wody (OpenTherm + True Radiant) | główna strategia: nisko, długo, rzadko | Krzywa, Przeciwdziałanie cyklowaniu |
| Seasonal Savings | sezonowe dostrojenie **krzywej** (nie nastaw pokojowych) | Dostrajanie krzywej |
| Home Report / Energy History | raport wyjaśniający zmiany (pogoda / c.w.u. / ustawienia) | Monitor |
| Furnace Heads-Up | wczesne ostrzeżenie: spaliny, zapłony, ciśnienie, histereza | Monitor |
| Leaf | wskaźnik kondensacji | Później (§9, S-60) |
| Aktualna pogoda i prognoza na najbliższe godziny | efektywna temperatura zewnętrzna, potem plan prac nad prognozą | Krzywa, Prognoza |
| Wczesne wyłączenie True Radiant dla wolnych układów | wcześniejsze obniżenie temperatury wody dla podłogówki | Prognoza |
| Sterowanie c.w.u. przez OpenTherm | prośba „grzej wodę teraz” dla automatyzacji użytkownika; bez harmonogramu | C.w.u. |

**Nie bierzemy:** Auto-Schedule, Home/Away, Early-On, Sunblock, czasu do osiągnięcia temperatury
(warstwa pokoju i obecności — zadanie VT); Rush Hour Rewards (nie dotyczy gazu).

## 9. Później / wyłączone

**Później (poza obecnym zakresem):** nastawa zależna od obciążenia (strategia C); korekta krzywej o
wiatr i słońce (FC4); tryby zużycia gazu (eko / zrównoważony / komfort); emulowany termostat
OpenTherm; wbudowana obsługa kolejnych urządzeń bez zapisywalnych encji (EMS-ESP, ebusd, BSB-LAN, w
miarę potrzeb); gaz szacowany z mocy kotła tam, gdzie nie podano stawek za gaz.

Na razie bez wydania, chyba że użytkownik wskaże je przy K4 (S-60): świeży odczyt zasilania po
zapisie; kalibracja przeregulowania; MemberID kotła i obsługiwane komunikaty; wskaźnik kondensacji;
ustawienia instalatora kotła;
komendy przekaźnika poza włącznikiem i encją termostatu kotła (dowolne akcje VT), jeśli ktoś o to
poprosi; osobna encja echa dla przekaźnika; dla zaawansowanego użytkownika (§4) surowe dane cykli,
odrzucone próbki dopasowania budynku i ręczne zmiany nauczonych wartości; dane kotła odczytane z
integracji jako podpowiadane wartości parametrów (§6).
Sterowanie obiegiem „sterowany osobno” (`docs/en/development/plans/plan-0.2.3.md`, sekcja „Open
after 0.2.3”, pozycja 52) powstaje w 0.2 jako obieg „sterowany przez inną automatykę” (§5; I8.8).
Z przypisanym wydaniem: tryb „zastosuj” najniższej temperatury wody (później, gdy symulator pokaże, że
pomaga); termostat ścienny jako rezerwa na wypadek awarii Home Assistanta — w jedną stronę, od VT do
termostatu: użytkownik wybiera encję nastawy termostatu i strefę VT, domyślnie wyłączone;
zaokrąglone do kroku termostatu, nigdy niezapisywane w stałej pamięci termostatu ani bramki, nic nie
wysyłane w okresie rozpoznania (później; `docs/en/development/plans/plan-i8-boiler-forms.md` I1);
grzejniki i podłogówka za zaworem mieszającym jako jeden zapisywany obieg plus bierne obiegi stałe
(później; obieg za zaworem mieszającym prowadzonym przez wtyczkę, z własną wodą, powstaje w I28, §5 —
zastępuje W14 z planu 0.3). Zapisywana encja i zdarzenie „grzanie zlecone”, planowane na późniejsze wydanie, powstają już w 0.2
(decyzja użytkownika z 2026-10-14): **Wezwanie do grzania** (włączone, wyłączone wraz z powodem,
nieznane, gdy wtyczka nie steruje — `core/boiler_call.py`), wołające pokoje (**Wołające
o ciepło**) oraz zdarzenie `vtherm_smart_boiler_boiler_call`, gdy wezwanie się zmienia albo kocioł
centralny VT zaczyna odczekiwać swoje opóźnienie włączenia. Od I12 kocioł centralny VT zostaje
i decyduje, kiedy grzać; wtyczka może odmówić, według wyjątków zasady 12, a od VT 14 mówi o tym VT
(§7). Auto-TPI VT pomija naukę, gdy ten kocioł jest wyłączony, tak jak zamierza VT.

**Skreślone przez użytkownika 2026-10-12:** „lepszy sygnał” SmartPI — czytanie wyjścia jego
regulatora (`u_pi`, `u_ff`) zamiast cyklu pracy stref (S-29); od I12.9 nic ze SmartPI nie jest
czytane, więc z części SmartPI w S-29 nic nie zostaje.

**Skreślone przez użytkownika 2026-10-10** (`docs/en/development/plans/plan-i8-boiler-forms.md` B):
przełączanie lato/zima w jakiejkolwiek formie (FC1; zdjęte 2026-12-18 tylko dla odcięcia
zewnętrznego, przełącznika opartego na bieżącej temperaturze zewnętrznej — FC1, przełącznik z
prognozy, zostaje skreślone), ostrzeżenie o strefach, których kocioł nie
zasila, propozycja dla autorów SmartPI i adaptacyjnego TPI, pole okablowania dla przekaźnika.

**Wyłączone:** pompy ciepła, regulacja pokojowa, sterowanie zaworami (zaworami pomieszczeń; zawór
mieszający obiegu jest prowadzony od I28, §5), wysyłanie danych na zewnątrz.

**Jeden wąski wyjątek: wtyczka zapisuje zawór pokoju** (W9, właściciel, 2026-12-15 i 2027-01-01).
Opcja „Trzymaj ostatnie zawory otwarte do zatrzymania pompy” trzyma ostatnie otwarte zawory przez
wybieg pompy kotła po grzaniu, żeby pompa nie pracowała na zamknięte zawory. Jest domyślnie
wyłączona (§7). Wtyczka zapisuje tylko to i nic więcej: **zamknięcie, o które prosił VT, a które
wtyczka odłożyła.** VT prosi o zamknięcie zaworu, wtyczka odpowiada, że się tym zajmie, zostawia
zawór tak, jak stoi, a później zapisuje dokładnie tę wartość, o którą prosił VT. Nie zapisuje
żadnego zaworu, którego nie trzyma, nigdy żadnego nie otwiera i nigdy nie otwiera szerzej. Trzyma
tylko ostatni otwarty zawór, a przy włączonym limicie otwartych zaworów (zasada 12, wyjątek 8)
tyle, ile potrzebuje jego suma stopu.

**Ryzyko.** VT sam nie zamyka trzymanego zaworu, więc zamknięcie należy do wtyczki:

- Gdy Home Assistant ulegnie awarii albo wtyczka zostanie wyłączona lub usunięta, kiedy zawór jest
  trzymany, zawór może zostać otwarty do następnego startu wtyczki albo do chwili, gdy VT znów go
  ruszy lub ktoś zamknie go ręcznie. Pokój grzeje się wtedy bardziej, niż miał. Tak samo, gdy w tym
  czasie zmieniono termostat albo zawór zniknął z Home Assistanta. Poza awarią zawór wymienia
  zgłoszenie naprawy.
- Zawór, do którego polecenie nie dotarło, zostaje otwarty. Wtyczka odczytuje go, zapisuje jeszcze
  raz, a po 10 minutach wskazuje go alarm.
- Polecenie, które dotarło z opóźnieniem, może zamknąć zawór już po tym, jak VT znów go otworzył.
  Pokój zostaje wtedy zimny, dopóki VT znów nie ruszy zaworu; mówi o tym zgłoszenie naprawy.

Przy każdej awarii — utrata sygnału, zatrzymanie, oddanie sterowania, usterka kotła — trzymanie się
kończy, a zawór jest zamykany tak, jak prosił VT. Wszystko inne o zaworach pomieszczeń zostaje
wykluczone: wtyczka nigdy nie otwiera ich ani nie zamyka dla ogrzewania, nie decyduje o cieple
w pokoju i nie trzyma zaworu wbrew VT poza tym czasem. Opcja nie zastępuje obejścia.

## 10. Ocena obok sterowania

Etap Monitor pozwala każdemu użytkownikowi ocenić swoją instalację, przed sterowaniem lub obok
niego: cyklowanie przy małym obciążeniu, czasy palenia, udział kondensacji oraz obciążenie budynku
w porównaniu z minimalną mocą kotła. Zwykli użytkownicy dostają diagnozę kotła z każdym powodem
opisanym prostymi słowami; zaawansowani dostają dane, na których się opiera. Sterowanie można włączyć od pierwszego dnia (decyzja
użytkownika z 2026-10-08). Dopóki użytkownik go nie włączy, kocioł pracuje jak dotąd — pod
centralnym kotłem VT, termostatem ściennym albo własną regulacją — a wtyczka tylko patrzy. Po
włączeniu nic nie rusza samo poza twardymi granicami: woda idzie za krzywą użytkownika, w granicach
najniższej i najwyższej temperatury wody, a w tej wersji przy sterowaniu nic się nie uczy (zasady
8 i 13; pasmo dostrajania przyjdzie później). Dlatego tydzień czekania niczego
nie chroni. Diagnoza potrzebuje 7 dni danych — wartości w kodzie od I14.14 — liczonych w dniach
kalendarzowych od utworzenia wpisu, więc utrata magazynu danych nie zaczyna
ich liczenia od nowa (odpowiedź K). Do tego czasu mówi „za mało danych” (S-43).

Diagnoza kotła (I15.3, decyzja właściciela z 2026-11-30, zamiast werdyktu sterowania: „nasza
wtyczka jest po to, żeby sterować kotłem”) to stan samego kotła, ekran diagnostyczny:
„w porządku” (nie znaleziono problemu, zrobiono dość sprawdzeń), „warto się przyjrzeć”
(znaleziono problem) albo „za mało danych”. Nie mówi nic o włączaniu sterowania, a sterowanie
jej nie czyta. Obejmuje każdy dzień z danymi, ze sterowaniem i bez — pokazuje kocioł taki, jaki
pracuje teraz — i liczy dni pod sterowaniem. Liczą się tylko palenia na ogrzewanie
(`core/metrics.CH_KINDS`); bez sygnału ciepłej wody albo ogrzewania podział paleń jest
zgadywany, i diagnoza o tym mówi. Strona Smart Boiler opisuje każdy powód prostymi słowami z jego
liczbami — temperaturą zewnętrzną, powyżej której dom potrzebuje mniej niż najniższa moc kotła,
średnim paleniem, progiem powrotu dla kondensacji — bez kodów źródeł; źródła są tutaj i w
instrukcji.
- Problemy: częste starty, dużo paliwa traconego na starty, mało kondensacji i obciążenie
  często poniżej mocy minimalnej kotła, gdy kocioł szybko taktuje albo jego moc minimalna to
  połowa obciążenia projektowego lub więcej. Wartość między „w porządku” a problemem to
  informacja, z obiema granicami.
- Krótkie palenia ocenia się po paliwie traconym na ich startach (model badania EST/GASTEC);
  obciążenie często poniżej mocy minimalnej kotła to informacja, problem tylko wtedy, gdy moc
  minimalna to połowa obciążenia projektowego lub więcej albo kocioł szybko taktuje; „dobra
  kondensacja” zależy od paliwa; diagnoza z mniej niż 21 dni z ogrzewaniem jest wstępna (wartości
  i ich źródła: §7, wartości stałe; decyzja właściciela z 2026-11-30). Sprawdzenie obciążenia
  liczy się tylko wtedy, gdy straty ciepła i próg grzania są oba pewnie zmierzone (pewność co
  najmniej 0.5): domyślna wartość orientacyjna niczego nie rozstrzyga (S-17), a o domu niczego się
  nie wpisuje (I14.11). Do tego czasu diagnoza mówi, czego brakuje i jak daleko jest pomiar.
- „W porządku” tylko przy co najmniej 3 z 4 zrobionych sprawdzeniach — 2 z 3 dla kotła
  niekondensacyjnego (tymczasowe); w innym razie „za mało danych”, z ich liczbą (S-32).
  Znaleziony problem daje „warto się przyjrzeć”, choćby sprawdzeń było mało.
- Gaz zmierzony przy wyłączonym palniku — inni odbiorcy na tym samym liczniku — jest podawany osobno
  i nie liczy się jako gaz na ogrzewanie (S-31; tymczasowe).
- Model budynku zasila tylko monitor; jest widoczny i można go zresetować. Ograniczona nauka
  (zasada 13) obejmuje to, czego używa sterowanie.

Diagnoza obejmuje ostatnie 28 dni z danymi — wartość w kodzie od I14.14; jej udział obciążenia
obejmuje wszystkie zachowane dni, dotychczasowy sezon. Sprawdzenia zależne od pogody są ważone w
pasmach temperatury zewnętrznej co 5 K do sezonu odniesienia — przeciętnego sezonu Ecodesign, dopóki
nie ma pełnego roku dni, potem własnego roku domu — a diagnoza mówi, jakiej części tego sezonu
jeszcze nie widziała; poniżej 60 % widzianego sezonu jest wstępna. Powstaje z dziennych podsumowań,
które wtyczka trzyma do roku, uzupełnianych przy starcie z rejestratora tak daleko wstecz, jak sięga
rejestrator, więc nie zależy od ustawień rejestratora. Stopniodni to godzinowa całka z tego, o ile
temperatura zewnętrzna jest niższa od progu ogrzewania budynku; gaz na stopniodzień nie liczy gazu
na c.w.u. tam, gdzie znane jest grzanie c.w.u. Starty na godzinę są liczone po godzinach, w których
było ogrzewanie.

## 11. Otwarte decyzje

- Tryb na wzór termostatu z OTGW (później): z fizycznym termostatem (nadpisanie) i bez niego
  (wstrzykiwanie `AA` — czy kocioł grzeje według własnej regulacji bez `CS`); wersja firmware, która
  dodała `RT` i `BS`; co przyjmują ESPHome OpenTherm i EMS-ESP (przed tym).
- Zdjęcie blokady ze sterowania bez włącznika grzania („wyłączone” jako niska nastawa) oraz z
  niskiego `CS` z decyzji 1 przy pozostawionym `CH`: tylko użytkownik, na podstawie badania,
  czy niska nastawa zatrzymuje i kocioł, i jego pompę — nawet jeśli badanie wypadnie dobrze
  (decyzja 11, odpowiedź K; L4 z `docs/en/development/plans/plan-0.2.1.md` zamyka decyzja 11). Już
  zdjęta dla samego EMS-ESP, którego własna nastawa 0 utrzymuje wyłączone grzanie (użytkownik,
  2026-10-08; I6, decyzja 4). K4 zamknięty z blokadą na miejscu (właściciel, 2026-12-08).
- Z I6 (`docs/en/development/plans/plan-i6-connection-setup.md`, „Open after I6”): wartości tabeli
  połączeń (K4); scalenie trzech pól najwyższej temperatury wody — kotła, obiegu i sterowania —
  które krzywa na razie podaje osobno (K4; pola obiegu i sterowania scalone w I8, decyzja F2); pelet
  i biomasa jako źródła ciepła; sterowanie kilkoma obiegami naraz (zbudowane
  w W32 dla dowolnej liczby obiegów zasilanych prosto z kotła i jednego obiegu mieszanego przez
  kocioł, przez ESPHome i EMS-ESP; obiegi za stałym zaworem albo sterowane przez inną automatykę
  są sterowane od I8.8, a obiegi za zaworem mieszającym prowadzonym przez wtyczkę, każdy z własną
  wodą, od I28; czego W32 odmawia, zostaje przy pozycji CH2 tablicy); sam tryb
  temperatury pokojowej (później); wskazówka, że kocioł często zgłaszający jednocześnie grzanie i
  c.w.u. może nie mieć priorytetu c.w.u.
- Pierwsza opublikowana wersja i zawartość repozytorium (decyzja 16): wersja po niezależnym
  sprawdzeniu 0.2.2 i przy K4 — tymczasowo wersja wstępna 0.2.2b1, potem 0.2.2; zawartość przy K5 (zmienione 2026-11-29:
  pierwsze wydanie to beta 0.2.3-beta.1, przedpremierowe wydanie na GitHubie,
  `docs/en/development/history-to-0.2.7.md`).
- Przerwa przed ponownym startem (I13.6, 2026-11-26): sprawdzona w symulatorze i niezbudowana, więc
  zasada 12 nie ma takiego wyjątku. Przerwa 3 minut po zatrzymaniu grzania nie zmniejszyła liczby
  startów w żadnym przypadku: cykle VT 5, 10 i 15 minut, −5 °C i +8 °C z dobowym wahaniem, cykle
  stref zgrane lub nie, z własnym 3-minutowym zegarem kotła i bez niego. TPI w VT uruchamia kocioł
  raz na cykl, a przerwa krótsza od cyklu tylko skraca następny impuls; kocioł z własnym 3-minutowym
  zegarem i tak tyle trzyma palnik. Przy skracaniu, gdy pokojowi brakuje 1 K, przerwa 5 minut
  zmniejszyła liczbę startów tylko przy 5-minutowym cyklu VT, tak jak cykl 10-minutowy, który daje
  przy tym cieplejsze pokoje; przy cyklu 10-minutowym nie zmniejszyła jej wcale, a pokoje były
  chłodniejsze o najwyżej 0,13 K. Mniej startów daje dłuższy cykl VT (10–15 minut, rada wtyczki).
  Nadal otwarte: czy własny zegar kotła działa po „wyłączeniu grzania” przez OpenTherm, oraz pokoje
  z konwektorami z wentylatorem (niesymulowane).
- Tymczasowe decyzje poniżej, oznaczone (tymczasowe), użytkownik miał potwierdzić lub zmienić na
  przeglądzie
  przed tym, zanim cokolwiek trafi do prawdziwego kotła (`docs/en/development/plans/plan-0.2.md`,
  K4). **K4 zamknięty 2026-12-08** (właściciel), przed pierwszym uruchomieniem sterowania na
  prawdziwym kotle: każda tymczasowa decyzja i wartość zostaje taka, jak ją zbudowano, i każdą
  sprawdzamy ponownie na danych tego kotła; blokady zostają, w tym sterowanie bez włącznika
  grzania; oddanie kotła, które zatrzymuje grzanie, jak przy bramce bez termostatu, przyjęte
  tak, jak zaprojektowano.

**Postanowione**

- Licencja: **AGPL-3.0-only** (właściciel, 2026-12-14): darmowa dla każdego, a kto wbuduje
  wtyczkę we własne oprogramowanie albo udostępni ją przez sieć, udostępnia swój kod na tej samej
  licencji. Cała logika i kod są pisane od zera; żaden kod nie jest kopiowany z żadnego projektu,
  inne projekty są tylko źródłem pomysłów.
- Pasmo dostrajania: Niskie / Średnie / Wysokie = 3 / 8 / 15 % różnicy między zasilaniem a pokojem
  przy bieżącej temperaturze zewnętrznej, nigdy poniżej 1 K; Własne dla zaawansowanych
  użytkowników. Poza pasmem: tylko sugestie (tymczasowe).
- Zegary: krok sterowania co 10 s, który sprawdza świeżość i włącza oraz wyłącza grzanie zgodnie z
  decyzją VT; temperatura wody jest ustalana co odstęp decyzji (opcja, domyślnie 5 min,
  domyślny cykl VT — wtyczka nie czyta cykli stref); podtrzymanie co 30 s tam, gdzie ścieżka zapisu
  go potrzebuje — OTGW wymaga `CS` co najmniej raz na minutę, 30 s zostawia zapas.
- Baza sprzętu OTGW: nie dołączamy jej. Wtyczka używa MemberID kotła i obsługiwanych komunikatów,
  gdy integracja je udostępnia; profile kotłów są własne.
- 0.2 steruje tylko w trybie nastawy zasilania; tryb wartości pokojowych przychodzi później
  (2026-09-24); zmieniono mu nazwę na tryb na wzór termostatu, a użytkownik określił go na nowo
  2026-10-10 (§5).
- 0.2 obsługuje każdą ścieżkę zapisu, dla każdej instalacji: zapisywalną encję wybraną przez
  użytkownika oraz wbudowany OTGW przez `opentherm_gw` albo jego firmware przez MQTT (2026-09-24).
- GitHub i każda publikacja przychodzą po 0.2.2 — 0.2.1 i 0.2.2 poprawiają 0.2 po jego przeglądach;
  pierwsza wersja wstępna to 0.2.2b1 (tymczasowo, decyzja 16) i najpierw tylko monitoruje, bo
  sterowanie jest domyślnie wyłączone (2026-09-24, 2026-09-25, 2026-09-27; zmienione 2026-11-29:
  pierwsze wydanie to beta 0.2.3-beta.1, `docs/en/development/history-to-0.2.7.md`).
- Zapisywalne encje nastawy zasilania (badanie F1, 2026-09-24): ESPHome `opentherm` (`number`,
  trzymana przez ESP, które samo ją powtarza), DIYLess (ESPHome albo jego własny `climate`), EMS-ESP
  (`selflowtemp` wygasający — powtarzany w ciągu minuty; `heatingtemp` zapisywany na stałe).
  Firmware OTGW do 2.0.0-alpha nie ma żadnej; jego komendy MQTT są ścieżką. Występują wszystkie trzy
  rodzaje, więc wybrana encja ma zadeklarowany typ zapisu: wygasający, zapisywany na stałe,
  trzymany albo nieznany. Sterowanie zapisuje tylko do celów wygasających lub trzymanych; wtyczka
  nigdy nie zapisuje do celu zapisywanego na stałe ani nieznanego (decyzja użytkownika z
  2026-09-25).
- OTGW (badania F3, F5–F7): topologia jest deklarowana w konfiguracji — trybu bramki i podłączonego
  termostatu nie da się wiarygodnie odczytać przez Home Assistant. Z termostatem każdy awaryjny
  powrót (`CS=0`, wygaśnięcie, zatrzymanie Home Assistanta) oddaje sterowanie termostatowi; bez
  termostatu (samodzielnie) każdy awaryjny powrót kończy grzanie; bramka w trybie monitora nie
  pozwala na sterowanie — tryb sterowania „tylko monitorowanie” (I8 B7: to już nie topologia;
  wersja podrzędna 16). „Każdy awaryjny powrót oddaje sterowanie termostatowi” dotyczy tylko
  termostatu OpenTherm; styk włącz/wyłącz na zaciskach blokuje sterowanie (decyzja 1, S-01). `CS`
  równe 8 °C lub więcej wygasa, jeśli nie jest powtórzone w ciągu minuty; poniżej 8 °C nigdy nie
  wygasa, więc wtyczka nigdy nie zapisuje go jako nastawy, a „wyłączone” zapisuje jako `CS` równe co
  najmniej 8 °C przy wyłączonym CH. Tryb bramki jest zapisany w bramce; wtyczka nigdy go nie zmienia
  i nigdy nie wysyła `HW=` ani `BW=`, więc bit włączenia c.w.u. zostaje taki, jaki był. `TSet` w
  firmware odzwierciedla to, co wysyła bramka, a nie to, co kocioł przyjmuje. `CH=` jest trzymane:
  bramka utrzymuje `CH=0` mimo `CS=0` i wygaśnięcia nadpisania, aż do `CH=1` albo do zresetowania
  jej PIC, i stosuje je do każdego późniejszego `CS` oraz do zapotrzebowania termostatu
  włącz/wyłącz, a `TSet` nadal niesie `CS` przy `CH=0` (firmware PIC 6.6, ustalone w przeglądzie z
  2026-09-24). Oddanie sterowania to bezpieczne oddanie sterowania: `CS` na najniższej temperaturze
  wody, `CH=1`, potem `CS=0`.
- Auto-TPI (badanie F2; VT 10.6.5 sprawdzony 2026-11-26): pomija naukę, gdy centralny kocioł VT
  jest wyłączony, w strefach oznaczonych jako „używane przez centralny kocioł”; centralny kocioł VT
  decyduje razem z wtyczką (I12), więc Auto-TPI się uczy. Gdy wtyczka odmawia wezwaniu VT, VT od
  wersji 14 się o tym dowiaduje, jego kocioł się wyłącza, a Auto-TPI pomija także te cykle (W61,
  §7). `set_auto_tpi_mode` nie jest czystym
  wstrzymaniem (domyślnie kasuje naukę i przepisuje wpis); wtyczka go nie wywołuje i nie czyta
  Auto-TPI.
- Menedżer funkcji VT (badanie F4): rejestrowany, gdy tylko istnieje API VT; działający już
  termostat przejmuje go przy następnym przeładowaniu VT, którego wtyczka nigdy nie wywołuje.
- Decyzje właściciela z 2027-01-01 (`docs/en/development/plans/plan-w61-enough-flow.md`): limit
  otwartych zaworów, domyślnie wyłączony; zawór, którego nie da się odczytać, liczy się jako
  zamknięty, a gdy żaden inny nie jest dość otwarty, blokuje grzanie, z alarmem, na tak długo, jak to
  trwa; czas otwierania siłownika, dłuższy z dwóch: opóźnienie włączenia w VT i pole wtyczki;
  zaznaczenie dla obiegu z własną drogą dla wody. **Bez najkrótszego czasu palenia:** oznaczałby
  wymuszanie grzania, wezwania VT i otwartych zaworów, a do tego dochodzi własna automatyka kotła.
  Najkrótsza przerwa po grzaniu zostaje: domyślnie wyłączona, 3 do 10 minut od kroku, który
  zatrzymuje grzanie, nigdy nie przerywa palenia. Alarm braku przepływu po 3 minutach palenia
  i 5 od zgaśnięcia płomienia (wcześniej 10), z jednym ustawieniem: „tylko alarm” albo „blokada
  i alarm”. Ostatnie zawory trzymane otwarte do zatrzymania pompy (W9), domyślnie wyłączone, zbudowane
  na VT 14, gdy był on jeszcze wydaniem wstępnym; wtyczka zapisuje wtedy zawór pokoju, tylko po to, by
  zamknąć go tak, jak prosił VT (§9).
- Decyzje użytkownika z 2026-09-25: VT decyduje, czy grzać, nic, co wtyczka liczy lub odmierza w
  czasie, nie powstrzymuje grzania wbrew VT (2027-01-01: poza limitem otwartych zaworów, najkrótszą
  przerwą i wezwaniem samych trzymanych zaworów, wyborem użytkownika, wyjątkami od ósmego do
  dziesiątego zasady 12), a to, czego wtyczka się uczy, mieści się w twardych
  granicach (zasady 12 i 13); ochrona przed mrozem jako wyjątek, dla wszystkich stref albo jednej
  wybranej (2026-09-26/27: jeden z wymienionych wyjątków zasady 12, grzanie tylko stref, które mogą
  przyjąć ciepło; usunięte w I12.10: ochrona przed mrozem należy do VT); lato i zimę wyznacza
  VT (2026-12-18: z jednym wyjątkiem, odcięciem zewnętrznym, szóstym wyjątkiem zasady 12);
  tryby centralne VT działają przez zapotrzebowanie stref, a „Stopped” nie jest oddaniem
  sterowania; utrata łączności z kotłem podnosi alarm i oddaje
  sterowanie w każdej topologii — samodzielnie grzanie się zatrzymuje (2026-09-26/27: przekaźnik
  dostaje alarm, a nie oddanie sterowania); granice korekty komfortu; nic nie zapisywane w trwałej
  pamięci kotła; wartość, która nigdy nie została potwierdzona względem innej ustabilizowanej
  wartości, liczy się jako zmieniona z zewnątrz (2026-09-26/27: zastąpione czterema klasami z
  decyzji 6); gdy część stref jest nieznana, decydują znane, z alarmem (2026-09-26/27: po 10 min
  karencji, decyzja 3) (§7). Dla monitora: okno diagnozy, stopniodni i starty na godzinę (§10);
  „ciepła woda dostępna” jest nieznana, dopóki nieznane jest zasilanie (§5).
- Decyzje użytkownika z 2026-09-26/27 (`docs/en/development/plans/plan-0.2.2.md`):
  1. Obie topologie bramki pytają, co jest podłączone do zacisków termostatu; sterowanie jest
     zablokowane dla styku włącz/wyłącz i dla odpowiedzi „nie wiem”.
  2. Jedno ustawienie, najniższa temperatura wody, domyślnie 20 °C; 0.2.2 tylko sugeruje wartość
     (zmienione 2026-11-30: domyślna wartość zależy od technologii kotła — kondensacyjny 20 °C,
     niskotemperaturowy 40 °C, standardowy brak, pyta się o wartość z instrukcji, §7).
  3. Okres rozpoznania i karencja 10 min; gdy wszystkie strefy są nieznane, oddanie sterowania
     działającemu termostatowi, w przeciwnym razie brak grzania, z alarmem (zmienione w I12,
     2026-11-25: także gdy decyzja VT jest nieznana, a jego pomocnik ani włączony, ani
     wyłączony; w I8.8, 2026-10-12, decyzja F3: obieg prowadzony przez inną automatykę, który
     prosi o ciepło, nadal grzeje tam, gdzie nie ma działającego termostatu, §7).
  4. Ochrona przed mrozem grzeje tylko strefy, które mogą przyjąć ciepło; zgłoszenie naprawy dla
     zamkniętej (usunięte w I12.10: ochrona przed mrozem należy do VT).
  5. Opóźnienie włączenia VT przejęte, 0–600 s, domyślnie 0 (usunięte w I12.8: opóźnienie
     należy do VT).
  6. Cztery klasy zmiany z zewnątrz: zgubiona komenda, zignorowana od początku, obcięta, inny
     sterownik.
  7. Tylko błąd wewnętrzny, utrata łączności, inny sterownik, awaria monitora i „grzanie
     wyłączone” zignorowane od początku oddają sterowanie; wszystko inne tylko informuje
     (zmienione 2026-10-05: oddają je także „grzanie włączone” zignorowane od początku i
     przekaźnik, który przestaje przyjmować „wyłączone”, decyzje 4 i 6 z 0.2.3, §7).
  8. Włączone do decyzji 6.
  9. Ostatnia wartość temperatury zewnętrznej obowiązuje 3 h; potem średnia z zapisanych
     odczytów ostatniej doby, trzymana; przy mniej niż 6 h zapisu woda z krzywej przy −15 °C
     (zmienione 2026-11-30: ostatnia wartość obowiązuje 1 h, §7).
  10. Maksimum obiegu ogranicza nastawę; alarm informacyjny powyżej temperatury alarmowej.
  11. Sterowanie bez włącznika grzania jest zablokowane, dopóki użytkownik nie zdejmie blokady przy
      K4 (zmienione 2026-10-08: zdjęta tylko dla EMS-ESP, którego własna nastawa 0 trzyma grzanie
      wyłączone; K4 zamknięty 2026-12-08 z blokadą zachowaną dla reszty, §7).
  12. Odbiegający czujnik temperatury zewnętrznej: wybierana jest niższa temperatura z czujnika i
      encji pogody.
  13. Klasa 3 wchodzi do 0.2.2 bez minimalnych czasów i bez limitu przełączeń; przeciwdziałanie
      cyklowaniu, później, do rozstrzygnięcia wobec zasady 12.
  14. CI pobiera najnowsze VT i SmartPI, 13.0.2 i 1.2.1 (reguła właściciela z 2026-12-07: zawsze
      najnowsze; SmartPI 1.2.0 do 2026-12-30, VT 13.0.1 do 2026-12-25, 13.0.0 do 2026-12-24, VT 12.1.1 i SmartPI 1.1.3 do 2026-12-22, VT 12.0.0 i SmartPI 1.0.2 do 2026-12-15, VT 10.6.5 do 2026-12-07, 10.5.1 do
      2026-11-25, 10.4.0 do 2026-10-13; SmartPI 0.4.0 do 2026-12-07), po commitach ich wydań na
      serwerach GitHuba.
  15. J4 wywołuje nagły restart i utratę łączności tylko w kontenerze testowym.
  16. Pierwsza opublikowana wersja po niezależnym sprawdzeniu i przy K4; zawartość przy K5
      (zmienione 2026-11-29: pierwsze wydanie to beta 0.2.3-beta.1, przedpremierowe wydanie na
      GitHubie, `docs/en/development/history-to-0.2.7.md`).
  Do tego: reguła braku danych, ochrona kotła na podstawie jego własnej usterki, bezpieczne oddanie
  sterowania, sterowanie włącz/wyłącz przez przekaźnik oraz termostat ścienny na bramce (§5, §7).
- Odpowiedzi użytkownika z 2026-09-27: C, D — przekaźnik przełączony, gdy jest dostępny, to inny
  sterownik, a znaleziony w stanie po zaniku zasilania to restart; E — pojedynczy niewyjaśniony
  powrót to zgubiona komenda, drugi w ciągu godziny, którego nie tłumaczy żadne wysłanie, to inny
  sterownik; F — bez odpowiedzi VT kocioł przechodzi do działającego termostatu, a jeśli go nie ma,
  grzanie ustaje; G — pole „osobny styk” przekaźnika; H — wycofanie się to pełne bezpieczne oddanie
  sterowania; I — awaria własnego monitora wtyczki trwająca 5 min oddaje sterowanie i sterowanie
  wznawia się samo; J — przycisk „Zresetuj korektę komfortu”; K — utracony magazyn danych oznacza
  „sterował”, sterowanie wraca tak, jak zostawił je użytkownik, werdykt liczył tylko to, co zmienia
  0.2.2 (zniknął w I15.3), zdjęcie blokad czeka do K4 (rozstrzygnięte 2026-12-08: K4 zachował
  blokady, §7), wpis bramki bez odpowiedzi o zaciskach zostaje zatrzymany; L —
  przekaźnik raz ustawiony w stan spoczynku przy wycofaniu się; M — pole „własny regulator
  pokojowy” liczy się na ścieżce przekaźnika tylko ze stanem spoczynku „włączony” i nie jest
  oferowane na bramce; N — czwarty restart przekaźnika w ciągu 24 h to inny sterownik; O —
  „grzanie wyłączone” zignorowane od początku blokuje sterowanie i oddaje je.
- Tymczasowe decyzje o sterowaniu: sterowanie dla dowolnej liczby obiegów zasilanych prosto z
  kotła (W32), z obiegami za stałym zaworem, sterowanymi przez inną automatykę albo za zaworem
  mieszającym prowadzonym przez wtyczkę obok nich (przy drugich woda jest trzymana na poziomie ich
  potrzeby, gdy o nią proszą; przy trzecich, od I28, na ich wodzie plus zapas, dopóki roszczą do
  wody, a roszczenie trwa 15 minut albo jeden cykl po ostatnim wezwaniu — własny wybór wtyczki,
  tymczasowy), jednego obiegu mieszanego przez kocioł (W32), i
  kocioł klasy „nastawa
  zasilania” albo „włącz/wyłącz” (przekaźnik); nachylenie krzywej ma wartość
  domyślną (I14.12, decyzja właściciela z 2026-11-30, odwracająca „wpisywane, nigdy domyślne”); sterowanie jest odrzucane, gdy skonfigurowano własny centralny kocioł VT
  (odwrócone w I12.8: kocioł centralny VT, z poleceniami na pomocniku, jest wymagany); żaden okres
  monitorowania nie wstrzymuje sterowania (2026-10-08); pierwsza nastawa sesji to wartość krzywej,
  a nie rampa od bieżącego zasilania; reakcje na alarmy jak w decyzji 7; ochrona przed mrozem
  w okresie rozpoznania dla stref już znanych (usunięta w I12.10); sterowanie wznawia się samo po
  oddaniu sterowania przy wszystkich strefach nieznanych.
- Tymczasowe decyzje o zapisie: dane kotła są dostępne, gdy znany jest płomień i zasilanie —
  stały odczyt nie jest nieświeżym, bo wiele źródeł raportuje tylko przy zmianie; ich wiek liczy się
  tylko przy limicie ustawionym przez użytkownika albo takim, na jaki źródło zapracowało (I6,
  decyzja 9); bez danych nic nie jest zapisywane, a po 5 min podnoszony jest alarm i sterowanie
  zostaje oddane (samodzielnie bramka przestaje grzać w ciągu minuty od ostatniego podtrzymania);
  łącznością przekaźnika jest sam przekaźnik. Nieudany zapis jest wysyłany ponownie w następnym
  kroku; nastawa idzie przed włączeniem/wyłączeniem grzania, które jest powtarzane przy nastawie
  wygasającej. Zmiany widoczne w odczycie zwrotnym idą według czterech klas z decyzji 6, bez reakcji
  do wyboru; zmiana przez inny sterownik jest nadpisywana raz, a w ciągu doby nigdy więcej,
  cokolwiek wtyczka zapisała w międzyczasie; wtedy wtyczka wycofuje się pełnym bezpiecznym oddaniem
  sterowania (odpowiedź H) i nie podejmuje prób wbrew niemu. Wygaśnięcie, które wtyczka sama
  spowodowała (milczenie, gdy dane były nieświeże), nie jest zmianą z zewnątrz. „Wyłączone” idzie
  przez włącznik grzania (wbudowany OTGW: `CH=0` z `CS` równym co najmniej 8 °C); bez niego
  sterowanie jest zablokowane, dopóki użytkownik nie zdejmie blokady przy K4 (odpowiedź K); kocioł,
  który od początku ignoruje „grzanie wyłączone”, jest zablokowany, a sterowanie oddane, dopóki
  użytkownik nie wyłączy i nie włączy sterowania (odpowiedź O). Włącznik grzania jest włączany przy
  oddaniu sterowania tylko tam, gdzie kocioł wraca do termostatu albo do własnego sterowania.
  Oddanie sterowania przez upływ czasu wymaga zapisów wygasających. Nieudane oddanie sterowania jest
  pokazywane i ponawiane co minutę, aż zostanie potwierdzone; przy zatrzymaniu Home Assistanta
  oddanie sterowania następuje, zanim integracje się zatrzymają. Zatrzaski przeżywają restart;
  sterowanie wraca po restarcie tak, jak zostawił je użytkownik, a życzenie jest zapisywane od
  razu (I11: z magazynu, przywrócone przez start wtyczki);
  sterowanie czeka na swoje blokady. Awaria własnego monitora wtyczki trwająca 5 min oddaje
  sterowanie, a sterowanie wznawia się samo, gdy monitor znów działa (odpowiedź I).
- Odpowiedzi na pytania z przeglądu (tymczasowe): 3 — „ciepło płynie” to płomień, gdy jest
  znany, w przeciwnym razie komenda; 5 — uszkodzony albo utracony magazyn danych jest nieczytelny:
  najpierw pełne oddanie sterowania, a dni diagnozy liczą się od utworzenia wpisu; 6 — sterowanie
  wraca tak, jak zostawił je użytkownik, życzenie zapisane od razu; 8 — „ciśnienie 0 = nieznane”
  tylko dla źródeł bramki; 9 — alarm z nieznanym wejściem trzyma swój stan 60 min, potem pokazuje
  „nieznane”; 10 — każdy zapis opcji oprócz poziomu przeładowuje wpis, co oddaje sterowanie (poza przypadkiem, gdy
  sterowanie trzyma kocioł przez zapis, §7), a sterowanie potem przywraca kocioł; opcje o tym mówią
  (tak jak zbudowano; K4 może to zawęzić do zapisów, które dotykają sterowania, Z4-08); 11 — ograniczona nauka obejmuje to, czego używa
  sterowanie, a model budynku zasila tylko monitor i jest widoczny i można go zresetować; 12 —
  wpisane obciążenie projektowe zawsze wygrywa (do I14.11: odtąd o domu niczego się nie wpisuje); 19 — wybór strefy przyjmuje tylko klimaty VT,
  sprawdzane po stronie serwera (ostrzeżenie o strefach, których kocioł nie zasila, skreślono 2026-10-10, §9); 20 — diagnostyka działa dla wpisu z błędem konfiguracji.

## 12. Wydanie

Wtyczka jest publikowana jako wydania na GitHubie. Właściciel robi tag na `main`; workflow
Release przygotowuje wtedy wydanie z notatkami z dziennika zmian i jednym plikiem,
`vtherm_smart_boiler.zip`. Home Assistant instaluje ten plik (`hacs.json`: `zip_release`
i `filename`), a pokazywana wersja to ta zapisana w nim. Beta albo kandydat na wydanie to
wydanie wstępne. Jak powstaje wydanie: `CONTRIBUTING.md`.

Wtyczka wymaga Home Assistanta 2026.11.0 lub nowszego (wymaga go najnowszy VT, 13.0.2,
a wtyczka jest na nim testowana), Versatile Thermostat 10.6.5 lub nowszego oraz
`vtherm_api` 0.9.0 lub nowszego, instalowanego razem z VT i wtyczką. Limit otwartych zaworów,
najkrótsza przerwa i ostatnie zawory trzymane otwarte wymagają Versatile Thermostat 14 (§7). Licencja to
AGPL-3.0-only.
Wtyczka jest na domyślnej liście Marketplace od 2026-12-28.
