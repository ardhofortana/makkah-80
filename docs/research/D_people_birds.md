# D — People and birds: tawaf crowd behaviour, clothing by era, rock pigeons

Research for the Ka'bah reconstruction film (Blender). Topic D: crowd motion, clothing silhouettes, body dimensions, pigeons, ambient sound.
Compiled 2026-12-20.

**Certainty grades:** **A** = measured, and sources agree · **B** = documented but approximate or conflicting (range given) · **C** = reasoned estimate (method stated) · **NF** = not found.

> **Limits of this research (please read).** In this session WebFetch was blocked for every host I tried (gkstill.com, arxiv.org, saudipedia.com, scirp.org), and the shared web-search budget ran out before I finished. Every number below comes from search-engine summaries and snippets of the cited pages, not from reading the full PDFs. The URLs are the pages those snippets came from. Before the simulation is locked, someone should check the starred (★) values against the primary PDFs: Dridi 2015, Koshak & Fouda 2008, Nagy 2010, Dial & Biewener 1993.

---

## 0. Key simulation parameters (summary table)

| Parameter | Value | Grade | Source (details in sections) |
|---|---|---|---|
| Tawaf direction | anticlockwise seen from above; Ka'bah on walker's left; 7 circuits starting and ending at the Black Stone line; path outside the Hijr | A | haj.gov.sa/en/Hajj/Tawaf |
| Peak density, inner mataf (Hajj/Ramadan) | 7–8 p/m², locally >9 p/m² at the Black Stone corner | B ★ | Dridi 2015; HRC via K. Still |
| Density gradient | ~6–7 p/m² at the wall → ~1 p/m² at ~40 m from the Ka'bah | B | quoted in Dridi 2015 (secondary) |
| Mean speed near the Ka'bah wall | 0.33 m/s (0.3267) | B ★ | Dridi 2015 (Hajj 2009 video) |
| Speed at the outer edge of the mataf | ~1.08 m/s | B ★ | Dridi 2015 (in one summary only) |
| GPS-measured tawaf speed range | 0.27–0.73 m/s (zone means 0.86–2.64 km/h, i.e. 0.24–0.73 m/s) | B ★ | Koshak & Fouda 2008 |
| Free-flow walking speed (unimpeded adults) | 1.30–1.46 m/s (Weidmann v₀ = 1.34) | A | gait literature; Weidmann 1993 |
| Time for 7 circuits | ~22–28 min at peak (computed); 10.4 min fastest to 50 min slowest (SimWalk) | C / B | §1.5 |
| Crowd angular velocity | ≈0.026–0.033 rad/s (1.5–1.9 °/s), almost the same at every radius | C | computed in §1.5 |
| Mataf throughput | ~30,000–52,000 tawafs/h (pre-2013 studies) | B | K. Still; DES papers |
| Sa'i one-way length | ~394–395 m (some sources say ~450 m); 7 legs ≈ 2.76 km | B | MoHU via secondary sources; Saudi official |
| Sa'i "green section" (men jog) | ~50 m (sources give 50–100 m) | B | guides; Islamweb |
| Sa'i average pace including stops | ≈0.9 m/s (2.76 km in ~51 min) | C | computed |
| Body ellipse (planning) | 0.60 m × 0.45 m (≈0.21 m²) | A | Fruin 1971, via secondary sources |
| Height, global mean | men ≈171 cm, women ≈159 cm | A | NCD-RisC (eLife 2016) |
| Comfortable gait | 1.32 m/s, 118 steps/min, step 0.67 m | A/B | gait studies |
| Gait in dense crowd | step length falls a lot, cadence falls a little (−75 % vs −33 % over 0.46→2.28 ped/m) | B | Jelić 2012; Zeng 2018 |
| Women among pilgrims (Hajj 2024) | 47.7 % (875,027 of 1,833,164) | A | GASTAT |
| Pigeon length / span / mass | 30–35 cm / 62–68 cm (to 72) / 238–380 g | A | Wikipedia (rock dove); Wildlife Trusts; BTO |
| Pigeon wingbeat, level flight | 8.6 ± 0.3 Hz at 6–9 m/s | A ★ | Dial & Biewener 1993 |
| Pigeon wingbeat, take-off | ~20 % higher than level flight (≈10 Hz) | B / C | Dial 1992, cited in Berg & Biewener 2010 |
| Pigeon wingbeat, long cruise | <6 Hz solo, >6 Hz in flocks | B | Tyson 2013 thesis; Taylor 2019 |
| Pigeon cruising airspeed | 15–20 m/s (mean 19.9 ± 2.6 m/s, max 23 m/s) | A/B | R. Soc. Open Sci. 2021 |
| Flock leader→follower delay | 0.33–0.38 s (SD 0.2–0.27 s) | A ★ | Nagy et al. 2010, Nature |
| Haram pigeon colour | "grayish-green or bluish-white"; "gray with shades of green" | B | Saudipedia; Arab News |

---

## 1. Tawaf crowd dynamics

### 1.1 Densities
- **Peak near the Ka'bah: 8 p/m².** Haj Research Centre (HRC) studies found that peak-season density "reaches 8 persons per square meter … close to the Ka'abah not the overall density". **B.** Source: Keith Still, "Modelling Tawaf" — https://www.gkstill.com/CV/Projects/Tawaf.html
- **Dridi's Hajj 2009 video study** (27 Nov 2009) reports 7–8 p/m² as its registered maximum, "extreme levels (8–9 persons/m²) on the inner Mataf", and over 9 p/m² at the Black Stone corner. Density falls as distance from the Ka'bah wall grows. **B ★.** Dridi, *Current Urban Studies* 3 (2015) 35–53 — https://www.scirp.org/html/5-1150118_55150.htm ; arXiv 1407.2044 — https://arxiv.org/html/1407.2044 ; density-vs-distance figure — https://www.researchgate.net/figure/Decrease-of-pedestrian-density-on-the-Mataf-Area-as-function-of-the-distance-from-the_fig6_278713644
- **Radial profile:** "6 to 7 people per square meter near the Kaaba to 1 person per square meter in a distance of about 40 meters". This is cited in Dridi's introduction from another source, so it is secondary. **B.**
- **Simulation maxima:** Virtual Tawaf (UNC) reached 7.3 agents/m² (http://gamma.cs.unc.edu/LARGE/papers/virtualTawaf.pdf). A spiral-path agent model cut density from 8.8 to 4.2 p/m² and completion time from 60.1 to 38.0 min (https://eprints.whiterose.ac.uk/91035/8/WRRO_91035.pdf). **B** (both are models).

### 1.2 Speed against density

**Measured mataf data points:**

| Location / condition | Speed | Grade | Source |
|---|---|---|---|
| Near the Ka'bah wall, Hajj 2009, ~7–8 p/m² | 0.327 m/s mean | B ★ | Dridi 2015 (fig.) https://www.researchgate.net/figure/Pilgrims-walking-speeds-in-the-Mataf-area-near-the-Kaaba-wall-The-average-walking_fig13_263773605 |
| Edge of the mataf | ~1.08 m/s | B ★ (only one summary gave this) | Dridi 2015 |
| GPS loggers, Hajj 2004, 7 zones | slowest zone 0.86 km/h (0.24 m/s) on 10 Dhu al-Hijja; 3-day mean of slowest zone 0.98 km/h (0.27 m/s); fastest zone 2.64 km/h (0.73 m/s) — another summary says 2.94 km/h | B ★ | Koshak & Fouda 2008 https://papers.cumincad.org/data/works/att/ddss2008-08.content.pdf ; https://www.academia.edu/4078206/ |
| Same data as summarised by Virtual Tawaf | 0.27–0.73 m/s | B | http://gamma.cs.unc.edu/LARGE/papers/springerTawafChapter.pdf |
| Cellular-automaton model of 45,000 agents (calibrated) | 0.36 m/s mean (the social-force model gave 0.61 m/s) | B | Sarmady, Haron & Talib 2011 https://www.sciencedirect.com/science/article/abs/pii/S1569190X10002431 |
| Microscopic model | ≈0.87 m/s mean | B | Dridi, arXiv 1501.06496 (via search summary) |
| SimWalk, 1000 pilgrims (low density) | 1.15 m/s mean | B | https://www.simwalk.com/downloads/Kaaba_simwalk.pdf |

Note on Koshak & Fouda: zones 6–7 were the slowest and most crowded. I could not confirm where each zone lies on the mataf, so do not map zone numbers to radii.

**General fundamental diagrams, for reference:**
- **Weidmann (1993):** v(ρ) = 1.34·[1 − exp(−1.913·(1/ρ − 1/5.4))], with ρ in p/m². This gives 1.30 m/s at 0.5 p/m², 1.06 at 1, 0.61 at 2, 0.33 at 3, 0.16 at 4, 0.04 at 5, and 0 at 5.4 p/m². **A** for the formula (https://arxiv.org/pdf/0901.0170). It predicts standstill below the densities at which Hajj crowds are observed still moving, so it is **too pessimistic for the mataf**. Reported jam densities range from 3.8 to 10 p/m² across studies.
- **Aljohani 2015** (Hajj pilgrims on Ajyad Street, not the mataf): u ≤ 1.75·(1 − k/5.47). This gives 1.11 m/s at 2 p/m² and 0.47 at 4 p/m². **B.** https://etheses.bham.ac.uk/id/eprint/6070
- **Helbing, Johansson & Al-Abideen 2007** (Jamarat, 2006): above a critical density, flow changes into stop-and-go waves and then "crowd turbulence". I did not verify the numerical thresholds this session. From memory, local densities approached ~10 p/m² (**C**, check https://arxiv.org/abs/physics/0701203).
- **Level of service:** the HCM/FHWA values found were LOS A ≥ 12 m²/ped and ≥ 1.32 m/s; LOS E 0.75–1.4 m²/ped (0.7–1.3 p/m²) at 0.75–1.14 m/s; LOS F ≤ 0.75 m²/ped (>1.33 p/m²) with variable speed (https://www.fhwa.dot.gov/publications/research/safety/pedbike/98107/section3.cfm). I did not confirm Fruin's original A–F space thresholds this session (**NF**). From memory they run from A ≥ 3.3 m²/p to F < 0.5 m²/p (**C**).

**Suggested mataf lookup table for the crowd solver** (**C**). It is built from the measured mataf anchors above. Between anchors I interpolated; the Weidmann values were discarded above 3 p/m² because pilgrims are observed still moving at 7–8 p/m².

| ρ (p/m²) | v (m/s) | Notes |
|---|---|---|
| ≤ 0.5 | 1.20–1.30 | free flow; outer mataf, night/off-season |
| 1 | 1.00–1.10 | matches Dridi edge value of 1.08 |
| 2 | 0.75–0.90 | between Weidmann (0.61) and Aljohani bound (1.11) |
| 4 | 0.50–0.65 | Koshak "fast zone" value of 0.73 sits just above |
| 6 | 0.35–0.45 | |
| 7–8 | 0.25–0.35 | Dridi 0.33; Koshak minimum 0.24–0.27; Sarmady 0.36 |
| > 9 | < 0.25, stop-and-go | add random pauses of 0.5–2 s (C) |

### 1.3 Variation with distance from the Ka'bah
The inner rings are denser and slower; the outer edge is faster. Dridi: the edges had faster walking speeds because they had lower density. **B.** Suggested radial profile (**C**, interpolated from §1.1 and §1.2):

| Distance from Ka'bah centre | Speed |
|---|---|
| ~10 m (just off the walls) | 0.33 m/s |
| 20 m | 0.6 m/s |
| 30 m | 0.8 m/s |
| ≥ 40 m | 1.05–1.2 m/s |

### 1.4 Entering, exiting, lane changes, the Black Stone line
- **Inward and outward movement:** some pilgrims move "orthogonally to the circular flow, inwards, toward the Kaaba", and others move outwards toward the exit. Some queue to touch the Black Stone. When the crowd is very dense, agents keep circling. **B.** Virtual Tawaf, http://gamma.cs.unc.edu/LARGE/papers/virtualTawaf.pdf
- **Lane switching** during tawaf is a key cause of densification. Koshak & Fouda recommended spiral paths. **B.**
- **Spiral entry/exit** is the pattern that simulation studies recommend; it gives ~50,000 tawafs/h (https://www.researchgate.net/publication/283804348). I found no measured trajectories that prove pilgrims actually spiral in and out (**NF**). For the sim (**C**): spawn pilgrims at the mataf edge, give them a radial drift inward of about 0.05–0.1 m/s while circling, start the count on the Black Stone line, then drift outward during the 7th circuit and leave near the Black Stone / Maqam Ibrahim side.
- **Start line:** tawaf begins in line with the Black Stone corner; green lights mark it on the upper floors (https://haj.gov.sa/en/Hajj/Tawaf). A brown marble line used to run from the Black Stone across the mataf floor (https://www.islamweb.net/en/printfatwa.php?id=89598). It existed during the 2004 GPS study and was later removed. The removal date is **NF**.
- **Istilam gesture:** if the Stone cannot be touched, the pilgrim faces it, raises or points the right hand toward it, and says "Allahu akbar". It is sunnah (not obligatory) and is done when passing the corner at the start of each circuit (https://thepilgrim.co/istilam/ ; https://seekersguidance.org/answers/hajj/what-is-the-ruling-of-istilam-during-the-tawaf/). **B.** Motion note (**C**): this causes a short slow-down or turn toward the Ka'bah on the start line, about 1–2 s, with the right arm raised to roughly shoulder–head height, palm toward the Stone. Studies report slow-downs at the line (Virtual Tawaf vs Koshak & Fouda), but I found no measured duration.
- **No istilam toward the Yemeni corner from a distance** (it is only touched if reachable). **B.**

### 1.5 Time per circuit (computed, C)
Assumption: circular paths, lap length L = 2πr, speeds from §1.3. Real paths bulge around the Hijr, so the inner laps are a little longer.

| r (m) | Lap (m) | v (m/s) | Lap time | 7 circuits | ω |
|---|---|---|---|---|---|
| 10 | 63 | 0.33 | 3.2 min | 22 min | 1.9 °/s |
| 20 | 126 | 0.60 | 3.5 min | 24 min | 1.7 °/s |
| 30 | 189 | 0.80 | 3.9 min | 27.5 min | 1.5 °/s |
| 40 | 251 | 1.05 | 4.0 min | 28 min | 1.5 °/s |
| 60 (off-peak) | 377 | 1.20 | 5.2 min | 37 min | 1.15 °/s |

**Implication for the sim:** at peak, the crowd turns almost like a rigid disc at ~0.03 rad/s, so the shorter inner path roughly cancels its slower speed. One source gives a full tawaf of 28.1 min (attribution unclear). SimWalk gives 10.35 min (fastest) to 50 min (slowest). **B.**

### 1.6 Ramal and idtiba' (relevant to motion)
- **Ramal:** brisk walking with short steps. Done by men only, in the first 3 circuits of the arrival tawaf (tawaf al-qudum) and the 'umrah tawaf; the other 4 circuits are at normal pace. Women do not do ramal. **A** for the rule (https://islamqa.org/hanafi/themufti/152284/ ; https://islamonline.net/en/ar-ramal-walking-briskly-in-dignity/). No measured speed was found. **C** for the sim: cadence +15–25 %, a slight bounce, speed +20–30 % but only where the local density is below ~3 p/m² (in a dense crowd it is impossible).
- **Idtiba':** men's right shoulder bare, with the rida' passed under the right armpit and over the left shoulder. Sources disagree on whether this lasts all 7 circuits of that tawaf or less; it is covered again afterwards. **B.** This is a visible silhouette cue for male ihram figures in tawaf al-qudum and 'umrah scenes.

---

## 2. Sa'i between Safa and Marwa
- **Length:** ~394 m one way (Ministry of Hajj figure, via secondary sources); some sources say ~450 m; the Mas'a building is ~375 m long. Saudi official sources give ~2.7 km for the 7 legs (7 × 394 = 2.76 km). **B.** https://en.wikipedia.org/wiki/Safa_and_Marwa ; https://gulfnews.com/world/gulf/saudi/saudi-arabia-al-masaa-capacity-at-grand-mosque-increased-to-118000-pilgrims-per-hour-1.101724789
- **Width and floors (today):** widened from 20 m to 40 m in the King Abdullah expansion; sa'i can be done on the basement, ground, first and second floors and the roof; capacity ~118,000 per hour (Gulf News; an earlier projection said 120,000/h). **B.**
- **Green markers (al-milayn al-akhdarayn, Batn al-Wadi):** the section is ~50 m long (most guides); Islamweb gives ~55 m; one glossary says ~100 m. One guide puts the first marker ~90 m from Safa. **B.** https://www.islamweb.net/en/article/154839/as-safa-and-al-marwah ; https://ihramos.com/en/glossary/green-markers
- **Pace:** men walk normally up to the green lights, jog lightly between them, then walk normally again. Women keep a normal pace throughout. **A** for the rule. No measured speeds were found (**NF**). **C** for the sim: walk 1.0–1.3 m/s when the crowd allows; men's jog in the green section 1.8–2.5 m/s (ordinary slow-jog range); pause at Safa and Marwa facing the Ka'bah direction with hands raised in du'a, 30–120 s (C).
- **Duration:** typically 45–60 min (guides); ~51 min average reported for late 2025 (https://yuusr.com/en/blog/safa-and-marwa-sai-guide). That gives an overall average of ≈0.9 m/s including stops. **C.**
- **Lanes:** the Mas'a has separate directions of travel; historically a central lane was railed off for wheelchairs. I could not confirm the current lane layout or a wheelchair lane (**NF**).

---

## 3. Clothing by era (silhouettes for faceless figures)

### 3.1 Seventh-century Hijaz
**Men** (**B**):
- **Izar:** an unsewn length of cloth wrapped around the waist.
- **Rida':** a shoulder mantle.
- **Qamis:** a sewn shirt or tunic, also worn by women at home.
- **Jubba:** a woollen tunic with fairly narrow sleeves, imported from Syria/Byzantium.
- **Burd / burda:** a woven striped wrap of Yemeni origin, often with a border. The *hibara* is a burd with reddish stripes.
- **'Imama:** a turban wound from a long strip of cloth.
- The unsewn izar + rida' pair survives as the men's ihram.
- Sources: https://encyclopedia.com/history/news-wires-white-papers-and-books/clothing-and-textiles ; Stillman, *Arab Dress* (Brill 2003), https://archive.org/stream/ArabDress.FromTheDawnOfIslamToModernTimesByYedidaKalfonStillman/ ; https://en.wikipedia.org/wiki/Jubbah_(Muslim_garment)

**Women** (**B**):
- **Khimar:** a head covering draped over the head and across the chest.
- **Jilbab:** an outer wrap covering the body, compared by early authorities to a rida'-sized shawl.
- **Izar.**
- The terms **dir'** (shift) and **mirt** (wrap) are attested, but I found no description of them (**NF**).
- Source: https://ejournal.uin-suka.ac.id/adab/thaqafiyyat/article/download/2325/1251/7776

**Colours and dyes:**
- White was the preferred colour in hadith-based accounts; green, red, yellow and black wool also appear (https://www.juancole.com/library/dictionary-of-islam-hughes/dress). **B.**
- Dyes: indigo (blue), madder/kermes (red), saffron/weld (yellow); indigo over madder gave a costly black (Balfour-Paul, *Indigo in the Arab World*). **B.**
- Cloth dyed with safflower (*'usfur*) was disliked for men. Saffron or *wars* dye is forbidden for pilgrims in ihram (Hirsch, https://www.researchgate.net/publication/381216958). **B.**
- Everyday palette for the crowd (**C**, inferred from the fibres): undyed wool and camel hair (cream, beige, brown), black goat hair, off-white cotton and linen, plus a minority of indigo-blue and red/yellow striped Yemeni cloth.

**Ihram:**
- Men wear two unstitched cloths (izar + rida'), leave the head uncovered, and wear sandals that leave ankle and toes visible.
- Women wear any modest clothing, but no niqab and no gloves (https://islamqa.info/en/answers/106571 ; https://en.wikipedia.org/wiki/Ihram_clothing). **A.**
- Burton (1853) described his ihram as "two new cotton cloths, each six feet long by three and a half broad" (≈1.83 × 1.07 m), "white, with narrow red stripes and fringes". **B:** the wording was found in one transcript; the Gutenberg text was not checked (https://www.gutenberg.org/cache/epub/4657/pg4657.html).
- Use ≈1.8 × 1.0–1.1 m per sheet for cloth simulation (**C**).

**Use in the film:** during pilgrimage scenes most men wear white ihram; women wear their ordinary dress. In non-pilgrimage scenes the 7th-century mix above applies.

### 3.2 Medieval and Ottoman pilgrims from many regions
Few verified details were found (**mostly NF**). Verified anchors:
- *Bilder-Atlas zu Mekka* (1888) plate: "Pilgrims from Morocco, Malaysia, Java, Sumbawa, Baghdad and Zanzibar".
- Groups from Sumatra (Mandailing, Greater Aceh) and Selayar.
- "Meccan merchants" and "the Meccan doctor's family" (https://ediscovery.qnl.qa/islandora/object/QNL:00056408 ; https://hyphenonline.com/2025/06/06/photography-hajj-vintage-saudi-arabia-mecca-history/).
- 1873 Sébah / Osman Hamdi Bey costume plates for the Hejaz: an 'alim of Mecca, a resident of the environs, a guard of the Sharif, a married Muslim woman of Mecca (https://www.loc.gov/item/2004666941).

Silhouette guidance (**C**, from general costume history; not verified this session — check against the plates above):
- **Ottoman:** turban, or the fez after the 1820s–30s; long entari / cübbe robes.
- **Egyptian:** gallabiya and turban; women in a black wrap with a long face veil.
- **Maghrebi:** hooded burnous; white haik.
- **Indian:** long kurta or jama with a turban.
- **Malay / Jawi:** sarong, baju, songkok or white turban.
- **Persian:** tall felt or lambskin cap with a cloak ('aba).
- **East and West African:** white jallabiya or robe with turban; women in wrapped tobes.

### 3.3 About 1880–1889 (Sadiq Bey; 'Abd al-Ghaffar / Snouck Hurgronje)
- **Sadiq Bey (1880–81):** albumen prints including "Circumambulation around the Ka'bah" and "Prayers around the Ka'bah" (Khalili Collections, https://www.khalilicollections.org/?p=2981).
- **'Abd al-Ghaffar (1886–89):** more than 250 photos of Mecca, its people and pilgrims, published in *Bilder-Atlas zu Mekka* (1888) and *Bilder aus Mekka* (1889) (https://www.qdl.qa/en/%E2%80%98abd-al-ghaff%C4%81r-first-meccan-photographer). The latter half of the atlas is mostly group portraits of pilgrims by origin.
- **Ihram:** in the Hajj views most pilgrims are in white two-piece ihram (https://simergphotos.com/2019/08/07/). **B.**
- **Garment-level descriptions of Meccans** (jubba, 'aba, turban types, women's outdoor wrap and face veil) are **NF** in text form. They need to be read off the plates directly; the QDL scans are public domain.

### 3.4 1950s–1970s
**NF** in this session. **C** placeholder:
- Hajj scenes are dominated by white ihram.
- Saudi men in white thobe with white or red-checked ghutra and black iqal.
- Women in black abaya and face veil, or in national dress.
- Black umbrellas are common.

Verify against dated photographs before use.

### 3.5 Today
- **Gender ratio:** Hajj 2024 had 1,833,164 pilgrims: 958,137 men (52.3 %) and 875,027 women (47.7 %) (GASTAT, https://stats.gov.sa/en/news/532). **A.** Hajj 2025 had 1,673,230 pilgrims; I found no gender split (**NF**). Umrah and off-season ratios: **NF**.
- **Men:** white ihram during Hajj and 'umrah; outside ihram, national dress (thobes, shalwar kameez, etc.).
- **Women:** black abaya is common, but white and many national dresses appear. The face is uncovered in ihram, or covered with a loosely hanging cloth (not a fitted niqab).
- **Umbrellas:** 12,000 were distributed in the Grand Mosque in 2021 (https://arabnews.com/node/1895516). The Ministry of Health promotes umbrellas, saying they can cut the surrounding temperature by up to 10 °C (2026, https://www.moh.gov.sa/en/ministry/mediacenter/news/pages/news-2026-05-23-003.aspx). **A.** The share of pilgrims carrying umbrellas is **NF**. **C:** 5–20 % in midday sun scenes, near 0 % at night.
- **Wheelchairs:** numbers **NF**. **C:** 1–3 % of mataf users in outer rings and upper floors.
- **Guards:** female officers (since 2021) wear a khaki or tan/mocha military uniform: hip-length jacket, loose trousers, black beret over a veil (https://tribune.com.pk/story/2311781/entertainment ; https://www.arabnews.pk/node/1850851). **B.** Male guard uniform **NF**. **C:** a similar khaki/tan military silhouette with a beret.

---

## 4. Body dimensions and gait
- **Height:** global mean ≈171 cm for men and ≈159 cm for women; 170.8 / 158.6 cm for 19-year-olds in 2019 (NCD-RisC, https://lens.elifesciences.org/13410/). National means range from about 160 cm (Timor-Leste men) to 184 cm (Dutch men), and down to 151 cm for Guatemalan women. **A/B.** Within-population SD ≈ 7 cm for men and ≈ 6.5 cm for women (**C**, standard anthropometric value). Suggested crowd sampling (**C**): men N(169, 7.5) cm and women N(157, 7) cm, which widens the global mean to cover a South/Southeast Asian- and African-heavy mix.
- **Shoulder width:**
  - Biacromial (bone): 41.1 cm men, 36.7 cm women (CDC NHANES III, via https://www.healthline.com/health/average-shoulder-width). **B.**
  - Bideltoid (soft tissue): ≈50.9 cm men, ≈45.0 cm women (ANSUR table, https://www.ergocenter.ncsu.edu/wp-content/uploads/sites/18/2017/09/Anthropometric-Summary-Data-Tables.pdf). **B,** column labels uncertain.
- **Planning ellipse:** Fruin 0.60 × 0.45 m, based on a 95th-percentile male with clothing (https://liftescalatorlibrary.org/paper_indexing/papers/00000059.pdf). **A.** Use an agent radius of 0.22–0.28 m; this allows ~8 p/m² packing.
- **Gait at comfortable speed:**
  - Murray: men step 79 cm, 117 steps/min, 1.54 m/s; women step 66 cm, 117 steps/min, 1.31 m/s (https://ouhsc.edu/bserdac/dthompso/web/gait/KNMATICS/stride.htm). **B.**
  - A 2007 study: 1.32 m/s, 118 steps/min, step 0.67 m. **B.**
- **Gait in crowds:** step length scales with speed and with free space ahead, while step duration varies less (Jelić et al. 2012, https://arxiv.org/pdf/1207.0832). From 0.46 to 2.28 ped/m (single file), step length falls ~75 % and step frequency ~33 % (Zeng 2018, https://ideas.repec.org/a/eee/phsmap/v500y2018icp106-120.html). **B.**
  - **C** rule for animation: cadence f = 1.95 Hz × (1 − 0.33·s), with s = 0 at free flow and s = 1 at jam; step length = v / f.
  - At 0.33 m/s that gives f ≈ 1.3 Hz and a step of ≈ 0.25 m (shuffling).

---

## 5. Rock pigeon (*Columba livia*) of the Haram

### 5.1 Body
- Length 30–35 cm (31–34 cm per Wildlife Trusts).
- Wingspan 62–68 cm (some sources up to 72 cm).
- Mass 238–380 g for feral birds; BTO mean 359.6 g; Madrid feral mean 275.6 g.
- Wing chord ~22.3 cm; tail 9.5–11 cm; bill ~1.8 cm; tarsus 2.6–3.5 cm.
- **A.** https://en.wikipedia.org/wiki/Rock_dove ; https://bto.org/understanding-birds/birdfacts/rock-dove ; https://wildlifetrusts.org/node/83

### 5.2 Flight kinematics
- **Wingbeat:** 8.6 ± 0.3 Hz in level flight at 6–9 m/s (Dial & Biewener 1993); 8.3 ± 0.3 Hz at 3.3 m/s during a turn (Ros et al. 2011, https://sites.bu.edu/pierson/files/2021/05/ros2011pnas.pdf). Take-off is ~20 % higher than level flight (Dial 1992, cited by Berg & Biewener 2010, https://biewenerlab.oeb.harvard.edu/publications/wing-and-body-kinematics-takeoff-and-landing-flight-pigeon-columba-livia), i.e. ≈10 Hz (**C**). On long homing flights, solo birds flew below 6 Hz and flocks above 6 Hz; flying in pairs raised frequency by 18 % (Taylor et al. 2019, https://www.doi.org/10.1371/journal.pbio.3000299). **A/B.**
- **Speed:** homing airspeed 19.9 ± 2.6 m/s, max 23 m/s (https://royalsocietypublishing.org/doi/pdf/10.1098/rsos.210130); 10–18 m/s in circling flight (Usherwood, via a PMC table); 17.9 m/s mean in 2025 flock data. **A/B.** **C** for short circuits over the Haram: 6–12 m/s.
- **Take-off:** the wings meet above the back ("wing clap"; clap-and-fling) as the bird leaves the perch (Heppner & Anderson 1985, https://core.ac.uk/download/212937614.pdf; https://audubon.org/news/how-and-why-rock-pigeons-clap-their-wings). **A.**
- **Glide:** in the male display flight, a series of claps on take-off is followed by a glide with the wings held up in a V. This happens in the breeding season (https://www.birdsoutsidemywindow.org/?p=107024). **B.** **C:** short flat-winged glides just before landing.
- **Turning / banking:** at low speed pigeons turn by rolling the whole body, keeping the aerodynamic force fixed relative to the body ("steer like helicopters"); the upstroke produces ~27–50 % of downstroke force (Ros et al. 2011, PNAS 108:19990). **A.** Bank angle values: **NF.** **C:** 20–45° in flock turns.

### 5.3 Flocks
- Hierarchical leadership: followers copy direction changes 0.376 ± 0.27 s later (C_min = 0.5) or 0.326 ± 0.20 s later (C_min = 0.9). Studied flocks had up to 10 birds; faster birds tend to lead (Nagy et al. 2010, https://hal.elte.hu/pigeonflocks/files/pigeonflocks_nature.pdf). **A.**
- Flock speed is a compromise: individuals change speed by up to 6 % from their solo speed (https://www.biology.ox.ac.uk/node/929506). **A.**
- Typical flock size and population in the Haram: **NF.** **C:** ground groups of tens to hundreds at feeding spots; flushes of 20–200 birds.

### 5.4 Colour
- **Wild type:** blue-grey body; head and neck darker; iridescent green–purple neck and upper breast; two black wing bars; dark outer primaries; broad black terminal tail band; white rump; orange eye; red to pink feet; dark bill with a pale cere (https://www.allaboutbirds.org/guide/Rock_Pigeon/ ; https://www.audubon.org/birds/rock-pigeon). **A.**
- **Haram birds** (*Hamam al-Haram / al-Hima / Rabb al-Bayt*): described as "grayish-green or bluish-white" (https://saudipedia.com/en/article/1718/religion/the-grand-mosque/pigeons-of-the-grand-mosque) and "gray-colored with shades of green" (https://www.arabnews.com/node/2325206). They are protected and killing them is prohibited. Al-Suyuti traced their origin to the two pigeons at the Cave of Thawr; a claimed European lineage is unproven. **B:** descriptive only, no plumage survey. **C:** mostly wild-type blue-bar birds with a strong neck sheen, plus a minority of checkers and pale birds.

---

## 6. Sound reference (brief)
- **Pigeons:** wing claps on take-off, a sharp applause-like crack, with clap runs in display (Audubon; BirdNote https://birdnote.org/node/15353). Cooing in courtship. **A.**
- **Not found this session:** documented recordings or descriptions of wind, footsteps on marble vs sand or gravel, or the crowd murmur specific to the mosque (**NF**). **C** guidance: before 1950s paving, bare or sandalled feet on sand/gravel give a soft crunch. On today's marble, many barefoot or sandalled steps give a soft patter beneath a continuous murmur of talbiya and du'a. Wind is mostly audible on open upper levels at night. Keep human voices non-intelligible.
