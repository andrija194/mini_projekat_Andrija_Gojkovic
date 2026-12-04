# Mini projekat 4: optimizacija i skaliranje

**Student:** Andrija Gojković, FIST 26/016  
**Predmet:** Napredno programiranje

## 1. Odabrana funkcija i profilisanje

Odabrao sam obračun ukupnog prihoda hotelskih rezervacija:

```text
ukupan_prihod = Σ (broj_noćenja × cijena_noćenja_u_centima)
```

Podaci su sintetički: 1–30 noćenja i cijena 1.000–50.000 centi po noćenju. Početna funkcija koristi Python petlju:

```python
def total_python(nights, prices):
    total = 0
    for night, price in zip(nights, prices, strict=True):
        total += int(night) * int(price)
    return total
```

Profilisanje sam izvršio pomoću `cProfile`. Profil identifikuje funkciju `total_python` kao mjesto obračuna, a pregled koda pokazuje ponovljene operacije u petlji kao usko grlo.

Izvještaj: [profile.txt](results/profile.txt).

## 2. NumPy optimizacija

Python petlju zamijenio sam množenjem i sabiranjem NumPy nizova:

```python
def total_numpy(nights, prices):
    return int(np.sum(nights * prices, dtype=np.int64))
```

Obje verzije koriste iste podatke i daju potpuno isti prihod u centima. NumPy je na 2.000.000 rezervacija postigao **35,23× ubrzanje**, čime je ispunjen zahtjev od najmanje 5×.

## 3. Skaliranje pomoću Dask-a

Obradu sam proširio sa 2.000.000 na **20.000.000 rezervacija**, podijeljenih u blokove od 1.000.000 zapisa.

Koristim `dask.delayed`, `da.from_delayed` i `da.concatenate`, a obračun pokrećem pozivom `sum().compute()`. Upoređujem izvršavanje sa jednim i dva radnika.

Sve metode velikog eksperimenta koriste iste blokove i seed-ove. Podaci se generišu po blokovima, bez potrebe da se kompletan ulazni skup učita odjednom.

## 4. Mjerenje i rezultati

Mjerenja su izvršena na mom Windows računaru. Koristim `time.perf_counter()`, jedno zagrijavanje i tri mjerena ponavljanja. Prikazana je medijana.

Na manjem skupu mjeri se samo obračun. Na većem se mjeri generisanje i obračun, uključujući Dask graf i izvršavanje.

Ubrzanje predstavlja odnos vremena Python reference i posmatrane metode unutar istog eksperimenta.

<!-- RESULTS_START -->

| Eksperiment | Metoda | Vrijeme (s) | Ubrzanje |
|---|---|---:|---:|
| 2 miliona rezervacija | Python | 0.182380 | 1.00× |
| 2 miliona rezervacija | NumPy | 0.005177 | 35.23× |
| 20 miliona rezervacija | Python streaming | 1.939390 | 1.00× |
| 20 miliona rezervacija | NumPy streaming | 0.198353 | 9.78× |
| 20 miliona rezervacija | Dask, jedan radnik | 0.213965 | 9.06× |
| 20 miliona rezervacija | Dask, dva radnika | 0.128115 | 15.14× |

<!-- RESULTS_END -->

![Grafikon ubrzanja](results/speedup.png)

Sve metode unutar istog eksperimenta dale su potpuno isti prihod. Prošlo je svih **10 testova**.

Detalji: [CSV rezultati](results/benchmark.csv) i [JSON mjerenja](results/benchmark.json).

## 5. Zaključak

<!-- CONCLUSION_START -->

NumPy optimizacija ostvarila je **35,23× ubrzanje**, uz potpuno isti rezultat. Time je ispunjen zahtjev od najmanje pet puta.

Dask je omogućio obradu desetostruko većeg skupa po blokovima. Sa dva radnika postigao je **15,14× ubrzanje** u odnosu na Python obradu, odnosno približno **1,67×** u odnosu na Dask sa jednim radnikom.

Dask sa jednim radnikom bio je sporiji od NumPy streaming verzije zbog dodatnog troška raspoređivanja zadataka. Korist paralelizacije zavisi od količine podataka, veličine blokova i računara.

<!-- CONCLUSION_END -->

## 6. Upotreba AI alata 

Koristio sam ChatGPT za pripremu koda, objašnjenja, testove i izvještaj. Nakon toga sam na svom računaru pokrenuo testove i kompletan eksperiment.


## 7. Pokretanje

Uz aktivirano virtuelno okruženje, iz foldera projekta:

```bash
python -m pip install -r requirements.txt
python -m pytest -q
python main.py
```

Program osvježava tabelu, grafikon, zaključak i rezultate u folderu `results`.