#!/usr/bin/env python3
"""The World Desk -- Saturday 28 November 2026.

Pure-stdlib PNG renderer (zlib/struct only, no PIL, no network).
Draws a "world desk" front page: navy header with the date, a dot-grid
world map with numbered pins for the top stories, 40 date-checked stories
in two columns grouped by region, and a markets strip at the bottom.
Deterministic: same input always writes the same bytes.
"""
import os
import struct
import zlib

W, H = 1024, 1024

PAPER = (247, 241, 227)
INK = (28, 32, 44)
NAVY = (22, 38, 77)
NAVY_DK = (15, 27, 56)
SEA = (214, 226, 232)
LAND = (46, 111, 106)
LAND_LT = (90, 150, 145)
PIN = (192, 57, 43)
WHITE = (255, 255, 255)
RULE = (180, 168, 140)
MUTED = (96, 92, 80)

# Region colours (badge + legend): (key, label, colour)
REGIONS = [
    ("ME", "MIDDLE EAST", (176, 58, 46)),
    ("EU", "EUROPE", (31, 97, 141)),
    ("EA", "EAST ASIA", (30, 132, 73)),
    ("SA", "SOUTH ASIA", (125, 102, 8)),
    ("SE", "S-E ASIA", (14, 122, 134)),
    ("OC", "OCEANIA", (40, 116, 166)),
    ("AF", "AFRICA", (185, 119, 14)),
    ("NA", "N. AMERICA", (108, 52, 131)),
    ("SA2", "S. AMERICA", (148, 49, 38)),
]
RCOL = {r[0]: r[2] for r in REGIONS}

# (number, region, headline) -- every story happened or was first
# reported on Saturday 28 November 2026.
STORIES = [
    (1, "ME", "GAZA: ISRAELI STRIKE KILLS 2 MSF STAFF OUTSIDE CLINIC; IDF ADMITS IT"),
    (2, "ME", "SAUDI DEFENCES INTERCEPT HOUTHI CRUISE MISSILE OVER RIYADH"),
    (3, "ME", "NETANYAHU OFFERS ROTATING PREMIERSHIP TO EISENKOT"),
    (4, "ME", "IRAN-MADE DRONE KILLED TWO ITALIANS IN KUWAIT, ITALY SAYS"),
    (5, "ME", "FLYDUBAI TO RESTART TEL AVIV FLIGHTS IN DECEMBER"),
    (6, "ME", "HOUTHIS WARN BRITAIN OVER BACKING SAUDI FORCES"),
    (7, "ME", "PAKISTAN, SAUDI ARABIA, TURKIYE REAFFIRM DEFENCE PACT"),
    (8, "EU", "RUSSIA CLAIMS 1,246 UKRAINIAN DRONES DOWNED OVERNIGHT"),
    (9, "EU", "KYIV PROPOSES BLACK SEA CEASEFIRE FOR FOOD EXPORTS"),
    (10, "EU", "ZELENSKYY WARNS OF LOOMING RUSSIAN ATTACK ON POWER GRID"),
    (11, "EU", "GERMANY PASSES RECORD EUR 556BN BUDGET FOR 2027"),
    (12, "EU", "GERMANY APPROVES ABOUT EUR 12BN UKRAINE AID FOR 2027"),
    (13, "EU", "SPAIN VOTES SUNDAY IN SNAP ELECTION; PP LEADS POLLS"),
    (14, "EU", "UK ENERGY BILLS TO RISE 26% IN JANUARY"),
    (15, "EU", "KREMLIN REACTS TO FAILED FUEL DELIVERIES TO TRUMP"),
    (16, "EU", "GREECE TO GET ISRAELI-MADE SPICE MUNITIONS FOR F-16S"),
    (17, "EA", "TAIWAN VOTES IN LOCAL ELECTIONS AND NUCLEAR REFERENDUM"),
    (18, "EA", "CHINA SENDS 33 WARPLANES, 8 WARSHIPS AS TAIWAN VOTES"),
    (19, "EA", "KMT HOLDS TAIPEI IN TAIWAN LOCAL ELECTIONS"),
    (20, "OC", "VICTORIA: LIBERALS WIN LANDSLIDE, ENDING 12 YEARS OF LABOR"),
    (21, "OC", "JESS WILSON TO BE FIRST POPULARLY ELECTED FEMALE PREMIER"),
    (22, "EA", "NORTH KOREAN HACKERS LAUNDER $6.3BN CRYPTO HAUL"),
    (23, "EA", "KIM URGES LOCAL LEADERS TO RELAY ORDERS"),
    (24, "EA", "SOUTH KOREA CRACKS DOWN ON AI CHEATING IN EXAMS"),
    (25, "SE", "MYANMAR AIRSTRIKE ON WEDDING VENUE KILLS ABOUT 20"),
    (26, "SA", "KUNAR BLAST BESIDE SCHOOL KILLS 7 STUDENTS, ABOUT 100 HURT"),
    (27, "SA", "BANGLADESH MAY SEEK ICJ IF INDIA WON'T EXTRADITE HASINA"),
    (28, "EA", "YANDEX PLANS HUMANOID-ROBOT DELIVERY"),
    (29, "OC", "AUSTRALIA SANCTIONS PEOPLE OVER IRAN-LINKED ANTISEMITIC ATTACKS"),
    (30, "EA", "DENISOVAN REMAINS FOUND IN SOUTHERN CHINA"),
    (31, "AF", "KENYA: CULT LEADER MACKENZIE CONVICTED OVER 123 DEATHS"),
    (32, "AF", "SUDAN: WAR STEALING A GENERATION OF CHILDHOOD"),
    (33, "AF", "UGANDA BEGINS AFRICA'S FIRST MRNA EBOLA VACCINE TRIAL"),
    (34, "AF", "MIGRANT BOAT OFF CANARY ISLANDS: AT LEAST 8 DEAD"),
    (35, "SA2", "PERU HELICOPTER CRASH IN VRAEM KILLS 8"),
    (36, "SA2", "ARGENTINA TRIBUNAL REJECTS BID TO HALT FALKLANDS OIL DRILLING"),
    (37, "SA2", "ARGENTINA CONGRESS BANS CENTRAL BANK PRINTING MONEY"),
    (38, "NA", "MEXICO FILES COMPLAINT OVER DEA TIP LINES"),
    (39, "NA", "TWO US PASSENGER JETS MAKE CONTACT AT WASHINGTON AIRPORT"),
    (40, "NA", "CANADA TOP COURT LARGELY UPHOLDS QUEBEC RELIGIOUS SYMBOLS BAN"),
]

# Numbered map pins: (story number, lon, lat, dx, dy) -- dx/dy nudge a
# pin's drawn spot so neighbours in a tight cluster stay readable.
PINS = [
    (1, 34.5, 31.5, 0, 0), (2, 46.7, 24.6, 0, 0), (8, 37.6, 55.7, 7, -7),
    (9, 30.5, 50.4, -9, 11), (11, 13.4, 52.5, 0, 0), (13, -3.7, 40.4, 0, 0),
    (17, 121.5, 25.0, 0, 0), (20, 145.0, -37.8, 0, 0),
    (26, 71.0, 34.9, 0, 0), (31, 36.8, -1.3, 0, 0), (35, -77.0, -12.0, 0, 0),
    (36, -58.4, -34.6, 0, 0),
]

# Land masses as ellipses in (lon, lat, rx_lon, ry_lat).
LAND_ELLIPSES = [
    (-100, 48, 38, 22), (-85, 15, 10, 7), (-42, 74, 10, 6),
    (-60, -15, 18, 28), (18, 5, 22, 30), (12, 52, 22, 12),
    (90, 60, 55, 14), (100, 20, 28, 16), (134, -25, 16, 10),
    (-2, 54, 4, 5), (138, 37, 5, 8), (172, -41, 4, 6), (115, -2, 14, 5),
]

# 5x7 pixel font, uppercase + digits + punctuation. Each glyph is 7 rows
# of 5 bits written as strings.
FONT = {
    "A": ("01110", "10001", "10001", "11111", "10001", "10001", "10001"),
    "B": ("11110", "10001", "10001", "11110", "10001", "10001", "11110"),
    "C": ("01110", "10001", "10000", "10000", "10000", "10001", "01110"),
    "D": ("11110", "10001", "10001", "10001", "10001", "10001", "11110"),
    "E": ("11111", "10000", "10000", "11110", "10000", "10000", "11111"),
    "F": ("11111", "10000", "10000", "11110", "10000", "10000", "10000"),
    "G": ("01110", "10001", "10000", "10111", "10001", "10001", "01111"),
    "H": ("10001", "10001", "10001", "11111", "10001", "10001", "10001"),
    "I": ("01110", "00100", "00100", "00100", "00100", "00100", "01110"),
    "J": ("00111", "00010", "00010", "00010", "00010", "10010", "01100"),
    "K": ("10001", "10010", "10100", "11000", "10100", "10010", "10001"),
    "L": ("10000", "10000", "10000", "10000", "10000", "10000", "11111"),
    "M": ("10001", "11011", "10101", "10101", "10001", "10001", "10001"),
    "N": ("10001", "11001", "10101", "10011", "10001", "10001", "10001"),
    "O": ("01110", "10001", "10001", "10001", "10001", "10001", "01110"),
    "P": ("11110", "10001", "10001", "11110", "10000", "10000", "10000"),
    "Q": ("01110", "10001", "10001", "10001", "10101", "10010", "01101"),
    "R": ("11110", "10001", "10001", "11110", "10100", "10010", "10001"),
    "S": ("01111", "10000", "10000", "01110", "00001", "00001", "11110"),
    "T": ("11111", "00100", "00100", "00100", "00100", "00100", "00100"),
    "U": ("10001", "10001", "10001", "10001", "10001", "10001", "01110"),
    "V": ("10001", "10001", "10001", "10001", "10001", "01010", "00100"),
    "W": ("10001", "10001", "10001", "10101", "10101", "10101", "01010"),
    "X": ("10001", "10001", "01010", "00100", "01010", "10001", "10001"),
    "Y": ("10001", "10001", "01010", "00100", "00100", "00100", "00100"),
    "Z": ("11111", "00001", "00010", "00100", "01000", "10000", "11111"),
    "0": ("01110", "10001", "10011", "10101", "11001", "10001", "01110"),
    "1": ("00100", "01100", "00100", "00100", "00100", "00100", "01110"),
    "2": ("01110", "10001", "00001", "00010", "00100", "01000", "11111"),
    "3": ("11111", "00010", "00100", "00010", "00001", "10001", "01110"),
    "4": ("00010", "00110", "01010", "10010", "11111", "00010", "00010"),
    "5": ("11111", "10000", "11110", "00001", "00001", "10001", "01110"),
    "6": ("00110", "01000", "10000", "11110", "10001", "10001", "01110"),
    "7": ("11111", "00001", "00010", "00100", "01000", "01000", "01000"),
    "8": ("01110", "10001", "10001", "01110", "10001", "10001", "01110"),
    "9": ("01110", "10001", "10001", "01111", "00001", "00010", "01100"),
    " ": ("00000", "00000", "00000", "00000", "00000", "00000", "00000"),
    ".": ("00000", "00000", "00000", "00000", "00000", "01100", "01100"),
    ",": ("00000", "00000", "00000", "00000", "01100", "00100", "01000"),
    ":": ("00000", "01100", "01100", "00000", "01100", "01100", "00000"),
    ";": ("00000", "01100", "01100", "00000", "01100", "00100", "01000"),
    "-": ("00000", "00000", "00000", "01110", "00000", "00000", "00000"),
    "'": ("00100", "00100", "01000", "00000", "00000", "00000", "00000"),
    "(": ("00010", "00100", "01000", "01000", "01000", "00100", "00010"),
    ")": ("01000", "00100", "00010", "00010", "00010", "00100", "01000"),
    "%": ("11001", "11010", "00010", "00100", "01000", "01011", "10011"),
    "+": ("00000", "00100", "00100", "11111", "00100", "00100", "00000"),
    "/": ("00001", "00010", "00010", "00100", "01000", "01000", "10000"),
    "&": ("01100", "10010", "10100", "01000", "10101", "10010", "01101"),
    "$": ("00100", "01111", "10100", "01110", "00101", "11110", "00100"),
    "!": ("00100", "00100", "00100", "00100", "00100", "00000", "00100"),
    "?": ("01110", "10001", "00001", "00010", "00100", "00000", "00100"),
    "=": ("00000", "00000", "11111", "00000", "11111", "00000", "00000"),
}


class Canvas:
    def __init__(self, w, h, bg):
        self.w, self.h = w, h
        self.px = bytearray(bg * (w * h))

    def set(self, x, y, c):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            self.px[i:i + 3] = bytes(c)

    def rect(self, x, y, w, h, c):
        for yy in range(y, y + h):
            for xx in range(x, x + w):
                self.set(xx, yy, c)

    def hline(self, x, y, w, c):
        for xx in range(x, x + w):
            self.set(xx, y, c)

    def vline(self, x, y, h, c):
        for yy in range(y, y + h):
            self.set(x, yy, c)

    def circle(self, cx, cy, r, c, fill=True):
        for yy in range(cy - r, cy + r + 1):
            for xx in range(cx - r, cx + r + 1):
                d = (xx - cx) ** 2 + (yy - cy) ** 2
                if fill and d <= r * r:
                    self.set(xx, yy, c)
                elif not fill and r * r - 2 * r <= d <= r * r:
                    self.set(xx, yy, c)

    def disc(self, cx, cy, r, c):
        self.circle(cx, cy, r, c, fill=True)

    def text(self, s, x, y, scale, c):
        """Draw s at (x, y); glyph advance is 6*scale, height 7*scale."""
        cx = x
        for ch in s.upper():
            glyph = FONT.get(ch, FONT[" "])
            for row in range(7):
                bits = glyph[row]
                for col in range(5):
                    if bits[col] == "1":
                        self.rect(cx + col * scale, y + row * scale,
                                  scale, scale, c)
            cx += 6 * scale
        return cx

    def text_w(self, s, scale):
        return len(s) * 6 * scale


def wrap(text, width_chars):
    """Greedy word wrap to at most 2 lines of width_chars."""
    words = text.split(" ")
    lines, cur = [], ""
    for wd in words:
        nxt = wd if not cur else cur + " " + wd
        if len(nxt) <= width_chars:
            cur = nxt
        else:
            lines.append(cur)
            cur = wd
    if cur:
        lines.append(cur)
    if len(lines) > 2:
        lines = lines[:2]
        while len(lines[1]) > width_chars - 3:
            lines[1] = lines[1][:-1]
        lines[1] = lines[1].rstrip() + "..."
    return lines


def lonlat_to_xy(lon, lat, mx, my, mw, mh):
    x = mx + int((lon + 180.0) / 360.0 * mw)
    y = my + int((90.0 - lat) / 180.0 * mh)
    return x, y


def draw_map(cv, mx, my, mw, mh):
    cv.rect(mx, my, mw, mh, SEA)
    # faint graticule
    for lon in range(-150, 181, 30):
        x, _ = lonlat_to_xy(lon, 0, mx, my, mw, mh)
        for y in range(my, my + mh, 4):
            cv.set(x, y, (196, 210, 218))
    for lat in range(-60, 91, 30):
        _, y = lonlat_to_xy(0, lat, mx, my, mw, mh)
        for x in range(mx, mx + mw, 4):
            cv.set(x, y, (196, 210, 218))
    # land dots
    step = 8
    for gy in range(my + 4, my + mh - 2, step):
        for gx in range(mx + 4, mx + mw - 2, step):
            lon = (gx - mx) / mw * 360.0 - 180.0
            lat = 90.0 - (gy - my) / mh * 180.0
            on_land = False
            for (clon, clat, rx, ry) in LAND_ELLIPSES:
                dx = (lon - clon) / rx
                dy = (lat - clat) / ry
                if dx * dx + dy * dy <= 1.0:
                    on_land = True
                    break
            if on_land:
                cv.disc(gx, gy, 2, LAND if (gx // step + gy // step) % 2 else LAND_LT)
    # pins
    for (num, lon, lat, dx, dy) in PINS:
        px, py = lonlat_to_xy(lon, lat, mx, my, mw, mh)
        px += dx
        py += dy
        cv.disc(px, py, 10, WHITE)
        cv.circle(px, py, 10, PIN, fill=False)
        cv.disc(px, py, 9, PIN)
        label = str(num)
        tw = len(label) * 6
        cv.text(label, px - tw // 2, py - 3, 1, WHITE)


def draw_story(cv, num, region, headline, x, y):
    col = RCOL[region]
    cv.disc(x + 9, y + 7, 9, col)
    label = str(num)
    tw = len(label) * 6
    cv.text(label, x + 9 - tw // 2, y + 4, 1, WHITE)
    lines = wrap(headline, 37)
    tx = x + 24
    for i, ln in enumerate(lines):
        cv.text(ln, tx, y + i * 15, 2, INK)
    return y + 31


def main():
    cv = Canvas(W, H, PAPER)

    # ---- header: dark navy band ----
    cv.rect(0, 0, W, 80, NAVY)
    cv.rect(0, 80, W, 4, (200, 164, 60))
    cv.text("THE WORLD DESK", 16, 10, 4, WHITE)
    cv.text("SATURDAY 28 NOVEMBER 2026", 16, 52, 2, (200, 164, 60))
    right = "40 STORIES - 9 REGIONS - ONE DAY"
    cv.text(right, W - 16 - cv.text_w(right, 2), 52, 2, WHITE)

    # ---- world map ----
    mx, my, mw, mh = 16, 88, 992, 204
    draw_map(cv, mx, my, mw, mh)
    cv.text("PINNED: THE DAY'S 12 BIGGEST STORIES", 16, 296, 1, MUTED)
    # region legend, right side of the same line
    lx = 340
    for (key, label, col) in REGIONS:
        cv.rect(lx, 296, 8, 8, col)
        lx += 11
        lx = cv.text(label, lx, 296, 1, MUTED) + 10

    # ---- stories: two columns ----
    cv.hline(16, 316, 992, RULE)
    col_x = [16, 520]
    y = 324
    for i, (num, region, headline) in enumerate(STORIES):
        cx = col_x[i // 20]
        cy = 324 + (i % 20) * 31
        draw_story(cv, num, region, headline, cx, cy)
    cv.vline(512, 320, 624, RULE)

    # ---- markets strip ----
    cv.rect(0, 950, W, 74, NAVY_DK)
    cv.text("MARKETS   S&P 500 +1.6%    SHANGHAI +3.73%    BRENT ABOUT $91",
            16, 958, 2, WHITE)
    cv.text("ALSO   UN: HUNGER TO DEEPEN IN 16 COUNTRIES - WHO: MEASLES STALLED",
            16, 978, 2, (200, 164, 60))
    cv.text("UK ENERGY BILLS TO RISE 26% IN JAN - US DISABLES SHIP IN GULF OF OMAN",
            16, 998, 2, WHITE)

    # ---- PNG encode (deterministic: fixed filter, level 9) ----
    raw = bytearray()
    stride = W * 3
    for yy in range(H):
        raw.append(0)
        raw += cv.px[yy * stride:(yy + 1) * stride]
    comp = zlib.compress(bytes(raw), 9)

    def chunk(typ, data):
        c = struct.pack(">I", len(data)) + typ + data
        c += struct.pack(">I", zlib.crc32(typ + data) & 0xFFFFFFFF)
        return c

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", comp)
    png += chunk(b"IEND", b"")

    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    out_path = os.path.join(out_dir, "entry.png")
    with open(out_path, "wb") as f:
        f.write(png)


if __name__ == "__main__":
    main()
