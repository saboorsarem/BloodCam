#pragma once
#include <sal.h>
#include <stdarg.h>
#include <stddef.h>
#ifndef _UINTPTR_T_DEFINED
#define _UINTPTR_T_DEFINED
typedef __UINTPTR_TYPE__ uintptr_t;
#endif
#define _CRT_STRINGIZE(_Value) #_Value
#define _CRT_STRINGIZEW(_Value) L#_Value
#define _CRT_DEPRECATE_TEXT(_Text) __declspec(deprecated(_Text))
#define _CRT_SECURE_NO_WARNINGS 1
#define _CRT_NONSTDC_NO_WARNINGS 1
#define _CRT_INSECURE_DEPRECATE(replacement)
#define _CRT_INSECURE_DEPRECATE_MEMORY(replacement)
#ifndef _CRT_BEGIN_C_HEADER
#define _CRT_BEGIN_C_HEADER
#endif
#ifndef _CRT_END_C_HEADER
#define _CRT_END_C_HEADER
#endif
#ifndef __CRTDECL
#define __CRTDECL __cdecl
#endif
#ifndef _CRTIMP
#define _CRTIMP __declspec(dllimport)
#endif
#ifndef _CRTIMP2
#define _CRTIMP2 __declspec(dllimport)
#endif
#ifndef _VCRT_COMPILER_PREPARE_RETURN
#define _VCRT_COMPILER_PREPARE_RETURN
#endif
#ifndef _CRT_NO_VA_START_VALIDATION
#define _CRT_NO_VA_START_VALIDATION
#endif
#ifndef _CRT_USE_WINAPI_FAMILY_DESKTOP_APP
#define _CRT_USE_WINAPI_FAMILY_DESKTOP_APP
#endif
typedef __WCHAR_TYPE__ wchar_t;

#ifndef _VCRTIMP
#define _VCRTIMP __declspec(dllimport)
#endif
#define __crt_va_start(ap, arg) va_start(ap, arg)
#define __crt_va_end(ap) va_end(ap)
#define __crt_va_arg(ap, t) va_arg(ap, t)
#define __crt_va_copy(dst, src) va_copy(dst, src)
typedef unsigned short wint_t;

