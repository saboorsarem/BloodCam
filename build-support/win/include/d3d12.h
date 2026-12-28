#pragma once
// Blood 0.0.25 (and D3D12Core.dll on x64) use the post-10.0.20348 descriptor-handle
// ABI: GetCPUDescriptorHandleForHeapStart / GetGPUDescriptorHandleForHeapStart write
// the handle through an out-pointer in RDX and return void. Windows SDK 10.0.19041
// still declares them as one-argument by-value getters, so a call such as
// `heap->lpVtbl->GetCPUDescriptorHandleForHeapStart(heap, &h)` fails to compile.
//
// The interface block is skipped and re-declared here with the corrected member
// signatures; every other slot keeps the SDK's order and type so the vtable layout
// still matches the runtime.
#if defined(_WIN32) && !defined(__cplusplus) && !defined(BLOOD_D3D12_DESC_HEAP_SHIM)
#define BLOOD_D3D12_DESC_HEAP_SHIM
#define __ID3D12DescriptorHeap_INTERFACE_DEFINED__
typedef struct ID3D12DescriptorHeap ID3D12DescriptorHeap;
#include_next <d3d12.h>

typedef struct ID3D12DescriptorHeapVtbl {
    HRESULT (STDMETHODCALLTYPE *QueryInterface)(ID3D12DescriptorHeap *This, REFIID riid, _COM_Outptr_ void **ppvObject);
    ULONG (STDMETHODCALLTYPE *AddRef)(ID3D12DescriptorHeap *This);
    ULONG (STDMETHODCALLTYPE *Release)(ID3D12DescriptorHeap *This);
    HRESULT (STDMETHODCALLTYPE *GetPrivateData)(ID3D12DescriptorHeap *This, REFGUID guid, _Inout_ UINT *pDataSize, _Out_writes_bytes_opt_(*pDataSize) void *pData);
    HRESULT (STDMETHODCALLTYPE *SetPrivateData)(ID3D12DescriptorHeap *This, REFGUID guid, UINT DataSize, _In_reads_bytes_opt_(DataSize) const void *pData);
    HRESULT (STDMETHODCALLTYPE *SetPrivateDataInterface)(ID3D12DescriptorHeap *This, REFGUID guid, _In_opt_ const IUnknown *pData);
    HRESULT (STDMETHODCALLTYPE *SetName)(ID3D12DescriptorHeap *This, LPCWSTR Name);
    HRESULT (STDMETHODCALLTYPE *GetDevice)(ID3D12DescriptorHeap *This, REFIID riid, _COM_Outptr_opt_ void **ppvDevice);
    D3D12_DESCRIPTOR_HEAP_DESC (STDMETHODCALLTYPE *GetDesc)(ID3D12DescriptorHeap *This);
    void (STDMETHODCALLTYPE *GetCPUDescriptorHandleForHeapStart)(ID3D12DescriptorHeap *This, D3D12_CPU_DESCRIPTOR_HANDLE *pOut);
    void (STDMETHODCALLTYPE *GetGPUDescriptorHandleForHeapStart)(ID3D12DescriptorHeap *This, D3D12_GPU_DESCRIPTOR_HANDLE *pOut);
} ID3D12DescriptorHeapVtbl;

struct ID3D12DescriptorHeap {
    CONST_VTBL struct ID3D12DescriptorHeapVtbl *lpVtbl;
};

#define ID3D12DescriptorHeap_GetCPUDescriptorHandleForHeapStart(This, Out) \
    ((This)->lpVtbl->GetCPUDescriptorHandleForHeapStart((This), (Out)))
#define ID3D12DescriptorHeap_GetGPUDescriptorHandleForHeapStart(This, Out) \
    ((This)->lpVtbl->GetGPUDescriptorHandleForHeapStart((This), (Out)))
#else
#include_next <d3d12.h>
#endif
