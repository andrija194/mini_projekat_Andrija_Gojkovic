# Mini projekat 4: optimizacija i skaliranje

**Predmet:** Napredno programiranje  
**Student:** Andrija Gojković  
**Broj indeksa:** FIST 26/016  
**Fakultet:** Fakultet za informacione sisteme i tehnologije, Univerzitet Donja Gorica

## 1. Opis zadatka

Za ovaj projekat odabrao sam obračun ukupnog prihoda hotelskih rezervacija, kao nastavak teme iz prethodnih mini projekata. Cilj je bio da uporedim početnu Python implementaciju sa optimizovanom NumPy verzijom, a zatim da obradu proširim na veći skup podataka pomoću Dask-a.

Projekat obuhvata profilisanje spore funkcije, ubrzanje od najmanje pet puta uz isti rezultat, skaliranje na veći skup i prikaz rezultata kroz tabelu i grafikon.

## 2. Podaci i početna implementacija

Koristim sintetički generisane podatke o rezervacijama. Svaka rezervacija sadrži broj noćenja, od 1 do 30, i cijenu jednog noćenja, od 1.000 do 50.000 centi. Ukupan prihod računam prema izrazu:

`ukupan_prihod = Σ (broj_noćenja × cijena_noćenja_u_centima)`

Cijene čuvam u centima da bih izbjegao greške zaokruživanja pri računanju sa decimalnim brojevima. Podaci predstavljaju validirane rezervacije, pa učitavanje CSV fajlova i validacija pojedinačnih zapisa nijesu dio ovog eksperimenta.

Početna funkcija `total_python` prolazi kroz nizove pomoću petlje:

```python
def total_python(nights, prices):
    total = 0
    for night, price in zip(nights, prices, strict=True):
        total += int(night) * int(price)
    return total
```

Ovaj način je jednostavan, ali se za svaki zapis izvršavaju Python operacije. Na skupu sa više miliona rezervacija taj trošak postaje značajan.

## 3. Profilisanje i usko grlo

Za profilisanje koristim `cProfile`. Funkcija `total_python` profiliše se odvojeno od mjerenja vremena, na manjem skupu podataka. Tekstualni izvještaj čuva se u [profile.txt](results/profile.txt), a binarni profil u `results/baseline.prof`.

Profil pokazuje vrijeme provedeno u funkciji `total_python`. Pošto se cijeli obračun nalazi unutar te funkcije, profil ne razdvaja vrijeme pojedinačnih naredbi u petlji. Pregledom implementacije vidi se da se ponavljaju iteracija, pretvaranje vrijednosti u Python `int`, množenje i sabiranje. Zato sam optimizaciju usmjerio na zamjenu petlje operacijama nad cijelim nizovima.

Binarni profil može se dodatno pregledati komandom:

```bash
python -m pstats results/baseline.prof
```

U prikazanom interaktivnom okruženju koriste se komande `sort cumulative` i `stats 15`.

## 4. Optimizacija pomoću NumPy-ja

Optimizovana funkcija koristi množenje nizova i sabiranje pomoću NumPy-ja:

```python
def total_numpy(nights, prices):
    return int(np.sum(nights * prices, dtype=np.int64))
```

Umjesto pojedinačnih Python operacija za svaku rezervaciju, NumPy obrađuje nizove kroz kompajlirane operacije. Obje funkcije dobijaju iste ulazne nizove tipa `int64` i vraćaju prihod u centima.

Tačnost provjeravam poređenjem cjelobrojnih rezultata. Ne koristim približnu jednakost jer rezultat mora biti potpuno isti. Za zadati opseg broja noćenja i cijena ograničenje `MAX_ROWS` sprečava prekoračenje ukupne `int64` sume. Funkcije obračuna namijenjene su validiranim nizovima iz generatora.

## 5. Skaliranje pomoću Dask-a

Manji skup sadrži **2.000.000 rezervacija**, a veći **20.000.000 rezervacija**. Veći skup obrađuje se u blokovima od **1.000.000 zapisa**.

Za Dask verziju koristim `dask.delayed` da odložim generisanje prihoda za pojedinačne blokove. Pomoću `da.from_delayed` i `da.concatenate` formiram Dask niz, a `sum().compute()` pokreće sabiranje. Obrada se izvršava lokalno pomoću thread scheduler-a, sa jednim ili dva radnika.

Kompletan ulazni skup ne mora da bude učitan u memoriju odjednom. Blokovi se generišu tokom izvršavanja, a raspoloživi radnici obrađuju zadatke. Potrošnju memorije nijesam mjerio; eksperiment prikazuje povećanje broja zapisa deset puta i obradu po blokovima, bez tvrdnje da je skup veći od dostupnog RAM-a.

Radi ponovljivosti koristim početni seed `42`. Za blok sa indeksom `i` koristi se seed `42 + i`. Python, NumPy i Dask verzije velikog eksperimenta koriste iste blokove. Promjena veličine bloka mijenja generisani skup, ali sve metode u okviru jednog pokretanja i dalje dobijaju iste podatke.

## 6. Postupak mjerenja

Vrijeme mjerim funkcijom `time.perf_counter()`. Za svaku metodu prvo se izvršava jedno zagrijavanje, a zatim tri mjerena ponavljanja. U tabeli prikazujem medijanu tri vremena.

Kod manjeg skupa mjeri se samo obračun, jer su podaci prethodno generisani. Kod većeg skupa mjeri se generisanje i obračun po blokovima. Dask mjerenje uključuje i formiranje grafa zadataka i izvršavanje `compute()` poziva. Zbog različitog obuhvata mjerenja, vremena manjeg i većeg eksperimenta ne treba direktno porediti.

Ubrzanje računam kao:

`ubrzanje = vrijeme_Python_verzije / vrijeme_posmatrane_verzije`

Za svaku grupu koristi se njena Python referenca. Pojedinačna vremena, verzije biblioteka i konfiguracija nalaze se u [benchmark.json](results/benchmark.json).

Priložena mjerenja izvršena su tokom pripreme projekta u udaljenom Linux okruženju, a ne na mom lokalnom računaru. Ponovnim pokretanjem programa tabela, grafikon i ostali rezultati osvježavaju se prema računaru na kojem je program izvršen.

<!-- ENV_START -->
Mjerenje (UTC): `2026-12-04T00:39:32.133854+00:00`. Okruženje: `Windows-11-10.0.26300-SP0`, Python `3.15.2`, NumPy `2.5.5`, Dask `2026.11.0`; broj prijavljenih logičkih procesora: 16.
<!-- ENV_END -->

## 7. Rezultati

<!-- RESULTS_START -->
| Skup | Metoda | N | Vrijeme (s) | Ubrzanje | Prihod (centi) |
|---|---|---:|---:|---:|---:|
| Mali: samo obračun | Python | 2,000,000 | 0.182380 | 1.00x | 790351904904 |
| Mali: samo obračun | NumPy | 2,000,000 | 0.005177 | 35.23x | 790351904904 |
| Veliki: generisanje + obračun | Python streaming | 20,000,000 | 1.939390 | 1.00x | 7905288609148 |
| Veliki: generisanje + obračun | NumPy streaming | 20,000,000 | 0.198353 | 9.78x | 7905288609148 |
| Veliki: generisanje + obračun | Dask 1 worker | 20,000,000 | 0.213965 | 9.06x | 7905288609148 |
| Veliki: generisanje + obračun | Dask 2 workers | 20,000,000 | 0.128115 | 15.14x | 7905288609148 |
<!-- RESULTS_END -->

![Ubrzanje Python, NumPy i Dask implementacija](results/speedup.png)

Na lijevom dijelu grafikona prikazano je ubrzanje NumPy obračuna na manjem skupu. Desni dio prikazuje NumPy i Dask obradu većeg skupa u odnosu na Python obradu po blokovima. Numerički rezultati dostupni su i u [CSV tabeli](results/benchmark.csv).

Sve metode unutar iste grupe dale su potpuno isti ukupan prihod.

## 8. Provjera ispravnosti

Testovi provjeravaju obračun za unaprijed poznat iznos, prazan skup, jedan zapis, nepotpun posljednji blok, ponovljivost generatora, neispravnu konfiguraciju i jednakost Python, NumPy i Dask rezultata. U pripremljenom okruženju prošlo je svih **10 testova**.

Testovi se pokreću komandom:

```bash
python -m pytest -q
```

Pored testova, program pri svakom mjerenju provjerava jednakost rezultata svih metoda u istoj grupi. Ako NumPy ubrzanje na manjem skupu ne dostigne 5x, program čuva rezultate i prijavljuje da uslov nije ispunjen na tom računaru.

## 9. Zaključak

<!-- CONCLUSION_START -->
Na manjem skupu NumPy je postigao **35.23x** ubrzanje u odnosu na Python petlju. Uslov od najmanje 5x je ispunjen. Na većem skupu Dask sa 2 radnika postigao je **15.14x** ubrzanje u odnosu na Python obradu po blokovima. Odnos vremena Dask verzije sa jednim radnikom i verzije sa 2 radnika iznosi **1.67**, a odnos NumPy streaming vremena i vremena iste Dask verzije **1.55**. Odnos veći od 1 znači da je posmatrana Dask verzija brža. Sve metode unutar istog eksperimenta dale su potpuno isti rezultat.
<!-- CONCLUSION_END -->

Na osnovu poređenja zaključujem da je uklanjanje Python petlje najvažnija optimizacija ovog obračuna. NumPy je pogodan kada se operacije mogu izraziti nad cijelim nizovima, dok Dask omogućava podjelu većeg posla na blokove i paralelno izvršavanje.

Dask uvodi trošak raspoređivanja zadataka, pa povećanje broja radnika ne mora uvijek donijeti bolje vrijeme od NumPy-ja. Rezultat zavisi od računara, veličine bloka i količine posla. U nastavku bih ispitao više veličina blokova i obradu stvarnih podataka iz CSV fajlova.

## 10. Upotreba AI alata i korišćeni upiti

Pri izradi projekta koristio sam ChatGPT za pripremu početnog koda, objašnjenje optimizacije, testove i oblikovanje izvještaja. Početna implementacija i priložena mjerenja pripremljeni su uz AI pomoć u udaljenom izvršnom okruženju. Tačnost je provjerena testovima i poređenjem rezultata različitih implementacija.

Korišćeni upiti iz razgovora:

1. „Odradi mi domaci radili smo vec ovakve domace da ga ubacim u fajl“ — uz fotografiju zadatka.
2. „ubacam ga u visual studio kod ostalih projekata“
3. „hajde odradi mi bez git hub upustva to cemo ja i ti odje ispratiti i odradi mi read me kako profesor trazi da mi ej doibar za njega kao da sam ga ja pisao i onda cemo zajedno istp provjeriti da li sve radi“

## 11. Pokretanje projekta

Potreban je Python **3.11 ili noviji**. Komande se izvršavaju iz foldera projekta.

Windows:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe main.py
```

Linux/macOS:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m pytest -q
.venv/bin/python main.py
```

Uz aktivirano virtuelno okruženje ili izabrani interpreter, podrazumijevani eksperiment pokreće se komandom `python main.py`. Parametri se mogu promijeniti, na primjer:

```bash
python main.py --small 2000000 --large 20000000 --chunk-size 1000000 --workers 2 --repeats 3
```

## 12. Struktura projekta

| Fajl ili folder | Namjena |
|---|---|
| `revenue.py` | Generator podataka i Python, NumPy i Dask funkcije |
| `main.py` | Profilisanje, mjerenje i generisanje rezultata |
| `tests/test_revenue.py` | Testovi tačnosti i graničnih slučajeva |
| `requirements.txt` | Verzije direktnih zavisnosti |
| `pytest.ini` | Podešavanje testova |
| `results/` | Profil, CSV i JSON rezultati i grafikon |
| `README.md` | Izvještaj o projektu i komande za pokretanje |

## 13. Literatura i dokumentacija

- [Python — cProfile](https://docs.python.org/3/library/profile.html)
- [Python — time.perf_counter](https://docs.python.org/3/library/time.html#time.perf_counter)
- [NumPy — numpy.sum](https://numpy.org/doc/stable/reference/generated/numpy.sum.html)
- [Dask — kreiranje nizova](https://docs.dask.org/en/stable/array-creation.html)
- [Dask — raspoređivanje zadataka](https://docs.dask.org/en/stable/scheduling.html)
