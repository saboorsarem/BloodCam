.intel_syntax noprefix
.section .tls$,"dr"
.p2align 3
.globl tls_begin_sym
tls_begin_sym:
    .quad 0x5a5a5a5a5a5a5a5a
