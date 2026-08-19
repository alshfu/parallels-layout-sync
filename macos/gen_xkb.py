#!/usr/bin/env python3
"""gen_xkb — turn a dump_kbd JSON dump into xkb symbol/keymap files that
clone macOS keyboard layouts 1:1 inside a Linux (X11) guest.

Usage:
  ./gen_xkb.py mac_layouts.json \
      --map "com.apple.keylayout.RussianWin=mac_ruwin" \
      --map "com.apple.keylayout.Russian-Phonetic=mac_phon" \
      --out ./xkb_out

Output:
  <out>/symbols/mac            one file, one xkb_symbols section per variant
  <out>/keymaps/<variant>.xkb  full keymap per variant (load with xkbcomp)

Keycode table assumes an ISO Mac keyboard (the extra "<>" key next to the
left Shift). On ANSI keyboards the TLDE/LSGT entries are simply unused,
so the output is still correct.
"""
import argparse
import json
import os

CODE2KEY = {  # macOS virtual keycode -> evdev (pc105, ISO) key name
    10: 'TLDE', 50: 'LSGT',
    18: 'AE01', 19: 'AE02', 20: 'AE03', 21: 'AE04', 23: 'AE05', 22: 'AE06',
    26: 'AE07', 28: 'AE08', 25: 'AE09', 29: 'AE10', 27: 'AE11', 24: 'AE12',
    12: 'AD01', 13: 'AD02', 14: 'AD03', 15: 'AD04', 17: 'AD05', 16: 'AD06',
    32: 'AD07', 34: 'AD08', 31: 'AD09', 35: 'AD10', 33: 'AD11', 30: 'AD12',
    0: 'AC01', 1: 'AC02', 2: 'AC03', 3: 'AC04', 5: 'AC05', 4: 'AC06',
    38: 'AC07', 40: 'AC08', 37: 'AC09', 41: 'AC10', 39: 'AC11', 42: 'AC12',
    6: 'AB01', 7: 'AB02', 8: 'AB03', 9: 'AB04', 11: 'AB05', 45: 'AB06',
    46: 'AB07', 43: 'AB08', 47: 'AB09', 44: 'AB10',
}

PUNCT = {
    '!': 'exclam', '"': 'quotedbl', '#': 'numbersign', '$': 'dollar',
    '%': 'percent', '&': 'ampersand', "'": 'apostrophe', '(': 'parenleft',
    ')': 'parenright', '*': 'asterisk', '+': 'plus', ',': 'comma',
    '-': 'minus', '.': 'period', '/': 'slash', ':': 'colon', ';': 'semicolon',
    '<': 'less', '=': 'equal', '>': 'greater', '?': 'question', '@': 'at',
    '[': 'bracketleft', '\\': 'backslash', ']': 'bracketright',
    '^': 'asciicircum', '_': 'underscore', '`': 'grave', '{': 'braceleft',
    '|': 'bar', '}': 'braceright', '~': 'asciitilde',
}

DEAD = {'\u00b4': 'dead_acute', '`': 'dead_grave', '\u00a8': 'dead_diaeresis',
        '^': 'dead_circumflex', '~': 'dead_tilde', '\u00b8': 'dead_cedilla',
        '\u02da': 'dead_abovering', '\u02c7': 'dead_caron', '\u00af': 'dead_macron'}


def keysym(s):
    """macOS output string -> xkb keysym name (None = skip this key)."""
    if s.startswith('dead:'):
        ch = s[5:6]
        if ch in DEAD:
            return DEAD[ch]
        return 'U%04X' % ord(ch) if ch else None
    if len(s) != 1 or ord(s) < 0x20:   # control chars / multi-char output
        return None
    if s.isascii() and s.isalnum():
        return s
    if s in PUNCT:
        return PUNCT[s]
    return 'U%04X' % ord(s)            # universal Unicode keysym


def section(name, keys):
    lines = [f'xkb_symbols "{name}" {{']
    for code in sorted(keys, key=int):
        key = CODE2KEY.get(int(code))
        if not key:
            continue
        levels = [keysym(keys[code].get(m, '')) for m in ('b', 's', 'o', 'os')]
        if not levels[0]:              # no base output -> not a printable key
            continue
        syms = [x if x else 'NoSymbol' for x in levels]
        while len(syms) > 1 and syms[-1] == 'NoSymbol':
            syms.pop()
        typ = ' type[Group1]="FOUR_LEVEL",' if len(syms) > 2 else ''
        lines.append(f'    key <{key}> {{{typ} [ {", ".join(syms)} ] }};')
    lines.append('};')
    return '\n'.join(lines)


def keymap(variant):
    return f"""xkb_keymap {{
    xkb_keycodes  {{ include "evdev+aliases(qwerty)" }};
    xkb_types     {{ include "complete" }};
    xkb_compat    {{ include "complete" }};
    xkb_symbols   {{ include "pc+mac({variant})+inet(evdev)+level3(ralt_switch)" }};
    xkb_geometry  {{ include "pc(pc105)" }};
}};
"""


def main():
    ap = argparse.ArgumentParser(description='Generate xkb clones of macOS layouts')
    ap.add_argument('input', help='JSON file produced by dump_kbd')
    ap.add_argument('--map', action='append', required=True, metavar='SRCID=VARIANT',
                    help='input-source ID (or its suffix) = xkb variant name; repeatable')
    ap.add_argument('--out', default='xkb_out', help='output directory (default: xkb_out)')
    args = ap.parse_args()

    mapping = {}
    for m in args.map:
        src, _, variant = m.partition('=')
        if not variant:
            ap.error(f'bad --map entry: {m!r} (want SRCID=VARIANT)')
        mapping[src] = variant

    d = json.load(open(args.input))
    os.makedirs(os.path.join(args.out, 'symbols'), exist_ok=True)
    os.makedirs(os.path.join(args.out, 'keymaps'), exist_ok=True)

    syms = []
    for src_id, keys in d['sources'].items():
        variant = next((v for s, v in mapping.items() if src_id.endswith(s)), None)
        if not variant:
            print(f'skip (no --map): {src_id}')
            continue
        syms.append(section(variant, keys))
        with open(os.path.join(args.out, 'keymaps', variant + '.xkb'), 'w') as f:
            f.write(keymap(variant))
        n = len([c for c in keys if int(c) in CODE2KEY])
        print(f'{src_id} -> {variant}: {n} keys')

    if not syms:
        raise SystemExit('nothing matched --map, no output written')
    with open(os.path.join(args.out, 'symbols', 'mac'), 'w') as f:
        f.write('\n\n'.join(syms) + '\n')
    print(f'OK: {args.out}/')


if __name__ == '__main__':
    main()
