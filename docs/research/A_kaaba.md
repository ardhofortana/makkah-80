# A — The Ka'bah and the objects immediately around it, by era

Research notes for Blender modellers. Compiled 2026-12-20.

**Read this first: how these numbers were gathered**
- In this session WebFetch could not reach `saudipedia.com` or `en.wikipedia.org` (blocked by the network allowlist), so I could not open those pages. Every number tagged with a URL below comes from **search-engine extracts of that page**, not from reading the page myself. Even grade-A items should be checked against the page once someone can open it.
- The shared WebSearch budget ran out partway through. Items 1–7 were researched. Items 8–12 (Zamzam, mataf paving, kiswah, Black Stone, Ottoman lamps) **could not be searched**. What is written for them is unverified background knowledge, marked **"UNVERIFIED"**, with no URL. Do not model from those numbers until someone has checked them.
- Grades: **A** = official or consistent across independent sources. **B** = documented but approximate, or sources conflict (all values listed). **C** = my own estimate or derivation (method stated).
- Cubits: early sources do not agree on one cubit length. Saudipedia notes that historians used "hand cubits" and "iron cubits", so old figures are inconsistent ([Saudipedia dims](https://saudipedia.com/en/article/1241/religion/the-grand-mosque/a-list-of-the-dimensions-of-the-four-sides-of-the-holy-kaaba)). Where I convert, I give a range of **0.46–0.54 m per cubit** (hand cubit to "black" cubit). That range is my assumption (C).

## Top 15 modelling numbers (present structure unless stated)

| # | Item | Value | Grade | Source |
|---|---|---|---|---|
| 1 | NE wall (door wall, Black Stone corner → north corner) | **11.68 m** (Hajj Research Centre blog: 11.6) | B+ | [Saudipedia](https://saudipedia.com/en/article/1241/religion/the-grand-mosque/a-list-of-the-dimensions-of-the-four-sides-of-the-holy-kaaba), [haramexpansion](https://haramexpansion.blogspot.com/2022/04/the-kaaba-building-dimensions.html) |
| 2 | SW wall (Yamani corner → west corner) | **12.04 m** | B+ | same |
| 3 | SE wall (Black Stone corner → Yamani corner) | **10.18 m** | B+ | same |
| 4 | NW wall (Hijr side, north corner → west corner) | **9.90 m** | B+ | same |
| 5 | Height | **13.1 m** (Wikipedia) / **14 m** (EI2 via O'Meara 2020) / 15 m (older popular sources) | B | see §1 |
| 6 | Footprint at the sloping marble base (Shadharwan), "at its widest" | 11.53 × 13.16 × 11.28 × 12.84 m | B | [O'Meara 2020](https://dokumen.pub/the-kaba-orientations-readings-in-islams-ancient-house-9780748699315.html) |
| 7 | Door threshold above floor | **2.22 m** above Shadharwan / **2.25 m** above mataf / 2.13 m | B | §3 |
| 8 | Door (1979 gold door), height × width | **3.10 × 1.90 m** (alt. 3.18 × 1.71 m); depth 0.50 m | B | §3 |
| 9 | Hijr wall height | **~1.30 m** (1.31–1.33; 1.23 m measured inside, early 20th c.) | A− | §4 |
| 10 | Hijr wall thickness | **0.90 m** (SPA 2025) vs 1.44–1.52 m (Rifaat Pasha, early 20th c.) | B | §4 |
| 11 | Hijr depth: Ka'bah NW wall → inner face of Hijr wall at mid-arc | **8.44 m** | B | §4 |
| 12 | Mizab (water spout): total length / embedded / trough | 2.58 m total, 0.58 m embedded (≈2.0 m projects); trough 26 cm wide, sides 23 cm | B | §5 |
| 13 | Maqam Ibrahim from the Ka'bah | **~10–11 m**, east of the door wall, "slightly more than 10 m, leaning east" | B | §7 |
| 14 | Long-axis bearing (long walls NE and SW run along it) | **≈149° / 329° true** (±3°); Black Stone corner points ≈105–110° | C | §2 |
| 15 | Era heights / threshold | Quraysh **18 cubits** → Ibn al-Zubayr **27 cubits** (≈12.4–14.6 m) → al-Hajjaj filled under the east door to **4 cubits** (≈1.8–2.2 m) | B | §1, §3 |

---

## 1. Footprint, height, plan shape, roof

### Present structure (Murad IV rebuild 1630–31, restored 1996)

**Per-wall lengths** (corner to corner, wall body). Saudipedia says these are modern metric measurements. A blog attributes the same set to the Hajj Research Centre, Umm al-Qura University.
- **NE wall (door, Multazam)**, Black Stone corner → "Levantine" corner: **11.68 m** (the blog gives 11.6 m).
- **SW wall (back, Mustajar)**, Yamani corner → "Western" corner: **12.04 m**.
- **SE wall**, Black Stone corner → Yamani corner: **10.18 m**.
- **NW wall (Hijr side, carries the Mizab)**, "Levantine" corner → "Western" corner: **9.90 m**.
- Sources: [Saudipedia EN](https://saudipedia.com/en/article/1241/religion/the-grand-mosque/a-list-of-the-dimensions-of-the-four-sides-of-the-holy-kaaba), [Saudipedia AR](https://saudipedia.com/قائمة-أبعاد-الجهات-الأربع-للكعبة-المشرفة), [haramexpansion blog](https://haramexpansion.blogspot.com/2022/04/the-kaaba-building-dimensions.html). The same set is repeated by [islamcontent PDF](https://islamcontent.com/storage/contents/18390/en-the-honourable-kaaba.pdf) and [WikiHaj](https://en.wikihaj.com/index.php?mobileaction=toggle_view_desktop&title=Ka%27ba). WikiHaj prints "12.4", which is probably a typo for 12.04. Grade **B+**: one measurement set, repeated widely.
- **Naming trap:** in this list Saudipedia calls the **north** corner "Levantine (Shami)" and the **west** corner "Western". The more common convention calls the north corner **Iraqi** and the west corner **Shami** ([Wikidata Q4115878](https://www.wikidata.org/wiki/Q4115878)). Map the walls by geometry, not by corner name.
- Saudipedia also lists two "inner" figures: centre of Yamani wall → centre of Levantine wall **10.15 m**, and centre of Eastern wall → centre of Western wall **8.10 m**. These imply walls roughly 0.8–1.0 m thick. That thickness is my inference (C).

**Conflicting sets (do not mix them with the above):**
- Wikipedia infobox: **12.86 × 11.03 m**, height **13.1 m** ("some claim 12.03 m"), from search extract of [Wikipedia](https://en.wikipedia.org/wiki/Kaaba). [Al Jazeera 2026](https://www.aljazeera.com/features/2026/5/25/whats-inside-the-kaaba-and-what-covers-it-the-story-of-the-kiswah) repeats ~13.1 × 12.8 × 11.03 m.
- O'Meara, *The Ka'ba Orientations* (Edinburgh UP 2020), citing EI2: "an irregular oblong, with a height of **14 m** and a sloping base that measures at its widest **11.53 × 13.16 × 11.28 × 12.84 m**", and names that sloping marble base the Shādharwān ([dokumen.pub copy](https://dokumen.pub/the-kaba-orientations-readings-in-islams-ancient-house-9780748699315.html)).
- Al Jazeera Arabic encyclopedia and an Islamonweb fatwa: Multazam side **12.84**, Hijr side **11.28**, Yamani corner → Hijr side **12.11**, Yamani → "Shami" **11.52** ([ajnet](https://www.ajnet.me/encyclopedia/2015/9/6/الكعبة-المشرفة), [Islamonweb](https://en.islamonweb.net/fatwa-on-web/general/33-31)).
- My interpretation (C): the 12.84/11.28 family is the **base including the Shadharwan**, and the 11.68/9.90 family is the **wall body**. Pairing them (NE 11.68→12.84, SW 12.04→13.16, NW 9.90→11.28, SE 10.18→11.53) gives differences of 1.1–1.4 m. That is consistent with Shadharwan widths of 39–87 cm per side (§6).
- **Recommendation:** model the wall body from the Saudipedia set and add the Shadharwan as a separate flared skirt.

**Height:** 13.1 m ([Wikipedia](https://en.wikipedia.org/wiki/Kaaba)); 14 m (O'Meara/EI2; a kiswah vendor blog calls 14 m the "official 2018" height, [kiswahalkabah](https://www.kiswahalkabah.com/blog/our-blog-1/how-tall-is-the-kaaba-complete-dimensions-structure-and-fascinating-facts-51), weak source); 15 m ([marefa](https://www.marefa.org/الكعبة_المشرفة), [New World Encyclopedia](https://www.newworldencyclopedia.org/entry/Kaabah)). Grade **B**. Part of the spread probably comes from the reference level (the mataf floor has been raised and re-paved over time) and from whether the parapet is included. That explanation is my inference.

**Not a true rectangle:** opposite walls differ (11.68 vs 12.04 m; 10.18 vs 9.90 m). King gives the side ratio as about 8:7 ([Muslim Heritage](https://muslimheritage.com/sacred-geography/)). No source I reached gives a diagonal or corner angle, so the quadrilateral is under-determined. As an estimate (C), I fixed a 90° angle at the Black Stone corner and closed the shape with the four Saudipedia sides. The other angles come out at north 92.1°, west 89.3°, south 88.6°, with diagonals E–W 15.58 m and N–S 15.49 m. Corner coordinates relative to the centroid (x = east, y = north, metres, long axis at 329°):

| Corner | x | y |
|---|---|---|
| E (Black Stone) | +7.36 | −2.50 |
| N (Iraqi) | +1.34 | +7.51 |
| W (Shami) | −7.32 | +2.72 |
| S (Yamani) | −1.37 | −7.74 |

**Interior:** three wooden pillars, about 9 m ([WikiShia](https://en.wikishia.net/view/Ka'ba)). Inside, a door called Bab al-Tawbah leads to the roof stair; Saudipedia has an article on the gold in it ([Saudipedia](https://saudipedia.com/en/what-is-the-weight-of-the-gold-in-the-door-of-al-kaaba-al-musharrafa-and-bab-al-tawbah)).

**Roof and parapet:** I found no sourced dimensions. UNVERIFIED: a flat roof with a low parapet; the kiswah is fixed along the roof edge.

**1996 restoration (1417 AH, King Fahd):** roof, columns, walls, marble floor, internal stair, Shadharwan, Mizab and Hijr were all restored. The source is a search extract from either [qr.biennale.org.sa/mizab-spout](https://qr.biennale.org.sa/mizab-spout/) or [islamonweb.net/kaba](https://en.islamonweb.net/kaba); I could not open either to tell which. Grade B.

### Quraysh building (c. 605–608 → 683)
- Before this rebuild the sanctuary was "a small roofless enclosure with four walls, built of rough stone laid dry." The Quraysh rebuild used **alternating courses of teak and stone up to the top**, known from al-Azraqi's account of the 683 fire. Creswell reconstructs the timber courses as plastered over, not exposed ([Creswell, "The Ka'ba in A.D. 608", *Archaeologia* 94](https://www.cambridge.org/core/journals/archaeologia/article/abs/ivthe-kaba-inad-608/652CE58FCA029CE44E19F2016B276879)). Grade A− for the method of construction.
- Timber came from a Greek ship wrecked at Shu'ayba; the carpenter is named as Baqum (described as Coptic, or as a Roman). Source: search extract of Ibn Ishaq's account; it was among the results for the Creswell query but not tied to a specific page.
- **Height: 18 cubits** (≈8.3–9.7 m at 0.46–0.54 m). Sources: [dompetdhuafa](https://www.dompetdhuafa.org/en/the-history-of-kaaba-construction-and-its-renovation-over-time/) (weak) and [islam101](http://islam101.com/hajj/kabaHistory.htm). Grade B.
- **Plan:** the Quraysh left part of the Hijr outside the building for lack of funds. The hadith of 'A'isha gives this reason and also says they raised the door so they could admit whom they wished ([Sahih Muslim 1333](https://sunnah.com/muslim:1333f)). The excluded strip was about **6 cubits (and a span)**; see Ibn al-Zubayr below.
- Al-Azraqi's side figures, **NE 32, NW 22, SW 31, SE 20 cubits** (proportion about 3:2), are cited by Creswell for the *earlier* enclosure, the one that included the Hijr strip ([resolve.cambridge.org](https://resolve.cambridge.org/core/journals/archaeologia/article/ivthe-kaba-inad-608/652CE58FCA029CE44E19F2016B276879); also [alukah PDF](https://www.alukah.net/books/files/book_10854/bookfile/kaaba.pdf)). A rough check (C): taking ~6.5 cubits off the NE and SW walls gives 25.5/22/24.5/20 cubits. At about 0.46 m per cubit that is 11.7/10.1/11.3/9.2 m, close to the modern 11.68/9.90/12.04/10.18 m. So the Quraysh-era footprint can reasonably be modelled the same as today's.
- A fringe video uses these cubits to argue for Petra ([nabataea.net](https://nabataea.net/cinema/archeologyislam/archeology-and-islam-4-measuring-kaba/)). It is not a reliable source; I list it only because it converts at 0.4572 m per cubit.

### Ibn al-Zubayr (683/684–692)
- Rebuilt on the "Abrahamic" foundation, bringing about **6 cubits and a span** of the Hijr inside the building ([tqmagazine](https://www.tqmagazine.net/Details.aspx?id=292)). Hadith commentary also gives: Mizab to the Hatim wall 17 cubits, of which the wall is 2⅓ cubits thick and 15 cubits lie inside ([tohed, Nasa'i 2913 commentary](https://en.tohed.com/hadith/nasai/2913)).
- **Height raised by 9 cubits to 27** (≈12.4–14.6 m). This is the best-known report ([withprophet](https://www.withprophet.com/ar/بنيان-الكعبة-وقضية-التحكيم_256); Creswell abstract). Variants: "+10 cubits", from Muslim via 'Ata' ([muarrikh](https://muarrikh.com/pages/topics/bna621-alkyb629-fi-al625slam.php)); and a Shi'i report giving Ibn al-Zubayr 18 cubits and al-Hajjaj 27 ([alkafeel](https://alkafeel.net/islamiclibrary/hadith/wasael-13/wasael-13/v11.html)). Grade B.
- **Plan in metres (C):** today's footprint with the NE and SW walls lengthened about 3 m north-westward, into what is now the Hijr. That is 6 cubits and a span at 0.46–0.54 m per cubit ≈ 2.9–3.4 m. The Hijr strip beyond that stayed open.

### Al-Hajjaj (692/693–694)
- On orders from 'Abd al-Malik he demolished **6 cubits (some say 6 cubits and a span)** on the Hijr side, rebuilt the NW wall on the Quraysh foundation, blocked the west door, and filled under the east door ([areq](https://areq.net/m/الكعبة.html), [alwatanvoice](https://www.alwatanvoice.com/arabic/news/2008/12/05/133540.html), [al-Madina](https://www.al-madina.com/article/630856)). Grade B.
- Height stayed at 27 cubits under the standard account. A widely repeated claim is that the rest of the fabric remained Ibn al-Zubayr's (search extract, [bible.ca](https://www.bible.ca/islam/islam-kaba-history.htm) / [islam101](http://islam101.com/hajj/kabaHistory.htm), weak sources). Grade B−.

---

## 2. True orientation (correcting the simplified atlas)

- **Corners face roughly the cardinal directions** ([Smarthistory](https://smarthistory.org/?p=1244), [Wikidata](https://www.wikidata.org/wiki/Q4115878)):
  - **Black Stone corner (Rukn al-Aswad)** = east.
  - **Rukn al-Iraqi** = north.
  - **Rukn al-Shami** = west.
  - **Rukn al-Yamani** = south.
  - Grade A for which corner is which. The Ministry of Hajj is quoted, second-hand, with the same scheme.
- **Walls:**
  - **Door and Multazam on the NE wall**, between the Black Stone (E) and Iraqi (N) corners, close to the Black Stone end ([WikiShia](https://en.wikishia.net/view/Ka'ba)).
  - **Hijr and Mizab on the NW wall**, between the Iraqi (N) and Shami (W) corners.
  - **Mustajar and the blocked west door on the SW wall**, near the Yamani corner, "directly behind" the door (extract of [duas.org](https://www.duas.org/mobile/hajj-umra-duas.html)).
  - **SE wall** between the Yamani and Black Stone corners.
- **Axis alignment** (Hawkins & King 1982, *J. Hist. Astronomy* 13: 102–109, not read directly): the **long axis points to the rising of Canopus**, within about 2° for around the 1st century CE. The **short axis** points roughly to summer-solstice sunrise and winter-solstice sunset, but "several degrees off" ([King, Muslim Heritage](https://muslimheritage.com/sacred-geography/), [King PDF](https://muslimheritage.com/wp-content/uploads/2024/11/king-kaaba-061124.pdf)).
- **Bearing (my calculation, C):** at latitude 21.4225° N, Canopus (declination about −52.6°) rises at azimuth **≈148.6°** on a flat horizon with no refraction. Summer-solstice sunrise is at ≈64.7°. Taking the long axis as ≈149°/329° (±3°):
  - The long walls (NE, SW) run along about 329°–149°.
  - The **door wall faces about 59° (ENE)**; the NW (Hijr) wall faces about 329° (NNW); the SW wall about 239°; the SE wall about 149°.
  - From the centroid, the corners point to: **Black Stone ≈105–110° (ESE)**, Iraqi ≈10–15°, Shami ≈285–290°, Yamani ≈190°.
  - **Check this against an orthophoto or OpenStreetMap before final layout.** I could not reach OSM from here.
- **How the atlas differs from reality.** The atlas says "door on the east side, Black Stone at the south-east corner". That is the real building **rotated about 30° clockwise**, with its walls squared to the cardinal directions. In reality:
  1. The door wall faces **north-east (ENE, ~59°)**, not east.
  2. The Black Stone sits at the **east corner**, where the NE and SE walls meet. That corner points ESE (~105–110°), not SE (135°).
  3. The Hijr lies off the **north-west wall**, not the north wall.
  4. The Yamani corner points about due south (~190°), not south-west.

## 3. Door(s), Multazam

| Era | Doors | Threshold height | Leaf height | Grade |
|---|---|---|---|---|
| Quraysh | 1, NE wall | raised "so they could admit whom they wished" ([Sahih Muslim 1333](https://sunnah.com/muslim:1333f)); height in cubits not found | not found | A (raised) / – |
| Ibn al-Zubayr | **2, at ground level, east (NE wall) and west (SW wall)** | 0 | **11 cubits** (≈5.1–5.9 m) ([al-Madina](https://www.al-madina.com/article/630856)) | B |
| Al-Hajjaj → today | West door blocked; east door kept | filled to **4 cubits** (≈1.8–2.2 m), some say 4 cubits and a span ([alwatanvoice](https://www.alwatanvoice.com/arabic/news/2008/12/05/133540.html), [al-Madina](https://www.al-madina.com/article/630856)) | **6 cubits 10 fingers** (al-Madina) | B |
| Present | 1 | **2.22 m above Shadharwan** ([Islamweb](https://islamweb.net/ar/print.php?id=217237), Haramain portal via [Ahram](https://gate.ahram.org.eg/News/4843828.aspx)); **2.25 m above mataf** ([al-Madina](https://www.al-madina.com/article/630856), [Saudi Gazette](https://saudigazette.com.sa/article/659671)); 2.13 m / 7 ft ([Ihramos](https://ihramos.com/en/places/door-of-kaaba)) | see below | B |

- **The 1979 gold door** (King Khalid; installed 13 Oct 1979 per [Madain Project](https://madainproject.com/door_of_the_kabah)):
  - Size **3.10 m × 1.90 m** ([Saudi Gazette](https://saudigazette.com.sa/article/659671), [Ihramos](https://ihramos.com/en/places/door-of-kaaba); al-Madina says "nearly 2 m" wide), **0.50 m** deep. The alternative figure **3.18 × 1.71 m** comes from Islamweb and the Haramain portal. Grade B.
  - Gold: about **280 kg** at 99.99%. The goldsmith's Wikipedia page says 300 kg ([Ahmad bin Ibrahim Badr](https://en.wikipedia.org/wiki/Ahmad_bin_Ibrahim_Badr)).
  - Construction is disputed: solid gold over a steel/teak frame ([kaabakiswa](https://kaabakiswa.com/golden-kaaba-door-history-design-weight/)) versus "2.5 cm aluminium coated with gold-dipped silver plates" ([IslamicLandmarks](https://www.islamiclandmarks.com/makkah-haram-sharief/door-of-kabah)). For rendering: a gold door with two leaves.
- **Blocked west door:** its outline shows on the SW wall when the kiswah is raised ([Makkah newspaper](https://makkahnewspaper.com/article/610133/%D8%A7%D9%84%D8%A8%D9%84%D8%AF/%D8%A5%D8%AD%D8%B1%D8%A7%D9%85-%D8%A7%D9%84%D9%83%D8%B9%D8%A8%D8%A9-%D9%8A%D9%83%D8%B4%D9%81-%D9%85%D9%84%D8%A7%D9%85%D8%AD-%D8%A8%D8%A7%D8%A8%D9%87%D8%A7-%D8%A7%D9%84%D8%BA%D8%B1%D8%A8%D9%8A), [Al Arabiya 2018](https://www.alarabiya.net/saudi-today/2018/08/22/قصة-باب-الكعبة-الثاني-الذي-ظهر-في-المشهد-المهيب-)). This is optional detail for close-ups.
- **Multazam:** the stretch of the NE wall between the Black Stone corner and the door ([WikiShia](https://en.wikishia.net/view/Ka'ba)). Width UNVERIFIED (about 2 m is commonly said; C).

## 4. Hijr Isma'il / Hatim

- **Shape:** a low, semicircular (horseshoe) wall opposite the NW wall, open at both ends. Material: **polished white marble** ([SPA 2025](https://spa.gov.sa/en/N2536968)).
- **Height:** ~1.3 m ([SPA](https://spa.gov.sa/en/N2536968)); 1.31 m ([WikiShia AR](https://ar.wikishia.net/view/حجر_إسماعيل)); up to 1.32 m ([Wikipedia](https://en.wikipedia.org/wiki/Hijr_Ismail)); 1.33 m ([Wikiwand](https://www.wikiwand.com/en/Hijr_Ismail)). Ibrahim Rifaat Pasha measured **1.23 m on the inside** (early 20th c., via [Okaz](https://www.okaz.com.sa/article/864789)). Grade A− (≈1.3 m).
- **Thickness:** **0.90 m** ([SPA](https://spa.gov.sa/en/N2536968), Wikiwand) versus 1.5 m ([WikiShia AR](https://ar.wikishia.net/view/حجر_إسماعيل)) versus Rifaat Pasha **1.52 m at the top, 1.44 m at the base** ([Okaz](https://www.okaz.com.sa/article/864789)). Grade B. This may be a real change between eras (early 20th c. vs today) or a difference in measurement method; that explanation is my inference. Use 0.90 m for present-day and about 1.5 m for Ottoman/1900s scenes (C).
- **Depth:** mid-point of the Ka'bah's NW wall → mid-point of the Hijr wall's inner face = **8.44 m** ([WikiShia EN](https://en.wikishia.net/view/Hijr_Isma'il), AR); "about 8.4 m per Saudi references" ([wadanago](https://wadanago.com/blog/hijr-ismail-hatim)). Ihramos says about 2 m ([Ihramos](https://ihramos.com/en/glossary/hateem)), which is clearly an error. Grade B.
- **Openings** (Rifaat Pasha via [Okaz](https://www.okaz.com.sa/article/864789)): **2.30 m and 2.23 m** wide; "distance between its two ends 8 m". Okaz also gives "ground distance between the Ka'bah's north wall and the Hijr 12 m", whose meaning is unclear. Grade B, period: early 20th century.
- **Modelling note (C):** a depth of 8.44 m is greater than half the 9.90 m wall, so the plan is a **stretched U**: two short straight legs plus a semicircular end, not a semicircle drawn on the wall line.
- **Ibn al-Zubayr enclosure:** about 6 cubits and a span of the Hijr (≈2.9–3.4 m) was built into the Ka'bah from 684 to 693 (see §1).

## 5. Mizab (water spout)

- **Position:** top of the **NW (Hijr) wall**, at mid-length, discharging into the Hijr (Wikipedia, extract of [Mizab al-Rahma](https://en.wikipedia.org/wiki/Mizab_al-Rahma)). Grade A.
- **Present (1417 AH / 1996, King Fahd, 24-carat gold):**
  - Length **2.58 m**, of which **0.58 m** is embedded in the roof wall, so about **2.00 m projects** (my arithmetic).
  - Trough floor **26 cm** wide, sides **23 cm** high.
  - Sources: [al-Jazirah 2020](https://www.al-jazirah.com/2020/20200612/so1.htm), [Saudipedia AR](https://saudipedia.com/article/4570/%D8%B4%D8%A4%D9%88%D9%86-%D8%AF%D9%8A%D9%86%D9%8A%D8%A9/%D8%A7%D9%84%D9%85%D8%B3%D8%AC%D8%AF-%D8%A7%D9%84%D8%AD%D8%B1%D8%A7%D9%85/%D9%85%D9%8A%D8%B2%D8%A7%D8%A8-%D8%A7%D9%84%D9%83%D8%B9%D8%A8%D8%A9).
  - Conflicts: 2.53 m (elsewhere on Saudipedia); 25 cm × 16 cm ([Al Arabiya 2018](https://www.alarabiya.net/saudi-today/2018/11/19/%D8%AA%D8%B9%D8%B1%D9%81-%D8%B9%D9%84%D9%89-%D9%82%D8%B5%D8%A9-%D9%88%D9%85%D9%88%D8%A7%D8%B5%D9%81%D8%A7%D8%AA-%D8%A3%D8%B5%D8%BA%D8%B1-%D9%82%D8%B7%D8%B9%D8%A9-%D9%81%D9%8A-%D8%A7%D9%84%D9%83%D8%B9%D8%A8%D8%A9-%D8%A7%D9%84%D9%85%D8%B4%D8%B1%D9%81%D8%A9)). Grade B.
- **Ottoman (1859/60 → 1996):** Sultan Abdulmejid's spout, commissioned in 1273 AH (1856–57) and installed in 1276 AH (1859–60). It had solid gold plaques pinned onto a **teak box lined with lead**. It replaced a spout put up about 250 years earlier ([Islamic Arts Biennale](https://qr.biennale.org.sa/mizab-spout/)). Grade A−.
- **Earlier spouts** (Quraysh, Umayyad, Abbasid): material not found. The Quraysh building was the first roofed one (Creswell), so a spout from 608 onward is plausible (C).

## 6. Shadharwan (marble base skirt)

- A sloped (*musannam*) marble skirt along the foot of the walls on **three sides, not on the Hijr side**. It carries **brass rings that tie down the kiswah**: 41 rings in one account, 55 in another ([Okaz](https://www.okaz.com.sa/article/608907), [Okaz](https://www.okaz.com.sa/article/575471), [makkawi](https://www.makkawi.info/Article/890)). WikiHaj says it is also absent under the door ([WikiHaj](https://en.wikihaj.com/view/Shadharwan)).
- **Dimensions conflict.** Grade B; model as a slope about 25–50 cm high and 40–90 cm wide.
  - Rifaat Pasha (early 20th c., via Okaz/makkawi), height × width per side, using his side labels: north **50 × 39 cm**, west **27 × 80 cm**, south **24 × 87 cm**, east **22 × 66 cm**.
  - Other sources: 13 cm high × 45 cm wide; 68–77 cm high × 52–54 cm wide (odd); **35 cm high, average 30 cm wide** ([tohed commentary](https://en.tohed.com/hadith/muslim/3249/)); "25 cm base projecting 35 cm" ([religion.fandom](https://religion.fandom.com/wiki/Kaaba)).

## 7. Maqam Ibrahim

- **Position:** opposite the door, on the east/NE side. "Slightly more than 10 m, inclined to the east" (government media centre, [vpc.media.gov.sa](https://vpc.media.gov.sa/Home/News?id=7a8dbdcf-8a77-44b1-e93a-08db7437fc38)). The Haramain presidency gives **10–11 m east** of the Ka'bah ([Youm7](https://www.youm7.com/story/2024/6/12/%D9%85%D9%82%D8%A7%D9%85-%D8%A5%D8%A8%D8%B1%D8%A7%D9%87%D9%8A%D9%85-%D8%A2%D9%8A%D8%A9-%D8%A8%D9%8A%D9%86%D8%A9-%D9%88%D9%85%D8%B5%D9%84%D9%89-%D9%84%D9%84%D8%B7%D8%A7%D8%A6%D9%81%D9%8A%D9%86-%D9%88%D8%A7%D9%84%D8%B9%D8%A7%D9%83%D9%81%D9%8A%D9%86-%D9%88%D8%A7%D9%84%D8%B1%D9%83%D8%B9-%D8%A7%D9%84%D8%B3%D8%AC%D9%88%D8%AF/6606969)). Other figures: 13 m ([WikiShia](https://en.wikishia.net/view/Maqam_Ibrahim_(a)), possibly the historical position); 15.40 m (Turkish heritage inventory, [kulturenvanteri](https://kulturenvanteri.com/en/yer/makam-i-ibrahim-binasi/), probably the old building). Grade B. The reference point (door wall or Shadharwan) is not stated.
- **Stone:** about 40–50 cm ([hajinformation](https://www.hajinformation.com/makkah/maqam-ibrahim)), set in a gold-plated metal frame.
- **Enclosure by era:**
  - **Before 1967:** a larger domed building over the stone. It was removed on **17 Oct 1967** (1387 AH, King Faisal) after a Muslim World League agreement, and replaced by a small **hexagonal glass-fronted** cover ([kulturenvanteri](https://kulturenvanteri.com/en/yer/makam-i-ibrahim-binasi/), [vpc.media.gov.sa](https://vpc.media.gov.sa/Home/News?id=7a8dbdcf-8a77-44b1-e93a-08db7437fc38)). Grade A− for the event. No dimensions found for the old building.
  - **From 24 Jan 1997 (King Fahd):** a new enclosure of high-grade brass with glass ([kulturenvanteri](https://kulturenvanteri.com/en/yer/makam-i-ibrahim-binasi/), [vpc.media.gov.sa](https://vpc.media.gov.sa/Home/News?id=7a8dbdcf-8a77-44b1-e93a-08db7437fc38)). The inventory describes it as "elliptical north–south, height 3.5 m, width 1.7 m". Grade B; one source only, and the 3.5 m probably includes the base.

## 8. Zamzam well (not researched: search budget ran out)

UNVERIFIED (C), to check against Saudipedia "Zamzam Well" and GAH:
- The well lies **east of the Ka'bah**, about 20 m away (often given as 21 m); about 30 m deep.
- Ottoman period: a building over the well whose upper storey served as the Shafi'i muezzin's station, with a pair of domed service buildings nearby. These are visible in 1880s photographs (Sadiq Bey, Snouck Hurgronje).
- Saudi era: the building was removed in the 1960s and the well-head moved below the mataf, reached by stairs (separate men's and women's basements with taps). The basement was closed and paved over in the early 2000s. Today nothing is visible on the mataf except the water taps and dispensers elsewhere.
- **No numbers here are sourced.**

## 9. Mataf paving and extent (not researched)

UNVERIFIED (C):
- Early periods: sand and gravel.
- Ottoman: a paved oval mataf of polished stone/marble, with gravel (*hasba*) courtyard areas crossed by paved causeways to the gates.
- Later: white heat-reflective marble (reported as Thassos, Greece) from the late 1970s–80s.
- 2013–2016: mataf expansion, with a temporary ring bridge, removed in 2016.
- Mataf extents at given dates were not found. The arcades/expansion agent may have them.

## 10. Kiswah (not researched)

UNVERIFIED (C), to check against Saudipedia "Al-Kaaba's Kiswa" and Arab News:
- Made of about 47 vertical silk strips, each about 14 m long and about 1 m wide; black-dyed silk with gold- and silver-plated thread; lined with cotton.
- Belt (*hizam*): about 95 cm wide, about two-thirds of the way up (around 9 m).
- Door curtain (*sitara*): about 7.5 × 4 m.
- Fixed to rings at the roof edge and tied down to the Shadharwan rings at the base (the base rings are sourced in §6).
- Before Hajj it is raised about 3 m and the exposed band is covered with white cotton about 2.5 m wide.
- It has been replaced on 1 Muharram since 2022; before that, on 9 Dhu al-Hijjah.
- Historical colours: striped Yemeni cloth (early); white Egyptian *qubati* (Rashidun); under al-Ma'mun, red brocade, white *qubati* and white brocade at different seasons; black from the late Abbasid period (al-Nasir) onward. The kiswah was sent from Egypt from the Mamluk period until 1962.

## 11. Black Stone (not researched)

UNVERIFIED: set in the east corner. The height of its centre above the mataf is given as about 1.1 m in some sources and about 1.5 m in others; this conflict needs checking. It sits in a silver frame that has been renewed several times since antiquity. No frame dimensions found.

## 12. Ottoman lamps and pebble areas (not researched)

UNVERIFIED: 19th-century descriptions and photographs (Burton 1853; Snouck Hurgronje; Sadiq Bey 1880) show a ring of slender metal posts around the paved mataf, joined by bars hung with glass oil lamps. My recollection of Burton is 32 posts with several lamps between each pair; this needs checking against the text. Gravel areas lay beyond the mataf. These posts were removed in the Saudi era.

**Era-visibility checklist for nearby objects** (from §7–§9, all UNVERIFIED except the Maqam building's removal in 1967): Maqam building (to 1967); Zamzam building (to the 1960s); Ottoman lamp posts (to the Saudi era); gravel courtyard (to the Saudi marble paving); temporary mataf bridge (2013–2016).
