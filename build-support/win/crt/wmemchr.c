typedef __SIZE_TYPE__ size_t;
typedef unsigned short wide_char;

/*
 * ucrt 26100 declares wmemchr as dllimport, and no system DLL exports it
 * (msvcrt.dll has wcslen/wcscmp but no wmem*), so provide the function plus
 * the import pointer the dllimport call site binds to.
 */
wide_char *wmemchr(const wide_char *s, wide_char c, size_t n) {
    for (; n != 0; --n, ++s) {
        if (*s == c) return (wide_char *)s;
    }
    return 0;
}

void (*__imp_wmemchr)(void) = (void (*)(void))wmemchr;
