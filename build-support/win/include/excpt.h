#pragma once
#include <vcruntime.h>
typedef enum _EXCEPTION_DISPOSITION {
    ExceptionContinueExecution = 0,
    ExceptionContinueSearch = 1,
    ExceptionNestedException = 2,
    ExceptionCollidedUnwind = 3
} EXCEPTION_DISPOSITION;
#define EXCEPTION_EXECUTE_HANDLER 1
#define EXCEPTION_CONTINUE_SEARCH 0
#define EXCEPTION_CONTINUE_EXECUTION -1
_CRT_BEGIN_C_HEADER
int __cdecl _XcptFilter(unsigned long _ExceptionNum, void* _ExceptionPtr);
unsigned long __cdecl GetExceptionCode(void);
void* __cdecl GetExceptionInformation(void);
_CRT_END_C_HEADER
#define GetExceptionCode() ((unsigned long)__exception_code())
#define GetExceptionInformation() ((void*)__exception_info())
