# MoreHuurwoningen Funda Scraper

Deze private Apify Actor gebruikt de bestaande Python-client in deze repository om Funda-zoekresultaten op te halen en als gestructureerde records in de Apify-default-dataset op te slaan.

## Gebruik

1. Laat de locatie leeg om **heel Nederland** te doorzoeken, of vul een plaats in om lokaal te zoeken.
2. Kies `Huur`, `Koop` of `Verkocht`.
3. Stel filters in. `maxItems` staat standaard op 5.000; verlaag dit voor een korte technische test.
4. Laat `Volledige woningdetails ophalen` ingeschakeld voor kenmerken en foto's.
5. Start de run en controleer de dataset voordat je de limiet verhoogt.

## Gegevens

De output bevat gescheiden adresvelden, prijs, woonoppervlakte, inhoud, kamers, slaapkamers, woningkenmerken, beschrijving, URL en maximaal acht foto's per woning. De geneste objecten uit pyfunda blijven behouden; de belangrijkste velden zijn daarnaast op recordniveau beschikbaar.

De Actor slaat geen onbewerkte API-response of verborgen sessiegegevens op.

## Verzoekfrequentie en kosten

De Actor gebruikt standaard één worker en een pauze van één seconde tussen verzoeken. Volledige details veroorzaken extra Funda-verzoeken. Een landelijke run tot 5.000 woningen kan daardoor langere tijd duren. De Actor maakt geen betaalde proxykeuze automatisch en gebruikt geen proxyconfiguratie die de onderliggende pyfunda-client niet ondersteunt.

## Belangrijke gebruiksvoorwaarden

Dit project gebruikt pyfunda, een onofficiële client voor niet-gedocumenteerde Funda-app-API's. Funda kan deze API's wijzigen of blokkeren. Gebruik de Actor alleen op een manier die voldoet aan de toepasselijke voorwaarden en wetgeving. Controleer ook de AGPL-3.0-or-later-licentie van de onderliggende bibliotheek voordat je deze code distribueert of als onderdeel van een commerciële dienst aanbiedt.
