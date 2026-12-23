# Brief: Makkah, from about 630 CE to today

This is the specification the film was built from: sizes of the Ka'bah and the mosque per era, orientation, years per second of film, camera, sun, crowd, pigeons, sound, and the content rules. How the work was organised is in [PRODUCTION.md](PRODUCTION.md). The timeline numbers that the code reads are in [`refs/atlas/atlas_data.json`](../refs/atlas/atlas_data.json). The full research notes, with links to their sources, are in [`docs/research/`](research/).

Version 1.1, 20 December 2026, with later revisions marked by date. Version 1.1 added the results of the stage 2 checks: the orientation of the Ka'bah from OpenStreetMap, terrain and horizon from the DEM, and the position of the final camera from a matchmove of a dusk photograph.

The brief was written for 80 seconds. The finished film is 85 s (2,041 frames at 24 fps, 3840 × 2160): the last 5 s are a closing orbit around the final composition, with no new events. Where the finished film differs from the brief, this is stated.

**The atlas** mentioned throughout is the project's own historical atlas and script (edition of 18 December 2026): eight acts, timing of the cloths, crowd numbers, pigeon flocks, notes on sound, and rules for depiction. Only its numbers are in this repo, as `refs/atlas/atlas_data.json`.

## How to read this

Every number has a certainty grade:

| Mark | Meaning | How to use it |
|---|---|---|
| **A** | Official, measured, or consistent across sources | Use as it is |
| **B** | Has a source, but approximate, or sources differ | Use the value given here, keep it as a parameter that is easy to change |
| **C** | No good source; a reasoned estimate | Use as a starting point, check against reference photographs |
| **✱** | Not yet checked against the original page | See [section 16](#16-open-questions-and-how-to-check-them) |

**Limits of the research for this version.** Many source sites could not be opened during the research (Saudipedia, Wikipedia, Arab News, Archnet, Gutenberg, archive.org), and the web search quota ran out partway. Almost all numbers come from excerpts in search results. For that reason practically every number counts as ✱, except those that were calculated here. The numbers were good enough for the animatic and the grey-box, but each should be checked before a detail module relies on it.

## 1. Units, coordinates, orientation

**Scene coordinate system**

| | |
|---|---|
| Origin | Centre of the Ka'bah's plan, on the surface of the mataf floor |
| Axes | +X east, +Y north, +Z up. Units are metres |
| Real location | `21.422517 N, 39.826182 E` (A, centre of the Ka'bah's footprint in OSM, way 103914569) |
| Height of the mataf floor | ±277 m above sea level (B, the figure for the city). The SRTM DEM cannot measure it because its 30 m cells also contain the galleries (it reads ±295 m); 277 m is still used as height zero |
| Cubit | **0.485 m** (C). Chosen because three calculations agree: 27 cubits = 13.09 m (the Ka'bah is 13.1 m high today), 6 cubits 10 fingers = 3.11 m (the door is 3.10 m today), 404 cubits = 196 m (length of the Abbasid plan) |

**Orientation of the Ka'bah.** The atlas uses simplified compass directions. The model follows reality:

| Element | Atlas | Reality | Certainty |
|---|---|---|---|
| Black Stone corner | Southeast | The **eastern** corner, at bearing **105°** from the centre | A (OSM) |
| Other corners | – | Iraqi in the north (8°), Shami in the west (286°), Yamani in the south (187°) | A (OSM) |
| Door | East side | **Northeast** wall (NE), facing **56.3°**, near the Black Stone end. Threshold 2.22 m, width 1.9 m (OSM tags) | A (OSM) |
| Hijr and mizab | North | **Northwest** wall (NW), facing **326°** | A (OSM) |
| Long axis | – | **146.3°/326.3°** (direction of the NE and SW walls) | A (OSM) |

In other words, the atlas equals the real building rotated ±30° clockwise. **Checked against OpenStreetMap (stage 2):** the four corners of the Ka'bah, the door, the Hijr and the Maqam in OSM all agree with this brief. The Ottoman courtyard and today's mataf opening do face roughly the compass directions (rotated 9.4°), so the Ka'bah appears turned ±35° against the courtyard. These numbers are used in `source/lib/plan.py`.

What this means for the tawaf: seen from above, the pilgrims move anticlockwise. When the camera is in the northeast looking southwest, pilgrims in front of the Ka'bah move from left to right on screen.

## 2. Timeline: historical year per second of film

The era engine reads this table. Every object stores `t_in` and `t_out` in seconds of film.

| Second of film | Year | What is seen |
|---|---|---|
| 0 | ±630 | The Ka'bah as built by the Quraysh, open forecourt between the houses |
| 7–9 | ±634–638 | White cloth comes down over the striped cloth |
| 8–10 | 638 | Houses at the edge collapse with dust (physika). Umar's low wall starts to form |
| 10–11 | 646/647 | Uthman's wooden portico |
| 12–14 | 683–685 | Ibn al-Zubayr's Ka'bah: longer towards the Hijr, higher, two doors at ground level. The white cloth lifts at about 13 s |
| 14.7–16.5 | ±685 | Red cloth comes down |
| 17–19 | 692–693 | Al-Hajjaj's changes: the NW wall returns to the Quraysh foundation, the west door is closed, the east threshold is raised |
| 20–22 | 709 | Al-Walid's marble columns |
| 22–26 | 754–785 | Abbasid expansion (al-Mansur, al-Mahdi), arcades, first minarets |
| 26–27 | 894–918 | Additions: Dar al-Nadwa (north) and Bab Ibrahim (west) |
| 27.3–29.2 | jump to ±1200 | Black cloth comes down. It must not be dated to al-Mahdi |
| 30–34 | 1571–1577 | The flat roof is replaced by Ottoman domes (152 by the Meccan count, one per bay along the portico faces) |
| 30.5–36 | 1540–1663 | Courtyard contents: Kubbatain, minbar, inner Bab al-Salam arch, then Zamzam with the Maqam Shafi'i, and the Hanafi, Maliki and Hanbali maqams |
| 34–39 | 1600s–1700s | The number of minarets grows to 7. The Ka'bah was rebuilt in 1630–31, without a flood scene (its shape did not change) |
| 40–50 | ±1880 | Dense Hijazi city with rawashin, based on Sadiq Bey's photographs |
| 50–52 | 1955–56 | Safa hill is separated from Abu Qubays, the Mas'a starts to be joined to the mosque |
| 52–58 | 1956–1973 | First Saudi gallery outside the Ottoman portico |
| ±56 | 1967 | The Maqam Ibrahim building is replaced by a small enclosure |
| ±57 | 1960s | The Zamzam building on the mataf disappears ✱ |
| 60–63 | 1988–1993 | King Fahd's west wing and plaza |
| 63–65 | 2002 | Ajyad Fortress and Bulbul hill are levelled |
| 65–68 | 2004–2012 | Abraj Al Bait rises in steps |
| 66–70 | 2006–2020s | Jabal Omar is levelled, northern expansion, mataf expansion |
| 70–80 | ±2025 | Modern Makkah at dusk |
| 80–85 | ±2025 | Closing orbit (added in the finished film): the same place, the dusk held |

**Not shown:** the temporary mataf bridge of 2013–2016, the flood of 1630, and any historical event or person.

## 3. The Ka'bah per era

**Plan of the wall body today** (B ✱, one widely quoted set of measurements):

| Wall | Length | Contains |
|---|---|---|
| NE (Black Stone → Iraqi) | 11.68 m | Door, Multazam |
| SW (Yamani → Shami) | 12.04 m | Former west door |
| SE (Black Stone → Yamani) | 10.18 m | |
| NW (Iraqi → Shami) | 9.90 m | Hijr, mizab |

The plan is not a perfect rectangle. Corners measured from the centre according to OSM (A), with x east and y north: Black Stone (+7.50, −2.05), Iraqi (+1.03, +7.64), Shami (−7.54, +2.22), Yamani (−0.91, −7.76). Wall lengths in OSM: NE 11.65 m, SW 11.99 m, SE 10.16 m, NW 10.14 m. The first three agree with the table above within 5 cm; the NW wall is 24 cm longer. The model uses the OSM corners (`source/lib/coords.py`).

The sloping marble base (*shadharwan*) is a separate object on three sides; the Hijr side does not have it. Height 25–50 cm, width 40–90 cm, with brass rings for tying the kiswah (B ✱).

| Era | Height | Plan | Door | Material | Certainty |
|---|---|---|---|---|---|
| Quraysh (±608 → 683) | 18 cubits = **8.73 m** | Same as today | One, in the NE wall, raised. Threshold ±1.94 m (C, set equal to al-Hajjaj's restoration) | Alternating courses of stone and teak, plastered | B for height and material |
| Ibn al-Zubayr (684 → 692) | 27 cubits = **13.1 m** | NE and SW walls extended **±3.1 m to the NW**, into the Hijr area | **Two doors at ground level**: east (NE) and west (SW). Door leaves 11 cubits = 5.3 m | Stone (C) | B |
| Al-Hajjaj → today (693 →) | **13.1 m** (today) | Back to today's plan | West door closed. East threshold 4 cubits = 1.94 m (today 2.13–2.25 m). Door leaves ±3.1 m | Grey granite (C ✱) | B |
| Gold door of 1979 | | | 3.10 × 1.90 m, 0.50 m thick, two leaves | Gold | B |

- Ibn al-Zubayr's two doors are on opposite sides. From any one viewpoint **only one may be visible** (atlas rule).
- Other sources give the present height of the Ka'bah as 14 m. This was to be checked before the close-ups at 13 s and 28 s; the model uses 13.1 m.
- Black Stone: at the eastern corner, in a silver frame. The height of its centre above the floor is between 1.1 and 1.5 m (✱, not yet checked).

## 4. Around the Ka'bah

| Element | Size and position | Eras in which it is visible | Certainty |
|---|---|---|---|
| Hijr Ismail | White marble wall ±1.3 m high. 0.90 m thick today, ±1.5 m before the 20th century. Depth from the NW wall to the inner side of the curve 8.44 m. The plan is an elongated U, not a semicircle. Openings at the two ends 2.23 and 2.30 m | All eras. In Ibn al-Zubayr's time part of the Hijr was inside the building | A− for the height, B for the rest |
| Mizab | At the top of the NW wall, in the middle. 2.58 m long, of which ±2.0 m projects. Trough 26 × 23 cm | All eras. Gold since 1996, gold-plated teak box 1859–1996 | B |
| Maqam Ibrahim | ±10–11 m from the door wall, to the east | Domed building until 1967; glass enclosure 1967–1997; brass and glass enclosure ±3.5 m high since 1997 | B. No size found for the old building |
| Zamzam | ±20 m east of the Ka'bah, further south than the Maqam | Building over the well in the Ottoman period and in the 1880 photographs; gone from the mataf surface since the 1960s | ✱ not researched |
| Mataf floor | Sand and gravel in the early period → stone or marble oval with a gravel courtyard and paths to the gates (Ottoman) → white marble (since the 1970s–80s) | | ✱ |
| Ottoman lamp posts | Ring of slender metal posts around the mataf, joined by bars with glass oil lamps | Ottoman period to the start of the Saudi era | ✱ (remembered from Burton; number of posts not checked then. Burckhardt later gave 32, see `docs/research/E_ottoman_mosque.md`) |
| Umar's wall | Low, "less than the height of a man": **1.5–1.8 m** (C), with oil lamps on top | From 9 s | B |

## 5. The mosque per stage

| Stage | Year | Size | Form | Minarets | Certainty |
|---|---|---|---|---|---|
| Open forecourt | 630–634 | ±2,100 m² | No wall; houses face the mataf directly; lanes on all sides | 0 | C |
| Umar | 638 | ±3,600 m² | Low wall with lamps | 0 | B |
| Uthman | 646/647 | Slightly larger | Roofed portico one row deep, wooden columns. Proposal: 3–4 m deep, clear height 3–4 m, flat roof of beams, palm fronds and mud | 0 | B / C |
| Al-Walid | ±709 | +1,725 m² | Marble columns replace the wood, mosaic on the arches (made abstract), teak roof | 0 | B |
| Abbasid | 754–785 | ±**196 × 142 m**, ±28,000 m², long axis **east–west** (revised 20 Dec 2026; in the model the footprint is the same as the Ottoman one, 188 × 132 m) | Arcades 3 rows deep on marble columns, flat roof, Ka'bah in the centre | 1 (al-Mansur, west), then +3 with crenellated crowns (al-Mahdi) | B |
| Additions of the 9th–10th century | 894–918 | ±30,000 m² | Annex courtyards in the north (Dar al-Nadwa) and west (Bab Ibrahim) | 4 → 7 in steps | B |
| Ottoman | 1571–1577 | Outer walls ±192 × 132 m (Archnet), courtyard ±164 × 108 m (Ali Bey), long axis **east–west**; model 188 × 132 m with a courtyard of 160 × 108 m. **19 gates, 39 arches** (Burckhardt, Burton; see `docs/research/E_ottoman_mosque.md`) | Arcades **4 rows deep on the east, 3 on the other sides**. Pointed arches. **152 domes**, small and whitewashed, one above each bay. 450–555 columns (marble and local stone). Some walls and minarets striped in yellow, red and blue. The courtyard is lower than the city streets | **7** in the 19th century, height ±35–45 m (C) | A for the domes and minarets, B for the rest |
| First Saudi expansion | 1955–1973 | 160,168 m² | Gallery of 3 floors (basement, ground, first) **outside** the Ottoman portico, which was kept; 5 m arches in the same style. Mas'a 394 × 20 m, 2 floors | 7 × **89 m** (B; other sources say 4 or 2) | B |
| King Fahd | 1988–1993 | +76,000 m², plaza ±86,000 m² | Southwest wing between Bab al-Malik Abdulaziz and Bab al-Umrah. Basement 4.30 m high, ground floor 9.80 m, first floor, roof. 3 domes | +2 (89 or 96 m) | B |
| Third expansion | 2011–2020s | Northern building 320,000 m² + courtyards 175,000 m² | Northern building with 5–6 prayer floors, King Abdullah Gate. Mas'a 394 × **40 m**, 4 floors. Mataf extended 20 m into the zone of the old portico ("Saudi Riwaq") | 13 minarets today, 98–**137 m** | B |
| Abraj Al Bait | 2004–2012 | 15-storey podium ±115 m | 7 towers in the **south**, across the plaza from Bab al-Malik Abdulaziz. Clock Tower **601 m**, clock faces ±43 × 43 m, gold crescent ±23 m. The other towers 220–279 m | – | A for 601 m, B for the rest |

**Number of domes.** 152 is the count of the Meccans in Burton. It probably covers only the front row, because the 1880 photographs show several rows. The model puts a dome on every bay in all aisles (426, plus 43 in the annex courtyards); the number of dome rows remains C. See `docs/research/E_ottoman_mosque.md`.

**The Ottoman portico today (B):** an aerial video still at 01:06.5 (reference image, not included) shows a row of pointed arches in yellow-brown stone with small white domes above. The row frames the mataf, in front of the white, multi-storey Saudi Riwaq. The columns are grey marble with dark rings. What is not certain is whether the whole ring was put back complete, and in its original position.

## 6. City and terrain

**Hills** (B ✱). In the mesh, follow the DEM; encyclopedia figures are for labels only.

| Hill | Summit | Position from the Ka'bah | Change |
|---|---|---|---|
| Abu Qubays | 372 or 420 m | East, 280–370 m | Safa separated 1955–56; palace on the summit |
| Qu'ayqi'an (Jabal Hindi) | 427 m | Arc from west through northwest to north | The Shamiyyah slope was cleared for the third expansion |
| Khandama | 420 m | East–southeast, behind Abu Qubays | Road tunnels pass through it |
| Bulbul / Ajyad | ±150 m above the SW corner of the mosque | South–southwest | Ajyad Fortress and the hill levelled in January 2002 → Abraj |
| Jabal Omar | Not found | West–southwest, right next to the mosque (C) | Levelled from 2006–2008 |
| Jabal al-Nour, Thawr | 513–642 m, 750–759 m | Distant background, northeast and south | – |

- **Rock:** Precambrian diorite and granodiorite, greenish grey to dark grey, heavily fractured (A). Weathered surfaces are darker and browner (C). Modern cut slopes are covered with grey *shotcrete* and wire mesh. Almost no vegetation (C).
- **Valley:** Wadi Ibrahim comes down from al-Ma'la in the north–northeast, passes the Haram, and continues to al-Misfalah in the south–southwest (C, from place names). The Haram is at the lowest point.
- **7th-century houses** (C): 1–2 storeys, dry stone or stone in mud, and mud brick; flat roofs of palm trunks and wood covered with mud. The houses stand right up to the edge of the forecourt, with lanes between them.
- **Hijazi houses ±1880** (B):
  - 3–4 storeys, 5–6 for tall houses near the Haram.
  - Storey height ±3.5–4 m (C).
  - Walls of local stone in mud mortar, 60–75 cm thick at the bottom and ±35 cm at the top, plastered and limewashed. Many were not limewashed and look dark grey. Makkah used local stone, **not coral stone** as in Jeddah.
  - Horizontal timber beams (*takliilah*) between the storeys.
  - Roof terraces surrounded by parapets ±2 m high with lattices of red and white brick.
  - Rawashin of teak or jawi wood: 2.4–2.8 m wide, projecting 0.4–0.7 m, ±3–3.5 m high per storey, often stacked over several storeys, on stone brackets. Natural wood colour, brown, faded green. The rawashin of Makkah are described as the tallest and largest.
  - The width of the lanes is measured from the 1880 photographs, using the width of the rawashin as a ruler.
- **Modern city:**
  - Building footprints and roads from OpenStreetMap, heights from `height` or `building:levels`.
  - Roads follow the valleys and tunnels and **must not form a perfect ring** (atlas rule).
  - The heights of the Jabal Omar hotels, the Hilton and the Swissôtel were left to stage 2.

## 7. Materials and palette

| Material | Era | Notes |
|---|---|---|
| Hill rock | All | Diorite, greenish grey to dark, cracked, brown dust in the crevices |
| Ground of the forecourt | 630–16th century | Compacted sand and gravel, footprints |
| Stone of the houses and early walls | 630–1950s | Dark grey local stone, some reddish-yellow Shumaysi stone, mud mortar |
| Plaster and lime | 10th century–1950s | Off-white to cream, patchy and weathered; dirt runs downwards |
| Wood | All | Palm and rough timber (early); teak (Umayyad, rawashin); natural colour, brown, faded green |
| Marble | 709 → today | Umayyad and Abbasid columns; white mataf floor (since the 1970s–80s); white Hijr wall |
| Ottoman domes | 1571 → | White lime plaster, slightly dull |
| Saudi galleries | 1955 → | Grey stone and artificial stone (C ✱), cream arches |
| Kiswah cloth | All | Faint red and white stripes → white → red → black, with a belt of abstract gold ornament |
| Modern lamps | 1970s → | Galleries warm white ±3,000–3,500 K; mataf neutral white ±4,000–5,000 K; clock green and white; street lamps orange sodium mixed with white LED (C) |

## 8. The crowd

**Number per second:** follow the atlas table in `refs/atlas/atlas_data.json`, from 387 to 32,000 figures, divided into tawaf, courtyard and gallery.

**Appearing and leaving** (revised 21 Dec 2026): figures never grow out of the floor or sink into it; they always have full size. New figures appear one by one, with opacity rising smoothly over 1 s (their shadow with it), and those that leave fade out over 1 s. A new figure may only start to appear if during that 1 s it is outside the frame or small on screen (body height < 4% of the frame height, which means the camera is far away). When the number has to go down, the figures chosen to leave are also ones that do not look large. Structural departures (the tawaf circle narrowing to the ellipse of lamp posts, building footprints) are moved up to 6 s earlier, to a moment when the camera is far away, if there is one; if not, the figure fades at its own time. The ends of walking lanes only fade. Figures already present at second 0 do not fade in. See `source/greybox/crowd.py` (`Lensa` [lens], `bahan_pudar` [fade material]).

**Clothing and camera distance** (revised 22 Dec 2026): the cloth of the figures is simulated (`source/detail/figures_cloth.py`, baked into `cache/bake/crowd/`, about 30 minutes of CPU time if repeated). 32 variants, weighted by era; clothing changes while the camera is far away (18.5–25.5 s; 33.5–40.5 s; 50.5–56.5 s; 57.5–61 s). While the camera is low, no body is closer than 9 m to the lens. Umbrellas 13–17% during the day, none from 74 s.

**Movement parameters** (B ✱ from tawaf studies; C for the derived tables):

| Parameter | Value |
|---|---|
| Direction | Anticlockwise from above, the Ka'bah on the pilgrims' left, starting and ending level with the Black Stone corner, always outside the Hijr (A) |
| Peak density | 7–8 people/m² near the wall, >9 at the Black Stone corner, ±1 person/m² at a distance of ±40 m |
| Speed by density | ≤0.5/m²: 1.2–1.3 m/s · 1: 1.0–1.1 · 2: 0.75–0.9 · 4: 0.5–0.65 · 6: 0.35–0.45 · 7–8: 0.25–0.35 · >9: stop-and-go with pauses of 0.5–2 s |
| Speed by distance from the centre of the Ka'bah | 10 m: 0.33 · 20 m: 0.6 · 30 m: 0.8 · ≥40 m: 1.05–1.2 m/s |
| Rotation | When dense, the crowd turns almost like a disc, ±1.5–1.9°/s at every radius |
| Entering and leaving | Enter from the edge of the mataf, drift inwards 0.05–0.1 m/s while circling. Leave on the 7th circuit near the Black Stone line or on the Maqam side |
| Starting line | Slow down for 1–2 s, right hand raised towards the Black Stone corner |
| Ramal | Men in the first 3 circuits of the umrah tawaf: pace +15–25%, only when density is <3/m² |
| Sa'i | 394 m one way, 7 legs, straight back and forth. Walking 1.0–1.3 m/s; men jog at 1.8–2.5 m/s in the ±50 m section marked in green. In the Mas'a since 1956 |
| Body | Height of men N(169, 7.5) cm, women N(157, 7) cm. Body ellipse 0.60 × 0.45 m, agent radius 0.22–0.28 m. 47.7% women (A, Hajj 2024) |
| Step | Frequency = 1.95 Hz × (1 − 0.33·s), with s = 0 when free and 1 when jammed. Step length = speed / frequency. At 0.33 m/s the step is ±0.25 m |

**Clothing per era.** All heads are plain, without eyes, nose or mouth.

| Era | Men | Women | Certainty |
|---|---|---|---|
| 7th century | White ihram (izar and rida') during worship. Daily wear: qamis, wool cloak, striped Yemeni cloth, turban | Khimar and jilbab, wide cloth | B |
| 7th-century palette | Undyed wool and camel hair (cream, beige, brown), black goat hair, off-white cotton; a little indigo blue and red-yellow striped cloth | | C |
| Ottoman and 1880 | Mostly white ihram. Pilgrims from many countries: Ottoman (turban or fez, long robe), Egyptian, Maghribi (burnous), Indian, Malay-Javanese (sarong, kopiah), Persian, African | Dark outer cloth | C, compare with 'Abd al-Ghaffar's photographic plates |
| 1950s–1970s | White ihram; residents in white thobe and ghutra; black umbrellas | Black abaya or dress of the home country | C |
| Today | White ihram during hajj and umrah; national dress outside ihram | Black or white abaya, and dress of many countries | A / B |
| Today, additional | Umbrellas 5–20% in the midday sun (almost 0% at night), wheelchairs 1–3% in the outer ring and on the upper floors, staff in khaki uniform | | C |

Ihram cloth: two sheets of ±1.8 × 1.0–1.1 m. For the umrah tawaf, the men's right shoulder is bare (*idtiba'*).

## 9. Pigeons

**Schedule:** 7 flocks, 67 birds, exactly as in the atlas (`refs/atlas/atlas_data.json`).

| Parameter | Value | Certainty |
|---|---|---|
| Body | Length 30–35 cm, wingspan 62–68 cm | A |
| Wingbeat | 8.6 Hz in level flight; ±10 Hz at take-off; <6 Hz in distant flight | A ✱ |
| Speed | 6–12 m/s for short circles above the Haram, 15–20 m/s in distant flight | B / C |
| Flock | Followers copy the leader's turn 0.33–0.38 s later, with a variation of ±0.2 s | A ✱ |
| Turning | The whole body rolls 20–45°, the tail opens | C |
| Gliding | Only with level wings; a short glide before landing | Rule from cinematic-city |
| Take-off | Wings clap above the back | A |
| Colour | Blue-grey, head and neck darker, thin green-purple sheen on the neck, two black bars on the wing, black band at the end of the tail, pink feet. The Haram pigeons are described as "greenish grey". No eye or beak detail | A / B |

## 10. Camera

One continuous path, without cuts. The proposal was derived from the atlas and from stills of an earlier version of the film, then tested and fixed in the stage 2 animatic. Distance is measured horizontally from the centre of the Ka'bah; height from the mataf floor.

**Direction.** The camera is mostly on the **northeast** side: the side of the door, the Maqam, Zamzam and the Mas'a, the elements that tell most of the story. The film ends at the camera position of the dusk photograph.

**Reading the dusk photograph** (reference image, not included; 2000 × 1498, without GPS, time or lens data):
- The Mas'a appears as a straight row of arches running from upper left (the Safa end, near the palace on Abu Qubays) to lower right (the Marwah end). The rocky hills Abu Qubays and Khandama are at lower left, the northern expansion building on the right, and the Jabal Omar twin towers at upper right.
- Two faces of the Clock Tower are visible: the right one almost straight towards the camera, the left one at a very steep angle. If the clock faces point to the compass directions, the right one is the north face.
- **Result of the stage 2 matchmove** (`tools/matchmove_senja.py`, 10 points: the Ka'bah, the crescent and clock face of the Clock Tower, 7 minaret tops from OSM; mean error 10 px in the 2000 px image): the camera is at **(807, 1283, 777)**, that is bearing **32°** from the Ka'bah, horizontal distance **1,516 m**, height **777 m** above the mataf. Viewing direction **213°**, tilted down **20.9°**, roll 0.5°, lens equivalent to **26 mm** (36 mm sensor). In 16:9 the width of the field of view is kept; the top and bottom of the photograph are cropped.
- **Composition at the end of the film (changed in stage 3 so that more sky is visible and the dusk has more weight):** the camera is at **(807, 1283, 600)**, tilted down **10.5°**, viewing direction **217.9°**, lens still **26 mm**. The sky fills ±36% of the frame height (±15% in the photograph); the Clock Tower rises into the sky; the direction of the sunset enters the frame at ±87% of the width; the Ka'bah is at ±43% of the width and ±75% of the height; the whole mosque complex stays inside the frame (±67–93% of the height). The matchmove result is still used as the reference for location and light (`MATCH_*` in `source/lib/camera.py`).
- On 20 December the sun sets at azimuth ±245°, which is 20–45° to the right of the centre of the frame. This agrees with the remaining orange at upper right.
- The photograph also shows cranes and unfinished parts on the north side. These were not copied; the film uses the completed state.

**Camera beats.** The first columns are the proposal of this brief. The last column is what the finished film uses (`source/lib/camera.py`); "same" means unchanged. It has two more beats, at 2.0 s (3 m, 24 m, 28 mm) and 57.0 s (150 m, 300 m, 35 mm). The path between the beats is smooth.

| Second | Moment | Height | Distance | Lens | Notes | Finished film (height, distance, lens) |
|---|---|---|---|---|---|---|
| 0–1 | Between the steps | 1.6 m | 15–20 m | 24–28 mm | Feet, hems, gravel. Pilgrims move left → right | 0 s: 1.6 m, 21 m, 26 mm |
| 4.5 | Lane between the houses | 25 m | 50 m | 35 mm | Flocks 1 and 2 pass | same |
| 7.5 | White cloth comes down | 35 m | 70 m | 35 mm | Three-quarter view of the Ka'bah | same |
| 9.6 | Edge of the courtyard forms | 80 m | 140 m | 35 mm | Houses at the edge collapse with dust, Umar's wall | 60 m, 112 m, 35 mm |
| 10.5 | Shade of the portico | 45 m | 90 m | 35 mm | Uthman's wooden portico | 11.0 s: 40 m, 82 m, 35 mm |
| 13–14 | Stone and threshold | 6 m | 22 m | 50 mm | From north–northeast: the door wall and the Hijr side can be read. Morning light grazes the door wall | 13.5 s: 7 m, 33 m, 35 mm |
| 15.4 | Red hem | 8 m | 25 m | 50 mm | | 9 m, 34 m, 40 mm |
| 19.5 | Open courtyard | 90 m | 160 m | 35 mm | | same |
| 22 | New space | 150 m | 260 m | 35 mm | | same |
| 25.5 | Row of arches | 45 m | 110 m | 35 mm | The distance from tawaf to portico can be felt | same |
| 28–29.5 | Black cloth | 15 m | 45 m | 50 mm | In front of the door wall | 28.7 s: same |
| 31 | Low in the courtyard | 4 m | 60 m | 24–28 mm | Rises while turning; one corner of the roof passes in front | 4 m, 52 m, 27 mm |
| 34 | Domes can be read | 55 m | 150 m | 35 mm | | same |
| 39.5 | Portico boundary complete | 130 m | 260 m | 35 mm | | same |
| 42 | Settlement | 70 m | 300 m | 35 mm | Follows the edges of the roofs | 150 m, 250 m, 35 mm |
| 46–47 | As if on the roof of a house | 18–20 m | 150 m | 35 mm | Rawashin and minarets in the foreground | 46.5 s: 105 m, 160 m, 35 mm |
| 49.5 | The mosque inside the city | 90 m | 320 m | 35 mm | | 150 m, 280 m, 35 mm |
| 51–54 | Old roof → transition | 120–200 m | 250–350 m | 35 mm | The low old arches meet the new structure. **Not a plain round surface** | 52.5 s: 160 m, 300 m, 35 mm |
| 59.5 | New galleries filled | 160 m | 330 m | 35 mm | | 88 m, 175 m, 35 mm |
| 61 | The mataf from the gallery | 35 m | 70 m | 35 mm | From inside the upper floor | 61.5 s: 32 m, 125 m, 35 mm (above the first Saudi gallery) |
| 64 | Plaza | 250 m | 450 m | 35 mm | | 64.5 s: 210 m, 400 m, 35 mm |
| 67 | Hills and city | 500 m | 900 m | 35 mm | | same |
| 69.8 | The tower dominates | 750 m | 1,300 m | 35 mm | | 720 m, 1,300 m, 33 mm |
| 71 → 80 | Dusk | 720 → 600 m | 1,516 m | 33 → 26 mm | Descends while tilting up and turning ±10° to the right, opening up the dusk sky; slows until it is almost still at 77–80 s | 77 s: 600 m, 1,516 m, 26 mm |
| 80 → 85 | Closing orbit | – | – | – | Not in the original brief | 599 m, 26 mm; the camera turns 15° to the left around its aim point |

Between 42 and 49.5 s the finished film uses a high angle instead of the roof-level view, because from a low position buildings hid the Ka'bah (see [ANIMATIC.md](ANIMATIC.md)).

**Size of one pixel in 4K** (36 mm sensor, 3840 px wide). Detail smaller than ±2 pixels does not need to be modelled.

| Distance | 24 mm | 35 mm | 50 mm |
|---|---|---|---|
| 3 m | 1.2 mm | 0.8 mm | 0.6 mm |
| 20 m | 7.8 mm | 5.4 mm | 3.8 mm |
| 150 m | 5.9 cm | 4.0 cm | 2.8 cm |
| 600 m | 23 cm | 16 cm | 11 cm |
| 1,500 m | 59 cm | 40 cm | 28 cm |

## 11. Sun and light

**Date: 20 December.** The reasons:
- The sun sets at azimuth 245°, which agrees with the orange at upper right in the dusk photograph.
- The midday sun is only 45° high, so shadows stay long throughout the film.

The numbers below are calculated with the NOAA algorithm ([`tools/sun.py`](../tools/sun.py)), time zone UTC+3.

| Second | Time | Elevation | Azimuth |
|---|---|---|---|
| 0 | 06:58 | 0.6° | 115° |
| 7.3 | 07:40 | 8.9° | 120° |
| 10 | 08:10 | 14.9° | 123° |
| 20 | 09:50 | 32.5° | 139° |
| 30 | 11:00 | 41.3° | 156° |
| 40 | 12:20 | 45.2° | 181° |
| 50 | 13:50 | 39.9° | 208° |
| 60 | 15:20 | 27.0° | 227° |
| 70 | 16:45 | 11.2° | 239° |
| 75 | 17:30 | 2.2° | 244° |
| 78.5 | 17:52 | −2.7° | 246° |
| 80 | 18:00 | −4.4° | 247° |

Sunrise is at 06:54 and sunset at 17:44. **The film starts just after sunrise** (decided on 21 December; before that it started at 08:15): second 0 is 06:58, then the clock runs faster to 08:10 at second 10 and is back on the earlier schedule from second 20. The end of the film falls in civil twilight, with the sun 3–4° below the horizon: the sky is not yet black, the orange holds, the city lights are on. During the closing orbit (80–85 s) the clock slows down almost to a stop, at about 18:04 and −5.2°, so that the dusk sky holds (`source/lib/sun.py`).

**Checks in stage 2:**
- **First direct sunlight on the Ka'bah at about second 7.3 (checked with the DEM).** Seen from the mataf, the horizon towards the sunrise (azimuth 115–120°) is 10.1° high, falling to 8.8°, and the sun only clears it at ±07:40. So in seconds 0–7 the forecourt lies in the shadow of the eastern hills and is lit only by the sky, while the tops of the western hills and high roofs catch the light first. The first direct sunlight touches the Ka'bah as the white cloth comes down (seconds 7–9), and the dusty collapse at seconds 8.0–8.4 is lit by low light from the east-southeast. The summit of Abu Qubays (370 m above sea level, 320 m to the east) is ±16° high, but at azimuth 89°, not in the direction of the sun. Other summits from the DEM: Khandama 544 m (1.5 km, azimuth 99°), Hindi/Qu'ayqi'an 371 m (930 m, 325°), Bulbul 349 m (400 m, 228°), Jabal al-Nour 776 m (5 km, 70°).
- In acts 5–6 the sun is ahead and to the left of the northeast camera. Check for glare and backlit objects; if necessary, the camera moves to the east or southeast.

**Haze:** not researched. Proposal: clear morning and midday with a little dust; afternoon hazier; dusk with layers of blue-grey hills fading towards the horizon, as the atlas describes. The values that were finally used are in `pipeline/look/look.json` and are explained in [LOOK.md](LOOK.md).

## 12. Sound (foley)

No music, narration, dialogue or recognisable speech. Sync points are taken from the scene data.

| Second | Main sounds | In sync with |
|---|---|---|
| 0–10 | Soles on compacted ground, left and right with different weight; the hem of cloth brushing; low cooing, wingbeats close by; the hiss of the white cloth **before** the first sound of stone; the distant, soft collapse of the houses at the edge, then a trickle of dust | Steps of the near figures, flocks 1 and 2, cloth 7–9 s, physika bake |
| 10–20 | Wood meeting wood, the roof settling, stone shifting; cloth pulled upwards (13 s), then heavy red folds falling (14.7–16.5); short wingbeats in between | Portico, change of plan, flock 3 |
| 20–30 | Small grains of stone before heavy beams; when the black cloth comes down, building sounds are reduced: weave, caught air, the edge of the cloth falling | Arcades, cloth 27.3–29.2, flock 4 |
| 30–40 | Stone resting on stone, brief metal; the pause loosens as the camera rises; the hum of the courtyard connects | Domes, flock 4 |
| 40–50 | Wood joints, shades opening at the side; the courtyard feels close for a moment | Rawashin, flock 5 |
| 50–60 | Heavy foundations, locking knocks, a metal door, echo of steps on hard surfaces; houses at the edge collapse with dust | Galleries, flock 6, physika |
| 60–70 | Building sounds move away; low traffic from the road corridors; open wind; wingbeats of the gallery flock at the start | |
| 70–80 | The last building sounds disappear; soft wind, hum of the city, distant wingbeats descend too; the end has no final hit | Flock 7 |

Sound rules:
- No two birds have identical wingbeats. The sound of the wings stops during a glide.
- Echo grows under the portico and softens under the open sky.
- Close up, single steps can be heard; as the camera moves away, only a collective rustle.

The effects were made with ElevenLabs (`audio/effects.py`, 289 files for the film), arranged in `audio/arrangement.py`, and mixed by `audio/mix.py` to 48 kHz stereo. Since 22 Dec 2026 the crowd, the low drone and the city sounds are built in layers. The crowd is only a murmur that blends together (bus `ZIKIR` [dhikr]: a faint dhikr murmur, 2–8 layers, slightly blurred, with no word that can be made out). Its loudness is calculated from the distance between the camera and each pilgrim and from their number, through `audio/scene_data.py`. The sounds of houses rising at 17–45 s use the schedule of each house. Footsteps always stay below the crowd. `audio/check_effects.py` checks loudness, silent parts, and sounds that resemble speech.

## 13. Content rules

The brief asked for these rules to be checked by code, so that any violation would stop the build. In this repo they are enforced inside the modules: heads come from one plain head function, tawaf figures have a fixed positive angular speed, the physika module filters out the sacred objects, ornament comes from abstract pattern generators. Several were measured on the animatic (results in [ANIMATIC.md](ANIMATIC.md)). There is no separate checking script. The right-hand column describes the check as it was specified.

| Rule | How to check it |
|---|---|
| Human figures and birds have no eyes, nose, mouth or beak | Heads may only be made by one plain head function. The checker looks for head meshes from any other source |
| The Prophet Muhammad is not depicted; no figure is singled out in the 630 act | In seconds 0–10 no figure stays close to the camera longer than 1.5 s, no figure is centred or given special light, there is no unique clothing |
| No readable writing | The ornament textures of the kiswah, doors and clock come only from abstract pattern generators. No text objects or fonts in the scene |
| Tawaf is anticlockwise and outside the Hijr | For every tawaf figure in every frame: angular speed around the centre of the Ka'bah > 0 (anticlockwise from above), position outside the Hijr polygon |
| Sa'i is straight, back and forth | The path of sa'i figures is inside the Mas'a corridor, direction parallel to the Mas'a axis |
| No intersections | Distance between figures ≥ 2 × radius; figures do not pass through columns, walls or the Hijr wall |
| The Ka'bah never enters physika | The Ka'bah, Hijr and Maqam must have no physika or fracture component |
| Pigeons do not cover things for long | The projection of a flock does not cover the Ka'bah, the clock face or a minaret top for more than 0.5 s in a row |
| Modern roads are not a perfect ring | No road segment has constant curvature along an arc of more than 120° around the mosque |
| No text, narration or music | The list of audio assets contains only foley; rendering without text overlays |

## 14. Modules of the build

**Core** (written before the first wave): `source/lib/`, containing
- coordinates and units
- the era table (section 2) and the era engine (planned with Geometry Nodes; built with keyframes for growing, rising, sinking and appearing, with the collapse handed over to physika)
- the camera path and the sun
- the detail budget by distance
- render settings

**Rules for every module:**
- one main Python file, deterministic with its own seed
- every part has its own random number (`rnd`)
- uses the shared material library
- writes `t_in`/`t_out` per object
- comes with a grey-box preview and a detail still
- follows the content rules (section 13)

The builder and the reviewer of a module were always different agents.

The brief planned more and smaller modules than were built. The table gives the plan and the file in `source/detail/` that contains it now.

| Wave | Planned module | File | Contents |
|---|---|---|---|
| 1 | `materials` | `source/detail/materials.py` | All materials of section 7, calibrated to reference photographs |
| 1 | `terrain` | `source/detail/terrain_detail.py`, `source/detail/terrain_hills.py` | Four planned states of the terrain: natural before 1955; Safa cut (1955); Bulbul levelled (2002); Jabal Omar and Shamiyyah cut (2008→). Based on SRTM 2000 and Copernicus 2011–15, with sculpted corrections for the early eras. The finished film has Bulbul and Jabal Omar as separate hills that disappear; the Safa and Shamiyyah cuts are not modelled |
| 1 | `kaaba` | `source/detail/kaaba.py` | Three states of the building (section 3), shadharwan, Hijr, mizab, Black Stone, doors per era |
| 1 | `kiswah` | `source/detail/kiswah.py` | Cloth simulation in four states, rings and ropes, belt with abstract ornament, abstract door curtain |
| 2 | `settlement_early` | `source/detail/early.py` | Houses and lanes of the 7th century, houses demolished in the time of Umar and Uthman |
| 2 | `enclosure_early` | `source/detail/early.py` | Umar's wall with lamps, Uthman's wooden portico, al-Walid's marble columns |
| 2 | `arcade_abbasid` | `source/detail/arcades.py` | East–west plan 188 × 132 m, arcades 3 rows deep (4 on the east), crenellated minarets, additions in the north (Ziyadah) and west (Bab Ibrahim) |
| 2 | `arcade_ottoman` | `source/detail/arcades.py` | A dome per bay, octagonal piers every 3–4 columns, 19 gates / 39 arches, 7 minarets at Burckhardt's positions |
| 2 | `courtyard` | `source/detail/courtyard.py` | Oval mataf, 32 lamp posts, 7 stone paths, Zamzam + Maqam Shafi'i, Hanafi/Maliki/Hanbali maqams, Kubbatain, Maqam Ibrahim with a pyramid roof, inner Bab al-Salam arch, minbar, wooden stairs |
| 2 | `hijaz_houses` | `source/detail/hijaz.py` | Houses of 1880 on the slopes, rawashin, lattice parapets, lanes, the Mas'a as a street |
| 3 | `saudi1` | `source/detail/saudi.py` | Gallery of 1955–73, two-storey Mas'a, 7 minarets of 89 m |
| 3 | `saudi2` | `source/detail/saudi.py` | King Fahd wing, 2 minarets, 3 domes, plaza, roof |
| 3 | `saudi3` | `source/detail/saudi.py` | Northern building, King Abdullah Gate, Saudi Riwaq, 40 m Mas'a, minarets up to 137 m |
| 3 | `abraj` | `source/detail/abraj.py` | 7 towers, Clock Tower 601 m, clock faces, crescent, podium, lights |
| 3 | `city_modern` | `source/detail/city.py` | City from OSM: procedural façades, roads, tunnels, street lamps, hotels |
| 4 | `crowd` | `source/detail/crowd.py`, `source/detail/figures.py`, `source/detail/figures_cloth.py` | Library of figures per era, solver for tawaf and sa'i, arrivals through lanes, gates and galleries, numbers from the atlas |
| 4 | `pigeons` | `source/detail/pigeons.py` | 7 flocks on schedule, 8 flapping poses + 1 glide, delay between leader and followers |
| 4 | `traffic` | `source/detail/city.py` | Light traffic in acts 7–8 |
| 4 | `physika_fx` | `source/detail/physika_fx.py`, `source/detail/city_dust.py` | Houses at the edge collapse with dust (8–10 s, 51–58 s, and other expansions at the edge of the frame), stones settling as walls and arcades form, fragments. In the finished film the collapse at 8–11 s is simulated; later demolitions sink into the ground with dust from the same recordings (`source/detail/city_dust.py`) |
| Stage 10 | `audio` | `audio/` | Foley list from the scene data, making the effects, mix |

**Memory limit:** the scene of each act must fit into 24 GB (RTX 4090). Act 8 was to be measured in stage 4, before wave 3 started. Measured values are in [PRODUCTION.md](PRODUCTION.md).

## 15. Data

| Data | Source | Used | Licence |
|---|---|---|---|
| Elevation ±30 m, surface of the year 2000 | AWS Terrain Tiles (SRTM, February 2000; Bulbul still there, Jabal Omar not yet levelled) | Yes (`source/data/fetch_dem.py`) | Public domain / attribution |
| Elevation ±30 m, surface of 2011–15 with buildings | Copernicus GLO-30 (AWS) | Available, not downloaded by the scripts | Copernicus licence, free |
| Building footprints, roads, heights | OpenStreetMap (Overpass and the main API) | Yes (`source/data/fetch_osm.py`). Building coverage is thin: ±2,600 buildings within 3 km, ±900 with a height | ODbL, attribution "© OpenStreetMap contributors" |
| Additional footprints | Microsoft Building Footprints, Overture | Reserve | ODbL |
| Reference photographs | `refs/` | Partly included | See [`refs/README.md`](../refs/README.md) |

## 16. Open questions and how to check them

The list as it stood during production. Points without a result were not settled by a primary source; the film uses the values given above.

| # | Subject | Needed in | How to check |
|---|---|---|---|
| 1 | Orientation of the Ka'bah. **Done:** the door wall faces 56.3° (OSM) | Stage 2 | – |
| 2 | Height of the mataf floor (the DEM cannot give it, 277 m kept). Profile of the eastern ridge: **done** | Stage 2 | Height of the mataf: an official source |
| 3 | Position of the final camera and lens. **Done (error 10 px):** checked again in stage 3 against a grey-box render of the Clock Tower and the mataf; the final composition was then changed (section 10) | Stages 2–3 | – |
| 4 | Height of the Ka'bah, 13.1 or 14 m; height of the Black Stone | Wave 1 | Saudipedia, official site of the Two Holy Mosques |
| 5 | Size of the kiswah and its belt; how the kiswah is tied | Wave 1 | Saudipedia "Al-Kaaba's Kiswa", Arab News |
| 6 | Zamzam and Maqam buildings of the Ottoman period; lamp posts | Wave 2 | Saudipedia, Burton, Snouck Hurgronje, photographs of 1880 |
| 7 | Size of the Ottoman courtyard, height of the minarets, number of gates (**gates and plan done on 20 Dec 2026**, `docs/research/E_ottoman_mosque.md`; height of the minarets and number of dome rows still C) | Wave 2 | Photogrammetry of Sadiq Bey's photographs, Burton Appendix II, Burckhardt |
| 8 | Width of the lanes, density of houses in 1880 | Wave 2 | Photographs of 1880, Ottoman military survey of 1880 (Albarqawi) |
| 9 | Height of the modern hotels, coverage of building heights in OSM | Wave 3 | OSM, CTBUH Skyscraper Center |
| 10 | Haze and visibility | Stage 3 | Saudi meteorological data, reference photographs |
| 11 | Clothing of the Ottoman period, 1880, and the 1950s–70s | Wave 4 | 'Abd al-Ghaffar's photographic plates (QDL, public domain) |
| 12 | Crowd and pigeon numbers marked ✱ (Dridi 2015, Koshak & Fouda 2008, Nagy 2010, Dial & Biewener 1993) | Wave 4 | Read the original papers |

Checking most of these points needs access to Saudipedia, Wikipedia, Arab News, Archnet, Gutenberg, archive.org and OpenStreetMap.
