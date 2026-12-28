/*
 * Tiny CRT-free clang launcher for Blood's external-package C scan. Invokes the
 * real clang.exe via an explicitly quoted CreateProcessW command line and
 * prepends a -I directory from BLOOD_CC_SHIM_INCLUDE so the repo's header shims
 * win over clang's own intrin.h and the toolchain system headers.
 */
#include <windows.h>

#define CMD_CAP 32768
#define PATH_CAP 1024

static wchar_t g_cmd[CMD_CAP];

static void wcopy(wchar_t *dst, const wchar_t *src) {
    while (*src != 0) *dst++ = *src++;
    *dst = 0;
}

static void append_quoted(wchar_t *dst, int *pos, const wchar_t *s) {
    if (*pos + 2 >= CMD_CAP) return;
    dst[(*pos)++] = L' ';
    dst[(*pos)++] = L'"';
    for (const wchar_t *p = s; *p != 0; ++p) {
        if (*pos + 4 >= CMD_CAP) break;
        if (*p == L'"' || *p == L'\\') dst[(*pos)++] = L'\\';
        dst[(*pos)++] = *p;
    }
    dst[(*pos)++] = L'"';
    dst[*pos] = 0;
}

static void env_or_exe_clang(wchar_t *out) {
    if (GetEnvironmentVariableW(L"BLOOD_CC_REAL", out, PATH_CAP) > 0) return;
    wchar_t exe[PATH_CAP];
    if (GetModuleFileNameW(NULL, exe, PATH_CAP) == 0) {
        wcopy(out, L"clang.exe");
        return;
    }
    wchar_t *slash = NULL;
    for (wchar_t *p = exe; *p != 0; ++p) {
        if (*p == L'\\' || *p == L'/') slash = p;
    }
    if (slash != NULL) {
        wcopy(slash + 1, L"clang.exe");
    } else {
        wcopy(exe, L"clang.exe");
    }
    wcopy(out, exe);
}

static int run(void) {
    wchar_t cc[PATH_CAP];
    env_or_exe_clang(cc);

    int pos = 0;
    g_cmd[0] = 0;
    g_cmd[pos++] = L'"';
    for (const wchar_t *p = cc; *p != 0 && pos + 2 < CMD_CAP; ++p) {
        if (*p == L'"' || *p == L'\\') g_cmd[pos++] = L'\\';
        g_cmd[pos++] = *p;
    }
    g_cmd[pos++] = L'"';
    g_cmd[pos] = 0;

    wchar_t shim[PATH_CAP];
    if (GetEnvironmentVariableW(L"BLOOD_CC_SHIM_INCLUDE", shim, PATH_CAP) > 0) {
        wchar_t flag[PATH_CAP + 8];
        flag[0] = L'-';
        flag[1] = L'I';
        wcopy(flag + 2, shim);
        append_quoted(g_cmd, &pos, flag);
    }

    const wchar_t *line = GetCommandLineW();
    const wchar_t *p = line;
    if (*p == L'"') {
        ++p;
        while (*p != 0 && *p != L'"') ++p;
        if (*p == L'"') ++p;
    } else {
        while (*p != 0 && *p != L' ' && *p != L'\t') ++p;
    }
    while (*p == L' ' || *p == L'\t') ++p;
    if (*p != 0 && pos + 2 < CMD_CAP && g_cmd[pos - 1] != L' ') g_cmd[pos++] = L' ';
    while (*p != 0 && pos + 2 < CMD_CAP) g_cmd[pos++] = *p++;
    g_cmd[pos] = 0;

    STARTUPINFOW si;
    for (int i = 0; i < (int)sizeof(si); ++i) ((char *)&si)[i] = 0;
    si.cb = sizeof(si);
    PROCESS_INFORMATION pi;
    for (int i = 0; i < (int)sizeof(pi); ++i) ((char *)&pi)[i] = 0;
    if (!CreateProcessW(NULL, g_cmd, NULL, NULL, TRUE, 0, NULL, NULL, &si, &pi)) return 1;
    CloseHandle(pi.hThread);
    WaitForSingleObject(pi.hProcess, INFINITE);
    DWORD code = 1;
    GetExitCodeProcess(pi.hProcess, &code);
    CloseHandle(pi.hProcess);
    return (int)code;
}

void mainCRTStartup(void) {
    ExitProcess((UINT)run());
}
