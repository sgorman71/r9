// Android 12 beta eng.FiiO.20241105.121144 only.
// Layout is relative to offset 0xdab934 in the uncompressed R9 kernel.
// Only the first branch and the block from Lcolors to Lblue are copied.
Lstart:
    b Ldispatch
Lfallback:
    // Stock b.lt, rainbow command, and other command handlers remain in place.
.org 0xdab9f8 - 0xdab934
Lprepare:
    // Stock initialization, start packet, and 80 delay calls.
.org 0xdaba28 - 0xdab934
Lcolors:
    cmp w21, #8
    b.hs Lrgb
    // Original ADRP x8, 0x1a4d000. Same PC page and target as stock.
    .long 0xd0006508
    add x8, x8, #0x7b0
    ldr w21, [x8, w21, sxtw #2]
Lrgb:
    mov w22, #1
Lchannel:
    strb w22, [sp, #4]
    lsr w9, w21, #16
    strb w9, [sp, #5]
    cmp w22, #3
    b.eq Lblue
    mov x0, x19
    mov w1, #3
    add x2, sp, #4
    bl Lsend
    mov w20, #30
Lwait:
    mov w0, #0x8958
    movk w0, #0x41, lsl #16
    sub w20, w20, #1
    bl Ldelay
    cbnz w20, Lwait
    lsl w21, w21, #8
    add w22, w22, #1
    b Lchannel
Ldispatch:
    lsr w8, w21, #24
    cmp w8, #1
    b.eq Lprepare
    cmp w21, #8
    b Lfallback
    nop
    nop
    nop
.org 0xdabaa8 - 0xdab934
Lblue:
    // Original final send and function epilogue.
.org 0xdabb0c - 0xdab934
Lsend:
.org 0x1094c1c - 0xdab934
Ldelay:
    nop
