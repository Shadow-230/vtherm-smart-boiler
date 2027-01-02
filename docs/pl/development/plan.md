[English version](../../en/development/plan.md)

# Plan rozwoju

Ten plik to jedna tablica pracy projektu: co jest zrobione, co jest w budowie i co zostało do
zrobienia, każdy wiersz z jego planem. Znaczniki ✅ w samym planie to szczegóły jednego wiersza.

Status: aktualny.

## W pracy

Nic nie jest teraz w pracy.

## Do zrobienia

Pogrupowane według wydania, do którego dana rzecz jest przeznaczona. 0.5 i 0.6 tylko odczytują i
liczą; nic w nich nie zmienia tego, co trafia do kotła. 0.4 zmienia sterowanie, każda część domyślnie
wyłączona. Kolejność i numery są decyzją właściciela z 2026-12-28.

| Planowane na | Kod | Co | Plan |
|---|---|---|---|
| 0.4 | 0.3 | Plan 0.4 i dalszych: dość przepływu wody i mniej startów (0.4), dane z kotła (0.5), skąd biorą się starty (0.6) i wydania po nich; każda rzecz niżej dostaje najpierw własny plan kroku | [`plan-0.3.md`](../../en/development/plans/plan-0.3.md) |
| 0.4 | W61 | Reszta po części pierwszej (zrobionej, niżej): pokoje z zaworami w procentach na stanowisku i scenariusze VG1 do VG6 dla testowego Home Assistanta (czekają na VT 14 i na stanowisko, które pyta decydenta i potrafi uczynić przekaźnik nieczytelnym); przypięcia przeniesione na VT 14, gdy będzie zwykłym wydaniem, zostanie sprawdzony i właściciel powie tak | w planie W61 |
| 0.4 | W9 | Reszta po napisaniu kodu (zrobionego, niżej): pokoje z zaworami w procentach na stanowisku i scenariusze HV1 do HV4 dla testowego Home Assistanta (czekają na VT 14 jako zwykłe wydanie); VT 14 przeczytany jeszcze raz przed wydaniem | w planie W61 |
| 0.5 | W24 | Prąd zużywany przez kocioł: moc teraz, ostatnie 24 godziny oraz pobór przy włączonym i wyłączonym palniku, z gniazdka z pomiarem; natężenie prądu to otwarte pytanie (🔒) | [`plan-w24-boiler-electricity.md`](../../en/development/plans/plan-w24-boiler-electricity.md) |
| 0.5 | W25 | Prąd jonizacji płomienia (OpenTherm ID 36), tam gdzie ma go jakaś encja | w planie W28 |
| 0.5 | W26 | Własne liczniki kotła: starty i godziny, do sprawdzenia liczby startów wtyczki; pierwsze w 0.5, razem z panelem ustawień i kartą, z których korzystają pozostałe odczyty | [`plan-w26-boiler-counters.md`](../../en/development/plans/plan-w26-boiler-counters.md) |
| 0.5 | W27 | Najwyższa nastawa grzania kotła (ID 57) odczytana jako podpowiedź; bez nowego limitu | w planie W28 |
| 0.5 | W28 | Kody błędów i diagnostyki producenta, pokazane jako liczby, i zapamiętane ostatnie usterki; plan obejmuje też W25 i W27 | [`plan-w28-boiler-readings.md`](../../en/development/plans/plan-w28-boiler-readings.md) |
| 0.5 | W23 | Bieżące zapotrzebowanie wobec progów VT, na Przeglądzie; czy wejdzie do 0.5, to otwarte pytanie (🔒) | w planie W21 |
| 0.6 | W10 | Diagnostyka przepływu: wybieg pompy i jej praca przy mrozie | w `plan-0.3.md` |
| 0.6 | W7 | Koszt przytrzymań w statystykach palnika | w `plan-0.3.md` |
| 0.6 | W5 | Praca w cyklach i limit startów: liczone w 0.6, działanie dopiero później, gdy właściciel zdecyduje | w `plan-0.3.md` |
| 0.6 | W8 | Impulsy stref znane z wyprzedzeniem: liczone w 0.6, działanie dopiero później, jak W5 | w `plan-0.3.md` |
| 0.6 | — | Przed 0.6, obok 0.5: symulator uczy się kryterium mocy VT, bypassu i podłogówki na długim cyklu | w `plan-0.3.md` |
| 0.6 | — | „Ignoruj” w zgłoszeniu o limicie mocy trzymane przez kolejne palenia, nie tylko w jednym (z `plan-i24-repair-issues.md`); propozycja | w `plan-0.3.md` |
| Później | CH2 | To, co po W32 zostaje z drugiego obiegu przez kocioł: OpenTherm CH2 na bramce (jej firmware wysyła 8 °C), własny moduł kotła albo wybrana encja, DIYLess i więcej niż jeden taki obieg | w `plan-0.3.md` i `plan-w32-water-by-callers.md` |
| Później | W14 | Reszta obiegu za zaworem mieszającym: siłownik trójpunktowy na dwóch przełącznikach, pompa obiegu (główna część weszła jako I28) | w `plan-0.3.md` |
| Później | W11 | Co zastąpi korektę komfortu, jeśli cokolwiek; po jej analizie | w `plan-0.3.md` |
| Później | W12 | Wolniejsze opadanie temperatury wody przy jej dolnej granicy, sprawdzone w symulatorze | w `plan-0.3.md` |
| Później | W13 | Tryb „zastosuj” dla najniższej temperatury wody | w `plan-0.3.md` |
| Później | W15, W16 | Drugi tryb pracy: kocioł albo jego własny sterownik dostaje temperaturę i nastawę pokoju i sam ustala wodę; o włączeniu grzania nadal decyduje VT; przez ESPHome, EMS-ESP, własną encję termostatu kotła albo, gdy kocioł na to reaguje, przez bramkę OpenTherm; jeszcze bez wersji (właściciel, 2026-12-28) | w `plan-0.3.md` |
| Później | W17 | Termostat ścienny jako zapas, gdy Home Assistant zawiedzie | w `plan-0.3.md` |
| Później | — | Lepsza znajomość kotła (punkty S-60 z zakresu): odczyt jego własnych ustawień; gaz liczony z jego mocy, gdy nie podano zużycia gazu | w `plan-0.3.md` |
| Później | W20 | I23.6: liczby z analiz trzymane rok w podsumowaniach dziennych, razem z doradcą (pierwsza część, I23.5, weszła w 0.2.5) | w `plan-0.3.md` |
| Później | — | Doradca: podpowiedzi ze zmierzonym skutkiem, próg grzania z regresji, czas nagrzewania po obniżeniu | w `plan-0.3.md` |
| Później | — | Starty palnika i gaz porównywane tydzień po tygodniu w ciągu roku (z W63) | w planie W63 |
| Później | — | Nauka po stronie wody (najpierw przesunięcie krzywej, potem jej nachylenie), potem prognoza dla wolnych obiegów | w `plan-0.3.md` |
| Później | W21 | Jeden sygnał „ta strefa dostaje teraz ciepło” dla każdego algorytmu strefy, najpierw omówiony z autorami VT i SmartPI (część pierwsza, ostrzeżenie o czujniku zewnętrznym, jest gotowa) | w `plan-0.3.md` |
| Później | — | Bez trybu monitorowania dla całej wtyczki: wyłączenie albo same podpowiedzi osobno dla każdej funkcji automatycznej | w `plan-0.3.md` |
| Później | B0 | Stanowisko porównujące wersje sterowania na symulatorze, pewnie we własnym repozytorium; nic nie zbudowano; czeka na decyzje właściciela (B0); niczego nie wstrzymuje | [`plan-b0-bench.md`](../../en/development/plans/plan-b0-bench.md) |
| Później | — | Inne przełączniki (encja zaworu jako włącznik grzania, polecenia przekaźnika poza włącznikiem), jeśli ktoś poprosi | w `plan-0.3.md` |
| Później | — | Relacje między pokojami jako osobna wtyczka, mniejsza niż Smart Boiler (z `plan-i16-long-burn.md`) | w `plan-0.3.md` |
| Później, odłożone | T1, T12 | Szablony urządzeń: ankieta testerów (T1) czeka, aż będą testerzy; pełny J4 (T12) czeka, aż uruchomi go właściciel | w `plan-t-device-templates-2.md` |
| Później, odłożone | M4 | Ostatni krok narzędzi dla asystentów AI; odłożony w całości | w `plan-m-mcp.md` |
| Później, odłożone | — | Ładowanie i sterowanie c.w.u.; wraca, jeśli poproszą testerzy | w `plan-0.3.md` |
| Później, odłożone | — | Zgłoszenia do autora SmartPI (°F) i do autora VT (stan bezpieczny) | w `plan-0.3.md` |
| Później, odłożone | — | Wbudowana obsługa kolejnych urządzeń | w `plan-0.3.md` |
| Później, odłożone | — | `DASHBOARD_VERSIONS` poszerzone, gdy VTherm Dashboard przejdzie do VT | w `plan-0.3.md` |

## Zrobione

Od najnowszego wydania; to, co ma „Następne wydanie”, jest zbudowane i wejdzie w nie. To, co weszło
w wydanie wstępne, weszło też w każde wydanie po nim.

| Wydanie | Kod | Co | Plan |
|---|---|---|---|
| Następne wydanie | — | Smart Boiler dostosowany do Zone Boiler Demand: tam, gdzie ona decyduje, kafelek w Przeglądzie pokazuje jej odpowiedź, powód i to, o co proszą jej strefy, w miejsce progów VT, a wiersz u góry Przeglądu i „Kocioł teraz” ją nazywają; to samo w narzędziu stanu asystentów AI i w diagnostyce; tylko pokazane, sterowanie tego nie czyta | w `plan-0.3.md` |
| Następne wydanie | W61 | Część pierwsza: kocioł rusza tylko przy dość otwartych zaworach — najmniejsza suma otwarć, jeden próg startu i niższy próg stopu; blokada, gdy nie da się odczytać zaworu, z alarmem i sposobem wyjścia z niej; czujnik „Grzanie wstrzymane”; Smart Boiler jako decydent Versatile Thermostat; pokój woła według reguły VT 14 (W59 dla pokoi, których zawory reguluje VT); własna droga wody obiegu; alarm braku przepływu po 3 minutach palenia albo 5 minut po zgaśnięciu płomienia, gdy pompa nadal tłoczy na zamknięte zawory; jedno ustawienie, „tylko alarm” (na początku) albo „wstrzymaj grzanie i alarm” (właściciel, 2027-01-01); widoczne na stronie, w dzienniku, w narzędziach asystentów i w diagnostyce; wstrzymywanie jest domyślnie wyłączone. Wstrzymywanie działa tylko z Versatile Thermostat 14; ze sprawdzoną wersją 13 nie jest oferowane, a alarm działa sam | [`plan-w61-enough-flow.md`](../../en/development/plans/plan-w61-enough-flow.md) |
| Następne wydanie | W66 | Pokój za mały na samodzielne grzanie: pokoje oznaczone w ustawieniach liczą się w limicie otwartych zaworów najwyżej tyle, ile pozostałe, więc ciepło rusza dla nich tylko razem z innymi; blisko zamarzania decyduje przełącznik z W67; widoczne na stronie, w dzienniku, w narzędziach asystentów i w diagnostyce. Na początku żaden pokój nie jest oznaczony. Tak jak limit, oferowane tylko z Versatile Thermostat 14. Razem z tym rada w przewodniku, jak Versatile Thermostat ma wołać. Na testowym Home Assistancie sprawdzi to VG1 z W61 (do zrobienia, wyżej) | [`plan-w66-small-rooms.md`](../../en/development/plans/plan-w66-small-rooms.md) |
| Następne wydanie | W67 | Limity blisko zamarzania: przełącznik przy każdym pokoju, na początku włączony, w osobnej zakładce ustawień. Gdy taki pokój prosi o ciepło i ma poniżej 7 °C, aż będzie miał 9 °C, limit otwartych zaworów i oznaczenie „za mały na samodzielne grzanie” nie wstrzymują kotła; wołać nadal musi Versatile Thermostat, a przy wszystkich zaworach zamkniętych nic nie rusza. Pokój stale zimny, np. garaż, odznacza się. Nie ma już powiadomienia o długim czekaniu oznaczonego pokoju. Tak jak limit, oferowane tylko z Versatile Thermostat 14 | [`plan-w67-limits-near-freezing.md`](../../en/development/plans/plan-w67-limits-near-freezing.md) |
| Następne wydanie | W68 | Wtyczka mówi, czego nie mogła odczytać: plik diagnostyki wymienia odczyty, które zawiodły od startu Home Assistanta, według miejsc, bez żadnej nazwy z domu; odpowiedź narzędzia dla asystentów mówi, gdy nie udało się odczytać jej części (`incomplete`), więc puste pole nie uchodzi już za „nic”. Także dlaczego zawór nie został trzymany otwarty dla pompy kotła, w narzędziu stanu i w diagnostyce, oraz lista pokoi z nazwami pokoi obok. Przy okazji poprawione ustalenia z dwóch pierwszych przebiegów testów na Versatile Thermostat 14 oraz usterka restartu: w instalacji założonej od wersji 0.2.3 wtyczka najpierw oddawała kocioł, zamiast grzać dalej według ostatniego polecenia | [`plan-w68-failed-reads.md`](../../en/development/plans/plan-w68-failed-reads.md) |
| Następne wydanie | W9 | Ostatnie otwarte zawory trzymane otwarte, aż pompa kotła stanie: gdy Versatile Thermostat zamknąłby ostatni zawór, a palnik albo pompa jeszcze pracuje, Smart Boiler odkłada to zamknięcie i sam zamyka zawór minutę po zatrzymaniu pompy; alarm i naprawy, gdy zawór się nie zamknął; czujnik „Zawór trzymany otwarty”; widoczne na stronie, w dzienniku, w narzędziach asystentów i w diagnostyce; z wyboru, domyślnie wyłączone, nieoferowane obok obejścia. Napisane pod wersję wstępną Versatile Thermostat 14.0.0-beta1 (właściciel, 2027-01-01); ze sprawdzoną wersją 13 nie jest oferowane | w planie W61 |
| Następne wydanie | W4 | Najkrótsza przerwa kotła po grzaniu, 3 do 10 minut, stała liczba ustawiana przez użytkownika, domyślnie wyłączona (właściciel, 2026-12-28); liczona od kroku, który zatrzymuje grzanie, nigdy nie przerywa palenia; oferowana tam, gdzie VT pyta decydenta (VT 14). Najkrótszy czas pracy (W2) odpadł (właściciel, 2027-01-01) | w planie W61 |
| Następne wydanie | W59 | Jedna zasada w każdym domu: pokój woła, gdy VT mówi, że grzeje, niezależnie od typu termostatu i obiegu; w większości miejsc zrobiona z W32, w pozostałych z częścią pierwszą W61 | w `plan-0.3.md` |
| 0.3.3 | W64 | „Nie daje ciepła” także wtedy, gdy kocioł sam robi przerwę: Versatile Thermostat woła, palnik nie pali, a pompa stoi, żeby SmartPI 1.2.1 mógł to nadrobić; jeden przełącznik dla całego kotła, domyślnie wyłączony, i tylko tam, gdzie pompa kotła ma sygnał | [`plan-w64-boiler-pause.md`](../../en/development/plans/plan-w64-boiler-pause.md) |
| 0.3.3 | — | Podłogówka za zaworem mieszającym, który ustawia wtyczka, zaczyna krzywą od nachylenia 0,5, a zapisane już nachylenie zostaje; formularz ostrzega przed zbyt stromą własną krzywą podłogówki; jaśniejsze opisy ustawień obiegu | brak planu |
| 0.3.3 | — | To, co nie pozwala sterowaniu działać, podawane asystentom AI razem z powodem, dla którego alarmu nie da się ocenić, i pokazywane jako problem w Przeglądzie VTherm Dashboard; testy na SmartPI 1.2.1 | brak planu |
| 0.3.2 | W21 | Ostrzeżenie o milczącym czujniku zewnętrznym: alarm i zgłoszenie w Naprawach, gdy czujnika nie ma od połowy opóźnienia bezpieczeństwa VT, zanim VT ograniczy ogrzewanie pokoi, które potrzebują dużo ciepła, albo gdy VT już ograniczył pokój; strona i VTherm Dashboard podają czujnik i pokoje dotąd ograniczone; tylko informacja | [`plan-w21-vt-safety-warning.md`](../../en/development/plans/plan-w21-vt-safety-warning.md) |
| 0.3.2 | W29 | Interfejs kotła: jedna karta w Analizach, w Diagnostyce, z jego restartami, nieudanymi zapłonami i zanikami płomienia z ostatnich 24 godzin i 7 dni; formularz odrzuca czujnik, który nie może pokazać restartu; bez fałszywego alarmu o niestabilnym zapłonie po restarcie bramki; w instrukcji opis, jak polecić bramce OpenTherm pytać o nieudane zapłony, zaniki płomienia, prąd płomienia i kod diagnostyczny (wtyczka nic nie wysyła) | [`plan-w29-gateway-health.md`](../../en/development/plans/plan-w29-gateway-health.md) |
| 0.3.2 | W63 | Przebudowana zakładka „Analizy” na stronie: trzy podzakładki (praca palnika, energia, diagnostyka); starty palnika jako słupki dla każdego dnia i każdej godziny zamiast siatki godzin; sygnatura energetyczna z wynikiem na początku i pusta karta, która mówi, czego brakuje; dni z innym źródłem gazu pominięte. Nic nie zmienia w sterowaniu | [`plan-w63-analyses-tab.md`](../../en/development/plans/plan-w63-analyses-tab.md) |
| 0.3.2 | W58 | Reszta: spokojniejszy zawór mieszający tam, gdzie wtyczka ustawia jego pozycję. Gdy grzeje się ciepła woda użytkowa, zawór tylko się przymyka, do pozycji dla gorętszej wody; po 22 minutach może się znów otwierać, ale do granicy; po ciepłej wodzie przez 10 minut otwiera się szybciej; a woda cieplejsza od celu o ponad 3 K przymyka go proporcjonalnie. Pułap przy wciąż za zimnym kotle, czekanie na gorącą wodę, pole czujnika powrotu i uczenie się pozycji wypróbowano i pominięto | [`plan-w58-calm-valve.md`](../../en/development/plans/plan-w58-calm-valve.md) |
| 0.3.1 | W62 | Ostrzeżenie o małym przepływie czyta własne otwarcie każdego zaworu i stan każdego przekaźnika, więc nie ostrzega już przy zaworze przytrzymanym w otwarciu ani nie milczy przy zamkniętym; pokój na przekaźniku ani zawór, którego przez chwilę nie da się odczytać, już go nie wyłącza; pojawia się po 5 minutach zamiast 15 | w `plan-0.3.md` |
| 0.3.0 | — | „Napraw problem” pyta o wodę dla podłogówki w krótkich oknach, z krokiem potwierdzenia; o dawny limit powyżej 55 °C pyta raz; każde pole da się zapisać na stronie ustawień; „Kocioł teraz” w VTherm Dashboard pokazuje wysłaną nastawę; bez sprawdzania pokojów, które same nie uruchomią kotła, gdy skonfigurowano Zone Boiler Demand; testy na VT 13.0.2 | brak planu |
| 0.3.0 | W32 | Woda dopasowana do odbiorników, które wołają, w każdym układzie: kocioł daje wodę najcieplejszego obiegu, który woła; kilka obiegów zasilanych prosto z kotła; zapas przed mieszaczem; obieg mieszany przez kocioł; jedna próba, gdy kocioł trzyma własną najniższą wodę; „Przywróć sterowanie” | [`plan-w32-water-by-callers.md`](../../en/development/plans/plan-w32-water-by-callers.md) |
| 0.3.0 | W34 | Zmierzone wartości budynku: straty ciepła pokazane już od 3 dni grzania, z dokładnością i postępem, a obok progu grzania równie wcześnie to, na co wskazują dni; kasowanie, które można cofnąć, które mówi, ile kosztuje, i trafia do dziennika; tylko do pokazania, nic dla sterowania | [`plan-w34-measured-values.md`](../../en/development/plans/plan-w34-measured-values.md) |
| 0.3.0 | W53 | Minimalna temperatura zasilania na łagodną pogodę oceniana według przedziałów prawdziwej temperatury wody z kotła, z kilku tygodni; dotąd przy włączonym sterowaniu nigdy nie miała wartości; jej szacunek z mocy kotła liczony od tej samej granicy co w diagnozie | w planie W34 |
| 0.3.0 | W54 | Palenia, których minimalna temperatura zasilania nie potrafi ocenić: palenie trwające 10 minut lub dłużej liczy się jako długie, cokolwiek je zakończyło; werdykt trzyma się, czymkolwiek były palenia nierozstrzygnięte; „Nie da się ocenić”, gdy nie | [`plan-w54-undecided-burns.md`](../../en/development/plans/plan-w54-undecided-burns.md) |
| 0.3.0 | W55 | Woda z kotła rośnie od razu, gdy obok grzejącego obiegu zawoła cieplejszy: do 2 K poniżej jego potrzeby, reszta rampą; spadek zachowuje podtrzymanie, a potem idzie według nowego ustawienia „Rampa krzywej podłogówki” (puste: jak rampa) | [`plan-w55-water-rise.md`](../../en/development/plans/plan-w55-water-rise.md) |
| 0.3.0 | W58 | Część pierwsza: woda z kotła rośnie od razu także obok zaworu mieszającego, któremu wtyczka ustawia pozycję; przy skoku o 3 K lub więcej zawór w tym samym kroku przymyka się do wyliczonej pozycji na 2 minuty grzania, potem się otwiera, a przez godzinę podczas grzania ciepłej wody tylko się przymyka. Gdzie zawór nie może nadążyć, zostaje rampa | w planie W55 |
| 0.3.0 | W60 | Zamknięcie zaworu mieszającego dla bezpieczeństwa zawsze wychodzi, cokolwiek wysłano ostatnio, i jest ponawiane co minutę, dopóki trwa (zawory sterowane położeniem); przy utraconym czujniku i zaworze, który ostatnio podał otwarcie, woda z kotła jest po 3 minutach trzymana na najwyższej temperaturze obiegu | w `plan-0.3.md` |
| 0.3.0 | W57 | Krzywa grzewcza jako własny widżet na Overview VTherm Dashboard, po Kocioł teraz: tylko pokazuje i tylko tam, gdzie sterowanie ustawia wodę; zmienia się tylko strona | [`plan-w57-dashboard-curve.md`](../../en/development/plans/plan-w57-dashboard-curve.md) |
| 0.2.8 | — | Testy na VT 13.0.0 i SmartPI 1.2.0, strona zbudowana z SDK VTherm Dashboard 0.5.2 i testowana w panelu 0.5.2; Home Assistant 2026.11.0 lub nowszy; próg mocy VT czytany w poradach i analizach tak, jak czyta go działający VT (wartość dziesiętna w kW zachowuje ułamek od VT 13); panel 0.5 jest dla VT 13 | brak planu |
| 0.2.8 | W38 | Wykres modulacji palnika na dole „Ostatnich 24 h” w VTherm Dashboard, gdy wybrano sygnał modulacji; podąża za wybraną lub odtwarzaną chwilą; tylko strona | [`plan-w38-dashboard-modulation.md`](../../en/development/plans/plan-w38-dashboard-modulation.md) |
| 0.2.8 | W46 | Gdy „wyłącz” z VT jest przytrzymane, Stan sterowania podaje dla przytrzymania własny powód, `vt_off_held`, zamiast „kocioł centralny VT prosi o ciepło”; to, co trafia do kotła, się nie zmienia. Nowy scenariusz J4, V11, sprawdza powód i odczyty, z których korzysta rysunek, w trzech stanach | [`plan-w46-vt-off-hold-reason.md`](../../en/development/plans/plan-w46-vt-off-hold-reason.md) |
| 0.2.8 | W43 | Przestarzałe komentarze w kodzie poprawione, a dane z domu autora usunięte z kodu i z zakresu; tylko komentarze. Najdłuższe czekanie po zamknięciu okna w pokoju z ogrzewaniem podłogowym zostaje 6 h, teraz z publicznym uzasadnieniem | w `plan-0.3.md` |
| 0.2.8 | W44 | Polska etykieta porównania dzień do dnia na stronie: „Zużycie wobec wczoraj”, jak mówi czujnik wtyczki, oraz dwa miejsca w polskim przewodniku, które za nią idą | w `plan-0.3.md` |
| 0.2.8 | W45 | „Kocioł teraz”, gdy pokoje przestają wołać: płynąca woda jest rysowana tylko do ostatniego obiegu, do którego wpływa, kocioł mówi **pali · żaden pokój nie woła** albo **stoi · pompa pracuje**, a jego wiersz stanu mówi, dlaczego stoi, choć pokoje wołają; tylko strona. Usterka, którą właściciel zobaczył na stronie | [`plan-w45-boiler-now-no-call.md`](../../en/development/plans/plan-w45-boiler-now-no-call.md) |
| 0.2.8 | W41 | Regulator zaworu mieszającego, którego najniższa wartość leży powyżej maksimum obiegu: woda z kotła jest od razu trzymana na maksimum obiegu, gdy woda zmieszana jest za gorąca albo gdy jej czujnik zniknął, a regulator chce więcej; zgłoszenie naprawy wskazuje regulator | [`plan-w41-mixing-range.md`](../../en/development/plans/plan-w41-mixing-range.md) |
| 0.2.8 | W42 | Zawór mieszający, którego wtyczka już nie prowadzi, gdy nie udało się go oddać: zgłoszenie naprawy wskazuje encję i to, co ustawić ręcznie, trwa, dopóki użytkownik go nie potwierdzi, i wraca po restarcie tylko tam, gdzie zginęło; zmiana nazwy encji jest śledzona w ustawieniach | [`plan-w42-mixing-hand-back.md`](../../en/development/plans/plan-w42-mixing-hand-back.md) |
| 0.2.8 | W40 | Czujnik zewnętrzny uznany za zacięty albo za ciepły nie wraca do krzywej grzewczej, dopóki coś nie pokaże, że znów jest dobry, także po utracie encji pogody i po restarcie; średnia z ostatniej doby, która go zastępuje, pochodzi wtedy tylko z encji pogody | [`plan-w40-outdoor-day-mean.md`](../../en/development/plans/plan-w40-outdoor-day-mean.md) |
| — | W47 | Scenariusze J4 V6 i R19 czekają na nowe opóźnienia włączenia z VT (L69), do 12 minut; przewodnik użytkownika mówi, jak liczy się podtrzymanie przez opóźnienie VT. Wtyczka się nie zmienia. Oba scenariusze przeszły na testowym Home Assistancie z VT 13.0.0 2026-12-22 | [`plan-w47-delay-hold-call-end.md`](../../en/development/plans/plan-w47-delay-hold-call-end.md) |
| — | W39 | Testowy Home Assistant jest wdrażany, a J4 uruchamiane, z kodu na GitHubie, nigdy z kopii lokalnej: wdrożenie bierze `qas` z GitHuba i najpierw sprawdza VT i SmartPI, a program J4 sprawdza wdrożony commit. Wszystkie osiem instancji testowych wdrożono tak 2026-12-22. Nic, co użytkownik instaluje, się nie zmienia | [`plan-w39-deploy-from-github.md`](../../en/development/plans/plan-w39-deploy-from-github.md) |
| — | W65 | Pełny zestaw testów na GitHubie czeka około sześciu minut zamiast dziesięciu i pół (szacunek, do zmierzenia na następnych dziesięciu przebiegach): testy Pythona idą na darmowych maszynach ARM GitHuba, cztery naraz zamiast dwóch; testy w przeglądarce idą w dwóch zadaniach obok siebie; zegar testów integracyjnych jest poprawiony, więc timer przypadający dokładnie na zatrzymany czas się uruchamia. Wczesne ostrzeżenia nadal raz w tygodniu puszczają każdy test na x64. Nic, co instalują użytkownicy, się nie zmienia | [`plan-w65-faster-tests.md`](../../en/development/plans/plan-w65-faster-tests.md) |
| — | W49 | Pull request do `qas`, który zmienia same dokumenty (Markdown w `docs/<język>/`, pliki README, `CONTRIBUTING.md`, `CLAUDE.md`, `devenv/README.md` i `CHANGELOG.md`), uruchamia tylko testy dokumentów, w około dwie minuty, zamiast pełnego zestawu, i tak samo push po jego scaleniu; nie zostawia znacznika, więc pull request z `qas` do `main` zaraz po takim scaleniu uruchamia pełny zestaw sam. Każdy inny plik w zmianie, inna gałąź docelowa albo usunięty lub przemianowany dokument uruchamia pełny zestaw. Nic, co użytkownik instaluje, się nie zmienia | [`plan-w49-documents-lane.md`](../../en/development/plans/plan-w49-documents-lane.md) |
| — | W52 | Testy pełnego zestawu są rozdane na sześć równych części zamiast czterech, co daje około ośmiu minut czekania zamiast dziesięciu; każda część zapisuje, ile testów zebrała i ile zachowała, a przebieg przechodzi tylko wtedy, gdy zapisy dają razem każdy test, raz; wczesne ostrzeżenia idą na tych samych częściach; przy rozliczeniu każdego zwykłego wydania liczba części jest oglądana na nowo. Nic, co użytkownik instaluje, się nie zmienia | [`plan-w52-six-parts.md`](../../en/development/plans/plan-w52-six-parts.md) |
| — | W48 | Testy, które pilnują całego repozytorium (każdego modułu, każdego dokumentu, tłumaczeń), idą w każdym zestawie lokalnym przed pull requestem, więc to, co wyłapują, widać przed pełnym przebiegiem na GitHubie, a nie w nim; lista jest wymieniona w `CLAUDE.md` i `CONTRIBUTING.md`. Nic na GitHubie i nic, co użytkownik instaluje, się nie zmienia | [`plan-w48-local-guards.md`](../../en/development/plans/plan-w48-local-guards.md) |
| — | DR | Druga korekta dokumentacji: zakres, dokument techniczny, środowisko testowe i literatura zgodne z kodem; części przewodnika użytkownika „Jak to działa” i „Alarmy i zgłoszenia w Naprawach” krótszymi zdaniami i akapitami, z testem, który to pilnuje; użytkownik niczego z tego nie instaluje | [`plan-dr-docs-second-correction.md`](../../en/development/plans/plan-dr-docs-second-correction.md) |
| — | DC | Dokumentacja zgodna z kodem i sama ze sobą: przewodnik, pliki README, dokument techniczny, zakres i kody odwołań poprawione; ta tablica i historia do 0.2.7; plany pod nowymi nazwami; testy, które pilnują dokumentów (odnośniki, bliźniacze nagłówki, mapy, wiersze tablicy, nazwy w przewodniku). Nic z tego użytkownik nie instaluje | [`plan-dc-docs-corrections.md`](../../en/development/plans/plan-dc-docs-corrections.md) |
| — | W37 | Testy na GitHubie idą raz na zmianę: osobna gałąź robocza dla każdej zmiany, jej pull request do `qas` uruchamia cały zestaw raz, a ten sam kod jest potwierdzany, nie testowany ponownie, w drodze do `main` i do wydania; gałęzi `dev` nie ma; wdrożenie na testowy Home Assistant zapisuje, co tam wgrało; lokalnie uruchamia się tylko to, czego dotyka zmiana. W użyciu od 2026-12-20; użytkownik nic z tego nie instaluje. Pomiar odłożony na tydzień po przełączeniu odczytano tego samego dnia: pełny przebieg to około 7 do 8 minut czekania, potwierdzenie poniżej 2 minut | [`plan-w37-ci-stages.md`](../../en/development/plans/plan-w37-ci-stages.md) |
| 0.2.7 | W33 | C.o. wyłączone powyżej temperatury zewnętrznej; domyślnie włączone przy 20 °C, z pasmem 1 K | [`plan-w33-outdoor-cutoff.md`](../../en/development/plans/plan-w33-outdoor-cutoff.md) |
| 0.2.7 | W36 | Wydanie z `main` bez zmiany plików: workflow wpisuje wersję z tagu do zipa; pierwszy raz w 0.2.7-rc.1 | [`plan-w36-release-from-main.md`](../../en/development/plans/plan-w36-release-from-main.md) |
| 0.2.7 | — | Dwa czujniki temperatury (próg grzania budynku, najniższa temperatura wody przy łagodnej pogodzie) podają °F tam, gdzie Home Assistant używa °F | bez własnego planu |
| 0.2.7 | — | Zmiany ustawień w dzienniku pokazane w jednostce Home Assistanta | bez własnego planu |
| 0.2.7 | — | Uwagi do rysunku kotła tam, gdzie nie wybrano sygnału pompy, i uwaga o **Pompa pracuje** dla kotła na przekaźniku | bez własnego planu |
| 0.2.6 | 0.2.6 | Plan 0.2.6 i 0.2.7: W35, W36 i W33 | [`plan-0.2.6.md`](../../en/development/plans/plan-0.2.6.md) |
| 0.2.6 | W35 | „Kocioł teraz”: płynąca woda rysowana, gdy pali się palnik, tam gdzie nie wybrano sygnału pompy | w `plan-0.2.6.md` |
| 0.2.5 | 0.2.5 | Poprawki przed 0.3: plan jego dziesięciu punktów | [`plan-0.2.5.md`](../../en/development/plans/plan-0.2.5.md) |
| 0.2.5 | W31 | „Kocioł teraz” pokazuje kocioł zgodnie z prawdą | [`plan-w31-boiler-now.md`](../../en/development/plans/plan-w31-boiler-now.md) |
| 0.2.5 | W30 | Krzywa grzania ze zwykłymi osiami | [`plan-w30-curve-axes.md`](../../en/development/plans/plan-w30-curve-axes.md) |
| 0.2.5 | X | Słowo „eksperymentalne” usunięte z tekstów i dokumentów | [`plan-x-experimental.md`](../../en/development/plans/plan-x-experimental.md) |
| 0.2.5 | I23.5 | Zapis ustawień bez oddawania kotła tam, gdzie polecenie samo wygasa | [`plan-i23-5-settings-save.md`](../../en/development/plans/plan-i23-5-settings-save.md) |
| 0.2.5 | W18 | Usunięty stary kod zwalniania limitu modulacji | [`plan-w18-modulation-cap.md`](../../en/development/plans/plan-w18-modulation-cap.md) |
| 0.2.5 | W19 | Dokumenty zgodne ze stanem | w `plan-0.2.5.md` |
| 0.2.5 | W22 | Każde wydanie z tytułem „Smart Boiler v<wersja>” | w `plan-0.3.md` |
| 0.2.5 | — | Przykładowe automatyzacje „Podgrzej ciepłą wodę teraz” w przewodniku użytkownika, dla OpenTherm Gateway, EMS-ESP i ESPHome OpenTherm | w `plan-0.2.5.md` |
| 0.2.5 | — | Testy na VT 12.1.1 i SmartPI 1.1.3; Home Assistant 2026.11.0 lub nowszy; przewodnik użytkownika o SmartPI 1.1 | w `plan-0.2.5.md` |
| 0.2.4 | — | Kod 0.2.3, bez zmian w działaniu wtyczki | brak planu |
| 0.2.3 | K7 | Pierwsze zwykłe wydanie; jego notatki opisują całą wtyczkę | w `plan-0.2.md` |
| 0.2.3-rc.1 | I31 | Przed kandydatem do wydania: poprawki zakładki Palnik, podsumowanie alarmów, I22.16 na słowo właściciela, F37, F38 | [`plan-i31-before-rc.md`](../../en/development/plans/plan-i31-before-rc.md) |
| 0.2.3-beta.8 | I26 | Przytrzymanie „wyłącz” z VT: nigdy start, jego długość z danych instalacji | [`plan-i26-off-hold.md`](../../en/development/plans/plan-i26-off-hold.md) |
| 0.2.3-beta.8 | I27 | Wykres na Przeglądzie czytelny na telefonie | [`plan-i27-overview-chart.md`](../../en/development/plans/plan-i27-overview-chart.md) |
| 0.2.3-beta.8 | I28 | Obieg za zaworem mieszającym, sterowany przez wtyczkę | [`plan-i28-mixing-control.md`](../../en/development/plans/plan-i28-mixing-control.md) |
| 0.2.3-beta.8 | I29 | Obieg mieszany pokazany w każdym widoku | [`plan-i29-mixing-views.md`](../../en/development/plans/plan-i29-mixing-views.md) |
| 0.2.3-beta.8 | I30 | Zasilanie i powrót każdego obiegu, pokazane | [`plan-i30-supply-return.md`](../../en/development/plans/plan-i30-supply-return.md) |
| 0.2.3-beta.7 | I22 | „Podgrzej ciepłą wodę teraz” jako prośba oraz poprawki strony po sprawdzeniu na produkcji (I22.16 weszło w 0.2.3-rc.1) | [`plan-i22-heat-now.md`](../../en/development/plans/plan-i22-heat-now.md) |
| 0.2.3-beta.7 | I23 | Grzanie podtrzymane w czasie opóźnienia włączenia VT (I23.5 weszło w 0.2.5; I23.6 jest w W20) | [`plan-i23-activation-delay.md`](../../en/development/plans/plan-i23-activation-delay.md) |
| 0.2.3-beta.7 | I24 | Trwałe zgłoszenia naprawy i „Ignoruj”, które działa | [`plan-i24-repair-issues.md`](../../en/development/plans/plan-i24-repair-issues.md) |
| 0.2.3-beta.7 | I25 | Nastawa ciepłej wody przywracana tak, że nie może się przesuwać | [`plan-i25-hot-water-setpoint.md`](../../en/development/plans/plan-i25-hot-water-setpoint.md) |
| 0.2.3-beta.6 | I19 | Błędne, brakujące i pomieszane dane, wszędzie | [`plan-i19-wrong-input.md`](../../en/development/plans/plan-i19-wrong-input.md) |
| 0.2.3-beta.6 | I20 | Co mówi monitor, po prawdziwych danych właściciela | [`plan-i20-monitor.md`](../../en/development/plans/plan-i20-monitor.md) |
| 0.2.3-beta.6 | I21 | Nowe wejścia SmartPI 1.0 a wtyczka | [`plan-i21-smartpi-inputs.md`](../../en/development/plans/plan-i21-smartpi-inputs.md) |
| 0.2.3-beta.6 | VD1–VD8 | Wtyczka w VTherm Dashboard | [`plan-vd-vtherm-dashboard.md`](../../en/development/plans/plan-vd-vtherm-dashboard.md) |
| 0.2.3-beta.6 | U1–U8 | Wygląd wtyczki w VTherm Dashboard i na stronie, z testami automatycznymi | [`plan-u-dashboard-ui.md`](../../en/development/plans/plan-u-dashboard-ui.md) |
| 0.2.3-beta.6 | B1–B4 | „Kocioł teraz” z rysunkiem instalacji, w VTherm Dashboard | [`plan-b-dashboard-boiler-now.md`](../../en/development/plans/plan-b-dashboard-boiler-now.md) |
| 0.2.3-beta.6 | M1–M3 | Dane kotła dla asystentów AI, tylko do odczytu (M4 odłożony) | [`plan-m-mcp.md`](../../en/development/plans/plan-m-mcp.md) |
| 0.2.3-beta.5 | I18 | Zakresy czasu na zakładce Palnik i na Przeglądzie | [`plan-i18-time-ranges.md`](../../en/development/plans/plan-i18-time-ranges.md) |
| 0.2.3-beta.5 | T2–T11 | Szablony urządzeń: jeden plik na urządzenie (T2 weszło w 0.2.3-beta.4; T1 i T12 odłożone) | [`plan-t-device-templates-2.md`](../../en/development/plans/plan-t-device-templates-2.md) |
| 0.2.3-beta.4 | I15 | Ustawienia i strona po tym, jak właściciel obejrzał betę | [`plan-i15-settings-and-page.md`](../../en/development/plans/plan-i15-settings-and-page.md) |
| 0.2.3-beta.4 | I16 | Dlaczego kocioł to zrobił: poprawione długie palenie, jego dowody, starty, strefy, które nie mogą wezwać kotła | [`plan-i16-long-burn.md`](../../en/development/plans/plan-i16-long-burn.md) |
| 0.2.3-beta.4 | I17 | Poprawki po pełnym J4 na `qas` 9924a54 | [`plan-i17-after-j4.md`](../../en/development/plans/plan-i17-after-j4.md) |
| 0.2.3-beta.3 | I14 | Poprawki po pierwszej konfiguracji przez właściciela (pierwsza część weszła w 0.2.3-beta.2) | [`plan-i14-first-configuration.md`](../../en/development/plans/plan-i14-first-configuration.md) |
| 0.2.3-beta.1 | I13 | Poprawki z literatury | [`plan-i13-literature.md`](../../en/development/plans/plan-i13-literature.md) |
| 0.2.3-beta.1 | I12 | Dane przez `vtherm_api`; o grzaniu decyduje kocioł centralny VT | [`plan-i12-vtherm-api.md`](../../en/development/plans/plan-i12-vtherm-api.md) |
| 0.2.3-beta.1 | I11 | Sterowanie włączane i wyłączane tylko w ustawieniach wtyczki | [`plan-i11-control-switch.md`](../../en/development/plans/plan-i11-control-switch.md) |
| 0.2.3-beta.1 | I10 | Strona Smart Boiler w menu bocznym i jej karty | [`plan-i10-boiler-page.md`](../../en/development/plans/plan-i10-boiler-page.md) |
| 0.2.3-beta.1 | I9 | Dane o wodzie dla algorytmów stref; usunięte z powrotem przez I12 | [`plan-i9-water-data.md`](../../en/development/plans/plan-i9-water-data.md) |
| 0.2.3-beta.1 | I8 | Wtyczka kotła, jeden formularz na pozycję menu | [`plan-i8-boiler-forms.md`](../../en/development/plans/plan-i8-boiler-forms.md) |
| 0.2.3-beta.1 | I7 | Menu sekcji, zapisywane raz | [`plan-i7-settings-menu.md`](../../en/development/plans/plan-i7-settings-menu.md) |
| 0.2.3-beta.1 | G11 | Komfort, pokój krzywej, długie palenia i otwarte okna | [`plan-g11-comfort.md`](../../en/development/plans/plan-g11-comfort.md) |
| 0.2.3-beta.1 | I6 | Konfiguracja zaczyna się od tego, jak podłączony jest kocioł | [`plan-i6-connection-setup.md`](../../en/development/plans/plan-i6-connection-setup.md) |
| 0.2.3-beta.1 | 0.2.3 | Poprawki po przeglądzie z 2026-10-04 (nazwa planu, nie wydanie 0.2.3) | [`plan-0.2.3.md`](../../en/development/plans/plan-0.2.3.md) |
| 0.2.3-beta.1 | 0.2.2 | Szczegóły kroków planu 0.2.2 | [`plan-0.2.2-details.md`](../../en/development/plans/plan-0.2.2-details.md) |
| 0.2.3-beta.1 | 0.2.2 | Poprawki po przeglądzie z 2026-09-26 | [`plan-0.2.2.md`](../../en/development/plans/plan-0.2.2.md) |
| 0.2.3-beta.1 | 0.2.1 | Poprawki po przeglądzie z 2026-09-24 i model sterowania użytkownika | [`plan-0.2.1.md`](../../en/development/plans/plan-0.2.1.md) |
| 0.2.3-beta.1 | 0.2 | Podstawa sterowania i pierwsze wydanie; jego kroki wydania K5 do K7 nie mają ✅ w planie, a 0.2.3, pierwsze wydanie, dla którego były, już wyszło | [`plan-0.2.md`](../../en/development/plans/plan-0.2.md) |
| 0.2.3-beta.1 | 0.1 | Monitor, tylko odczyt; zbudowany 2026-09-24, opublikowany z 0.2 | [`plan-0.1.md`](../../en/development/plans/plan-0.1.md) |
| Niewydane | T | Szablony urządzeń, pierwszy plan; zastąpiony planem T2–T11 | [`plan-t-device-templates.md`](../../en/development/plans/plan-t-device-templates.md) |
| Niewydane | W1, W3 | Wezwanie ciepła i jego histereza; przeniesione do osobnej wtyczki, VTherm Fine-Grained Demand | w `plan-0.3.md` |
| Niewydane | W6 | „Nie daje ciepła” trzymane kilka minut po przyjściu ciepła; SmartPI 1.1 robi to sam; porzucone | w `plan-0.3.md` |
| Niewydane | W51 | Testy, które nie używają ani Home Assistanta, ani wtyczki, idą w pełnym zestawie raz, a nie raz na każdej wersji Home Assistanta; zaplanowane i niezbudowane (właściciel, 2026-12-30): na szybszych maszynach z W65 oszczędziłoby około 20 do 25 sekund (szacunek), przenosi 14 plików testów, a te testy szłyby wtedy tylko na jednej wersji Home Assistanta | [`plan-w51-tests-without-home-assistant.md`](../../en/development/plans/plan-w51-tests-without-home-assistant.md) |
| Niewydane | W50 | Wczesne ostrzeżenie, które przeszło, nieuruchamiane od nowa przy każdym scaleniu, dopóki wydania są te same; przeanalizowane i niezbudowane (właściciel, 2026-12-22): oszczędzałoby tylko czas maszyn GitHuba, na który nikt nie czeka; wraca, jeśli zadanie pull requesta poczeka na maszynę ponad 60 s | [`plan-w50-early-warning-once.md`](../../en/development/plans/plan-w50-early-warning-once.md) |

Zakres: `docs/pl/specification/scope.md`. Własna ocena autora dotycząca jego instalacji:
`home-assessment.md` (prywatna) — nigdy źródło wartości dla kodu, ustawień domyślnych, testów ani
dokumentacji.

## Podejście — jedno jądro, trzy źródła danych

Czysta logika w `core/` pracuje na jednym formacie szeregów czasowych (płomień, zasilanie, powrót,
modulacja, c.w.u., pogoda, migawki prognozy, obiegi, strefy). Ten sam kod dostaje dane z:

1. wyeksportowanej historii — odtwarzanie w testach,
2. symulatora — testowanie praw sterowania,
3. żywego HA — przez warstwę integracji.

Ocena, monitor i sterowanie to jedna baza kodu, a nie trzy projekty. Model obiegów
(kocioł → obiegi → strefy) jest częścią jądra od 0.1; w 0.2 jedna krzywa obsługuje jeden zapisywany
obieg, obieg za zaworem mieszającym prowadzonym przez wtyczkę ma od I28 własny cel, a
W32 daje obiegom zasilanym prosto i jednemu obiegowi mieszanemu przez kocioł (ESPHome, EMS-ESP)
własną wodę; to, co W32 odrzuca, zostaje w CH2 (`docs/pl/specification/scope.md` §5).

## Ścieżki

| Ścieżka | Zawartość | Działa na |
|---|---|---|
| A. Jądro | wykrywanie cykli palenia, metryki (starty, palenia, kondensacja, gaz, stopniodni), wykrywanie c.w.u., model obiegów, model parametrów ze źródłem i pewnością, oszacowanie budynku, prawa sterowania i nauki | Python 3.14 |
| B. Dane | wspólny format, importer historii, magazyn migawek prognozy, werdykt oceny z danych na żywo i wyeksportowanych | Python 3.14 |
| C. Symulator | kocioł (minimalna moc, histereza, objętość wody), dom jako jedna masa, jedna niemieszana pętla (`sim/custom_components/boiler_sim/profiles.py`), strefy; ogólne profile dla klasy kotła; obiegi mieszane i sterowane osobno od 0.3 | Python 3.14 |
| D. Integracja z HA | własny szkielet (`vtherm_hysteresis` jako wzór), config flow z poziomami prosty/zaawansowany, encje, tłumaczenia, rejestracja w `vtherm_api`, transport przez encje (odczyt; zapis od 0.2), wbudowana obsługa OTGW | środowisko testowe |
| E. Wydanie | dokumentacja, licencja, HACS (od Home Assistanta 2026.11 Marketplace), zgłoszenie na listę wtyczek VT | — |

## Środowisko testowe

Trzy warstwy:

1. Testy `core/` — zwykły pytest, bez Home Assistanta.
2. Testy integracji — `pytest-homeassistant` (Home Assistant 2026.11.3), a na najstarszej
   obsługiwanej wersji `pytest-homeassistant` 2026.11.0 (`pytest-homeassistant-custom-component`,
   2026.10.4, do 2026-12-15): Home Assistant działa wewnątrz procesu testowego; bez instancji, bez
   sieci.
3. Testowy HA — dedykowany LXC w Proxmox z oficjalnym kontenerem Home Assistanta w przypiętej
   wersji, przygotowany przez użytkownika (`devenv/`). Wtyczka, VT i SmartPI pochodzą z tego
   projektu; kocioł, pokoje i pogoda pochodzą z naszego własnego symulatora fizyki, komponentu
   tylko do testów (`sim/custom_components/boiler_sim`), z prawdziwymi termostatami VT sterującymi
   zaworami jego stref. Testowy LXC nie sięga do żadnego urządzenia w sieci domowej — w tym do
   produkcyjnego HA, jego brokera MQTT i prawdziwej bramki: blokuje to zapora sieciowa (firewall)
   na hoście Proxmox, niedostępna z wnętrza LXC (2026-10-08). Claude łączy się tylko z tą
   instancją (`CLAUDE.md`).

Sterowanie jest testowane tylko na symulatorze: scenariusze akceptacyjne działają najpierw w jednym
procesie, potem w testowym HA. Szczegóły: `docs/en/development/plans/plan-0.2.md`, faza J.

Testy działają na najnowszych wydanych wersjach VT, SmartPI i `vtherm_api` (reguła właściciela,
2026-12-07): dziś VT 13.0.2, SmartPI 1.2.1 i `vtherm_api` 0.15.0 (SmartPI 1.2.0 do 2026-12-30, VT 13.0.1 do 2026-12-25, 13.0.0 i
`vtherm_api` 0.14.1 do 2026-12-24, VT 12.1.1 i SmartPI 1.1.3 do 2026-12-22,
VT 12.0.0 i SmartPI 1.0.2 do 2026-12-15). CI pobiera VT i SmartPI na
serwerach GitHub po commitach ich wydań, więc testy z prawdziwym VT działają przy każdej zmianie
(`docs/en/development/plans/plan-0.2.2.md`, decyzja 14). Wczesne ostrzeżenia sprawdzają najnowsze
wydania: gdy któreś nie przejdzie na nowym wydaniu, wersje przechodzą na nie razem z testami, które
nowe wydanie zmienia. Te same wersje trafiają na testowy HA: wdrożenie sprawdza, że VT i SmartPI to
przypięcia z testów, i zatrzymuje się, gdy wyszło nowsze wydanie, by zdecydował właściciel
(`docs/pl/testing/test-environment.md`, §3).

Testy idą etapami. Na gałęzi roboczej żaden test nie rusza, zanim otworzy się jej pull request;
do tego czasu testy uruchamia się ręcznie, tam gdzie sięga zmiana. Pull request do `qas`
uruchamia pełny zestaw raz, na drzewie, które ma być scalone. Pull request z `qas` do `main`
potwierdza ten kod zamiast testować go jeszcze raz, gdy kod i jego pakiety są te same. Pull
request do `qas`, który zmienia same dokumenty, uruchamia tylko testy dokumentów, w około dwie
minuty, i nie zostawia znacznika, więc pull request do `main` zaraz po nim uruchamia pełny zestaw
sam (`CONTRIBUTING.md`, „Checks”). Testowy
HA bierze najnowszy `qas` z GitHuba, nigdy lokalną kopię, na słowo właściciela. Inną gałąź tylko
wtedy, gdy właściciel ją wskaże (`--owner-branch`).

Każde miejsce, którym dane wchodzą do wtyczki, ma testy negatywne (właściciel, 2026-12-05/06;
`docs/en/development/plans/plan-i19-wrong-input.md`). Te miejsca to pliki urządzeń, formularze,
zapisane ustawienia i magazyny danych, odczyty encji i wiadomości MQTT, dane VT, usługi oraz strona
i jej polecenia. Każde ma testy dla danych błędnych (typ, zakres, jednostka, NaN), brakujących
(nieobecne, niedostępne, puste, nieaktualne) i pomieszanych (zamienione, zdublowane, sprzeczne). Gdy
w grę wchodzi sterowanie, test sprawdza wynik przy kotle: nic złego nie jest zapisane, przychodzi
blokada albo oddanie kotła, gdy trzeba, komunikat jest jasny, nic się nie wysypuje.

Strona Smart Boiler i części wtyczki w VTherm Dashboard mają własne testy, w `frontend/`
(`docs/en/development/plans/plan-u-dashboard-ui.md`, „The automated tests”):

- testy jednostkowe (`npm test`, vitest), wśród nich każda część, którą pokazuje panel, osadzona
  tak, jak osadza ją panel 0.5.2, ze wszystkim, co przekazuje (T1);
- testy w przeglądarce (`npm run e2e`, Playwright, Chromium bez okna): widoki strony Smart Boiler
  (T3) i wtyczka w prawdziwym VTherm Dashboard 0.5.2 — jego wydanym frontendzie, pobranym przez
  `scripts/bootstrap_dashboard.sh` i sprawdzonym jego SHA-256 — z zastępczym Home Assistantem,
  którego dane pochodzą z własnych poleceń wtyczki (T2). Każdy widok przy 1280 i 390 px: nic, czego
  panel nie umie pokazać, żadnego błędu, sprawdzenie układu (karty w wierszu równej wysokości, nic
  szerszego niż jego karta, żaden tekst ucięty, marginesy, rozmiar schematu), zrzut ekranu;
- na testowym HA te same widoki w prawdziwym panelu, pokazane właścicielowi (T4), dla każdej
  wersji, która dotyka panelu.

## Wydania

Jeden wiersz na każdą opublikowaną wersję. 0.1 i 0.2 nie wyszły osobno: wyszły razem jako
0.2.3-beta.1. 0.2.3 i wcześniejsze wydania wstępne zostały później usunięte ze strony wydań na
GitHubie; ich notatki zostają w [`CHANGELOG.md`](../../../CHANGELOG.md). Wydania wychodzą wcześnie
i małymi krokami: każde wydanie zbiera dane dla następnego.

| Wydanie | Data | Co przyniosło |
|---|---|---|
| 0.2.3-beta.1 | 2026-11-29 | Pierwsza publiczna wersja: monitor (0.1) i podstawa sterowania (0.2); sterowanie wyłączone, dopóki administrator go nie włączy |
| 0.2.3-beta.2 | 2026-11-30 | Poprawki po pierwszej konfiguracji: bezpieczeństwo, konfiguracja, pamięć wtyczki, monitor, strona |
| 0.2.3-beta.3 | 2026-11-30 | Krzywa grzania ustawiana tak jak u producentów kotłów, ciepła woda tak, jak robi to kocioł, wartości oparte na opublikowanych źródłach |
| 0.2.3-beta.4 | 2026-12-04 | Prostsze ustawienia i strona, diagnoza kotła, dlaczego kocioł to zrobił, poprawki po pełnym J4 |
| 0.2.3-beta.5 | 2026-12-06 | Jeden plik na urządzenie; zakresy czasu na stronie; strona w menu bocznym jako ustawienie |
| 0.2.3-beta.6 | 2026-12-08 | Wtyczka w VTherm Dashboard, dane dla asystentów AI, błędne dane wyłapywane wszędzie, wejścia SmartPI 1.0 |
| 0.2.3-beta.7 | 2026-12-09 | „Podgrzej ciepłą wodę teraz” jako prośba, trwałe zgłoszenia naprawy, grzanie podtrzymane w czasie opóźnienia VT |
| 0.2.3-beta.8 | 2026-12-11 | Obieg za zaworem mieszającym prowadzony przez wtyczkę, zasilanie i powrót każdego obiegu, poprawione przytrzymanie „wyłącz” z VT |
| 0.2.3-rc.1 | 2026-12-12 | Kandydat do wydania: kod przeznaczony na 0.2.3, który miał przez tydzień działać na prawdziwym kotle |
| 0.2.3 | 2026-12-14 | Pierwsze zwykłe wydanie wtyczki |
| 0.2.4 | 2026-12-14 | Kod 0.2.3, bez zmian w działaniu wtyczki |
| 0.2.5 | 2026-12-16 | Poprawki przed 0.3: „Kocioł teraz” zgodny z prawdą, zwykłe osie krzywej, bez oddawania kotła przy zapisie ustawień, Home Assistant 2026.11.0 |
| 0.2.6 | 2026-12-16 | „Kocioł teraz”: płynąca woda rysowana, gdy pali się palnik |
| 0.2.7-rc.1 | 2026-12-17 | Wydanie wstępne, pierwsze zrobione nowym sposobem: z `main` bez zmiany plików, zip ma w sobie wersję (W36) |
| 0.2.7 | 2026-12-19 | C.o. wyłączone powyżej temperatury zewnętrznej; zip każdego wydania ma w sobie jego wersję |
| 0.2.8-rc.1 | 2026-12-23 | Wydanie wstępne 0.2.8, z tego samego commita |
| 0.2.8 | 2026-12-23 | Poprawione usterki: pominięty czujnik zewnętrzny zostaje pominięty, granica wody przy zaworze mieszającym i zgłoszenie o nieudanym oddaniu zaworu, „Kocioł teraz”, gdy pokoje przestają wołać; modulacja palnika w VTherm Dashboard; testy na VT 13 i SmartPI 1.2 |
| 0.3.0-rc.1 do rc.4 | 2026-12-26 i 27 | Wydania wstępne 0.3.0, każde z całą zawartością poprzedniego |
| 0.3.0 | 2026-12-27 | Woda z kotła dopasowana do obiegów, które wołają, każdy obieg z własną wodą; straty ciepła i próg grzania pokazywane wcześnie; zawór mieszający zawsze dostaje polecenie zamknięcia, gdy jego woda jest za gorąca; krzywa grzewcza w VTherm Dashboard |
| 0.3.1 | 2026-12-28 | Ostrzeżenie o małym przepływie czyta zawory i przekaźniki takie, jakie są, i pojawia się po 5 minutach zamiast 15 |
| 0.3.2-beta.1 | 2026-12-29 | Wydanie wstępne 0.3.2, dokładnie ten sam kod |
| 0.3.2 | 2026-12-30 | Ostrzeżenie o milczącym czujniku zewnętrznym, zanim VT ograniczy ogrzewanie pokoi; policzone restarty interfejsu kotła, nieudane zapłony i zaniki płomienia; Analizy w trzech podzakładkach; spokojniejszy zawór mieszający tam, gdzie wtyczka ustawia jego pozycję |
| 0.3.3-beta.1 | 2026-12-30 | Wydanie wstępne 0.3.3, ten sam kod wtyczki |
| 0.3.3 | 2027-01-01 | „Nie daje ciepła” także w przerwach, które kocioł robi sam (W64), z przełącznikiem, domyślnie wyłączonym; łagodniejszy początek krzywej dla podłogówki za zaworem mieszającym; asystenci i Przegląd mówią, co nie pozwala sterowaniu działać; testy na SmartPI 1.2.1 |
| 0.4 | cel: do ustalenia; czeka na zwykłe wydanie VT 14 | Dość przepływu wody i mniej startów: najmniejsza suma otwarć zaworów, zawór trzymany, aż pompa stanie, i najkrótszy postój; każde domyślnie wyłączone |
| 0.5 | cel: do ustalenia | Dane z kotła, tylko odczyt i pokazanie |
| 0.6 | cel: do ustalenia | Skąd biorą się starty, tylko obserwacja i liczenie |
| Później | cel: 2027 | Kolejność ustalana przy planowaniu: więcej obiegów, temperatura wody, tryb podobny do termostatu, lepsza znajomość kotła, doradca, nauka po stronie wody, mniej startów, gdy właściciel zdecyduje |

Terminy są celami, nie zobowiązaniami. Symulator pozostaje minimalny: wystarczy, by przyjąć 0.2,
zanim trafi do prawdziwego kotła.
Żadne wydanie nie trafia do prawdziwego kotła, zanim przejdzie w środowisku testowym. Testy
automatyczne działają w jednym procesie; Claude łączy się tylko z testowym HA.

Zamknięta historia tego planu — długa tabela wydań, otwarte punkty przeglądu K4,
droga do 0.2.3 — jest w
[`history-to-0.2.7.md`](../../en/development/history-to-0.2.7.md), tylko po angielsku. Przeglądy
kodu są wymienione w [`reviews/README.md`](../../en/development/reviews/README.md), też po
angielsku.

## Przed 0.3

- Punkt decyzyjny po 2–4 tygodniach danych grzewczych z 0.2: pełny zakres, odchudzony zakres albo
  zatrzymanie po 0.2.

Wszystko inne, co jest otwarte przed 0.3, jest na tablicy, w części „Do zrobienia”.

Gdzie stoi każda rzecz niżej, mówi tablica wyżej; te uwagi zostają tutaj, bo nie ma ich w żadnym
planie.

- **Tryb podobny do termostatu przez encję termostatu kotła** (decyzja właściciela z 2026-12-06):
  postać, o którą proszono VT w
  [versatile_thermostat#2154](https://github.com/jmcollin78/versatile_thermostat/issues/2154), gdzie
  dwóch użytkowników pisze, że ta sama zasada działa u nich z pompą ciepła i z kotłem
  (`research/2026-12-06-discussion-211-vtherm-dashboard.md`). Dziś wtyczka tylko przełącza taką
  encję między grzaniem a wyłączeniem, jak przekaźnik.
- **Pomysły z `vtherm_api`** (przeczytane 2026-11-22), żaden nie jest potrzebny do bety:
  - *Impulsy stref znane z wyprzedzeniem.* VT mówi menedżerowi funkcji, kiedy zaczyna się cykl każdej
    strefy i jak długo grzeje (`async_on_underlying_power`, od `vtherm_api` 0.9.0). Wtyczka mogłaby
    odróżnić krótką przerwę między strefami od prawdziwego końca zapotrzebowania, czyli przerwę,
    która gasi palnik przy 5-minutowym cyklu VT.
  - *Jeden sygnał dla każdego algorytmu strefy: „ta strefa dostaje teraz ciepło”.* Byłaby to mała,
    opcjonalna umowa w `vtherm_api`, najpierw omówiona z autorami VT i SmartPI, z działającą
    wtyczką jako dowodem i bez pull requesta przed ich zgodą.
- **Przejście VTherm Dashboard do VT** (jego autor, 2026-12-07, dyskusja #211): wersja 1.0 nie
  jest planowana; panel może zostać wbudowany w Versatile Thermostat; jego SDK i hooki zostają
  standardem. Gdy się przeniesie, sprawdzić, z jaką wersją porównywane są wtyczki, i poszerzyć
  `DASHBOARD_VERSIONS` (`dashboard.py`, dziś `>=0.3.0-0,<1.0`), zanim nasze części znikną.
