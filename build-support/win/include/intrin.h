#pragma once
/* Forward to clang's own intrinsic headers so the SDK's wchar.h AVX2 path sees
   __m256i/_mm256_*; MSVC's <intrin.h> emits inline asm that Blood's
   external-package C pre-scan refuses. */
#include <immintrin.h>
