#include <windows.h>
#include <shellapi.h>
#include <stdlib.h>
#include <stdint.h>

/*
 * Minimal C runtime entry point for MSVC-target native executables when Visual
 * Studio's crtexe.obj is not installed. Runs LLVM/Clang global constructors from
 * .CRT$XCA..XCZ, initializes command-line argv in UTF-8, and calls Blood's main.
 */
int _fltused = 0;
unsigned long _tls_index = 0;

extern char tls_begin_sym[];
extern char tls_end_sym[];

__declspec(allocate(".rdata"))
IMAGE_TLS_DIRECTORY64 _tls_used = {
    (uintptr_t)tls_begin_sym,
    (uintptr_t)tls_end_sym,
    (uintptr_t)&_tls_index,
    0, 0, 0
};

typedef void (*crt_init_fn)(void);
#pragma section(".CRT$XCA", long, read)
#pragma section(".CRT$XCZ", long, read)
__declspec(allocate(".CRT$XCA")) crt_init_fn __xc_a = 0;
__declspec(allocate(".CRT$XCZ")) crt_init_fn __xc_z = 0;

extern int main(int argc, char **argv);

/*
 * GUI launches (no command-line arguments) must not show a console window,
 * while CLI runs (`--convert`, `--version`) still need one when launched from
 * an interactive terminal. Called before Blood's main with the parsed argc.
 */
static void blood_console_setup(int argc) {
    if (argc <= 1) {
        FreeConsole();
        return;
    }
    if (GetStdHandle(STD_OUTPUT_HANDLE) == NULL) {
        if (AttachConsole(ATTACH_PARENT_PROCESS)) {
            HANDLE out = CreateFileW(L"CONOUT$", GENERIC_WRITE, FILE_SHARE_WRITE, NULL, OPEN_EXISTING, 0, NULL);
            HANDLE in = CreateFileW(L"CONIN$", GENERIC_READ | GENERIC_WRITE, FILE_SHARE_READ | FILE_SHARE_WRITE, NULL, OPEN_EXISTING, 0, NULL);
            if (out != INVALID_HANDLE_VALUE) {
                SetStdHandle(STD_OUTPUT_HANDLE, out);
                SetStdHandle(STD_ERROR_HANDLE, out);
            }
            if (in != INVALID_HANDLE_VALUE) SetStdHandle(STD_INPUT_HANDLE, in);
        }
    }
}

void __cdecl mainCRTStartup(void) {
    for (crt_init_fn *p = (crt_init_fn *)(void *)(&__xc_a + 1); (void *)p < (void *)&__xc_z; ++p) {
        if (*p != NULL) (*p)();
    }
    int argc = 0;
    LPWSTR *wargv = CommandLineToArgvW(GetCommandLineW(), &argc);
    char **argv = (char **)calloc((size_t)(argc + 1), sizeof(char *));
    if (argv != NULL && wargv != NULL) {
        for (int i = 0; i < argc; ++i) {
            int n = WideCharToMultiByte(CP_UTF8, 0, wargv[i], -1, NULL, 0, NULL, NULL);
            if (n > 0) {
                argv[i] = (char *)malloc((size_t)n);
                if (argv[i] != NULL) {
                    WideCharToMultiByte(CP_UTF8, 0, wargv[i], -1, argv[i], n, NULL, NULL);
                }
            }
        }
        LocalFree(wargv);
    }
    blood_console_setup(argc);
    int rc = main(argc, argv != NULL ? argv : NULL);
    exit(rc);
}
