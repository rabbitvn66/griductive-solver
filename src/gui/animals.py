"""Thú cưng dạng SVG (lấy từ design). {c1} là màu thân, thay khi render."""

SPECIES = ["cat", "corgi", "hedgehog", "owl", "rabbit", "mouse"]

# Màu thân theo từng loài, 3 sắc độ (design: palette).
PALETTE = {
    "cat": ["#A3B1CB", "#E2B07A", "#9A8F99"],
    "corgi": ["#EBA65F", "#D98C4E", "#C9A06A"],
    "hedgehog": ["#6B4E3F", "#7C6A5A", "#5B4A55"],
    "owl": ["#9A7FB0", "#B58F6A", "#7FA39A"],
    "rabbit": ["#DCCFF0", "#F0E0D0", "#E8D8E4"],
    "mouse": ["#D3CCC1", "#C7B8A8", "#CFC6D6"],
}

SVG = {
    "cat": (
        "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'><path d='M13 26 L15 6 L31 17 Z' fill='{c1}'></path><path d='M51 26 L49 6 L33 17 Z' fill='{c1}'></path><path d='M17 21 L18 12 L25 17 Z' fill='#F2B8BE'></path><path d='M47 21 L46 12 L39 17 Z' fill='#F2B8BE'></path><ellipse cx='32' cy='37' rx='22' ry='19' fill='{c1}'></ellipse><ellipse cx='32' cy='45' rx='10' ry='7' fill='#EEF1F7'></ellipse><circle cx='23.5' cy='34' r='2.8' fill='#2B2433'></circle><circle cx='40.5' cy='34' r='2.8' fill='#2B2433'></circle><path d='M29.5 41 L34.5 41 L32 44 Z' fill='#D9738A'></path><path d='M32 44 Q30 47 27 46 M32 44 Q34 47 37 46' stroke='#2B2433' stroke-width='1.5' fill='none' stroke-linecap='round'></path><ellipse cx='17' cy='41' rx='3.6' ry='2.2' fill='#F2A7B4'></ellipse><ellipse cx='47' cy='41' rx='3.6' ry='2.2' fill='#F2A7B4'></ellipse></svg>"
    ),
    "corgi": (
        "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'><path d='M11 30 L9 7 L28 17 Z' fill='{c1}'></path><path d='M53 30 L55 7 L36 17 Z' fill='{c1}'></path><path d='M14 25 L13 14 L23 19 Z' fill='#F7CFA6'></path><path d='M50 25 L51 14 L41 19 Z' fill='#F7CFA6'></path><ellipse cx='32' cy='37' rx='23' ry='19' fill='{c1}'></ellipse><path d='M28 20 L36 20 L38 36 L26 36 Z' fill='#FFF4DF'></path><ellipse cx='32' cy='45' rx='13' ry='9.5' fill='#FFF4DF'></ellipse><circle cx='22.5' cy='35' r='2.8' fill='#2B2433'></circle><circle cx='41.5' cy='35' r='2.8' fill='#2B2433'></circle><ellipse cx='32' cy='41' rx='4.2' ry='3' fill='#2B2433'></ellipse><path d='M32 44 Q29 48 26 47 M32 44 Q35 48 38 47' stroke='#2B2433' stroke-width='1.5' fill='none' stroke-linecap='round'></path><ellipse cx='32' cy='51' rx='3' ry='3.4' fill='#E26D7E'></ellipse></svg>"
    ),
    "hedgehog": (
        "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'><ellipse cx='32' cy='40' rx='26' ry='18' fill='{c1}'></ellipse><path d='M5 42 L7 27 L13 31 L14 16 L22 22 L27 9 L33 20 L40 10 L43 22 L50 15 L51 29 L58 27 L59 42 Z' fill='{c1}'></path><ellipse cx='32' cy='44' rx='19' ry='15' fill='#F1D5B0'></ellipse><circle cx='25' cy='42' r='2.6' fill='#2B2433'></circle><circle cx='39' cy='42' r='2.6' fill='#2B2433'></circle><circle cx='32' cy='49' r='3.2' fill='#2B2433'></circle><ellipse cx='20' cy='48' rx='3.4' ry='2.1' fill='#F2A7B4'></ellipse><ellipse cx='44' cy='48' rx='3.4' ry='2.1' fill='#F2A7B4'></ellipse><path d='M29 53 Q32 56 35 53' stroke='#2B2433' stroke-width='1.5' fill='none' stroke-linecap='round'></path></svg>"
    ),
    "owl": (
        "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'><path d='M14 22 L12 8 L25 16 Z' fill='{c1}'></path><path d='M50 22 L52 8 L39 16 Z' fill='{c1}'></path><ellipse cx='32' cy='38' rx='23' ry='21' fill='{c1}'></ellipse><ellipse cx='32' cy='49' rx='13' ry='9' fill='#F3EAF6'></ellipse><circle cx='22.5' cy='33' r='9.5' fill='#FFF8E8'></circle><circle cx='41.5' cy='33' r='9.5' fill='#FFF8E8'></circle><circle cx='22.5' cy='33' r='4.2' fill='#2B2433'></circle><circle cx='41.5' cy='33' r='4.2' fill='#2B2433'></circle><circle cx='23.8' cy='31.6' r='1.2' fill='#fff'></circle><circle cx='42.8' cy='31.6' r='1.2' fill='#fff'></circle><path d='M29.5 41 L34.5 41 L32 46 Z' fill='#E8A93B'></path></svg>"
    ),
    "rabbit": (
        "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'><ellipse cx='22' cy='15' rx='6' ry='14' transform='rotate(-8 22 15)' fill='{c1}'></ellipse><ellipse cx='22' cy='15' rx='3' ry='10' transform='rotate(-8 22 15)' fill='#F0B9CB'></ellipse><ellipse cx='42' cy='15' rx='6' ry='14' transform='rotate(8 42 15)' fill='{c1}'></ellipse><ellipse cx='42' cy='15' rx='3' ry='10' transform='rotate(8 42 15)' fill='#F0B9CB'></ellipse><ellipse cx='32' cy='41' rx='22' ry='18' fill='{c1}'></ellipse><circle cx='24' cy='39' r='2.7' fill='#2B2433'></circle><circle cx='40' cy='39' r='2.7' fill='#2B2433'></circle><ellipse cx='32' cy='45' rx='2.6' ry='1.9' fill='#D9738A'></ellipse><path d='M32 47 Q29 51 26 49 M32 47 Q35 51 38 49' stroke='#2B2433' stroke-width='1.5' fill='none' stroke-linecap='round'></path><ellipse cx='18' cy='46' rx='3.6' ry='2.2' fill='#F2A7B4'></ellipse><ellipse cx='46' cy='46' rx='3.6' ry='2.2' fill='#F2A7B4'></ellipse></svg>"
    ),
    "mouse": (
        "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'><circle cx='14' cy='22' r='11' fill='{c1}'></circle><circle cx='14' cy='22' r='6.5' fill='#F0B9CB'></circle><circle cx='50' cy='22' r='11' fill='{c1}'></circle><circle cx='50' cy='22' r='6.5' fill='#F0B9CB'></circle><ellipse cx='32' cy='40' rx='21' ry='19' fill='{c1}'></ellipse><ellipse cx='32' cy='48' rx='10' ry='7.5' fill='#F4EEE3'></ellipse><circle cx='24' cy='38' r='2.7' fill='#2B2433'></circle><circle cx='40' cy='38' r='2.7' fill='#2B2433'></circle><circle cx='32' cy='45' r='2.8' fill='#D9738A'></circle><path d='M32 47.5 Q29 51 26 49.5 M32 47.5 Q35 51 38 49.5' stroke='#2B2433' stroke-width='1.5' fill='none' stroke-linecap='round'></path></svg>"
    ),
}
