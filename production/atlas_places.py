"""Cartographic register for the unlettered 920-unit painted reference.

A place has one geographic anchor. Each regional composition has its own
lettering positions, measured on the same painting. Areas and traditions
have type but no point symbol. Lake landings are approximate shore locations.
"""

# (x, y, kind). The coordinates follow the painting, with north at the top.
PLACES = {
    "Hrafnborg": (117,477,"town"), "Saltvik": (225,522,"town"),
    "Ketilsfjord": (53,393,"town"), "Grátholm": (338,541,"town"),
    "Brimstead": (632,542,"town"), "Eldøy": (61,578,"town"),
    "Thornwall": (286,466,"town"), "Ormsund": (524,545,"town"),
    "Strandvik": (269,536,"town"), "Myrkwood": (194,280,"town"),
    "Kolhavn": (409,443,"town"), "Askveld": (548,466,"town"),
    "Rindgate": (755,401,"town"), "Stairwatch": (381,354,"town"),
    "Cairn Ness": (643,449,"shore"), "Reedbank": (693,449,"shore"),
    "Beinvaka": (551,376,"town"), "Frozen City": (451,98,"site"),
    "Chain-Boom": (80,516,"site"), "Salt-Pines": (127,396,"area"),
    "Siren’s Rock": (471,584,"site"), "Mast-Forest": (326,584,"water"),
    "Echoing Caves": (55,625,"site"), "Vent-Gardens": (83,609,"site"),
    "Grove of Upsal": (143,611,"site"), "High-Hall": (296,151,"site"),
    "Titan’s Stair": (422,330,"site"), "Ormá headwaters": (277,206,"river"),
    "Walking Stones": (297,277,"site"), "Myrvatn": (170,330,"lake"),
    "Methane Vents": (162,239,"area"), "Askfoss": (595,490,"river"),
    "Charcoal Keep": (452,403,"site"), "Asksjø": (493,444,"lake"),
    "Green Heart": (512,489,"legend"), "Bone-Fields": (576,344,"area"),
    "Ivory Tower": (656,343,"site"), "Hornvatn": (706,391,"lake"),
    "Iron Bogs": (164,256,"area"), "Ashen Woods": (365,315,"area"),
    "Ormá": (364,373,"river"), "Djupá": (237,357,"river"),
    "Saltá": (245,450,"river"), "Grátelva": (345,489,"river"),
    "Kolbekk": (458,454,"river"), "Urdvatn": (666,449,"lake"),
    "East-shore ring fort": (694,443,"shore"), "Aurora Spire": (694,98,"site"),
    "Vanaheim’s Joy": (814,74,"legend"), "Ancestral Lumenkin coves": (795,210,"area"),
    "Splintered Fjords": (101,503,"area"), "Weeping Coast": (513,580,"area"),
    "Singing Islands": (90,601,"area"), "Frozen Steppe": (670,307,"area"),
    "Throat of the World": (563,217,"area"), "Inland waters": (466,445,"area"),
    "White Waste": (494,40,"area"), "Midgard’s Shield": (367,216,"area"),
    "Surt’s Forge": (546,129,"site"), "Steam-Oasis": (550,255,"site"),
}

# (bounds, printed width, labels). Coordinates designate the middle of the type.
REGIONS = {
    "The Splintered Fjords": ((3,334,341,558),326,[
        ("Ketilsfjord",51,366), ("Salt-Pines",151,402), ("Hrafnborg",104,446),
        ("Chain-Boom",75,541), ("Saltvik",222,546), ("Thornwall",278,430)]),
    "The Weeping Coast": ((198,470,692,644),532,[
        ("Strandvik",254,501), ("Grátholm",337,517), ("Ormsund",525,516),
        ("Brimstead",644,576), ("Mast-Forest",321,616), ("Siren’s Rock",473,617),
        ("Ormá",486,485)]),
    "The Singing Islands": ((0,546,210,659),326,[
        ("Eldøy",45,563), ("Echoing Caves",39,645), ("Vent-Gardens",98,586),
        ("Grove of Upsal",155,640)]),
    "Midgard’s Shield": ((200,108,493,389),306,[
        ("High-Hall",296,129), ("Ormá headwaters",280,231),
        ("Titan’s Stair",439,297), ("Stairwatch",379,376)]),
    "The Iron Bogs": ((75,196,358,357),326,[
        ("Methane Vents",141,216), ("Walking Stones",299,304),
        ("Myrkwood",190,260), ("Myrvatn",154,348)]),
    "The Ashen Woods": ((274,278,640,523),326,[
        ("Charcoal Keep",452,373), ("Kolhavn",355,448), ("Asksjø",503,407),
        ("Askveld",552,444), ("Askfoss",602,508), ("Green Heart",460,491)]),
    "The Frozen Steppe": ((475,257,833,455),532,[
        ("Bone-Fields",559,315), ("Ivory Tower",648,288),
        ("Beinvaka",549,406), ("Hornvatn",672,419), ("Rindgate",770,378)]),
    "The inland waters": ((0,119,920,591),532,[
        ("High-Hall",295,143), ("Iron Bogs",134,244), ("Ashen Woods",385,282),
        ("Ormá",361,348), ("Djupá",184,363), ("Saltá",208,440),
        ("Grátelva",311,477), ("Kolhavn",379,419), ("Kolbekk",444,477),
        ("Askfoss",555,505), ("Urdvatn",656,387),
        ("Reedbank",809,477), ("East-shore ring fort",807,339),
        ("Cairn Ness",644,475), ("Hrafnborg",101,505), ("Saltvik",210,553),
        ("Ormsund",520,568), ("Brimstead",639,567)]),
    "The White Waste": ((321,0,917,242),532,[
        ("Frozen City",446,142), ("Aurora Spire",690,148),
        ("Vanaheim’s Joy",815,114), ("Ancestral Lumenkin coves",799,222)]),
    "The Throat of the World": ((308,27,692,301),326,[
        ("White Waste",604,61), ("Midgard’s Shield",396,232),
        ("Surt’s Forge",555,105), ("Steam-Oasis",554,282)]),
}

# The Ormá mouth on the coast plate is a different reach of the same river.
REGIONAL_ANCHORS = {("The Weeping Coast","Ormá"):(490,507)}
QUALIFIERS = {"Vanaheim’s Joy":"location unknown","Green Heart":"traditional site"}
