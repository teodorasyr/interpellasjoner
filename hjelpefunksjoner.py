import time
import requests
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns

FARGE_PRIMÆR = "#080382"
FARGE_SEKUNDÆR = "#9CADF0"
SVART = "#0D0D0D"
BAKGRUNN = "#FCFBF9"
DPI = 300

kommunevalg = {
    "0e4b1799-3f35-4e89-bad2-b1d5cc27b8e3": "Bystyret (2023-2027)",
    "2d813892-ecb9-44d0-9c92-5d1e7c03d7ab": "Bystyret (2019-2023)",
    "72ae5f0b-f4a6-4515-b75b-6ca4af915b87": "Bystyret (2015-2019)",
    "35c88d62-3bd7-4643-838b-8e3eb303aceb": "Bystyret (2011-2015)",
    "3cc4c621-d59d-41d2-885c-6e6d318d8a42": "Bystyret (2007-2011)",
}
def sett_tema():
    sns.set_theme(style="ticks")
    plt.rcParams["font.family"] = "sans-serif"
    plt.rcParams["font.sans-serif"] = ["Segoe UI", "Arial", "Helvetica"]
    plt.rcParams["axes.titleweight"] = "regular"
    plt.rcParams["font.size"] = 11
    plt.rcParams["axes.edgecolor"] = "#333333"
    plt.rcParams["text.color"] = SVART
    plt.rcParams["axes.labelcolor"] = SVART
    plt.rcParams["xtick.color"] = "#444444"
    plt.rcParams["ytick.color"] = "#444444"
    plt.rcParams["figure.dpi"] = 150
    plt.rcParams["savefig.dpi"] = 200
    plt.rcParams["figure.facecolor"] = BAKGRUNN
    plt.rcParams["axes.facecolor"] = BAKGRUNN
    plt.rcParams["savefig.facecolor"] = BAKGRUNN
def rydd_akse(ax, behold_y=True):
    """Standard opprydning: fjern unødvendige rammer/akser."""
    sns.despine(ax=ax)
    if not behold_y:
        ax.get_yaxis().set_visible(False)
        sns.despine(ax=ax, left=True)
def utled_moetetype(tittel: str) -> str:
    t = tittel.lower()
    if any(k in t for k in ["kommunestyre", "bystyre"]):
        return "kommunestyre"
    if any(k in t for k in ["formannskap", "byråd", "byrådets"]):
        return "formannskap"
    return "ukjent"


def kjor_politiskagenda(kommunevalg=kommunevalg):
    """Scraper alle saker (ikke bare interpellasjoner) for hvert bystyremøte"""
    BASE_URL = "https://politiskagenda.kristiansand.kommune.no/api/agenda/soeg/"
    HEADERS = {
        "User-Agent": "Mozilla/5.0",
        "Accept": "*/*",
        "Accept-Encoding": "gzip",
        "Content-Type": "application/json",
    }

    alle_resultater = []

    for kommunevalg_id, valgperiode in kommunevalg.items():
        PARAMS = {
            "request.select": '{"Id":"true","TillaegsDagsorden":"true","Udvalg":{"Navn":"true"},"Moede":{"Id":"true","Dato":"true","Afsluttet":"true"}}',
            "request.kriterie.moedeDato": "",
            "request.kriterie.udvalgId": kommunevalg_id,
            "request.paging.startIndex": 0,
            "request.paging.limit": 1000,
        }

        r = requests.get(BASE_URL, params=PARAMS, headers=HEADERS)
        r.raise_for_status()
        time.sleep(0.5)

        print(f"{valgperiode}")

        resultater = []

        for item in r.json()["Dagsordner"]:
            navn = item["Udvalg"]["Navn"].strip()
            dato = pd.to_datetime(item["Moede"]["Dato"]).date()

            print(f"{dato}  {navn}")

            saker = []

            try:
                pr = requests.get(
                    f"https://politiskagenda.kristiansand.kommune.no/api/agenda/dagsorden/{item['Moede']['Id']}",
                    headers=HEADERS,
                    timeout=30,
                )
                pr.raise_for_status()

                for punkt in pr.json()["Dagsordenpunkter"]:
                    tittel = punkt.get("Navn", "")
                    nr = punkt.get("Punktnummer", "")
                    saker.append({"saksnummer": str(nr), "tittel": tittel})

            except Exception:
                print("API feilet")

            print(f"{len(saker)} sak(er)")
            for s in saker:
                print(f"     {str(s.get('saksnummer', '')):<12} {s['tittel'][:60]}")

            resultater.append({
                "kommune": "Kristiansand",
                "tittel": navn,
                "moetedato": dato.strftime("%d.%m.%Y"),
                "saker": saker,
                "valgperiode": valgperiode,
                "url": f"https://politiskagenda.kristiansand.kommune.no/vis?&id={item['Moede']['Id']}",
            })

        print(f"\n {len(resultater)} møter hentet for {valgperiode}")
        alle_resultater.extend(resultater)

    return alle_resultater
