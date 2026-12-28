// BloodCam native capture: DXGI Desktop Duplication frame grab + top-level window
// enumeration. Compiled into the app through the package FFI block; every exported
// function is declared in src/capture.blood as `extern service CaptureHost`.
#include <stdint.h>
#include <stddef.h>
#include <stdio.h>
#include <stdlib.h>
#include <windows.h>
#include <d3d11.h>
#include <dxgi1_2.h>

#ifndef DWMWA_EXTENDED_FRAME_BOUNDS
#define DWMWA_EXTENDED_FRAME_BOUNDS 9
#endif
// From dwmapi.lib; declared here so the shim needs no extra SDK header.
HRESULT WINAPI DwmGetWindowAttribute(HWND hwnd, DWORD attribute, PVOID value, DWORD size);

static ID3D11Device *g_dev = NULL;
static ID3D11DeviceContext *g_ctx = NULL;
static IDXGIOutputDuplication *g_dup = NULL;
static ID3D11Texture2D *g_staging = NULL;
static int g_w = 0;
static int g_h = 0;
static int g_sx = 0;
static int g_sy = 0;
static int g_mx = 0;
static int g_my = 0;
// Set once the duplication hands back a blank frame: this session must use GDI BitBlt.
static int g_use_gdi = 0;
static int g_cw = 0;
static int g_ch = 0;

static void release_all(void) {
    if (g_staging) { ID3D11Texture2D_Release(g_staging); g_staging = NULL; }
    if (g_dup) { IDXGIOutputDuplication_Release(g_dup); g_dup = NULL; }
    if (g_ctx) { ID3D11DeviceContext_Release(g_ctx); g_ctx = NULL; }
    if (g_dev) { ID3D11Device_Release(g_dev); g_dev = NULL; }
    g_w = 0; g_h = 0; g_cw = 0; g_ch = 0;
}

int32_t bloodcam_monitor_count(void) {
    IDXGIFactory1 *factory = NULL;
    if (FAILED(CreateDXGIFactory1(&IID_IDXGIFactory1, (void **)&factory)) || !factory) return 0;
    int count = 0;
    for (UINT a = 0;; a++) {
        IDXGIAdapter1 *adapter = NULL;
        if (FAILED(IDXGIFactory1_EnumAdapters1(factory, a, &adapter)) || !adapter) break;
        for (UINT o = 0;; o++) {
            IDXGIOutput *output = NULL;
            if (FAILED(IDXGIAdapter1_EnumOutputs(adapter, o, &output)) || !output) break;
            count++;
            IDXGIOutput_Release(output);
        }
        IDXGIAdapter1_Release(adapter);
    }
    IDXGIFactory1_Release(factory);
    return count;
}

// Writes [left, top, width, height] of monitor `index` into out[0..4].
int32_t bloodcam_monitor_rect(int32_t index, int64_t *out, size_t len) {
    if (!out || len < 4) return -1;
    IDXGIFactory1 *factory = NULL;
    if (FAILED(CreateDXGIFactory1(&IID_IDXGIFactory1, (void **)&factory)) || !factory) return -1;
    int seen = 0;
    int ok = -1;
    for (UINT a = 0; ok != 0; a++) {
        IDXGIAdapter1 *adapter = NULL;
        if (FAILED(IDXGIFactory1_EnumAdapters1(factory, a, &adapter)) || !adapter) break;
        for (UINT o = 0;; o++) {
            IDXGIOutput *output = NULL;
            if (FAILED(IDXGIAdapter1_EnumOutputs(adapter, o, &output)) || !output) break;
            if (seen == index) {
                DXGI_OUTPUT_DESC desc;
                if (SUCCEEDED(IDXGIOutput_GetDesc(output, &desc))) {
                    out[0] = desc.DesktopCoordinates.left;
                    out[1] = desc.DesktopCoordinates.top;
                    out[2] = desc.DesktopCoordinates.right - desc.DesktopCoordinates.left;
                    out[3] = desc.DesktopCoordinates.bottom - desc.DesktopCoordinates.top;
                    ok = 0;
                }
                IDXGIOutput_Release(output);
                break;
            }
            seen++;
            IDXGIOutput_Release(output);
        }
        IDXGIAdapter1_Release(adapter);
    }
    IDXGIFactory1_Release(factory);
    return ok;
}

// Opens Desktop Duplication on monitor `index` and crops each frame to the rectangle
// (cx, cy, cw, ch) in desktop coordinates. A zero crop size keeps the whole monitor.
int32_t bloodcam_capture_open(int32_t index, int32_t cx, int32_t cy, int32_t cw, int32_t ch) {
    release_all();
    g_use_gdi = 0;
    IDXGIFactory1 *factory = NULL;
    if (FAILED(CreateDXGIFactory1(&IID_IDXGIFactory1, (void **)&factory)) || !factory) return -1;
    IDXGIAdapter1 *pick_adapter = NULL;
    IDXGIOutput *pick_output = NULL;
    int seen = 0;
    for (UINT a = 0; !pick_output; a++) {
        IDXGIAdapter1 *adapter = NULL;
        if (FAILED(IDXGIFactory1_EnumAdapters1(factory, a, &adapter)) || !adapter) break;
        for (UINT o = 0;; o++) {
            IDXGIOutput *output = NULL;
            if (FAILED(IDXGIAdapter1_EnumOutputs(adapter, o, &output)) || !output) break;
            if (seen == index) {
                pick_output = output;
                pick_adapter = adapter;
                break;
            }
            seen++;
            IDXGIOutput_Release(output);
        }
        if (!pick_output) IDXGIAdapter1_Release(adapter);
    }
    if (!pick_output || !pick_adapter) {
        IDXGIFactory1_Release(factory);
        release_all();
        return -2;
    }
    DXGI_OUTPUT_DESC od;
    IDXGIOutput_GetDesc(pick_output, &od);
    int mon_x = od.DesktopCoordinates.left;
    int mon_y = od.DesktopCoordinates.top;
    int mon_w = od.DesktopCoordinates.right - mon_x;
    int mon_h = od.DesktopCoordinates.bottom - mon_y;

    D3D_FEATURE_LEVEL level;
    HRESULT hr = D3D11CreateDevice((IDXGIAdapter *)pick_adapter, D3D_DRIVER_TYPE_UNKNOWN, NULL, 0, NULL, 0,
                                   D3D11_SDK_VERSION, &g_dev, &level, &g_ctx);
    if (FAILED(hr) || !g_dev) {
        IDXGIOutput_Release(pick_output);
        IDXGIAdapter1_Release(pick_adapter);
        IDXGIFactory1_Release(factory);
        release_all();
        return -3;
    }
    hr = IDXGIOutput1_DuplicateOutput((IDXGIOutput1 *)pick_output, (IUnknown *)g_dev, &g_dup);
    IDXGIOutput_Release(pick_output);
    IDXGIAdapter1_Release(pick_adapter);
    IDXGIFactory1_Release(factory);
    if (FAILED(hr) || !g_dup) {
        release_all();
        return -4;
    }

    g_w = mon_w;
    g_h = mon_h;
    g_mx = mon_x;
    g_my = mon_y;
    g_sx = 0;
    g_sy = 0;
    g_cw = mon_w;
    g_ch = mon_h;
    if (cw > 0 && ch > 0) {
        int rx = cx - mon_x;
        int ry = cy - mon_y;
        if (rx < 0) rx = 0;
        if (ry < 0) ry = 0;
        if (rx + cw > mon_w) cw = mon_w - rx;
        if (ry + ch > mon_h) ch = mon_h - ry;
        if (cw > 0 && ch > 0) {
            g_sx = rx;
            g_sy = ry;
            g_cw = cw;
            g_ch = ch;
        }
    }

    D3D11_TEXTURE2D_DESC sd;
    ZeroMemory(&sd, sizeof(sd));
    sd.Width = (UINT)g_w;
    sd.Height = (UINT)g_h;
    sd.MipLevels = 1;
    sd.ArraySize = 1;
    sd.Format = DXGI_FORMAT_B8G8R8A8_UNORM;
    sd.SampleDesc.Count = 1;
    sd.Usage = D3D11_USAGE_STAGING;
    sd.CPUAccessFlags = D3D11_CPU_ACCESS_READ;
    hr = ID3D11Device_CreateTexture2D(g_dev, &sd, NULL, &g_staging);
    if (FAILED(hr) || !g_staging) {
        release_all();
        return -5;
    }
    return 0;
}

int32_t bloodcam_capture_width(void) { return g_cw; }
int32_t bloodcam_capture_height(void) { return g_ch; }

// GDI BitBlt fallback: Desktop Duplication hands back an all-black image on some
// sessions (RDP, virtual displays), so the crop is retaken through the screen DC.
static int gdi_grab(uint8_t *out) {
    int w = g_cw;
    int h = g_ch;
    if (w <= 0 || h <= 0) return 0;
    HDC sdc = GetDC(NULL);
    if (!sdc) return 0;
    HDC mdc = CreateCompatibleDC(sdc);
    if (!mdc) {
        ReleaseDC(NULL, sdc);
        return 0;
    }
    BITMAPINFO bmi;
    ZeroMemory(&bmi, sizeof(bmi));
    bmi.bmiHeader.biSize = sizeof(BITMAPINFOHEADER);
    bmi.bmiHeader.biWidth = w;
    bmi.bmiHeader.biHeight = -h;
    bmi.bmiHeader.biPlanes = 1;
    bmi.bmiHeader.biBitCount = 32;
    bmi.bmiHeader.biCompression = BI_RGB;
    void *bits = NULL;
    HBITMAP bmp = CreateDIBSection(sdc, &bmi, DIB_RGB_COLORS, &bits, NULL, 0);
    if (!bmp || !bits) {
        DeleteDC(mdc);
        ReleaseDC(NULL, sdc);
        return 0;
    }
    HGDIOBJ old = SelectObject(mdc, bmp);
    BOOL ok = BitBlt(mdc, 0, 0, w, h, sdc, g_mx + g_sx, g_my + g_sy, SRCCOPY | CAPTUREBLT);
    GdiFlush();
    if (ok && bits) {
        const uint8_t *src = (const uint8_t *)bits;
        for (int y = 0; y < h; y++) {
            const uint8_t *row = src + (size_t)y * (size_t)w * 4u;
            uint8_t *dst = out + (size_t)y * (size_t)w * 4u;
            for (int x = 0; x < w; x++) {
                dst[x * 4 + 0] = row[x * 4 + 2];
                dst[x * 4 + 1] = row[x * 4 + 1];
                dst[x * 4 + 2] = row[x * 4 + 0];
                dst[x * 4 + 3] = 255u;
            }
        }
    }
    SelectObject(mdc, old);
    DeleteObject(bmp);
    DeleteDC(mdc);
    ReleaseDC(NULL, sdc);
    return ok ? 1 : 0;
}

// Grabs one frame into `out` as straight RGBA8. Returns 1 for a new frame, 0 when the
// desktop produced no change before the timeout, and negative on a lost or broken
// duplication (the caller re-opens the capture on any negative result).
int64_t bloodcam_capture_grab(uint8_t *out, size_t cap) {
    if (!out) return -1;
    size_t need = (size_t)g_cw * (size_t)g_ch * 4u;
    if (cap < need) return -6;
    if (g_use_gdi) return gdi_grab(out) ? 1 : -3;
    if (!g_dup || !g_staging) return -1;
    DXGI_OUTDUPL_FRAME_INFO info;
    IDXGIResource *res = NULL;
    HRESULT hr = IDXGIOutputDuplication_AcquireNextFrame(g_dup, 200, &info, &res);
    if (hr == DXGI_ERROR_WAIT_TIMEOUT) return 0;
    if (FAILED(hr) || !res) return -2;
    ID3D11Texture2D *tex = NULL;
    hr = IDXGIResource_QueryInterface(res, &IID_ID3D11Texture2D, (void **)&tex);
    IDXGIResource_Release(res);
    if (FAILED(hr) || !tex) {
        IDXGIOutputDuplication_ReleaseFrame(g_dup);
        return -3;
    }
    ID3D11DeviceContext_CopyResource(g_ctx, (ID3D11Resource *)g_staging, (ID3D11Resource *)tex);
    ID3D11Texture2D_Release(tex);
    D3D11_MAPPED_SUBRESOURCE map;
    hr = ID3D11DeviceContext_Map(g_ctx, (ID3D11Resource *)g_staging, 0, D3D11_MAP_READ, 0, &map);
    if (FAILED(hr) || !map.pData) {
        IDXGIOutputDuplication_ReleaseFrame(g_dup);
        return -4;
    }
    const uint8_t *src = (const uint8_t *)map.pData;
    for (int y = 0; y < g_ch; y++) {
        const uint8_t *row = src + (size_t)(g_sy + y) * (size_t)map.RowPitch + (size_t)g_sx * 4u;
        uint8_t *dst = out + (size_t)y * (size_t)g_cw * 4u;
        for (int x = 0; x < g_cw; x++) {
            dst[x * 4 + 0] = row[x * 4 + 2];
            dst[x * 4 + 1] = row[x * 4 + 1];
            dst[x * 4 + 2] = row[x * 4 + 0];
            dst[x * 4 + 3] = 255u;
        }
    }
    ID3D11DeviceContext_Unmap(g_ctx, (ID3D11Resource *)g_staging, 0);
    IDXGIOutputDuplication_ReleaseFrame(g_dup);
    {
        // A zeroed RGB plane means the duplication handed back a blank frame.
        int any = 0;
        for (size_t i = 0; i + 3u < need; i += 4u) {
            if (out[i] || out[i + 1] || out[i + 2]) { any = 1; break; }
        }
        if (!any) {
            g_use_gdi = 1;
            if (!gdi_grab(out)) return -3;
        }
    }
    {
        static int dumped = 0;
        const char *dump = getenv("BLOODCAM_DUMP");
        if (dump && !dumped) {
            dumped = 1;
            FILE *f = fopen(dump, "wb");
            if (f) {
                fwrite(out, 1u, need, f);
                fclose(f);
            }
        }
    }
    return 1;
}

void bloodcam_capture_close(void) { release_all(); }

// --- top-level window list -------------------------------------------------------

#define BLOODCAM_MAX_WINDOWS 96
typedef struct WinEntry {
    HWND hwnd;
    RECT rect;
    char title[512];
} WinEntry;

static WinEntry g_windows[BLOODCAM_MAX_WINDOWS];
static int g_window_count = 0;

// Visible frame bounds: DWMWA_EXTENDED_FRAME_BOUNDS drops the resize shadow that
// GetWindowRect includes, falling back to GetWindowRect when DWM is unavailable.
static void window_bounds(HWND hwnd, RECT *out) {
    RECT ex;
    if (SUCCEEDED(DwmGetWindowAttribute(hwnd, DWMWA_EXTENDED_FRAME_BOUNDS, &ex, sizeof(ex)))) {
        *out = ex;
        return;
    }
    GetWindowRect(hwnd, out);
}

static int title_contains_ci(const char *haystack, const char *needle, size_t needle_len) {
    if (needle_len == 0u) return 0;
    size_t hlen = 0;
    while (haystack[hlen] != 0) hlen++;
    if (needle_len > hlen) return 0;
    for (size_t i = 0; i + needle_len <= hlen; i++) {
        size_t k = 0;
        while (k < needle_len) {
            char a = haystack[i + k];
            char b = needle[k];
            if (a >= 'A' && a <= 'Z') a = (char)(a - 'A' + 'a');
            if (b >= 'A' && b <= 'Z') b = (char)(b - 'A' + 'a');
            if (a != b) break;
            k++;
        }
        if (k == needle_len) return 1;
    }
    return 0;
}

static BOOL CALLBACK collect_window(HWND hwnd, LPARAM lparam) {
    (void)lparam;
    if (g_window_count >= BLOODCAM_MAX_WINDOWS) return FALSE;
    if (!IsWindowVisible(hwnd)) return TRUE;
    if (IsIconic(hwnd)) return TRUE;
    if (GetWindow(hwnd, GW_OWNER) != NULL) return TRUE;
    wchar_t wtitle[256];
    int n = GetWindowTextW(hwnd, wtitle, 256);
    if (n <= 0) return TRUE;
    RECT r;
    window_bounds(hwnd, &r);
    if (r.right - r.left < 8 || r.bottom - r.top < 8) return TRUE;
    WinEntry *e = &g_windows[g_window_count];
    e->hwnd = hwnd;
    e->rect = r;
    WideCharToMultiByte(CP_UTF8, 0, wtitle, -1, e->title, (int)sizeof(e->title), NULL, NULL);
    g_window_count++;
    return TRUE;
}

int32_t bloodcam_window_count(void) {
    g_window_count = 0;
    EnumWindows(collect_window, 0);
    return g_window_count;
}

// Writes the title of window `index` into `title` (UTF-8, NUL-terminated) and its
// visible frame rectangle [left, top, width, height] into rect[0..4].
int32_t bloodcam_window_info(int32_t index, uint8_t *title, size_t title_cap, int64_t *rect, size_t rect_len) {
    if (index < 0 || index >= g_window_count) return -1;
    WinEntry *e = &g_windows[index];
    if (title && title_cap > 0) {
        size_t n = 0;
        while (n + 1 < title_cap && e->title[n] != 0) {
            title[n] = (uint8_t)e->title[n];
            n++;
        }
        title[n] = 0;
    }
    if (rect && rect_len >= 4) {
        rect[0] = e->rect.left;
        rect[1] = e->rect.top;
        rect[2] = e->rect.right - e->rect.left;
        rect[3] = e->rect.bottom - e->rect.top;
    }
    return 0;
}

typedef struct ProbeCtx {
    const char *needle;
    size_t needle_len;
    int minimised;
    RECT rect;
} ProbeCtx;

static BOOL CALLBACK probe_window(HWND hwnd, LPARAM lp) {
    ProbeCtx *c = (ProbeCtx *)lp;
    if (!IsWindowVisible(hwnd)) return TRUE;
    if (GetWindow(hwnd, GW_OWNER) != NULL) return TRUE;
    wchar_t wtitle[256];
    int n = GetWindowTextW(hwnd, wtitle, 256);
    if (n <= 0) return TRUE;
    char title[1024];
    WideCharToMultiByte(CP_UTF8, 0, wtitle, -1, title, (int)sizeof(title), NULL, NULL);
    if (!title_contains_ci(title, c->needle, c->needle_len)) return TRUE;
    if (IsIconic(hwnd)) {
        c->minimised = 1;
        return TRUE;
    }
    window_bounds(hwnd, &c->rect);
    return FALSE;
}

// Resolves a visible top-level window whose title contains `query` (case-insensitive,
// UTF-8). Returns 0 and writes [left, top, width, height] into rect on a match, -1 when
// nothing matches, and -2 when the only matching window is minimised.
int32_t bloodcam_window_probe(const uint8_t *query, size_t query_len, int64_t *rect, size_t rect_len) {
    if (!query || query_len == 0u) return -1;
    ProbeCtx ctx;
    ZeroMemory(&ctx, sizeof(ctx));
    ctx.needle = (const char *)query;
    ctx.needle_len = query_len;
    EnumWindows(probe_window, (LPARAM)&ctx);
    if (ctx.rect.right > ctx.rect.left) {
        if (rect && rect_len >= 4) {
            rect[0] = ctx.rect.left;
            rect[1] = ctx.rect.top;
            rect[2] = ctx.rect.right - ctx.rect.left;
            rect[3] = ctx.rect.bottom - ctx.rect.top;
        }
        return 0;
    }
    return ctx.minimised ? -2 : -1;
}
