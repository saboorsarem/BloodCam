.intel_syntax noprefix
.text
.globl __chkstk
.def __chkstk; .scl 2; .type 32; .endef
__chkstk:
    push rcx
    push rax
    cmp rax, 4096
    lea rcx, [rsp + 40]
    jb 2f
1:
    sub rcx, 4096
    test dword ptr [rcx], eax
    sub rax, 4096
    cmp rax, 4096
    ja 1b
2:
    sub rcx, rax
    test dword ptr [rcx], eax
    pop rax
    pop rcx
    ret
.att_syntax prefix
