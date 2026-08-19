// dump_kbd — dump macOS keyboard layouts to JSON, key by key.
//
// For every input source whose ID contains one of the given substrings,
// prints the full key map: for each macOS virtual keycode (0..127) and each
// modifier state (base / shift / option / shift+option) the Unicode string
// produced by UCKeyTranslate, i.e. exactly what macOS types.
//
// Dead keys are reported as "dead:X" where X is the standalone accent char.
//
// Usage:
//   ./dump_kbd "RussianWin" "Russian-Phonetic" "Swedish-Pro" > mac_layouts.json
//
// Build:
//   clang -framework Carbon -o dump_kbd dump_kbd.c
#include <Carbon/Carbon.h>
#include <stdio.h>
#include <string.h>

static int esc(const UniChar *s, UniCharCount n, char *out, int cap) {
    int off = 0;
    for (UniCharCount i = 0; i < n && off < cap - 8; i++) {
        unsigned c = s[i];
        if (c >= 0x20 && c < 0x7F && c != '"' && c != '\\') off += snprintf(out + off, cap - off, "%c", c);
        else off += snprintf(out + off, cap - off, "\\u%04x", c);
    }
    return off;
}

static void dump_src(TISInputSourceRef src, const char *id, UInt32 kbdType, int *found) {
    CFDataRef uchr = TISGetInputSourceProperty(src, kTISPropertyUnicodeKeyLayoutData);
    if (!uchr) return;
    const UCKeyboardLayout *kl = (const UCKeyboardLayout *)CFDataGetBytePtr(uchr);
    if (*found) printf(",");
    printf("\"%s\":{\"keys\":{", id);
    *found += 1;
    const char *modnames[4] = {"b", "s", "o", "os"};
    UInt32 modstates[4] = {0, (shiftKey >> 8) & 0xFF, (optionKey >> 8) & 0xFF, ((shiftKey | optionKey) >> 8) & 0xFF};
    int firstKey = 1;
    for (int code = 0; code < 128; code++) {
        char buf[4][300];
        int has[4] = {0, 0, 0, 0};
        for (int m = 0; m < 4; m++) {
            UInt32 dead = 0;
            UniChar str[16];
            UniCharCount len = 0;
            UCKeyTranslate(kl, (UInt16)code, kUCKeyActionDown, modstates[m], kbdType, 0, &dead, 16, &len, str);
            buf[m][0] = 0;
            if (len > 0) {
                esc(str, len, buf[m], 300);
                has[m] = 1;
            } else if (dead != 0) {
                // dead key: resolve its standalone char by "pressing" space
                UniChar s2[8];
                UniCharCount l2 = 0;
                UCKeyTranslate(kl, 49, kUCKeyActionDown, modstates[m], kbdType, 0, &dead, 8, &l2, s2);
                int off = snprintf(buf[m], 300, "dead:");
                esc(s2, l2, buf[m] + off, 300 - off);
                has[m] = 1;
            }
        }
        if (has[0] || has[1] || has[2] || has[3]) {
            if (!firstKey) printf(",");
            firstKey = 0;
            printf("\"%d\":{", code);
            int fm = 1;
            for (int m = 0; m < 4; m++) if (has[m]) {
                if (!fm) printf(",");
                fm = 0;
                printf("\"%s\":\"%s\"", modnames[m], buf[m]);
            }
            printf("}");
        }
    }
    printf("}}");
}

int main(int argc, char **argv) {
    if (argc < 2) {
        fprintf(stderr, "usage: %s <layout name substring> [more substrings...]\n", argv[0]);
        fprintf(stderr, "example: %s \"RussianWin\" \"Swedish-Pro\" > mac_layouts.json\n", argv[0]);
        return 2;
    }
    UInt32 kbdType = (UInt32)LMGetKbdType();
    CFArrayRef list = TISCreateInputSourceList(NULL, false);
    printf("{\"kbdType\":%u,\"sources\":{", kbdType);
    int found = 0;
    CFIndex n = CFArrayGetCount(list);
    for (CFIndex i = 0; i < n; i++) {
        TISInputSourceRef src = (TISInputSourceRef)CFArrayGetValueAtIndex(list, i);
        CFStringRef sid = TISGetInputSourceProperty(src, kTISPropertyInputSourceID);
        char id[256] = {0};
        if (sid) CFStringGetCString(sid, id, sizeof(id), kCFStringEncodingUTF8);
        for (int w = 1; w < argc; w++) if (strstr(id, argv[w])) dump_src(src, id, kbdType, &found);
    }
    printf("}}\n");
    fprintf(stderr, "found=%d kbdType=%u\n", found, kbdType);
    return found ? 0 : 1;
}
