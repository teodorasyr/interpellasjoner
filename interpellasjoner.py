import os
import json
import re
import datetime as datetime
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from hjelpefunksjoner import *

RÅ_JSON = "krs_alle_saker.json"

# # # Scraping (kun hvis rådata ikke allerede finnes) # # #
if not os.path.isfile(RÅ_JSON):
    print('Rådata mangler. Scraper alle bystyresaker.')
    alle = kjor_politiskagenda()

    for mote in alle:
        mote["moetetype"] = utled_moetetype(mote.get("tittel", ""))

    with open(RÅ_JSON, "w", encoding="utf-8") as f:
        json.dump(alle, f, ensure_ascii=False, indent=2)

with open(RÅ_JSON, encoding="utf-8") as f:
    data = json.load(f)

# # # Ymse patterns til data cleaning # # #
PATTERNS_NAVN_PARTI = [
    r"[Ii]nterpellasjon fra r(?:epr?|per|erp)\.\s+([^,]+),\s*([^,;.\"«»]+?)(?:\s*[,;.]|\s+(?:om|vedr)[\s\.])",
    r"[Ii]nterpellasjon fra representant\s+([^,]+),\s*([^,;.\"«»]+?)(?:\s*[,;.]|\s+(?:om|vedr)[\s\.])",
    r"[Ii]nterpellasjon fra ([A-ZÆØÅ][a-zæøå]+(?: [A-ZÆØÅ][a-zæøå.]+)+),\s*([^,;.\"«»]+?)(?:\s*[,;.]|\s+(?:om|vedr)[\s\.])",
    r"[Ii]nterpellasjon repr\.\s+([^,]+),\s*([^,;.\"«»]+?)(?:\s*[,;.]|\s+(?:om|vedr)[\s\.])",
    r"[Ii]nterpellasjon fra ([A-ZÆØÅ][a-zæøå]+(?: [A-ZÆØÅ][a-zæøå.]+)+)\.\s+([A-ZÆØÅ]+)\b",
    r"[Ii]nterpellasjon fra r(?:epr?|per|erp)\.\s+([^,]+),\s*([A-ZÆØÅ]+)\s+[\"\«]",
    r"[Ii]nterpellasjon fra ([A-ZÆØÅ][^,]+),\s*([A-ZÆØÅ]{1,10}),\s*og\s+",
    r"[Ii]nterpellasjon repr\.\s+([A-ZÆØÅ][a-zæøå]+ [A-ZÆØÅ][a-zæøå]+)\s+([A-ZÆØÅ][a-zæøå]+)\s+(?:vedr|om)\b",
    r"[Ii]nterpellajson fra r(?:epr?|per|erp)\.\s+([^,]+),\s*([^,;.\"«»]+?)(?:\s*[,;.]|\s+(?:om|vedr)[\s\.])",
]

PATTERNS_INTERPELLASJON_TITTEL = [
    r'"([^"]*)"',
    r'(?:,\s*om\s*|,\s*vedr\.\s*)(.+)',
    r'vedr\. (.+)',
]

# Til interpellasjoner som mangler partinavn
HARDKODEDE = {
    "Marte R. Ulltveit-Moe": "MDG",
    "Odd. A. Salvesen": "PP",
    "Odd A. Salvesen": "PP",
    "Steinar B. Andersen": "FrP"
}

# # # Parsing av json-filen som inneholder alle sakene # # #
df_interpellasjoner = []
for mote in data:
    for sak in mote["saker"]:
        tittel = sak["tittel"]
        if "interpellasjon" not in tittel.lower() and "interpellajson" not in tittel.lower():
            continue

        tittel = " ".join(tittel.split())  # normaliser whitespace
        tittel = tittel.replace('""', '"').replace('«', '"').replace('»', '"')

        rep_navn, rep_parti = None, None
        for pattern in PATTERNS_NAVN_PARTI:
            match = re.search(pattern, tittel)
            if match:
                rep_navn = match.group(1).strip()
                rep_parti = match.group(2).strip()
                break  # første treff

        if rep_navn is None:
            for navn, parti in HARDKODEDE.items():
                if navn in tittel:
                    rep_navn = navn
                    rep_parti = parti
                    break

        # Skip hvis fortsatt none etter hardkoding
        if rep_navn is None:
            continue

        if tittel is not None:
            for pattern in PATTERNS_INTERPELLASJON_TITTEL:
                match = re.search(pattern, tittel)
                if match:
                    interpellasjon_match = match.group(1).strip()
                    break  # Første treff

            if match is None:
                interpellasjon_match = None

        df_interpellasjoner.append({
            "interpellasjon": interpellasjon_match,
            "komplett_tittel": tittel,
            "rep_navn": rep_navn.title(),
            "rep_parti": rep_parti,
            "dato": mote["moetedato"],
            "år": datetime.datetime.strptime(mote["moetedato"], "%d.%m.%Y").year,
            "valgperiode": mote["valgperiode"],
            "saksnummer": sak["saksnummer"],
            "møte_url": mote["url"]
        })
df_interpellasjoner = pd.DataFrame(df_interpellasjoner)

# # # Generell data cleaning # # #
# 2007 inneholder bare to interpellasjoner
df_interpellasjoner = df_interpellasjoner[df_interpellasjoner['år'] != 2007]
# Gidder ikke ta med 2026 fordi det er ukomplett år
df_interpellasjoner = df_interpellasjoner[df_interpellasjoner['år'] != 2026]
# Fjern ikke-interpellasjoner
df_interpellasjoner = df_interpellasjoner[df_interpellasjoner['komplett_tittel'] != "Utvidelse av skjenketid i sommersesongen etter Interpellasjon fra repr. Halvor Hulaas, FRP."]
df_interpellasjoner = df_interpellasjoner[df_interpellasjoner['komplett_tittel'] != "Når et spørsmål bare skal være et spørsmål – om interpellasjoner i kommunene"]

# Fiks interpellasjonstitler manuelt som ikke har blitt korrigert av tidligere parsing
interpellasjon_tittel_erstatniger = ({
    "Interpellasjon fra repr. Espen Saga, H, Tilstanden innenfor kommunens tilbud til psykisk utviklingshemmede": "Tilstanden innenfor kommunens tilbud til psykisk utviklingshemmede",
    "Interpellasjon fra repr. Marte R. Ulltveit-Moe, MDG om Reparatørbyen Kristiansand": "Reparatørbyen Kristiansand",
    'Interpellasjon fra repr. Vidar Kleppe, DEM, vedr. "Feil bruk av "akuttrommet" på Vågsbygdtunet"': 'Feil bruk av "akuttrommet" på Vågsbygdtunet',
    'Interpellasjon fra repr. Vidar Kleppe, DEM, vedr. "Skal Kristiansand bosette "Kannibalen"."': 'Skal Kristiansand bosette "Kannibalen"',
    'Interpellasjon fra repr. Vidar Kleppe, DEM, vedr. "Bosetningen av "kannibalen" i Kristiansand kommune".': 'Bosetningen av "kannibalen" i Kristiansand kommune',
    'Interpellasjon fra repr. Helén R. Andersen, PP, om "Våg modellen - "Look to Kristiansand"': 'Våg modellen - "Look to Kristiansand"',
    'Interpellasjon fra repr. Ebbe Boel Pedersen, KRF, om "Breimyrkrysset - "Forsøksprosjekt - fjerning av lyskryss E39 - Breimyrveien"': 'Breimyrkrysset - "Forsøksprosjekt - fjerning av lyskryss E39 - Breimyrveien"',
    'Interpellasjon fra repr. Vidar Kleppe, DEM, om "lovløse" tilstander i Markens og på Nedre Torv"': '"lovløse" tilstander i Markens og på Nedre Torv',
    'Interpellasjon fra repr. Vidar Kleppe, DEM, vedr. "Innføre "næringslivet og grunderenes kvarter" i Kristiansand bystyre"': 'Innføre "næringslivet og grunderenes kvarter" i Kristiansand bystyre',
    'Interpellasjon fra repr. Vidar Kleppe, DEM, vedr. "Det sterke behovet for "flere varme hender" i helse- og sosialsektoren i Kristiansand"': 'Det sterke behovet for "flere varme hender" i helse- og sosialsektoren i Kristiansand',
    'Interpellasjon fra repr. Vidar Kleppe, DEM, vedr. "Lovløse" tilstander i Kvartal 6"': '"Lovløse" tilstander i Kvartal 6',
    'Interpellasjon fra repr. Helge E. Refsnes, PP, vedr. "Våre 7 kvinner fra valget i 1901 som kom inn i bystyret bør samlet få sitt minne i byens eget "Storting" - Bystyresalen"': 'Våre 7 kvinner fra valget i 1901 som kom inn i bystyret bør samlet få sitt minne i byens eget "Storting" - Bystyresalen',
    'Interpellasjon fra repr. Vidar Kleppe, DEM, vedr. "Innføring av "dusj garanti" for alle beboere på sykehjemmene i Kristiansand kommune"': 'Innføring av "dusj garanti" for alle beboere på sykehjemmene i Kristiansand kommune',
    'Interpellasjon fra repr. Vidar Kleppe, DEM, vedr. "Innføring av "hyggelige parkeringsbøter" i Kristiansand".': 'Innføring av "hyggelige parkeringsbøter" i Kristiansand',
    'Interpellasjon fra repr. Vidar Kleppe, DEM, vedr. "Innføre en "Dusørodrning" for å stoppe taggingen i Kristiansand"': 'Innføre en "Dusørodrning" for å stoppe taggingen i Kristiansand',
    'Interpellasjon fra repr. Liv Espeland, DEM, vedr. "Bussing" av eldre ved Kvales Minne Sykehjem"': '"Bussing" av eldre ved Kvales Minne Sykehjem',
    'Interpellasjon fra repr. Vidar Kleppe, DEM, vedr. "Kristiansand kommunes bruk av "eldremilliarden"': 'Kristiansand kommunes bruk av "eldremilliarden"',
    'Interpellasjon fra repr. Vidar Kleppe, DEM, vedr. "Barneverns "krisen" i Kristiansand"': 'Barneverns "krisen" i Kristiansand',
    'Interpellasjon fra repr. Vidar Kleppe, DEM, vedr. "Behov for å opprette en stilling som "hilseminister/omsorgminister" i Kristiansand kommune".': 'Behov for å opprette en stilling som "hilseminister/omsorgminister" i Kristiansand kommune',
    'Interpellasjon fra rerp. Vidar Kleppe, DEM, vedr. "Ordførerens støtte til "muslimsk aktivitetssenter" i Kristiansand"': 'Ordførerens støtte til "muslimsk aktivitetssenter" i Kristiansand',
    'Interpellasjon fra repr. Vidar Kleppe, DEM, vedr. "Innpåslitne tiggere og det stadig økende tilbud om "horeri" i Kristiansand".': 'Innpåslitne tiggere og det stadig økende tilbud om "horeri" i Kristiansand',
    'Interpellasjon fra repr. Hans Petter Horve, MDG, vedr. "Boligbygging og styrking av nærmiljøfunksjoner i byens "utkantstrøk"."': 'Boligbygging og styrking av nærmiljøfunksjoner i byens "utkantstrøk"',
    })

for feil_tittel, riktig_tittel in interpellasjon_tittel_erstatniger.items():
    df_interpellasjoner.loc[df_interpellasjoner["komplett_tittel"] == feil_tittel, "interpellasjon"] = riktig_tittel

# Rens partinavn
rep_parti_erstatninger = ({
    "Marte R. Ulltveit-Moe": "MDG",
    ">PP": "PP",
    "MG": "MDG",
    "Venstre": "V",
    "DE": "ND",
    "FP": "Folkets Parti",  # For å skille fra FrP
    "Marte R": "MDG",
    "vedr": "ND",  # Et tilfelle hvor VK parti blir registrert som "vedr"
    "Demokratene": "ND",
    "DEM": "ND",
    "FRP": "FrP",
    "AP": "Ap",
    "KRF": "KrF",
    "SP": "Sp"
    })

for feil_parti, riktig_parti in rep_parti_erstatninger.items():
    df_interpellasjoner.loc[df_interpellasjoner["rep_parti"] == feil_parti, "rep_parti"] = riktig_parti

# Rens feil i representantnavn
rep_navn_erstatninger = ({
    "Astrid Bekkens": "Astrid Bekkenes",
    "Dag Vige Og Astrid Bekkenes": "Dag Vige",
    "Harlad Hageland": "Harald Hageland",
    "Helge E. Refsens": "Helge E. Refsnes",
    "Helge Refsnes": "Helge E. Refsnes",
    "Helén R. Andersen": "Helén Rosvold Andersen",
    "Hildegunn M. T. Seip": "Hildegunn Seip",
    "Inger Wisløff Jæger": "Ingrid Wisløff Jæger",
    "Ingrid W. Jæger": "Ingrid Wisløff Jæger",
    "Jørgen Kristiansen": "Jørgen H. Kristiansen",
    "Kasper B. Espeland": "Kasper Bekkeli Espeland",
    "Marthe R. Ulltveit-Moe": "Marte R. Ulltveit-Moe",
    "Melissa Lesmana": "Melissa Lesamana",
    "Mette Gunderse": "Mette Gundersen",
    "Mira S. Thoresen": "Mira S. Thorsen",
    "Odd A. Salvesne": "Odd A. Salvesen",
    "Odd Salvesen": "Odd A. Salvesen",
    "Odd. A. Salvesen": "Odd A. Salvesen",
    "Stefan C. W. Avila": "Stefan Avila",
    "Vidar Klepe": "Vidar Kleppe",
    "Viggo Lütcherat": "Viggo Lütcherath"
    })

for feil_navn, riktig_navn in rep_navn_erstatninger.items():
    df_interpellasjoner.loc[df_interpellasjoner["rep_navn"] == feil_navn, "rep_navn"] = riktig_navn

# Ett møte er registrert to ganger i to forskjellige valgperioder
df_interpellasjoner = df_interpellasjoner[~(
        (df_interpellasjoner["dato"] == "16.09.2015") &
        (df_interpellasjoner["valgperiode"] == "Bystyret (2011-2015)"))]

# I enkelte tilfeller utsettes en interpellasjon pga. tidsnød til neste bystyremøte
# Dataen inneholder derfor dupliserte saker som i realiteten kun har blitt tatt opp én gang
# Filtrerer derfor ut tilfeller hvor saker blir tatt opp to ganger på rad
# Beholder kun første gang fordi jeg er mest interessert i timingen av når en interpellasjon ble meldt inn
df_interpellasjoner = (
    df_interpellasjoner
    .assign(dato=pd.to_datetime(df_interpellasjoner["dato"], format="%d.%m.%Y"))
    .sort_values("dato")
)

# Lag en nøkkel på representant + normalisert tittel
df_interpellasjoner["nøkkel"] = (
    df_interpellasjoner["rep_navn"].str.lower().str.strip() + "|" +
    df_interpellasjoner["interpellasjon"].str.lower().str.strip()
)

# Finn møtedatoer i rekkefølge
møtedatoer = sorted(df_interpellasjoner["dato"].unique())
møte_idx = {dato: i for i, dato in enumerate(møtedatoer)}

df_interpellasjoner["møte_nr"] = df_interpellasjoner["dato"].map(møte_idx)

# Behold bare første forekomst hvis samme nøkkel dukker opp i påfølgende møte
df_interpellasjoner = (
    df_interpellasjoner
    .sort_values("møte_nr")
    .assign(forrige_møte_nr=lambda x: x.groupby("nøkkel")["møte_nr"].shift(1))
    .assign(er_duplikat=lambda x: x["møte_nr"] - x["forrige_møte_nr"] == 1)
    .loc[lambda x: ~x["er_duplikat"]]
    .drop(columns=["nøkkel", "møte_nr", "forrige_møte_nr", "er_duplikat"])
)

# # # Deskriptiv statistikk # # #
rep_navn_antall = df_interpellasjoner["rep_navn"].value_counts().head(10)
parti_per_rep = (
    df_interpellasjoner
    .groupby("rep_navn")["rep_parti"]
    .apply(lambda x: ", ".join(sorted(x.unique()))))
rep_navn_antall.index = [f"{navn} ({parti_per_rep[navn]})" for navn in rep_navn_antall.index]
# Prosentvis fordeling av interpellasjoner per representant
rep_navn_pst = df_interpellasjoner["rep_navn"].value_counts(normalize=True).mul(100).round(1).head(10)
# Prosentvis fordeling av interpellasjoner per parti
rep_parti_pst = df_interpellasjoner["rep_parti"].value_counts(normalize=True).mul(100).round(1).head(10)

# # # Grafer # # #
sett_tema()

# Vidar kleppes interpellasjoner
fig, ax = plt.subplots(figsize=(3, 4))

colors = [FARGE_PRIMÆR if v == "Vidar Kleppe (KL, ND)" else FARGE_SEKUNDÆR for v in rep_navn_antall.index]
ax.barh(
    rep_navn_antall.index,
    rep_navn_antall.values,
    color=colors)

# left-align
for ticklabel in ax.get_yticklabels():
    ticklabel.set_horizontalalignment("left")

fig.canvas.draw()

ax.tick_params(axis='y', pad=150, length=0)
rydd_akse(ax)

bbox = ax.get_yticklabels()[0].get_window_extent()  # alle er identiske pga. ha="left"
VENSTRE = ax.transAxes.inverted().transform((bbox.x0, bbox.y0))[0]

ax.text(
    VENSTRE, 1.2, ". . .",
    transform=ax.transAxes,
    fontsize=45, fontweight="bold", color=FARGE_PRIMÆR,
    ha="left", va="bottom")
ax.text(
    VENSTRE, 1.10, "Vidar Kleppe har stilt klart flest interpellasjoner",
    transform=ax.transAxes,
    fontsize=14, fontweight="bold", color="#1a1a1a",
    ha="left", va="bottom")
ax.text(
    VENSTRE, 1.04, "Antall interpellasjoner per representant. Topp 10, 2008-2025.",
    transform=ax.transAxes,
    fontsize=10.5, color="#666666",
    ha="left", va="bottom")
ax.text(
    VENSTRE, -0.17, "Kilde: Data høstet fra politiskagenda.kristiansand.kommune.no",
    transform=ax.transAxes,
    fontsize=8.5, color="#999999",
    ha="left", va="top")

ax.set_facecolor(BAKGRUNN)

plt.savefig('grafer/interpellasjon_per_rep.png', bbox_inches='tight', dpi=DPI)
plt.show()


# Partifordelte interpellasjoner
df_kum = (
    df_interpellasjoner
    .assign(dato=pd.to_datetime(df_interpellasjoner["dato"], format="%Y-%m-%d %H:%M:%S"))
    .assign(måned=lambda x: x["dato"].dt.to_period("M").dt.to_timestamp())
    .groupby(["måned", "rep_parti"])
    .size()
    .reset_index(name="antall")
    .pivot(index="måned", columns="rep_parti", values="antall")
    .fillna(0)
    .cumsum()
    )

topp_partier = df_interpellasjoner["rep_parti"].value_counts().head(7).index
andre_partier = [p for p in df_kum.columns if p not in topp_partier]

df_kum["Resten"] = df_kum[andre_partier].sum(axis=1)
df_kum = df_kum[list(topp_partier) + ["Resten"]]

parti_farger = {
    "Ap": "#E72F36",
    "H": "#2D88E4",
    "FrP": "#003F92",
    "SV": "#BA0C63",
    "Rødt": "#E00101",
    "V": "#008176",
    "MDG": "#7AB800",
    "KrF": "#F7C600",
    "PP": "#F28C28",
    "ND": "#666666",
    'Sp': "#00491E",
    "Resten": "#C8C8C8"
    }
farger = [parti_farger.get(parti, "#CCCCCC") for parti in df_kum.columns]

fig, ax = plt.subplots(figsize=(5, 4))
ax.stackplot(
    df_kum.index,
    df_kum.T.values,
    labels=df_kum.columns,
    colors=farger,
    alpha=0.75)

ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.15), ncol=4,
           borderaxespad=0.0, edgecolor='none', fontsize=8.5)
fig.canvas.draw()
bbox = ax.get_window_extent()
VENSTRE = ax.transAxes.inverted().transform((bbox.x0, bbox.y0))[0]
ax.text(
    VENSTRE, 1.2, ". . .",
    transform=ax.transAxes,
    fontsize=45, fontweight="bold", color=FARGE_PRIMÆR,
    ha="left", va="bottom")
ax.text(
    VENSTRE, 1.10, "ND og PP har stilt flest interpellasjoner",
    transform=ax.transAxes,
    fontsize=14, fontweight="bold", color="#1a1a1a",
    ha="left", va="bottom")
ax.text(
    VENSTRE, 1.04, "Kumulativt antall interpellasjoner per parti.",
    transform=ax.transAxes,
    fontsize=10.5, color="#666666",
    ha="left", va="bottom")
ax.text(
    VENSTRE, -0.3, "Kilde: Data høstet fra politiskagenda.kristiansand.kommune.no",
    transform=ax.transAxes,
    fontsize=8.5, color="#999999",
    ha="left", va="top")
ax.yaxis.tick_right()
ax.yaxis.set_label_position("right")
ax.spines['top'].set_visible(False)
ax.spines['left'].set_visible(False)
ax.spines['right'].set_visible(False)
ax.tick_params(axis="x")
ax.xaxis.set_major_formatter(mdates.DateFormatter("%y"))
ax.set_xlim(df_kum.index.min(), df_kum.index.max())
ax.tick_params(axis='y', length=0)

plt.savefig('grafer/interpellasjoner_per_parti.png', dpi=DPI, bbox_inches='tight')
plt.show()

df_nd_pp = (df_interpellasjoner
    .assign(dato=pd.to_datetime(df_interpellasjoner["dato"], format="%Y-%m-%d %H:%M:%S"))
    .assign(er_småparti=lambda x: x["rep_parti"].isin(['ND', 'PP']))
    .groupby(["år", "er_småparti"])
    .size()
    .unstack(fill_value=0)
    .rename(columns={False: "Alle andre", True: "ND og PP"}))

df_nd_pp_år_pst = df_nd_pp.div(df_nd_pp.sum(axis=1), axis=0) * 100
df_nd_pp_år_pst = df_nd_pp_år_pst[["ND og PP", "Alle andre"]]
df_nd_pp_år_pst.index = df_nd_pp_år_pst.index.astype('str')

fig, ax = plt.subplots(figsize=(4.25, 6))
plt.plot(df_nd_pp_år_pst.index, df_nd_pp_år_pst['ND og PP'], color=FARGE_PRIMÆR)
fig.canvas.draw()
bbox = ax.get_window_extent()
VENSTRE = ax.transAxes.inverted().transform((bbox.x0, bbox.y0))[0]
ax.text(
    VENSTRE, 1.3, ". . .",
    transform=ax.transAxes,
    fontsize=45, fontweight="bold", color=FARGE_PRIMÆR,
    ha="left", va="bottom")
ax.text(
    VENSTRE, 1.10, "ND og PP bruker interpellasjoner\nstadig sjeldnere",
    transform=ax.transAxes,
    fontsize=14, fontweight="bold", color="#1a1a1a",
    ha="left", va="bottom")
ax.text(
    VENSTRE, 1.0, "Andel interpellasjoner stilt av ND og PP per år, 2008-2025.",
    transform=ax.transAxes,
    fontsize=10.5, color="#666666",
    ha="left", va="bottom")
ax.text(
    VENSTRE, -0.3, "Kilde: Data høstet fra politiskagenda.kristiansand.kommune.no",
    transform=ax.transAxes,
    fontsize=8.5, color="#999999",
    ha="left", va="top")
ax.set_xticks(df_nd_pp_år_pst.index[::2])  # annethvert år
ax.set_xticklabels([å[-2:] for å in df_nd_pp_år_pst.index[::2]])
ax.yaxis.tick_right()
ax.yaxis.set_label_position("right")
ax.spines['top'].set_visible(False)
ax.spines['left'].set_visible(False)
ax.spines['right'].set_visible(False)
ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda x, _: f"{x:.0f} %"))
ax.set_xlabel("")
ax.set_ylabel("")
ax.tick_params(axis="y", length=0)

plt.tight_layout()
plt.savefig("grafer/nd_pp_andel_år.png", bbox_inches="tight", dpi=DPI)
plt.show()

# Antall interpellasjoner per søkeord
# Én interpellasjon kan dukke opp i flere kategorier
SØKEORD = {
    "Innvandring og asyl": r"innvandr|migrant|asyl|flyktning|utlending",
    "Strøm og energi": r"\bstrøm|energi|\benøk",
    "Økonomi og kostnader": r"kostnad|utgift|inflasjon|økonomi",
    "Skole": r"\bskole|\belev\b|\blærer|\butdanning",
    "Helse og omsorg": r"helse|sykehjem|eldr|omsorg",
    "Klima og miljø": r"klima|miljø|utslipp|forsøpling",
    "Samferdsel": r"trafikk|\bvei|buss|kollektiv",
    "Kultur": r"\bkunst|kultur|festival",
    "Idrett": r"idrett|fotball",
    "Boliger": r"bolig"}

df_søkeord = df_interpellasjoner.copy()

# Lag én kolonne per søkeord
for label, pattern in SØKEORD.items():
    df_søkeord[label] = df_søkeord["interpellasjon"].str.contains(pattern, case=False, na=False).astype(int)

søkeord_samlet = df_søkeord[[key for key, value in SØKEORD.items()]].sum().sort_values(ascending=False)

fig, ax = plt.subplots(figsize=(3.3, 4))

colors = [FARGE_PRIMÆR if v == "Helse og omsorg" else FARGE_SEKUNDÆR for v in søkeord_samlet.index]
ax.barh(
    søkeord_samlet.index,
    søkeord_samlet.values,
    color=colors)

# left-align
for ticklabel in ax.get_yticklabels():
    ticklabel.set_horizontalalignment("left")

fig.canvas.draw()

ax.tick_params(axis='y', pad=125, length=0)
rydd_akse(ax)

bbox = ax.get_yticklabels()[0].get_window_extent()  # alle er identiske pga. ha="left"
VENSTRE = ax.transAxes.inverted().transform((bbox.x0, bbox.y0))[0]

ax.text(
    VENSTRE, 1.25, ". . .",
    transform=ax.transAxes,
    fontsize=45, fontweight="bold", color=FARGE_PRIMÆR,
    ha="left", va="bottom")
ax.text(
    VENSTRE, 1.10, "De fleste interpellasjoner handler om helse,\nikke SIAN og dusørordniger",
    transform=ax.transAxes,
    fontsize=14, fontweight="bold", color="#1a1a1a",
    ha="left", va="bottom")
ax.text(
    VENSTRE, 1.04, "Antall interpellasjoner som inneholder utvalgte søkeord*",
    transform=ax.transAxes,
    fontsize=10.5, color="#666666",
    ha="left", va="bottom")
ax.text(
    VENSTRE, -0.17, "*Én interpellasjon kan telles i flere kategorier",
    transform=ax.transAxes,
    fontsize=8.5, color="#999999",
    ha="left", va="top")
ax.text(
    VENSTRE, -0.25, "Kilde: Data høstet fra politiskagenda.kristiansand.kommune.no",
    transform=ax.transAxes,
    fontsize=8.5, color="#999999",
    ha="left", va="top")

ax.set_facecolor(BAKGRUNN)

plt.savefig('grafer/søkeord.png', bbox_inches='tight', dpi=DPI)
plt.show()

df_interpellasjoner.to_excel('interpellasjoner_renset.xlsx', index=False)
