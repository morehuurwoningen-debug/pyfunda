# MoreHuurwoningen Funda Scraper

Deze Apify Actor gebruikt de bestaande pyfunda-client en levert zowel de oorspronkelijke gestructureerde woninggegevens als expliciete veldnamen die aansluiten op de bestaande MoreHuurwoningen.nl / Channable-feed.

## Startinstellingen
- Locatie: bijvoorbeeld Amsterdam of Almere
- Aanbod: huur, koop of verkocht
- Begin met 3 tot 10 resultaten
- Volledige details ingeschakeld
- Maximaal acht foto's per woning

## Channable-velden
De Actor levert onder meer `huurprijs`, `rental_price`, `woning_huurprijs`, `woning_woonoppervlakte`, `woning_aantal_badkamers`, `woning_aantal_kamers`, `woning_aantal_slaapkamers`, `woning_postcode`, `postcode_kort`, `woning_straat`, `woning_plaats`, `woning_provincie`, `woning_energielabel`, `woning_beschrijving_kort`, `woning_beschrijving_lang`, `hoofdfoto`, `foto_1` t/m `foto_12`, `image_link`, `additional_image_link`, `imagesalttext`, `imagescaption` en `imagesfilename`.

Foto-URL's worden als maximaal acht afzonderlijke velden en als de bestaande Channable-compatibele `||`-lijst aangeleverd. WordPress-media-ID's, WordPress-bestandspaden, MoreHuurwoningen-post-ID's en velden die niet uit Funda komen worden bewust leeg gelaten; de Actor verzint deze waarden niet.

## Uitvoering en kostenbeheersing
De standaard run is begrensd op 30 resultaten, met maximaal 300 per run, één worker en een configureerbare pauze van minimaal 0,5 seconde. Het ophalen van volledige details veroorzaakt extra verzoeken.

## Bron en licentie
Deze Actor gebruikt de bestaande pyfunda-bibliotheek. Funda kan niet-gedocumenteerde API's wijzigen of blokkeren. Gebruik de Actor volgens toepasselijke voorwaarden en wetgeving. Controleer de AGPL-3.0-or-later-licentie voordat je de bibliotheek distribueert of als onderdeel van een commerciële dienst aanbiedt.
