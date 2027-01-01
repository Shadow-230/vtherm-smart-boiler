[English version](../../en/specification/references.md)

# Kody odniesień

Status: aktualny.

Komentarze w kodzie, testy, plany i zakres używają krótkich kodów, takich jak `P-12` czy
`PB-25`. Każdy kod wskazuje miejsce, w którym problem, decyzję albo wynik testu zapisano po raz
pierwszy, żeby dało się odszukać, skąd wziął się dany fragment kodu. Ta strona mówi, gdzie
wyjaśniony jest każdy rodzaj kodu.

Prawie wszystkie te miejsca to dokumenty historyczne: zostają po angielsku i nie są przepisywane
(zob. [mapę dokumentacji](../README.md)). Dwa podobne kody mogą pochodzić z różnych dokumentów,
dlatego tabela poniżej podaje dokładną postać każdego z nich.

## Problemy znalezione w przeglądach kodu

Każdy przegląd numeruje swoje problemy osobno. Postać kodu mówi, z którego przeglądu pochodzi.

| Kod | Przykład | Co to jest | Gdzie jest wyjaśniony |
|---|---|---|---|
| `P01`…`P66` (dwie cyfry, bez myślnika) | `P02` | problem w kodzie | [przegląd z 2026-09-24](../../en/development/reviews/review-2026-09-24.md), §3 |
| `S01`…`S20` (dwie cyfry, bez myślnika) | `S04` | problem w specyfikacji | przegląd z 2026-09-24, §4 |
| `P-n` | `P-60` | problem w kodzie | [przegląd z 2026-09-26](../../en/development/reviews/review-2026-09-26.md), §3 |
| `S-n` | `S-34` | problem w specyfikacji | przegląd z 2026-09-26, §4 |
| `T-n` | `T-01` | brakujący test | przegląd z 2026-09-26, §6 |
| `PB-n` | `PB-25` | problem w kodzie | [przegląd z 2026-10-04](../../en/development/reviews/review-2026-10-04.md), §3 |
| `SB-n` | `SB-02` | problem w specyfikacji | przegląd z 2026-10-04, §4 |
| `TB-n` | `TB-03` | brakujący test | przegląd z 2026-10-04, §6 |
| `SC1-n`, `SC2-n`, `PL-n`, `P21-n`, `P22-n`, `VT-n`, `HA-n` | `SC2-140` | jedno wymaganie w tabeli wymagań i testów | §5 przeglądu z 2026-09-26 albo z 2026-10-04 (każdy przegląd numeruje swoje wiersze osobno) |

Co zrobiono z każdym problemem, jest wypisane na końcu planu, który go naprawił: „Index: review
problem → step" w [planie 0.2.2](../../en/development/plans/plan-0.2.2.md) i
[planie 0.2.3](../../en/development/plans/plan-0.2.3.md). [Porównanie z 2026-09-26](../../en/development/reviews/review-2026-09-26-vs-0.2.md)
mówi, co stało się z każdym problemem pierwszego przeglądu.

## Wyniki niezależnych sprawdzeń wersji 0.2.2

| Kod | Co to jest | Gdzie jest wyjaśniony |
|---|---|---|
| `Z4-n` | wynik niezależnego sprawdzenia wydania 0.2.2 (krok Z4) | [plan 0.2.2](../../en/development/plans/plan-0.2.2.md), „Open after 0.2.2" |
| `Z4R-n`, `Z4R2-n`, `Z4R3-n` | wynik pierwszego, drugiego i trzeciego powtórzenia tego sprawdzenia | to samo miejsce |
| `KD-n`, `KDF-n` | test zablokowanego przełącznika grzania i czasomierz przekaźnika, rozstrzygnięte 2026-10-03 | plan 0.2.2, „Open after 0.2.2", punkty 35 do 37 |

Pełne raporty z tych sprawdzeń zostają w katalogu `research/` na komputerze autora; nie należy
on do repozytorium. To, co postanowiono, jest w planie.

## Decyzje użytkownika

| Kod | Przykład | Gdzie jest wyjaśniony |
|---|---|---|
| „decision n" (1 do 16) | „decision 6" | plan 0.2.2, „Decisions 1–16" |
| „answer A" do „answer O" | „answer H" | plan 0.2.2, „Decisions of 2026-09-26/27", odpowiedzi użytkownika z 2026-09-27; szczegóły w [szczegółach planu 0.2.2](../../en/development/plans/plan-0.2.2-details.md) |
| numerowana decyzja z 2026-10-05 | „decision 4 of 0.2.3" | [plan 0.2.3](../../en/development/plans/plan-0.2.3.md), „Decisions of 2026-10-05" |
| litera i liczba w kroku I8 | „F3", „A4" | [plan kroku I8](../../en/development/plans/plan-i8-boiler-forms.md), „Decisions of 2026-10-10": grupy od A (zakres) do I (plany) |
| „decision n of I6" | „decision 4 of I6" | [plan kroku I6](../../en/development/plans/plan-i6-connection-setup.md), „Decisions of 2026-10-08 and 2026-10-09" |
| „review question n" | „review question 4" | dodatek E przeglądu, „Open questions for the user" |
| numerowana decyzja kroku I12 | „I12, decision 4" | [plan kroku I12](../../en/development/plans/plan-i12-vtherm-api.md), druga część, „Decisions" (decyzje użytkownika z 2026-11-24 i 2026-11-25) |
| „gap n" w kroku I12 | „gap 19" | jedna luka między tym, co wtyczka czytała z VT, a tym, co daje `vtherm_api`; użytkownik przeszedł przez nie po kolei; notatki zostają w `research/`, a decyzja 8 planu I12 je podsumowuje |

## Kroki planów

Krok to litera i liczba. Każda litera należy do jednego planu:

| Litery | Plan |
|---|---|
| A, B, C, D | [plan 0.1](../../en/development/plans/plan-0.1.md) |
| F, G, H, I, J, K, S | [plan 0.2](../../en/development/plans/plan-0.2.md); kroki od I6 do I31 i G11 mają własne plany w tym samym katalogu (`I12.n` to jeden podkrok kroku I12) |
| L, M, N, O, R, U, W | [plan 0.2.1](../../en/development/plans/plan-0.2.1.md) |
| Q, V, X, Y, Z | [plan 0.2.2](../../en/development/plans/plan-0.2.2.md); `Q3.n` to jedno pytanie kroku badawczego Q3 |

Plan 0.2.3 jest podzielony na części od 1 do 4, a za kroki służą mu kody z przeglądów powyżej.

### Kroki od I13 do I31 planu 0.2

Każdy krok ma własny plan w katalogu planów. Kod taki jak `I28.9` to jeden podkrok kroku I28.
Kroki od I6 do I12 i G11 są w tabeli wyżej.

| Krok | Co to jest | Plan |
|---|---|---|
| I13 | poprawki z literatury | [plan-i13-literature.md](../../en/development/plans/plan-i13-literature.md) |
| I14 | poprawki po pierwszej konfiguracji bety przez właściciela | [plan-i14-first-configuration.md](../../en/development/plans/plan-i14-first-configuration.md) |
| I15 | ustawienia i strona po obejrzeniu bety przez właściciela | [plan-i15-settings-and-page.md](../../en/development/plans/plan-i15-settings-and-page.md) |
| I16 | dlaczego kocioł to zrobił: długie palenie, jego dowody, starty i strefy, które nie mogą wołać o ciepło | [plan-i16-long-burn.md](../../en/development/plans/plan-i16-long-burn.md) |
| I17 | poprawki po pełnym przebiegu J4 | [plan-i17-after-j4.md](../../en/development/plans/plan-i17-after-j4.md) |
| I18 | zakresy czasu na karcie Palnik i w Przeglądzie | [plan-i18-time-ranges.md](../../en/development/plans/plan-i18-time-ranges.md) |
| I19 | złe, brakujące i pomylone dane wejściowe, wszędzie | [plan-i19-wrong-input.md](../../en/development/plans/plan-i19-wrong-input.md) |
| I20 | co mówi monitor, po rzeczywistych danych właściciela | [plan-i20-monitor.md](../../en/development/plans/plan-i20-monitor.md) |
| I21 | nowe wejścia SmartPI 1.0 i wtyczka | [plan-i21-smartpi-inputs.md](../../en/development/plans/plan-i21-smartpi-inputs.md) |
| I22 | „Grzej teraz” jako prośba; poprawki strony po sprawdzeniu na produkcji | [plan-i22-heat-now.md](../../en/development/plans/plan-i22-heat-now.md) |
| I23 | opóźnienie włączenia VT, gdy wtyczka grzeje; `I23.5` ma [własny plan](../../en/development/plans/plan-i23-5-settings-save.md) | [plan-i23-activation-delay.md](../../en/development/plans/plan-i23-activation-delay.md) |
| I24 | zgłoszenia napraw, które trwają, i „Ignoruj”, które działa | [plan-i24-repair-issues.md](../../en/development/plans/plan-i24-repair-issues.md) |
| I25 | przywrócona nastawa ciepłej wody, która nie może się przesuwać; E5 w J4 | [plan-i25-hot-water-setpoint.md](../../en/development/plans/plan-i25-hot-water-setpoint.md) |
| I26 | przytrzymanie po „wyłączeniu” VT: nigdy start, jego długość z danych instalacji | [plan-i26-off-hold.md](../../en/development/plans/plan-i26-off-hold.md) |
| I27 | wykres w Przeglądzie, czytelny na telefonie | [plan-i27-overview-chart.md](../../en/development/plans/plan-i27-overview-chart.md) |
| I28 | obieg za zaworem mieszającym, sterowany przez wtyczkę | [plan-i28-mixing-control.md](../../en/development/plans/plan-i28-mixing-control.md) |
| I29 | obieg mieszający pokazany na każdym widoku | [plan-i29-mixing-views.md](../../en/development/plans/plan-i29-mixing-views.md) |
| I30 | zasilanie i powrót każdego obiegu | [plan-i30-supply-return.md](../../en/development/plans/plan-i30-supply-return.md) |
| I31 | prace przed kandydatem do wydania | [plan-i31-before-rc.md](../../en/development/plans/plan-i31-before-rc.md) |

## Elementy pracy i plany po 0.2

Plany po 0.2 mają własne kody. Gdy jeden kod znaczy więcej niż jedno, patrz niżej „Kody, które
znaczą więcej niż jedno”.

| Kod | Co to jest | Gdzie jest wyjaśniony |
|---|---|---|
| `W1` do `W66` (elementy pracy) | jeden element listy prac po 0.2.4: unikanie krótkich cykli, hydraulika, temperatura wody, dane kotła i inne; element, który zbudowano, ma plan swojego wydania | [plan-0.3.md](../../en/development/plans/plan-0.3.md), „Work items”; zbudowane w [plan-0.2.5.md](../../en/development/plans/plan-0.2.5.md) (W18, W30 i W31 mają plany kroków [plan-w18-modulation-cap.md](../../en/development/plans/plan-w18-modulation-cap.md), [plan-w30-curve-axes.md](../../en/development/plans/plan-w30-curve-axes.md), [plan-w31-boiler-now.md](../../en/development/plans/plan-w31-boiler-now.md)) i [plan-0.2.6.md](../../en/development/plans/plan-0.2.6.md) (W33: [plan-w33-outdoor-cutoff.md](../../en/development/plans/plan-w33-outdoor-cutoff.md); W35; W36: [plan-w36-release-from-main.md](../../en/development/plans/plan-w36-release-from-main.md)); W32 (woda według wzywających, budowana na własnej gałęzi) ma plan kroków [plan-w32-water-by-callers.md](../../en/development/plans/plan-w32-water-by-callers.md); W34 i W53 (zmierzone wartości budynku, minimalna temperatura zasilania) mają jeden: [plan-w34-measured-values.md](../../en/development/plans/plan-w34-measured-values.md); W54 (palenia, których minimalna temperatura zasilania nie potrafi ocenić): [plan-w54-undecided-burns.md](../../en/development/plans/plan-w54-undecided-burns.md); W55 i W58 (woda kotła rosnąca od razu, także obok zaworu mieszającego, który prowadzi wtyczka) mają jeden: [plan-w55-water-rise.md](../../en/development/plans/plan-w55-water-rise.md); W57 (krzywa grzewcza na Przeglądzie pulpitu): [plan-w57-dashboard-curve.md](../../en/development/plans/plan-w57-dashboard-curve.md); W63 (przebudowana zakładka „Analizy”): [plan-w63-analyses-tab.md](../../en/development/plans/plan-w63-analyses-tab.md); W61 z W9 i W4 (dość otwartych zaworów, zawory trzymane otwarte dla pompy, najkrótsza przerwa; `R1` do `R41` to jego reguły, `Rn` w komentarzach kodu, `W9.6` to krok planu) mają jeden: [plan-w61-enough-flow.md](../../en/development/plans/plan-w61-enough-flow.md); W66 (pokoje za małe na samodzielne grzanie; `S1` do `S6` to jego reguły): [plan-w66-small-rooms.md](../../en/development/plans/plan-w66-small-rooms.md) |
| `W37`, `W37.n` | testy na GitHubie, od gałęzi roboczej do wydania; `W37.n` to jeden krok | [plan-w37-ci-stages.md](../../en/development/plans/plan-w37-ci-stages.md) |
| `O1` do `O17` | prośby właściciela, na które odpowiada plan W37 | plan-w37-ci-stages.md |
| `W37-Q1` do `W37-Q10`, `W36-Q1` do `W36-Q5`, `W39-Q1` do `W39-Q4` | pytanie do właściciela; `Wn-Qm` to pytanie m elementu pracy n | plan-w37-ci-stages.md; plan-w36-release-from-main.md; plan-w39-deploy-from-github.md |
| `W39`, `W39.n` | testowy Home Assistant wdrażany, a J4 uruchamiane, z kodu na GitHubie, nigdy z kopii lokalnej; `W39.n` to jeden krok | [plan-w39-deploy-from-github.md](../../en/development/plans/plan-w39-deploy-from-github.md) |
| `W39-O1` | prośba właściciela, na którą odpowiada plan W39 | plan-w39-deploy-from-github.md |
| `W40`, `W40.n` | odrzucony czujnik zewnętrzny nie może wracać do krzywej grzewczej; `W40.n` to jeden krok | [plan-w40-outdoor-day-mean.md](../../en/development/plans/plan-w40-outdoor-day-mean.md) |
| `W40-D1` do `W40-D4` | decyzja w planie W40, rozstrzygnięta na podstawie literatury | plan-w40-outdoor-day-mean.md |
| `W41`, `W41.n` | zawór mieszający, któremu nie da się kazać zamknąć: najniższa wartość jego regulatora leży powyżej maksimum obiegu; `W41.n` to jeden krok | [plan-w41-mixing-range.md](../../en/development/plans/plan-w41-mixing-range.md) |
| `W41-D1`, `W41-D2` | decyzja w planie W41, rozstrzygnięta na podstawie literatury | plan-w41-mixing-range.md |
| `W42`, `W42.n` | zawór mieszający zostawiony tak, jak ustawiła go wtyczka, po nieudanym oddaniu albo zmianie nazwy encji; `W42.n` to jeden krok | [plan-w42-mixing-hand-back.md](../../en/development/plans/plan-w42-mixing-hand-back.md) |
| `W42-D1` | decyzja właściciela w planie W42 | plan-w42-mixing-hand-back.md |
| `W43`, `W44`, `W43.n`, `W44.n` | dwie małe usterki, które znalazło sprawdzenie dokumentów z 2026-12-21: przestarzałe komentarze w kodzie, polska etykieta porównania dzień do dnia na stronie; `.n` to jeden krok, `W43-D1` to decyzja rozstrzygnięta na podstawie literatury | [plan-0.3.md](../../en/development/plans/plan-0.3.md), „Work items”, grupa G |
| `W45`, `W45.n` | „Kocioł teraz”, gdy pokoje przestają wołać: bez płynącej wody rysowanej w ślepą rurę, napis przy kotle, gdy płomień jeszcze się pali i gdy pompa jeszcze pracuje, oraz powód, dla którego kocioł stoi, choć pokoje wołają; `W45.n` to jeden krok | [plan-w45-boiler-now-no-call.md](../../en/development/plans/plan-w45-boiler-now-no-call.md) |
| `W45-D1` | decyzja w planie W45, rozstrzygnięta na podstawie opublikowanych wytycznych | plan-w45-boiler-now-no-call.md |
| `VD1` do `VD8` | kroki wtyczki w VTherm Dashboard | [plan-vd-vtherm-dashboard.md](../../en/development/plans/plan-vd-vtherm-dashboard.md) |
| `U1` do `U8` (wygląd) | kroki wyglądu wtyczki w VTherm Dashboard i na stronie Kocioł | [plan-u-dashboard-ui.md](../../en/development/plans/plan-u-dashboard-ui.md) |
| `T1` do `T4` (panel) | testy tego wyglądu: montaż tak jak robi to gospodarz, prawdziwy panel, nasza własna strona, stanowisko testowe | plan-u-dashboard-ui.md, tabela testów |
| `M1` do `M4` (asystenci AI) | kroki udostępniania danych kotła asystentom AI | [plan-m-mcp.md](../../en/development/plans/plan-m-mcp.md) |
| `T1` do `T12` (szablony urządzeń) | kroki szablonów urządzeń | [plan-t-device-templates-2.md](../../en/development/plans/plan-t-device-templates-2.md), „4. Steps”; pierwszy plan, zachowany jako historia: [plan-t-device-templates.md](../../en/development/plans/plan-t-device-templates.md) |
| `B0` do `B7` | kroki stanowiska, które porównuje wersje sterowania wtyczki; `B0` to decyzje właściciela | [plan-b0-bench.md](../../en/development/plans/plan-b0-bench.md) |
| `DC0` do `DC6` | części poprawek dokumentacji; `DC3.4` to jeden krok | [plan-dc-docs-corrections.md](../../en/development/plans/plan-dc-docs-corrections.md) |
| `DC-D1` do `DC-D13` | decyzje właściciela w tym planie | plan-dc-docs-corrections.md |
| `DR.1` do `DR.28` | kroki drugiej korekty dokumentacji | [plan-dr-docs-second-correction.md](../../en/development/plans/plan-dr-docs-second-correction.md) |
| `DR-D1` do `DR-D11` | decyzje właściciela w tym planie | plan-dr-docs-second-correction.md |

## Kody, które znaczą więcej niż jedno

Niektóre kody późniejsze plany wykorzystały ponownie. Sam kod nie mówi, o które chodzi: patrz,
gdzie stoi, jaka jest data i jaki plan albo raport jest podany obok.

| Kod | Znaczenia | Jak je odróżnić |
|---|---|---|
| `W1` do `W7` | (1) krok fazy monitora planu 0.2.1; (2) element pracy z listy po 0.2.4 (wywołanie ciepła, minimalne palenie, histereza, pauza po restarcie, budżet startów, „nie daje ciepła” utrzymane); (3) scenariusz J4 (`W1`, `W2`); (4) kiedy następuje zapis, w tabeli sytuacji planu 0.2.2 (`W0` do `W7`: `W3` podczas oddania kotła, `W6` podczas poboru ciepłej wody) | (1) pochodzi z września i października 2026, [plan-0.2.1.md](../../en/development/plans/plan-0.2.1.md), „Phase W — monitor”; (2) z grudnia 2026, [plan-0.3.md](../../en/development/plans/plan-0.3.md), „Work items”; (3) jest w raportach z testów i w `devenv/j4/`; (4) stoi obok sytuacji `M8` do `M17` albo słów o oddaniu kotła lub zapisie, [plan-0.2.2-details.md](../../en/development/plans/plan-0.2.2-details.md), „When”. `W7` to (2) albo (4); `W8` i wyżej to zawsze (2) |
| `M0` do `M7` | (1) krok fazy zwrotu sterowania w planie 0.2.1; (2) wiersz tabeli sytuacji w szczegółach planu 0.2.2 (`M1` do `M17`); (3) krok planu asystentów AI (`M1` do `M4`) | (1) plan 0.2.1, „Phase M”; (2) [plan-0.2.2-details.md](../../en/development/plans/plan-0.2.2-details.md), tabela sytuacji; (3) [plan-m-mcp.md](../../en/development/plans/plan-m-mcp.md) i kod w `llm.py`. `M8` i wyżej to zawsze (2) |
| `T-n` | brakujący test znaleziony w przeglądzie | przeglądy (patrz wyżej); odróżnia go kreska |
| `T1` do `T12` | (1) krok szablonów urządzeń; (2) test wyglądu wtyczki w VTherm Dashboard (`T1` do `T4`); (3) scenariusz J4 (`T1` do `T5`) | (1) [plan-t-device-templates-2.md](../../en/development/plans/plan-t-device-templates-2.md); (2) [plan-u-dashboard-ui.md](../../en/development/plans/plan-u-dashboard-ui.md); (3) `devenv/j4/` i raporty z testów. Tylko (1) sięga wyżej niż `T5` |
| `U1` i podobne | (1) krok fazy integracji z Home Assistantem w planie 0.2.1; (2) krok wyglądu w panelu; (3) scenariusz J4 | plan podany obok kodu; scenariusze J4 są w raportach z testów |
| `B1` do `B7` | (1) scenariusz J4; (2) krok planu stanowiska | (2) [plan-b0-bench.md](../../en/development/plans/plan-b0-bench.md); (1) raporty z testów |
| `R1` do `R41` | (1) reguła planu W61 (limit otwartych zaworów i to, co z nim idzie); (2) scenariusz J4 (`R1`, `R4`, `R14`, `R18`, `R19`, `R20` i inne); (3) reguła planu W32 (`R1`, pisana „W32, R1”) | (1) [plan-w61-enough-flow.md](../../en/development/plans/plan-w61-enough-flow.md), „The rules”, w komentarzach kodu jako `R8` i tym podobne; (2) raporty z testów i `devenv/j4/`; (3) [plan-w32-water-by-callers.md](../../en/development/plans/plan-w32-water-by-callers.md) |

## Kody, których przedmiot zniknął

Krok I12 usunął części wtyczki, na które wskazują starsze kody. Kody zostają ważne, więc stare
odwołania nadal da się odnaleźć; tego, co opisują, nie ma już we wtyczce.

| Kod | Czym było | Usunięte w |
|---|---|---|
| decision 4 | własna ochrona przed mrozem wtyczki, grzejąca tylko strefy, które mogą przyjąć ciepło | I12.10: ochrona przed mrozem należy do VT (zamknięte zawory w symulatorze, S-05, zostają) |
| decision 5 | opóźnienie włączenia VT przeniesione do wtyczki | I12.8: opóźnienie należy do VT |
| S-04 | sterowanie potrzebuje co najmniej jednej strefy VT wybranej we wtyczce | I12.11: pokoje pochodzą z VT |
| S-35 | alarm o strefie nieznanej albo bez czujnika pokojowego zbyt długo | I12.10: zamiast tego taki pokój przestaje oceniać krzywą |
| S-36; decyzje 7 i 9 z 0.2.3 | przejście z kotła centralnego VT: jego wartości wstępnie wypełniane, czekanie na restart VT | I12.8: kocioł centralny VT zostaje |
| PB-23; decyzja 3 z 0.2.3, jej część o kryterium zapotrzebowania | alarm „kryterium zapotrzebowania nie ma danych” | I12.8: decyduje VT; nieznane strefy z decyzji 3 zostają |
| P-105 | karencja blokady „kocioł centralny VT nieznany” podczas przeładowania VT | I12.8 |
| F5 (krok I8) | pytanie o strefy „zawory zamykają się po wyłączeniu” | I12.11, razem z ochroną przed mrozem, której służyło |
| G11 C | pokój ze SmartPI oceniany względem własnej nastawy SmartPI | I12.9: każdy pokój względem nastawy VT |
| S-41, P-89 | wstrzymywanie nauki SmartPI przez wtyczkę (ciepła woda, wahania wody) | I12.9: w zamian czujnik „nie daje ciepła” |
| krok I9 | dane o wodzie dla algorytmów stref (atrybut `smart_boiler`) | I12.9; jego publiczne API w `hass.data` w I12.2 |

## Testy w testowym Home Assistancie (J4)

| Kod | Przykład | Co to jest | Gdzie jest wyjaśniony |
|---|---|---|---|
| scenariusz | `C5`, `N2`, `L1` | jeden test, który odgrywa program J4: litera i liczba | program `devenv/j4/run.py` i skrypty obok; wyniki w [raporcie z testów 0.2.3](../../en/testing/reports/0.2.3.md), §4, potem w raportach [0.2.5](../../en/testing/reports/0.2.5.md), [0.2.7](../../en/testing/reports/0.2.7.md), [0.2.8](../../en/testing/reports/0.2.8.md) i [0.3.0](../../en/testing/reports/0.3.0.md), §4, oraz [0.3.1](../../en/testing/reports/0.3.1.md), [0.3.2](../../en/testing/reports/0.3.2.md) i [0.3.3](../../en/testing/reports/0.3.3.md) |
| `MV1` do `MV8` | `MV3` | scenariusze obiegu za zaworem mieszającym | [plan-i28-mixing-control.md](../../en/development/plans/plan-i28-mixing-control.md), [plan-i29-mixing-views.md](../../en/development/plans/plan-i29-mixing-views.md); `devenv/j4/mixing.py` |
| `OC1` do `OC6` | `OC2` | scenariusze centralnego ogrzewania wyłączanego powyżej temperatury zewnętrznej; `OC6`, czujnika zewnętrznego pominiętego także po restarcie | [plan-w33-outdoor-cutoff.md](../../en/development/plans/plan-w33-outdoor-cutoff.md); `devenv/j4/cutoff.py` |
| `VG1` do `VG6`, `LT1` | `VG3` | zaplanowane scenariusze limitu otwartych zaworów i najkrótszej przerwy po grzaniu (`LT1`); jeszcze niezapisane (czekają na VT 14 i na dwie rzeczy, których brakuje stanowisku, V14.1 i V14.2) | [plan-w61-enough-flow.md](../../en/development/plans/plan-w61-enough-flow.md), „J4”; [raport niewydanej wersji](../../en/testing/reports/unreleased.md) |
| `HV1` do `HV4` | `HV1` | zaplanowane scenariusze ostatnich zaworów trzymanych otwartych dla pompy kotła; jeszcze niezapisane (czekają na VT 14 i na stanowisko z zaworami w procentach, krok W9.6) | [plan-w61-enough-flow.md](../../en/development/plans/plan-w61-enough-flow.md), „J4” |
| `DB1` | `DB1` | scenariusz, który montuje wtyczkę w prawdziwym VTherm Dashboard i sprawdza, że się rysuje | [plan-i25-hot-water-setpoint.md](../../en/development/plans/plan-i25-hot-water-setpoint.md), I25.5; `devenv/j4/vt_dashboard.py` |
| `code a` do `code bg` | `code ad` | jedna sesja J4: jedna wersja kodu, wgrana i przetestowana; kody idą po kolei: `a`, `b` … `z`, `aa` … `ap`, potem `as` do `az` (bez `aq` i `ar`) oraz `ba` do `bg` | lista niżej |
| `F-n` w ustaleniach raportu | `F7` | ustalenie z przebiegu J4 | raport z testów, §7 |
| `L-n` w ustaleniach raportu | `L6` | znane ograniczenie znalezione w przebiegu J4 | raport z testów, §7 |

Scenariusz i ustalenie mogą mieć ten sam kod (scenariusz `F1` to usterka niskiego ciśnienia w
kotle, ustalenie `F1` to brakujący plik w symulatorze); tabela, w której kod stoi, mówi, o które
chodzi. Kod scenariusza to też litera i liczba kroku planu (`I1`, `W1`, `T1`, `U1` i inne): kod
scenariusza stoi w raportach z testów i w `devenv/j4/`, kod kroku w planach.

Gdzie wymieniony jest kod każdej sesji, według jego litery:

| Kody | Raport |
|---|---|
| `a` do `al` | [raport z testów 0.2.3](../../en/testing/reports/0.2.3.md), §4 (sekcje od 4.1 do 4.26, w każdej jeden kod lub więcej; od `ac` do `ai` w 4.23) |
| `am`, `an` | [raport z testów 0.2.5](../../en/testing/reports/0.2.5.md), §4 |
| `ao`, `ap` | [raport z testów 0.2.7](../../en/testing/reports/0.2.7.md), §4 |
| `as` do `au` | [raport z testów 0.2.8](../../en/testing/reports/0.2.8.md), §4 |
| `av` do `bf` | [raport z testów 0.3.0](../../en/testing/reports/0.3.0.md), §4 |
| `bg` | [raport z testów 0.3.1](../../en/testing/reports/0.3.1.md) |

Obok, w tym samym katalogu, są raporty prostym językiem, `<data>-test-report.md`: do 0.2.7 jeden na
każdy przebieg, niektóre z kodem w nazwie (`2026-12-18-ao-test-report.md`), a od 0.2.8 jeden na całą
wersję. Mapa raportów to
[przewodnik po raportach](../../en/testing/reports/README.md).

Ustalenia i ograniczenia są numerowane przez wszystkie raporty i nie zaczynają się od nowa: `F1`
do `F39` i `L1` do `L56` są w §7 raportu 0.2.3, `L57` do `L61` w raporcie 0.2.5, `F40` i `L62`
do `L66` w raporcie 0.2.7, `L68` do `L70` w §6 raportu 0.2.8, `L71` do `L79` w §6 raportu 0.3.0. `F14`, z przebiegów z 2026-10-14, jest w raporcie 0.2.3, §7.
