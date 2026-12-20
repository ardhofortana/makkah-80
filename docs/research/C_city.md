# C — Terrain, city fabric per era, materials/colours, modern lighting (Makkah, 630 CE → today)

Research agent C. Compiled 2026-12-20.

**How this was researched (read first).** In this session WebFetch could not reach saudipedia.com or en.wikipedia.org (both hosts were blocked by the sandbox network), so I stopped trying other hosts. Everything below comes from **web-search result excerpts**, not from reading the full pages. Partway through, the shared web-search budget ran out. Because of that, **item 7 (haze/air quality) and parts of items 4–6 were not researched**. Where a fact rests only on a search excerpt, the grade allows for that. Before modellers rely on any number, check it against the page at the URL given.

Grades: **A** = official, measured or consistent across sources · **B** = documented but approximate or conflicting · **C** = reasoned estimate (the reasoning is given).

---

## 0. Key modelling numbers (summary table)

| Item | Value | Grade | Source |
|---|---|---|---|
| Makkah city elevation (the usual "Makkah" figure) | 277 m a.s.l. | B (no figure found for the mosque floor itself) | https://en.wikipedia.com/wiki/Mecca ; https://doi.org/10.3390/su142013369 ; https://en-us.topographic-map.com/map-c8szs/Mecca/ |
| Mosque floor (mataf) elevation | not found. Use about 277 m and sample the DEM at 21.4225 N, 39.8262 E (see §1.1) | C | — |
| Wadi Ibrahim watershed | 110.8–112.6 km², 210–968 m elevation, mean basin slope 0.03 m/m | B | https://www.mdpi.com/2306-5338/12/5/120 ; https://www.mdpi.com/2073-445X/15/5/742 ; https://www.mdpi.com/2073-4441/18/15/1906 |
| Jabal Abu Qubays summit | 372 m (Britannica, Saudipedia) **or** 420 m (Wikipedia/Wikidata) | B | see §1.3 |
| Abu Qubays from the Ka'bah | about 280–370 m, bearing about 84–95° (east) | B | computed from coordinates given on Wikipedia and Wikimedia Commons |
| Jabal Qu'ayqi'an (= Jabal Hindi in Arab News) | 427 m (1,401 ft), W/NW of the Haram | B | Britannica via https://kidskonnect.com/places/mecca/ ; Saudipedia geography |
| Jabal Khandama | 420 m (Saudipedia); ">500 m" (travel site); E/SE, behind Abu Qubays | B | see §1.3 |
| Jabal Ajyad | 406 m (1,332 ft) | B | Britannica-derived, https://ermakvagus.com/Asia/Saudi%20Arabia/Mecca/Mecca.htm |
| Bulbul hill (Ajyad Fortress) | about 150 m above the Haram's SW corner; levelled 1–9 Jan 2002 | B | https://aroundus.com/p/9477211-ajyad-fortress ; https://www.dawn.com/news/14006/ottoman-fort-near-makkah-demolished |
| Jabal al-Nour (background) | 642 m (Wikipedia, PeakVisor); 632 m (report); 555 m / 513 m (DEM-based) | B | §1.3 |
| Jabal Thawr (background) | 759 m (Saudipedia); 750 m (Wikipedia, "citation needed"); 4 peaks at 670–756 m | B | §1.3 |
| Rock | Precambrian diorite / quartz diorite / tonalite / granodiorite, greenish-grey to dark grey, heavily jointed | A (rock type) / B (colour) | §1.5 |
| Traditional house height c. 1800–1900 | 3–5 storeys is typical; 4–6 in academic studies; up to 7 has been claimed | B | §3 |
| House walls | stone set in mud mortar, plastered on both faces, lime-washed; 60–75 cm thick at basement, about 35 cm on upper floors | A (a single detailed source) | Aramco World 1993 |
| Roof parapet | about 2 m high wall around the roof terrace, with openings filled by red-and-white brick lattice | B | Aramco World 1993 |
| Rawshan (Jeddah measurements) | width 2.4–2.8 m, projection 0.4–0.7 m, height about 3.0–3.5 m (about one storey) | B | ISPRS 2013 papers; Springer 2023 |
| Rawshan colours | natural wood, shades of brown, green | B | Saudipedia "Al-Rawashin" |
| Floor-to-floor height | about 3.5–4.0 m | C (rawshan height 3–3.5 m plus floor build-up) | — |
| Clock Tower (Abraj Al Bait) | 601 m, 120 floors; highest occupied floor 494.4 m; the other Abraj towers about 232 m | A | https://www.skyscrapercenter.com/building/makkah-royal-clock-tower/84 ; https://skyscrapercenter.com/complex/169 |
| Grand Mosque lighting | more than 120,000 lighting units and 6,900 chandeliers, LED | A | https://www.spa.gov.sa/en/N2596170 |
| Street lighting | yellow-orange (sodium-type) highway lighting in the 2013 ISS photo; city LED retrofit of 57,765 lamps under way | B | NASA EO 81827; Nesma |

---

## 1. Terrain

### 1.1 Elevation of the mosque floor
- **277 m a.s.l. for "Makkah"** is the figure repeated by Wikipedia, Britannica ("in the dry beds of the Wadi Ibrāhīm"), topographic-map.com and a peer-reviewed DEM study. **Grade B**: it is a city figure, not a survey of the mosque. https://en.wikipedia.com/wiki/Mecca · https://doi.org/10.3390/su142013369 · https://en-us.topographic-map.com/map-c8szs/Mecca/
- topographic-map.com notes that the Masjid al-Haram area "is lower than most of the city". IslamQA gives "330 m" for the mosque, which conflicts with the other sources and has no stated basis. **B / unreliable.** https://islamqa.info/en/answers/3748
- **No surveyed level for the mataf or Ka'bah was found.**
- **Recommendation (C):** sample the Copernicus GLO-30 DEM over the open mataf, which is about 65 m across (the mataf diameter is given as 64.8 m in https://www.wikipedia.org/wiki/Sacred_Mosque). That area is roughly 2×2 pixels at 30 m, so the value should be close to the actual floor. Do not sample a pixel over the roofed arcades. All the global DEMs are surface models (§6).

### 1.2 Wadi Ibrahim: direction and gradient
- The Haram sits in the lowest part of the central valley. The surrounding districts (Ajyad, Misfalah, Jabal Omar) rise around it. **B** (travel blog plus a flood paper): https://hisartravel.sg/wadi-ibrahim-makkah-history-walk-tips-for-singaporeans/ · https://icwrae.org/papers/2008/Tech/16.pdf
- **Direction:** I found no source that states the flow direction explicitly. **C:** the traditional names are *al-Ma'la* ("the upper") to the north/north-east and *al-Misfalah* ("the lower") to the south. A summary of Albarqawi's study says historic growth ran along two axes from the Ka'bah, toward al-Ma'la and toward al-Masfalah. So the wadi descends from the N/NE (Ma'la) past the Haram toward the S/SW (Misfalah). https://umrah.guide/the-historic-quarters-of-makkah/ · https://japksu.com/index.php/jap/article/download/595/159
- **Watershed:** 110.8 km² (Hydrology 2025) or 112.6 km² (Water and Land papers). Elevation 210–968 m from the Copernicus 30 m DEM. Mean basin slope **0.03 m/m**, an average that includes the hillslopes, so it is not the valley-floor gradient. The lowest point depends on the DEM: SRTM 213 m, ALOS 218 m, Copernicus 199 m, Sentinel-1 245 m. **B.** https://doi.org/10.3390/hydrology12050120 · https://www.mdpi.com/2073-445X/15/5/742 · https://www.mdpi.com/2073-4441/18/15/1906 · https://doi.org/10.3390/su142013369
- **Valley-floor gradient near the Haram: not found.** The modellers should derive it from the DEM.
- Floods: water from the steep, impermeable rock slopes drains into the valley. Historical floods (for example 1941–42) flooded the mosque area. Under Caliph Umar a dam diverted floods. **B.** https://icwrae.org/papers/2008/Tech/16.pdf · https://www.islamicity.org/9631/lessons-from-the-first-two-expansions-of-al-masjid-al-haram/

### 1.3 Named hills (summit, position relative to the Ka'bah)
Ka'bah reference point: 21.4225 N, 39.8262 E.

| Hill | Summit | Position | Grade and sources |
|---|---|---|---|
| **Abu Qubays** | **372 m** (Britannica: 1,220 ft; Saudipedia geography) vs **420 m** (Wikipedia/Wikidata/Commons). A QDL caption gives "1220 ft / 460 m", which is a conversion error. | Directly **east** of the Haram. Wikipedia coordinates 21.42278 N 39.82889 E give **280 m at 84°**; Commons coordinates 21.42222 N 39.82972 E give **366 m at 95°** (my calculation). Al-Safa lies at its foot, **about 130 m SE of the Ka'bah**. | B. https://kidskonnect.com/places/mecca/ · https://www.wikidata.org/wiki/Q4159640 · https://commons.wikimedia.org/wiki/Category:Jabal_Abu_Qubays · https://www.wikipedia.org/wiki/Saee |
| **Qu'ayqi'an** (Arab News: "also called Jabal Hindi") | **427 m** (1,401 ft) | **West** (Britannica, Arab News). Saudipedia puts it in the **northern range** with Jabal Falaq. The Shamiyyah quarter lay "north and slightly northwest of the Ka'bah, occupying significant segments of the Qu'ayqi'an range". **C:** treat it as a W–NW–N arc. | B. https://www.arabnews.com/node/1845006/saudi-arabia · https://www.islamicity.org/18918/masjid-al-haram-expansion-the-case-of-shamiyyah/ |
| **Jabal Hindi** | not found | Arab News treats it as another name for Qu'ayqi'an. Another Arab News piece places it **north** of the mosque, where the "Northern Terraces" project was built on its slopes. | B (identity unclear) |
| **Khandama** | **420 m** (Saudipedia); "over 500 m" (Rehlat travel site) | E/SE, the ridge behind Abu Qubays. Saudipedia: southern range, "Abi Qubais in the southeast, followed by Khandama". Road tunnels run through it. | B. https://www.rehlat.es/en/explore/mecca/jabal-khandama-mecca-saudi-2idlzzw92u · https://umrah.guide/jabal-khandama/ · https://www.arabnews.com/node/1696476/saudi-arabia |
| **Jabal Omar** | not found (the hill is now levelled) | Saudipedia: **west** of the Grand Mosque. Wikipedia: neighbourhood "south of Al Haram district". Arab News: "600 m north", which conflicts with the others. **C:** W–SW, directly adjacent to the mosque's western side. | B/C. https://www.wikipedia.org/wiki/Jabal_Omar |
| **Jabal Ajyad** / Bulbul hill | Jabal Ajyad 406 m (1,332 ft). Bulbul hill was "about 150 m above the SW corner of the Grand Mosque". The fortress covered about 23,000 m² on Bulbul, "a spur in the northern part of Mount Khalifah (Kuda)". | South/south-west of the Ka'bah. The site is now Abraj Al Bait. | B. https://ermakvagus.com/Asia/Saudi%20Arabia/Mecca/Mecca.htm · https://aroundus.com/p/9477211-ajyad-fortress · https://www.wikipedia.org/wiki/Ajyad_Fortress |
| **Jabal al-Kaaba** | not found | Only engineering data: a **58 m high cut slope in granodiorite** on Jabal Kaaba Road, stabilised with rock anchors. Position: **C**, west/north-west of the Haram along Jabal al-Kaaba Road. | B (slope data). https://ascelibrary.org/doi/10.1061/41095(365)24 |
| **Jabal al-Nour** (background) | **642 m** (Wikipedia, PeakVisor; prominence 180 m). 632 m (report: base at 380 m, steep up to 500 m, then near-vertical). Mapcarta 555 m; GeoNames SRTM3 513 m. | NE of the Haram. Distance not verified; **C:** about 4–5 km. | B. https://peakvisor.com/peak/jabal-an-nur.html · https://firstforum.org/wp-content/uploads/2021/05/Report_13697.pdf · https://www.geonames.org/103459 |
| **Jabal Thawr** (background) | **759 m** (Saudipedia); 750 m (Wikipedia, "citation needed"); four peaks at 670–756 m | South, "8 km from Mecca" | B. https://en.wikipedia.org/wiki/Jabal_Thawr · Report_13697 above |

Saudipedia also names Jabal Abi Hadida (west) and Jabal Kada/Kuday (south) in the southern range. All these mountains belong to the **Sirat mountains** that ring the valley. https://saudipedia.com/en/geography-of-makkah-al-mukarramah-city

**Note for modellers:** the DEM summit values differ from the encyclopedia values (Jabal al-Nour: 513–555 m in DEMs vs 642 m quoted). For the terrain mesh, trust the DEM. Use the quoted figures only as labels.

### 1.4 Hills cut down or levelled (20th–21st c.)
- **Al-Safa** was cut off from Abu Qubays during the Saudi expansion of **1375 AH (1955–56)**. **B.** https://www.wikipedia.org/wiki/Saee
- **Al-Hamidiyah building** (Ottoman government house, Ajyad) was demolished in **1957** for King Saud's expansion. **B.** https://en.wikipedia.org/wiki/Al_Hamidiyah_Palace
- **Abu Qubays:** the summit is now occupied by royal palaces (As-Safa Royal Palace), according to a Makkah historian quoted by Arab News. **No source was found giving a date or volume for any levelling of the summit. B/not found.** https://www.arabnews.com/node/1696476/saudi-arabia
- **Ajyad Fortress / Bulbul hill:** the fort (built c. 1780; other sources give 1775, 1777 or 1781) was demolished **1–9 January 2002**, and "most of Bulbul mount was leveled" for Abraj Al Bait. **A** for the event, B for the build date. https://www.dawn.com/news/14006/ottoman-fort-near-makkah-demolished · https://www.arabnews.com/node/217526
- **Jabal Omar:** clearance began in **late 2006**. Saudi Oger excavation started in **March 2008**. The site covers **230,000 m²** (MEED). "The hill … was levelled" (Dawn). More than 200 hotels were demolished for it (Arab News). **The volume of excavated rock was not found. B.** https://www.meed.com/firms-begin-construction-work-on-jabal-omar-in-mecca/ · https://www.dawn.com/news/1135516 · https://www.arabnews.com/node/313390
- **Shamiyyah / Qu'ayqi'an slopes** (N–NW) were demolished, without systematic documentation, for the latest (King Abdullah) expansion. **B.** https://www.islamicity.org/18918/masjid-al-haram-expansion-the-case-of-shamiyyah/

### 1.5 Rock type, colour, vegetation
- The Makkah area lies on the **Precambrian Arabian Shield**. Plutonic rocks of the Makkah batholith range from **granodiorite–tonalite, quartz diorite and diorite to gabbro**. Makkah quartz diorite is described as "medium-grained and greenish grey". The rocks are **highly fractured** (shears, faults, joints). The city itself stands on **Quaternary alluvium of Wadi Ibrahim**. **A** for rock type. https://jksus.org/geotechnical-assessment-for-the-ground-conditions-in-makah-al-mukarramah-city-saudi-arabia/ · https://media.geolsoc.org.uk/iaeg2006/PAPERS/IAEG_552.PDF
- In the central area the ground profile is fill, then sand with gravel, then a **weathered rock** layer only 1–2 m thick, then fractured rock. Hillslopes carry regolith and have high surface roughness. Modern cut slopes are covered with rock netting, nailing and **shotcrete**. This matters for the look of the 2000s–2020s: grey shotcrete patches and mesh on the cuts. **B.** Same JKSUS paper · https://www.researchgate.net/publication/267368926_Assessment_of_Landslides_of_the_Hillslopes_in_Makkah_Using_Remote_Sensing_and_GIS_Techniques
- **Colour (C):** fresh rock is greenish-grey to dark grey (from the petrography above). Burckhardt called the local building stone "dark grey" (§3). Weathered surfaces are typically darker brown-grey with a desert-varnish tint; this part is my inference and not sourced.
- **Vegetation:** no source quantifying it was found. **C:** essentially bare rock, with at most scattered acacia shrubs in the wadi beds; arid climate. Not verified this session.

---

## 2. Settlement per era

### 2.1 7th century (c. 630 CE)
- **Qusayy ibn Kilab** settled his closest Quraysh kin around the Ka'bah (*Quraysh al-Biṭāḥ*). More distant kin lived on the outskirts. According to Azraqi as paraphrased, plots were ranked by prestige, the closer to the Ka'bah the higher. **B** (secondary paraphrase). https://en.wikipedia.org/wiki/Qusayy_ibn_Kilab · https://japksu.com/index.php/jap/article/download/595/159
- **How close the houses stood:** before Umar there was **no wall** around the open space at the Ka'bah. In **17 AH / 638 CE** Umar bought, and where owners refused simply demolished, the surrounding houses. He enclosed the space with a **wall "less than a man's height"** carrying lamps. Yaqut, quoted by IslamQA, says the reason was that "people were building their houses too close to the Ka'bah". **B.** https://medinanet.org/2015/11/lessons-from-the-first-two-expansions-of-al-masjid-al-haram/ · https://islamqa.info/en/answers/3748
- **Area of the open space:** the figures conflict: about 560 m² added, about 1,500 m² added, or about 3,600 m² in total after Umar. **B (conflicting).** https://hajjumrahplanner.com/masjid-al-haram/ · https://www.islamiclandmarks.com/makkah-haram-sharief/masjid-al-haram-the-sacred-mosque
- Example of how tight the fabric was: the house of Humayd ibn Zuhayr stood directly behind Khadijah's house, "so close it could sit in its shade". **B.** https://al-furqan.com/the-location-of-the-house-of-khadijah-%D8%B1%D8%B6%D9%8A-%D8%A7%D9%84%D9%84%D9%87-%D8%B9%D9%86%D9%87%D8%A7-and-the-houses-that-surrounded-it/
- **House heights and materials in the 7th c.: no direct source found.** **C:** one- to two-storey houses of local dry or mud-set stone and mud brick, with flat timber/palm-trunk roofs under mud. Reasoning: Saudipedia says mud brick and stone were the materials of Makkah, and it is the regional vernacular. The multi-storey stone and teak houses are first described in the 10th century. Treat this as a reconstruction hypothesis.
- **Lanes:** the classic layout of lanes opening onto the mataf between houses is not documented numerically. **C:** lanes radiated from the open space, with houses reaching to its edge (inferred from Umar's purchases).

### 2.2 8th–16th century growth
- **10th c. (al-Muqaddasi):** houses of **black smooth stone and also white stone**, with **upper parts of teak**, several storeys high. (Some summaries add that they were whitewashed; this was not confirmed.) **B.** https://archive.aramcoworld.com/issue/199304/homes.of.old.makkah.htm · https://en.wikisource.org/wiki/1911_Encyclop%C3%A6dia_Britannica/Mecca
- 1911 Britannica, citing Muqaddasi, says the building style "has not varied materially since the 10th century", and that dwellings run "up the sides and spurs of the mountains". **B.**
- Growth followed two axes, toward al-Ma'la (N/NE) and al-Misfalah (S). **B** (secondary). https://umrah.guide/the-historic-quarters-of-makkah/

### 2.3 The 1880s city
- **Muhammad Sadiq Bey** made the first photographs of Makkah. Khalili Collection: panorama "al-haram al-makki wa-ma hawluhu", dated 1297 AH / 1880, albumen print. **The vantage point was not confirmed.** **A** (object exists). https://artuk.org/discover/artworks/panorama-al-haram-almakki-wa-ma-hawluhu-the-meccan-sanctuary-and-its-environs-310082 · https://khalilicollections.org/collections/hajj-and-the-arts-of-pilgrimage/arc-pp-0254-4/ · https://commons.wikimedia.org/wiki/File:Edited_Khalili_Collection_Hajj_and_Arts_of_Pilgrimage_arc.pp_0211.02-Photo_of_Mecca_by_Muhammad_Sadiq_Bey_ca.1880-ccbysa3.0.png (CC BY-SA 3.0, usable as a reference image)
- **Snouck Hurgronje** lived in Makkah in 1884–85. His *Mekka* (1888–89) has a *Bilder-Atlas* of photographs. The English translation is *Mekka in the Latter Part of the 19th Century* (1931). **His text on houses was not retrieved.** https://www.loc.gov/item/05010097 · https://brill.com/display/title/13220
- An Ottoman military survey of 1880 is analysed by Albarqawi (2026?, *J. Architecture & Planning* 38(1):61–75). It may be the best source for the extent of the 1880 city. https://japksu.com/index.php/jap/article/download/595/159

### 2.4 1960s–70s
- No documented 1969 photo was found. A Flickr gallery (Martin Kramer, "Mecca: You don't know what you've got 'til it's gone") shows old houses packed around the mosque, with the Ajyad Fortress on its high hill at upper left. The gallery estimates "1960s or 1970s". **B.** https://www.flickr.com/photos/martin_kramer/galleries/72157627940174432/
- Burton (1850s) already described houses "clustering in amphitheatre shape" above the street, reached by steps. This is the "clinging to the slopes" image. **B.** https://www.gutenberg.org/cache/epub/4658/pg4658.html

### 2.5 Today
- Abraj Al Bait stands on the former Bulbul hill (S). The Jabal Omar hotels stand on the levelled Jabal Omar (W/SW). Royal palaces occupy Abu Qubays (E). Road tunnels run through Khandama (E/SE). The Northern Terraces were built on the Jabal Hindi slopes (N). Sources as in §1.4.
- **Ring roads:** I found no source describing their geometry. Per the atlas warning, model them as roads that follow the valleys and tunnels, **not** as perfect circles. **C.**

---

## 3. Traditional Makkan (Hijazi) house, c. 1800–1900

**Number of storeys**
- Burckhardt (visited 1814, published 1829): "Mekka (like Djidda) contains many houses **three stories** high". The houses are "lofty and built of stone", with "numerous windows that face the streets". **A** (primary text). https://ebooks.adelaide.edu.au/b/burckhardt/john_lewis/arabia/complete.html · https://robindouglas.org/2025/09/13/burckhardt-on-mecca/
- An 1807 traveller (Ali Bey): "three and four stories high, sometimes even more". **B.** https://archive.aramcoworld.com/issue/199304/homes.of.old.makkah.htm
- 1911 Britannica: "all of stone… many four or five storeys high, with terraced roofs and **large projecting windows as in Jidda**". **B.** https://en.wikisource.org/wiki/1911_Encyclop%C3%A6dia_Britannica/Mecca
- Al-Murahhem ("Kharja" paper, Umm Al-Qura Univ.): **4–6 storeys**; Uluengin claimed 7. Omrania: "up to five floors including the roof level". The lower floors were rented to pilgrims during the Hajj. **B.** https://www.researchgate.net/publication/334599271_Kharja_the_Lung_of_the_Traditional_House-The_Case_of_Makkah · https://omrania.com/inspiration/vernacular-architecture-of-makkah/
- **Use for modelling:** 3–4 storeys typical, 5–6 for tall houses near the Haram. **C**, combining the above.

**Floor-to-floor height:** not found. **C: about 3.5–4.0 m.** Reasoning: the rawshan height of 3.0–3.5 m is "consistent with a room's height" (see below), plus about 0.4–0.5 m of timber floor build-up. Aramco World describes the rooms as "long, broad and lofty", with a **second row of smaller windows** above the large ones.

**Walls**
- Stone walls **60–75 cm thick at basement level and about 35 cm on upper floors**, built with mud-based mortar, **plastered on both sides and lime-washed**. Materials were "stone, brick and wood". **A** (one detailed source). https://archive.aramcoworld.com/issue/199304/homes.of.old.makkah.htm
- **Stone type: Makkah used local stone, not Jeddah's coral.**
  - Burckhardt: "few at Mekka are white-washed", and "the dark grey colour of the stone" contrasts with Jeddah's glaring white. (The quote is from search excerpts and could not be fetched verbatim.) **B.**
  - Saudipedia (Makkah Province): *Shamisi stone (al-Qahoot)*, which is "red with a yellowish hue". Bricks were a primary material in Makkah alongside stone; mud brick and basalt were used in Makkah and Taif. *Manqabi/Kashour* coral limestone is also listed for the province, but that applies to the coast (Jeddah). Horizontal **takleelah** timber bands spread loads between floors. **B.** https://saudipedia.com/en/article/4003/culture/cultural-affairs/traditional-architecture-in-makkah-al-mukarramah-province
  - Muqaddasi (10th c.): black and white stone (§2.2).
  - **C:** in 1880 walls showed grey-to-dark local stone (diorite/granodiorite rubble and dressed blocks), with some reddish-yellow Shamisi stone. Rendered façades were off-white to buff lime wash, usually weathered and patchy. Burckhardt says few houses were whitewashed, so many façades were unpainted grey.

**Rawashin (projecting latticed timber windows)**
- Saudipedia: projecting windows/balconies of wooden panels, known since the **12th century**. Three types, the first being *al-Masmat*, which protrudes only slightly. **Colours: natural wood, shades of brown, green.** Makkah's rawashin are "the tallest and largest of their kind", stacked in rows "often from ground floor to upper levels". Benches inside served as seats for older family members. **B.** https://saudipedia.com/en/article/530/culture/cultural-affairs/al-rawashin
- Structure: three parts (lower panel, middle with openings, upper crown) (Al-Murahhem). They sit on **projecting stone corbels** or a projecting base wall ("Kharja" paper). **B.** https://www.witpress.com/Secure/elibrary/papers/ARC10/ARC10048FU1.pdf
- **Dimensions (measured in Jeddah; no Makkah measurements were found):**
  - width **2.4–2.8 m**, depth **0.4–0.6 m** (ISPRS Annals 2013, 3D documentation, https://isprs-annals.copernicus.org/articles/II-5-W1/7/2013/isprsannals-II-5-W1-7-2013.pdf);
  - width about 2.5 m, projection **0.5–0.7 m**, height **3.0–3.5 m** (ISPRS Archives 2013, https://isprs-archives.copernicus.org/articles/XL-5-W2/7/2013/isprsarchives-XL-5-W2-7-2013.pdf);
  - height "usually 3 m, consistent with a room's height", 60 cm outward projection (https://link.springer.com/article/10.1186/s40410-023-00204-6);
  - Nasif House: internally 3.2 × 1 m.
  - **B.** Saudipedia says Makkah's were larger, so a multi-storey stacked rawshan, e.g. 2 storeys × 3.5 m, is plausible for Makkah. **C.**
- **Wood:** mostly **teak**, "or *jawi* wood from Java", sun-dried before use (Al-Murahhem). Imported via Jeddah from India, Indonesia (and Sudan, according to Arab News/Samarkandi). **B.** https://www.arabnews.com/node/1847861/saudi-arabia

**Roof terraces and parapets**
- "The roofs form terraces, surrounded with a wall **about two meters** high, open at certain spaces, occupied by a **railing of red and white bricks** placed symmetrically, leaving holes for air." **B** (Aramco World quoting a historic description). This is the openwork *shurfa* to model: a solid parapet with panels of red/white brick lattice. https://archive.aramcoworld.com/issue/199304/homes.of.old.makkah.htm

**Streets**
- Burckhardt: streets "in general broader than those of eastern cities". 1911 Britannica: "fairly spacious, though ill-kept and filthy". Burton: one main street about 800–900 ft long with high houses on both sides and small lanes branching off. **B.**
- **No widths in metres were found.** **C:** measure them from the 1880 Sadiq Bey and 1880s Snouck photographs, using the rawshan width (about 2.5 m) or a storey (about 3.5–4 m) as a scale bar.

---

## 4. Mid-20th century to modern buildings
- **Abraj Al Bait:** Makkah Royal Clock Tower **601 m, 120 floors**; highest occupied floor **494.4 m**. The other towers (Maqam, Qibla, Marwah, Safa) are about **232 m**. **A.** https://www.skyscrapercenter.com/building/makkah-royal-clock-tower/84 · https://www.skyscrapercenter.com/building/makkah-royal-clock-tower-hotel/84 · https://skyscrapercenter.com/complex/169
- **Jabal Omar towers, Hilton, Swissôtel/Raffles: heights not retrieved** (the search budget ran out). Look them up at https://www.skyscrapercenter.com/city/mecca/buildings and https://awards-api.skyscrapercenter.com/complex/3270 (Jumeirah Jabal Omar).
- **Façade colours:** not researched. **C** (no source): the central-area hotels are mostly beige/cream stone-clad or precast, with grey glazing and green/white Hijazi-style rawashin motifs. Arab News reports that "rawasheen and Hijazi doors are still present on the façades of hotels overlooking the Grand Mosque". https://www.arabnews.com/node/1847861/saudi-arabia
- For the clock-tower district, defer to the agent that covers the mosque and Abraj.

---

## 5. Modern night lighting
- **Grand Mosque:** more than **120,000 lighting units** and **6,900 chandeliers**, moved from oil lamps to "high-efficiency LED". High-intensity lighting in the mataf and mas'a. Run from a central control room. **A** for the counts; **no Kelvin value published**. https://www.spa.gov.sa/en/N2596170 · https://www.arabnews.com/node/1850471/saudi-arabia
- Analogue only: the Prophet's Mosque in Madinah is lit at a uniform **4,000 K** ("neutral, between white and warm sunlight"). **C** for Makkah: assume a neutral white of 4,000–5,000 K for the Haram. https://www.spa.gov.sa/en/N2529004
- **Street lighting:** a 2013 ISS photo (NASA Earth Observatory 81827) describes highways near Mecca with "bright **yellow-orange** lighting", meaning sodium-type lamps around 2013. **B.** https://www.earthobservatory.nasa.gov/images/81827/southwestern-saudi-arabia-at-night
- **LED transition:**
  - Nesma Telecom & Technology won the **Makkah City street-lighting retrofit, 57,765 lamps to LED**, for the national programme Tarshid (undated, B). https://nesma.com/news?company=&page=8&search=&year=
  - Saudi Arabia aims to be the first G20 country with all-LED street lights. https://www.arabnews.com/node/2522371
  - Makkah Municipality installed a new lighting network at Arafat in 2025.
  - **C:** by the 2020s most corridors are white LED, typically 3,000–4,000 K for municipal retrofits, with some orange sodium remaining. The completion status for Makkah was not found.
- **Light following corridors and tunnels:** no source found. **C:** model continuous lines of light along the valley-floor roads and tunnel portals, while the rocky ridges stay dark. The 2013 ISS description of highways as bright lines supports this.
- **Hotel façade lighting:** not researched.

---

## 6. Data availability (no downloads made)
- **AWS Terrain Tiles (`elevation-tiles-prod`, Mapzen/Tilezen Joerd):**
  - Terrarium PNG in EPSG:3857, zoom 0–15. Decode: `(R×256 + G + B/256) − 32768` m.
  - Sources: GMTED at low zooms, then **SRTM**. The docs warn that a z15 pixel (~5 m) usually shows "an **oversampled zoom-12 SRTM value (nominally 30 m)**". Static build, 2017. **A.** https://github.com/tilezen/joerd/blob/master/docs/data-sources.md · https://registry.opendata.aws/terrain-tiles/ (registry page not opened)
  - Effective resolution over Makkah is therefore **SRTM about 30 m**.
  - **Important:** SRTM was flown in **February 2000**, so the tiles show the c. 2000 surface. Bulbul hill and the Ajyad Fortress are still there and Jabal Omar is not yet levelled. That is useful for a "c. 2000" state, but wrong for today. https://en.wikipedia.org/wiki/Shuttle_Radar_Topography_Mission
- **Copernicus GLO-30:**
  - 30 m. **DSM** (includes buildings) from **TanDEM-X 2011–2015**.
  - Free worldwide licence **except Armenia and Azerbaijan**, so Saudi Arabia is covered.
  - AWS bucket `copernicus-dem-30m` (eu-central-1).
  - Accuracy: <4 m LE90 is commonly quoted; the ESA pages label it inconsistently.
  - **A.** https://registry.opendata.aws/copernicus-dem/ · https://dataspace.copernicus.eu/explore-data/data-collections/copernicus-contributing-missions/collections-description/COP-DEM
  - Shows the Abraj towers and partly levelled Jabal Omar as surface.
- **ALOS AW3D30 (JAXA):**
  - About 30 m DSM from ALOS PRISM stereo imagery. **C:** ALOS flew 2006–2011.
  - Current version v4.x. Free, including commercial use; registration required.
  - **B.** https://www.eorc.jaxa.jp/ALOS/en/dataset/aw3d30/aw3d30_e.htm · https://developers.google.com/earth-engine/datasets/catalog/JAXA_ALOS_AW3D30_V4_1
- **OpenStreetMap:**
  - **Coverage of central Makkah could not be checked:** openstreetmap.org was not reachable from this session.
  - Relevant keys: `height` (`building:height` is deprecated) and `building:levels` (above-ground levels only). **A.** https://wiki.openstreetmap.org/wiki/Key:building:height · https://wiki.openstreetmap.org/wiki/Key:building:levels
  - Overpass query to run yourself: `[out:json];way["building"](21.410,39.815,21.435,39.840);out tags center;` then count the ways that have `height` or `building:levels`.
  - Licence **ODbL** (attribution "© OpenStreetMap contributors", share-alike for derived databases).
- **Microsoft Global ML Building Footprints:**
  - Saudi Arabia appears in the changelog: +590k footprints, then 2.5M updated.
  - Heights exist for only 174M of 1.2B footprints globally.
  - **ODbL.** **B.** https://github.com/microsoft/globalmlbuildingfootprints
- **Overture Maps buildings:** includes OSM, Microsoft and Esri heights; **ODbL**. **A.** https://docs.overturemaps.org/guides/buildings

---

## 7. Climate and atmosphere for look development
**Not researched.** The search budget ran out before this item.
- **C, unsourced:** expect frequent dust haze in late spring and summer, with low-contrast, milky skies, and clearer air in winter, especially after rain.
- Look for: the Saudi National Center for Meteorology visibility records for Makkah, and studies of PM10 in Makkah during the Hajj.

---

## Open items / gaps
1. Surveyed mataf/Ka'bah floor elevation.
2. Coordinates of the hill summits, other than Abu Qubays, for exact bearings. Get them from OSM `natural=peak` nodes or the DEM.
3. Snouck Hurgronje's own text on houses; the vantage point of the Sadiq Bey panorama.
4. Heights of the Jabal Omar, Hilton and Swissôtel towers.
5. OSM coverage check.
6. Haze/visibility data.
7. Colour temperature of Makkah's street LEDs.
8. Verbatim checks of the Burckhardt and Saudipedia quotes (saudipedia.com and wikipedia.org have to be allowed in the session's network settings for WebFetch).
