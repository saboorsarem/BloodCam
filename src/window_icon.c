#ifdef _WIN32
#include <windows.h>

typedef struct IconWindowSearch {
    DWORD pid;
    HWND hwnd;
} IconWindowSearch;

static BOOL CALLBACK find_process_window(HWND hwnd, LPARAM lparam) {
    IconWindowSearch *search = (IconWindowSearch *)lparam;
    DWORD pid = 0;
    GetWindowThreadProcessId(hwnd, &pid);
    if (pid != search->pid) return TRUE;
    if (!IsWindowVisible(hwnd)) return TRUE;
    if (GetWindow(hwnd, GW_OWNER) != NULL) return TRUE;
    search->hwnd = hwnd;
    return FALSE;
}

static HWND find_main_hwnd(void) {
    IconWindowSearch search;
    search.pid = GetCurrentProcessId();
    search.hwnd = NULL;
    EnumWindows(find_process_window, (LPARAM)&search);
    return search.hwnd;
}

static DWORD WINAPI install_icon_thread(LPVOID param) {
    (void)param;
    HINSTANCE instance = GetModuleHandleW(NULL);
    HICON big = (HICON)LoadImageW(instance, MAKEINTRESOURCEW(1), IMAGE_ICON,
                                  GetSystemMetrics(SM_CXICON), GetSystemMetrics(SM_CYICON), LR_DEFAULTCOLOR);
    HICON small = (HICON)LoadImageW(instance, MAKEINTRESOURCEW(1), IMAGE_ICON,
                                    GetSystemMetrics(SM_CXSMICON), GetSystemMetrics(SM_CYSMICON), LR_DEFAULTCOLOR);
    for (int attempt = 0; attempt < 400; ++attempt) {
        HWND hwnd = find_main_hwnd();
        if (hwnd != NULL) {
            if (big != NULL) SendMessageW(hwnd, WM_SETICON, ICON_BIG, (LPARAM)big);
            if (small != NULL) SendMessageW(hwnd, WM_SETICON, ICON_SMALL, (LPARAM)small);
            return 0;
        }
        Sleep(25);
    }
    return 0;
}

void bloodcam_install_window_icon(void) {
    HANDLE thread = CreateThread(NULL, 0, install_icon_thread, NULL, 0, NULL);
    if (thread != NULL) CloseHandle(thread);
}
#endif
