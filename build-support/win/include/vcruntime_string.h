#pragma once
#include <vcruntime.h>
_CRT_BEGIN_C_HEADER
_ACRTIMP void* __cdecl memcpy(void* _Dst, const void* _Src, size_t _Size);
_ACRTIMP void* __cdecl memmove(void* _Dst, const void* _Src, size_t _Size);
_ACRTIMP void* __cdecl memset(void* _Dst, int _Val, size_t _Size);
_ACRTIMP int __cdecl memcmp(const void* _Buf1, const void* _Buf2, size_t _Size);
_ACRTIMP void* __cdecl memchr(const void* _Ptr, int _Val, size_t _Size);
_ACRTIMP char* __cdecl strchr(const char* _Str, int _Ch);
_ACRTIMP char* __cdecl strrchr(const char* _Str, int _Ch);
_ACRTIMP char* __cdecl strstr(const char* _Str, const char* _Sub);
_ACRTIMP char* __cdecl strpbrk(const char* _Str, const char* _Control);
_ACRTIMP char* __cdecl strtok(char* _Str, const char* _Delimiter);
_ACRTIMP wchar_t* __cdecl wcschr(const wchar_t* _Str, wchar_t _Ch);
_ACRTIMP wchar_t* __cdecl wcsrchr(const wchar_t* _Str, wchar_t _Ch);
_ACRTIMP wchar_t* __cdecl wcsstr(const wchar_t* _Str, const wchar_t* _Sub);
_ACRTIMP wchar_t* __cdecl wcscpy(wchar_t* _Dst, const wchar_t* _Src);
_ACRTIMP wchar_t* __cdecl wcsncpy(wchar_t* _Dst, const wchar_t* _Src, size_t _Count);
_ACRTIMP wchar_t* __cdecl wcscat(wchar_t* _Dst, const wchar_t* _Src);
_ACRTIMP int __cdecl wcscmp(const wchar_t* _A, const wchar_t* _B);
_ACRTIMP int __cdecl wcsncmp(const wchar_t* _A, const wchar_t* _B, size_t _Count);
_ACRTIMP size_t __cdecl wcslen(const wchar_t* _Str);
_ACRTIMP wchar_t* __cdecl wmemcpy(wchar_t* _Dst, const wchar_t* _Src, size_t _Count);
_ACRTIMP wchar_t* __cdecl wmemmove(wchar_t* _Dst, const wchar_t* _Src, size_t _Count);
_ACRTIMP wchar_t* __cdecl wmemset(wchar_t* _Dst, wchar_t _Ch, size_t _Count);
_ACRTIMP int __cdecl wmemcmp(const wchar_t* _A, const wchar_t* _B, size_t _Count);
_ACRTIMP wchar_t* __cdecl wmemchr(const wchar_t* _Ptr, wchar_t _Ch, size_t _Count);
_CRT_END_C_HEADER
