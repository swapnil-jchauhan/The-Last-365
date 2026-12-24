"""Review cameras. Positions are concept-map pixels, heights are metres above the ground."""

VIEWS = {
    "overview": dict(at=(640, 1010), to=(640, 500), h=1500, th=0, lens=24),
    "valley": dict(at=(300, 640), to=(200, 300), h=70, th=0, lens=28),
    "forest": dict(at=(306, 262), to=(280, 235), lens=24),
    "lake": dict(at=(300, 305), to=(250, 450), h=4, th=2),
    "edge_east": dict(at=(1150, 700), to=(1236, 640), h=3, th=10),
    "edge_south": dict(at=(560, 990), to=(590, 1050), h=2, th=12),
    "street": dict(at=(627, 590), to=(627, 470), lens=26),
}
