; cordic_core.s- CORDIC iteration loop
; void cordic_core(cordic_vec_t *v, mode, op, iters)
;   r0 = pointer to {x, y, z}, r1 = mode (1 circular, 0 linear)
;   r2 = op (0 rotation, 1 vectoring)
;   r3 = iterations (max 16)

; For Each step i we calculate:
;   x = x - m*d*(y >> i)
;   y = y +   d*(x >> i)
;   z = z -   d*table[i]
; d = +1 if (rotation and z >= 0) or (vectoring and y < 0), else -1

        PRESERVE8
        THUMB
        AREA    cordic_code, CODE, READONLY

        IMPORT  cordic_atan_tab
        IMPORT  cordic_lin_tab

        EXPORT  cordic_core			;we export the function from cordic.h

N_MAX   EQU     16					

; r4 = x, r5 = y, r6 = z, r7 = i, r8 = table, r9 = table[i]
; r12 = x >> i, lr = y >> i

cordic_core PROC
        PUSH    {r0, r4-r9, lr}			;save ergisters we will be using
        LDM     r0, {r4-r6}             ;r0 = address of {x,y,z} and r4=x , r5=y , r6=z

        CMP     r1, #0					;select mode 
        ITE     NE
        LDRNE   r8, =cordic_atan_tab    ;circular i.e r8 = table of atan(2^-i)
        LDREQ   r8, =cordic_lin_tab     ;linear i.e r8 = table of 2^-i

        CMP     r3, #N_MAX              ; limit to 16 iterations as the table only has 16 entries
        IT      HI						;if-then block
        MOVHI   r3, #N_MAX				;if r3>16, set it to 16 as its the max value 

        MOVS    r7, #0
        CMP     r3, #0
        BEQ     done

loop
        LDR     r9, [r8, r7, LSL #2]    ;r9 = table[i] (address = r8 + i*4)
        ASR     r12, r4, r7             ; r12 = x >> i (ASR is arithmetic shift right)
        ASR     lr,  r5, r7             ; lr = y >> i (lr is a link register to store the reutrn address, same as r14)

		;for choosing direction 'd' i.e either +1 or -1
        CMP     r2, #0					
        ITE     EQ
        MOVEQ   r0, r6                  ; rotation: sign of z
        MVNNE   r0, r5                  ; vectoring: sign of -y
        CMP     r0, #0
        ITTT    LT                      ; d = -1
        RSBLT   r12, r12, #0
        RSBLT   lr,  lr,  #0
        RSBLT   r9,  r9,  #0

        ADD     r5, r5, r12             ; y += d*(x >> i)
        SUB     r6, r6, r9              ; z -= d*table[i]
        CMP     r1, #0
        IT      NE
        SUBNE   r4, r4, lr              ; x -= d*(y >> i), circular only

        ADDS    r7, r7, #1
        CMP     r7, r3
        BLT     loop					;repeat till i<steps

done
        LDR     r0, [sp]
        STM     r0, {r4-r6}             ; store x, y, z
        POP     {r0, r4-r9, pc}
        ENDP

        ALIGN   4
        LTORG
        END
