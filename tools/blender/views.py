"""Review cameras. Positions are concept-map pixels, heights are metres above the ground."""

VIEWS = {
    "overview": dict(at=(640, 1010), to=(640, 500), h=1500, th=0, lens=24),
    "valley": dict(at=(300, 640), to=(200, 300), h=70, th=0, lens=28),
    "forest": dict(at=(306, 262), to=(280, 235), lens=24),
    "lake": dict(at=(300, 305), to=(250, 450), h=4, th=2),
    "edge_east": dict(at=(1150, 700), to=(1236, 640), h=3, th=10),
    "edge_south": dict(at=(560, 990), to=(590, 1050), h=2, th=12),
    "north_slide": dict(at=(716, 66), to=(713, 40), h=2, th=8),
    "west_slide": dict(at=(74, 648), to=(46, 659), h=2, th=8),
    "tunnel": dict(at=(1212, 479), to=(1230, 480), h=2.2, th=6),
    "south_block": dict(at=(745, 1024), to=(745, 1046), h=5, th=3),
    "rail_block": dict(at=(1206, 746), to=(1230, 754), h=4, th=4),
    "river_n": dict(at=(66, 176), to=(44, 142), h=9, th=4),
    "river_s": dict(at=(66, 792), to=(44, 826), h=9, th=3),
    "tower14": dict(at=(262, 118), to=(236, 108), h=3, th=26, lens=22),
    "pylons": dict(at=(74, 880), to=(63, 720), h=6, th=22),
    "meadow": dict(at=(620, 720), to=(560, 700)),
    "street": dict(at=(627, 590), to=(627, 470), lens=26),
}
