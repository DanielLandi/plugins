# Worked example: Igreja Matriz de Batatais

The method in [SKILL.md](../SKILL.md) was developed on this site: the Igreja Matriz do
Senhor Bom Jesus da Cana Verde in Batatais, São Paulo, Brazil, its two praça blocks and
the shopfronts around them. Two independent scripted reconstructions are published at
https://haik.world/models/batatais/about/. Use this file when the user asks for this
site, or as a model of the level of detail each step reaches. The numbers below are
starting guides to check against fresh evidence, not a measured survey.

## Scope

- The church (exterior only), on the west block, Praça da Matriz.
- The garden block east of it, Praça Cônego Joaquim Alves: bandstand (coreto), two
  fountains and a pond, clipped topiary, palms and broad shade trees, benches, lamps.
- The street fronts facing both blocks, then further rings of blocks outward.
- The site is treated as flat: one ground plane at `z = 0`.

## Evidence

- OpenStreetMap: an initial area of latitude −20.8945…−20.8895, longitude
  −47.5875…−47.5815. It returns the streets, both praça outlines, footways, garden beds,
  the fountains, the coreto and some building footprints, including the church
  (footprint centroid near −20.891804, −47.584742; about 64 m by 40 m).
- Street-level panoramas for the fronts. Two street names differ between Google and
  OpenStreetMap (Rua Barão de Cotegipe there is Rua Dr. Leandro Cavalcante here; the
  garden-block stretch of Rua da Andorama is labelled Praça Cônego Joaquim Alves).
- Wikimedia Commons photographs of the church front, sides, rear and stained glass;
  their licences differ (several are CC BY-SA), so record each one.
- The municipal heritage inventory
  (https://www.batatais.sp.gov.br/uploads/tinymce/urbanistico/pdanexos.pdf) identifies
  the church, squares and surrounding facades as one heritage ensemble; it gives
  context, not measured elevations. The municipal tourism page
  (https://www.batatais.sp.gov.br/servicos/outros/pontos-turisticos) describes the
  church and its stained glass.

## Frame

Metres, origin near the church footprint centroid, `+x` north and `−y` east. The church
faces east; its nave runs along `y`. The map traces the church footprint about 2.5°
askew of its streets, while aerial views show church, kerbs and planting parallel: one
reconstruction rotated the church onto the street grid by that angle and recorded it.

| Feature | Starting guide |
|---|---|
| Church front / rear | y ≈ −31 / +33, x ≈ ±20 at the widest |
| Church block, Praça da Matriz | x ≈ −56…52, y ≈ −38…75 |
| Garden block, Praça Cônego Joaquim Alves | east of the church, y ≈ −39…−150 |
| Rua Celso Garcia / Rua da Andorama | north (x ≈ 54…60) / south (x ≈ −60) edges |
| Rua Maj. Antônio Cândido | between church and garden, y ≈ −39 |
| Rua Dr. Alberto Gaspar Gomes | east of the garden, y ≈ −153 |
| Rua Dr. Leandro Cavalcante | west of the church, y ≈ 79 |

Building lines sit about 6.5 m from the street centre-lines (4 m half-road plus a 2.5 m
sidewalk). The streets round the squares are one-way, counter-clockwise: check the
map's `oneway` tags and park vehicles accordingly.

## The church

Built 1928–1953 after the Duomo Nuovo of Brescia. Massing: nave, transept, apse,
crossing dome on a windowed drum, twin bell towers on the east front, a two-storey rear
block with a clock tower, small semicircular corner chapels.

- **East front:** a three-bay pedimented centre with engaged round columns and Ionic
  capitals (earlier passes modelled Corinthian pilasters until a close crop of the
  photograph showed otherwise); an inscribed entablature, *HIC DOMUS DEI ET PORTA
  CAELI*; an attic with a cartouche on the skyline; a dark double door under an arch
  holding a mosaic; a grey socle about 1.2 m high and a flight of front steps with
  handrails.
- **Towers:** statue niches in small aedicules, square louvred windows, recessed shaft
  panels, belfries with louvred arches and oculi, ribbed copper-brown domes, ball
  finials and crosses.
- **Sides and rear:** pilasters between arched stained-glass windows with a clerestory
  above, terracotta roofs, pedimented transept ends, ribbed half-domes on the chapels;
  the rear block has a balustrade parapet, arched doors and windows, an inscribed
  frieze and a clock stage with four faces.
- **Stained glass:** 48 windows by Conrado Sorgenicht Filho. From outside they read dark
  behind a lead grid; any figurative glass in a model is an interpretation, not a
  reproduction.

Heights are the least certain numbers. The two published reconstructions disagree:
one has taller, narrower front towers, the other lower towers and a more dominant dome.
Neither is ground truth; record your estimate and its basis.

## The garden

Build paths and beds from the mapped footways and garden polygons, then the planting.
The coreto stands in a round plaza: centre it on the mapped footway ring (the mapped
coreto footprint sat a few metres off that centre). Against an aerial photograph the
whole mapped garden layout appeared shifted by about 4 m; one reconstruction kept the
map's layout so the garden stayed consistent with itself, and recorded the offset.
Clipped hedges and topiary forms, palms, broad ficus and benches follow the photographs;
planting positions not visible in any image are estimates.

## Street fronts and the tour

The fronts facing the squares were surveyed lot by lot from panoramas, then the rings
beyond them, each front as data with a bespoke builder only for distinctive lots. Shop
signs were redrawn, not cropped from panoramas. Locate the Raytur travel agency from
evidence instead of guessing its lot. A camera tour from the garden, through an orbit
of the church, to a finish at Raytur is one route, not a required one.
