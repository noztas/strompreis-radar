# Strompreis-Radar

[English](README.md) · Deutsch

Eine End-to-End-Datenpipeline, die einem Unternehmen zeigt, wann Strom in Deutschland am günstigsten ist und wie viel es spart, wenn es flexible Arbeit in diese Stunden verlegt.

Jeden Tag um 14:00 Uhr lädt sie Daten vom deutschen Strommarkt, bereinigt und modelliert sie in Databricks mit dbt und liefert die Antwort auf zwei Wegen: als Power-BI-Bericht für Menschen und als FastAPI-Service für andere Programme.

![Power BI Übersicht](docs/overview.png)

---

## Für wen

**Nutzer:** ein Energiemanager in einem Unternehmen mit flexiblem Stromverbrauch, zum Beispiel eine Maschine, die 4 Stunden am Tag laufen muss, aber nicht zu festen Zeiten, oder eine E-Auto-Flotte, die zu jeder Tageszeit laden kann.

**Seine Frage:** *„Welche Stunden sind morgen am günstigsten, und lohnt es sich, danach zu planen?"*

**Die Entscheidung dahinter:** flexible Arbeit aus festen Zeiten (08:00–12:00 Uhr) in die günstigsten Stunden des Tages verlegen.

| | Produkt-Brief |
|---|---|
| **Problem** | Die Day-Ahead-Preise ändern sich jede Stunde. An einem sonnigen Sonntag können sie negativ sein, an einem Winterabend sehr hoch. Feste Zeitpläne ignorieren das. |
| **MVP** | Eine Zahl pro Tag: gesparte € durch 4 Stunden in den günstigsten Stunden statt 08:00–12:00 Uhr. Danach die günstigsten Stunden für morgen als API. |
| **Erfolg** | Die Ersparnis in Power BI stimmt auf den Euro mit meinem SQL-Modell überein, und die API-Antwort stimmt mit meiner eigenen SQL-Abfrage überein. |
| **Bewusst weggelassen** | Netzentgelte und Steuern (der Marktpreis beantwortet die Frage bereits), Streaming (die Preise ändern sich einmal am Tag), die ML-Prognose in der API (sie liegt ~40 €/MWh daneben, ein Programm sollte ihr noch nicht vertrauen) und die Regel, dass die 4 Stunden direkt hintereinander liegen müssen. |

## Ergebnisse

| Frage | Antwort |
|---|---|
| Wie viel spart eine 1-MW-Maschine, wenn sie jeden Tag in den 4 günstigsten Stunden statt von 08:00–12:00 Uhr läuft? | **≈ 500.000 € von 2018 bis 2026**, etwa 62.000 € pro Jahr (nur Marktpreis, ohne Netzentgelte und Steuern) |
| Wächst die Ersparnis? | **Ja: seit 2024 etwa 50 % dieser Stromkosten** (2022: 36 %), weil mehr Solarstrom die Mittagspreise senkt |
| Welche Stunden der Woche sind am günstigsten, welche am teuersten? | **Am Wochenende mittags am günstigsten, werktags abends am teuersten.** 2025 kostete Sonntag 13:00 Uhr im Schnitt 14,59 €/MWh (über alle Sonntage), Dienstag 19:00 Uhr 159,32 €/MWh: **mehr als 10-mal so viel** |
| Wie gut ist eine einfache Prognose („gleiche Stunde letzte Woche")? | **MAE 45,27 €/MWh.** Das ist die Baseline |
| Kann ein ML-Modell das schlagen? | **Ja: lineare Regression MAE 39,90 €/MWh (≈ 12 % besser).** Ich habe 4 Modelle in MLflow getestet, alle landeten bei etwa 40. Meine Merkmale sind 7 Tage alt, und der Preis hängt vom Wetter des Tages ab. Bessere Eingangsdaten würden mehr bringen als ein weiteres Modell |

**Zur Ersparnis:** 08:00–12:00 Uhr ist meine Annahme für einen typischen festen Vormittagsplan. Die 4 günstigsten Stunden müssen nicht direkt hintereinander liegen; eine Maschine, die 4 Stunden ohne Pause braucht, würde weniger sparen.

**Warum eine Prognose:** Die Preise für morgen sind nach der Day-Ahead-Auktion (gegen 12:45 Uhr) bereits bekannt. Für die Planung der Tage 2–7 noch nicht, deshalb sagt das Modell sie voraus.

## Architektur

```mermaid
flowchart LR
    A[SMARD API<br/>Bundesnetzagentur] -->|Python| B[Lokale JSON-Dateien]
    B -->|Upload| C[Databricks Volume]
    C -->|Auto Loader| D[(Bronze<br/>Rohdaten)]
    D -->|dbt| E[(Silver<br/>bereinigte Stundendaten)]
    E -->|dbt| F[(Gold<br/>Fakten, Dimensionen, Marts)]
    F --> G[Power-BI-Bericht<br/>für Menschen]
    F --> H[FastAPI in Docker<br/>für Programme]
    F --> J[ML-Prognose<br/>scikit-learn + MLflow]

    I[Airflow<br/>täglich 14:00] -.startet.-> B
    I -.startet.-> C
    I -.startet.-> D
    I -.startet.-> E
```

Der tägliche Airflow-Lauf am 05.12.2026: 4 Tasks in fester Reihenfolge, alle grün, insgesamt 2 Min. 49 Sek.

![Airflow-DAG strompreis_daily](docs/airflow_dag.png)

**Medaillon-Schichten:**
- **Bronze**: Rohdaten, genau so, wie sie von der API kommen
- **Silver**: bereinigt, eine Zeile pro Zeitreihe und Stunde, per inkrementellem MERGE geladen (keine Duplikate)
- **Gold**: Sternschema (`fct_market_hour`, `dim_date`, `dim_hour`), ein Business-Mart (`mart_load_shift`) und ML-Feature-Tabellen

Der dbt-Lineage-Graph: von der Bronze-Quelle (grün) über Silver und Gold bis zu den ML-Tabellen. Die `assert_...`-Kästen sind meine eigenen SQL-Tests.

![dbt-Lineage-Graph](docs/dbt_lineage.png)

## Tech-Stack

| Tool | Wofür ich es nutze |
|---|---|
| **Python** | Daten von der SMARD-API laden (mit Retries) und nach Databricks hochladen |
| **Databricks** (Free Edition) | Speicher und Rechenleistung: Unity Catalog, Volumes, Auto Loader, Delta-Tabellen, Change Data Feed |
| **dbt** | SQL-Transformationen Bronze → Silver → Gold, 15+ Datentests, Seeds |
| **Airflow** (Astro CLI, Docker) | Startet die ganze Pipeline jeden Tag um 14:00 Uhr, mit Retries |
| **Power BI** (PBIP) | Bericht mit 4 Seiten: Übersicht, Heatmap der günstigsten Stunden, Erneuerbare vs. Preis, Was-wäre-wenn-Ersparnis |
| **scikit-learn + MLflow** | Preisprognose-Modelle in einem Databricks-Notebook; MLflow speichert jeden Lauf und seinen MAE |
| **FastAPI + Docker** | API `/cheapest-hours`, verpackt in ein kleines Docker-Image (4 Pakete) |
| **GitHub Actions** | CI bei jedem Push und Pull Request: `pytest` + Docker-Image bauen und prüfen, ob die API startet |

**Daten:** 5 stündliche Zeitreihen von [SMARD](https://www.smard.de) für Deutschland/Luxemburg: Day-Ahead-Preis, Solar, Wind an Land, Wind auf See und Stromverbrauch.

## Die API

Ein anderes Programm fragt über eine Webadresse und bekommt JSON zurück:

```text
GET /cheapest-hours?date=2026-12-06&hours=4

{"date": "2026-12-06",
 "hours": [{"hour": 4, "price_eur_mwh": 215.91},
           {"hour": 3, "price_eur_mwh": 215.97},
           {"hour": 5, "price_eur_mwh": 218.84},
           {"hour": 6, "price_eur_mwh": 223.04}]}
```

| Endpoint | Antwort |
|---|---|
| `/health` | `{"status": "ok"}` |
| `/newest-date` | das neueste Datum mit Preisen |
| `/cheapest-hours?date=...&hours=4` | die n günstigsten Stunden des Tages; **404**, wenn die Preise noch nicht veröffentlicht sind, **422** bei falscher Eingabe (z. B. `hours=30`) |

Das Datum geht als Parameter in die SQL-Abfrage (keine SQL-Injection). Das Databricks-Token wird erst beim Start des Containers übergeben und steckt nie im Image.

## Probleme, auf die ich gestoßen bin

- **Die Quelldaten ändern sich nachträglich.** SMARD korrigiert Werte (z. B. den Verbrauch) Tage später. Meine Pipeline lädt bei jedem Lauf die 2 neuesten Wochen erneut, dbt führt sie per MERGE in Silver zusammen, und **Delta Change Data Feed** schreibt jede echte Korrektur in eine Audit-Tabelle `value_corrections`. Preise wurden nie korrigiert: das Auktionsergebnis ist endgültig.
- **Eine Pipeline, die nach 7 Tagen brach.** Mein Korrektur-Modell las das Änderungsprotokoll ab einer festen Version. Nach 7 Tagen löschte Delta dieses Protokoll, und der Airflow-Lauf schlug fehl. Lösung: ein inkrementelles Modell, das nur die letzten 3 Tage liest.
- **Eine Datenlücke, drei Schichten später entdeckt.** Eine fehlende Woche in den Rohdateien zeigte sich erst als leere Werte in meiner ML-Feature-Tabelle. Ich habe sie bis zur Quelle zurückverfolgt, die Woche neu geladen und eine Prüfabfrage ergänzt, die so etwas früher findet.
- **dbt lief unter Windows, aber nicht in Docker.** Der Parse-Cache von dbt, unter Windows geschrieben, brach den Linux-Lauf in Airflow. Lösung: `--no-partial-parse` im DAG.
- **Kein Data Leakage in der Prognose.** Ich teile Training und Test **nach Zeit** (Training vor 2026, Test ab 2026), nicht zufällig, und ein dbt-Test prüft, dass alle Trainingsdaten vor den Testdaten liegen.
- **Ein Prozentwert, der explodierte.** Negative Preise an Frühlingswochenenden ließen ein tägliches „% gespart" auf −54 % und 6.271 % springen. Lösung: erst summieren, dann teilen.

## Power-BI-Bericht

| Seite | Was sie zeigt |
|---|---|
| Overview | Durchschnittspreis und gesparte € pro Jahr |
| Cheapest Hours | Heatmap Stunde × Wochentag: grün = günstig, rot = teuer |
| Renewables vs Price | Mehr Solar und Wind → niedrigere Preise (und die Gaskrise 2022) |
| What-if Savings | Schieberegler: Maschinengröße (MW) und flexible Stunden → gesparte €. Mit 1 MW und 4 Stunden ergibt DAX genau dieselbe Summe wie der dbt-Mart |

![Heatmap der günstigsten Stunden](docs/cheapest_hours.png)

![Erneuerbare vs. Preis](docs/renewables_price.png)

![Was-wäre-wenn-Ersparnis](docs/what_if_savings.png)

## Projektstruktur

```
ingestion/     Python: Download von SMARD + Upload nach Databricks
databricks/    setup.sql (Catalog, Schemas, Volumes) + Auto-Loader-Notebook
dbt/           dbt-Projekt: Silver- und Gold-Modelle, Tests, Seeds
airflow/       Astro-Projekt: täglicher DAG (Download → Upload → Auto Loader → dbt build)
powerbi/       Power-BI-Bericht als PBIP (Textdateien, daher Git-fähig)
ml/            Notebook für das Prognosemodell (scikit-learn + MLflow)
api/           FastAPI-Service + Dockerfile
tests/         pytest-Tests für den Ingestion-Code und die API
scripts/       Hilfsskripte (z. B. Seed mit deutschen Feiertagen erstellen)
```

## So startest du es

1. **Databricks:** kostenloses Konto anlegen und `databricks/setup.sql` ausführen.
2. **Zugangsdaten:** `.env.example` nach `.env` kopieren und Databricks-Host, Token und HTTP-Pfad eintragen.
3. **Python:**
   ```bash
   python -m venv .venv
   .venv\Scripts\activate        # Windows
   pip install -r requirements.txt
   pytest                        # 3 Tests
   ```
4. **Airflow:** Databricks-Zugangsdaten in `airflow/.env` eintragen, Docker Desktop starten, dann:
   ```bash
   cd airflow
   astro dev start               # Oberfläche auf http://localhost:8080
   ```
5. **API in Docker:**
   ```bash
   docker build -t strompreis-api api
   docker run --rm -p 8000:8000 --env-file .env strompreis-api
   # http://127.0.0.1:8000/docs öffnen
   ```
6. **Power BI:** `powerbi/strompreis_radar.pbip` öffnen und aktualisieren.

## Nächste Schritte

- [x] Prognosedaten: Features, zeitbasierter Train/Test-Split, Baseline (MAE 45,27)
- [x] Preisprognose-Modell mit **MLflow** (lineare Regression, MAE 39,90)
- [x] **FastAPI**-Endpoint `/cheapest-hours` in **Docker**, in der CI gebaut und geprüft
- [ ] Bessere Merkmale für die Prognose: SMARDs eigene Prognosen für Solar, Wind und Verbrauch
- [ ] dbt in der CI ausführen (GitHub Secret + separates Dev-Schema)
- [ ] Airflow und die API in der Cloud statt auf meinem Laptop betreiben

---

## Über mich

Ich bin Neslihan Oztas Ates, Datenanalystin in Ingolstadt auf dem Weg ins Analytics Engineering. Mein Hintergrund ist Biochemie und Statistik. Ich habe dieses Projekt im Oktober 2026 begonnen, um dbt, Airflow und Docker mit echten deutschen Daten zu lernen, und es Schicht für Schicht aufgebaut: Download, Bronze, Silver, Gold, Tests, Zeitplanung, Bericht, Prognose und API.

Fragen oder Feedback: [LinkedIn](https://www.linkedin.com/in/neslihanoztas/)
