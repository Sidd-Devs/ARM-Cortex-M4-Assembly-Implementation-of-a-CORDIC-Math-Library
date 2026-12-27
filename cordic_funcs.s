;cordic_funcs.s - CORDIC library functions (Cortex-M4)
;All values are Q16.16 and the angles are in radians.
        PRESERVE8
        THUMB
        AREA    cordic_funcs_code, CODE, READONLY

        IMPORT  cordic_core				;the loop (cordic_core.s)
        IMPORT  cordic_consts			;constants (cordic_tables.s)

        EXPORT  cordic_sincos
        EXPORT  cordic_sin
        EXPORT  cordic_cos
        EXPORT  cordic_tan
        EXPORT  cordic_atan2
        EXPORT  cordic_magnitude
        EXPORT  cordic_mul
        EXPORT  cordic_div

;positions of constants in cordic_consts (4 bytes each)
C_INV_K         EQU     0               ; 1/K					;EQU or Equate just gives names from cordic_tables.s to the values 
C_PI            EQU     4               ; pi
C_HALF_PI       EQU     8               ; pi/2
C_TWO_PI        EQU     12              ; 2*pi

MODE_CIRC       EQU     1               ; circular mode
MODE_LIN        EQU     0               ; linear mode
OP_ROT          EQU     0               ; rotation (z -> 0)
OP_VEC          EQU     1               ; vectoring (y -> 0)
N_CIRC          EQU     16              ; number of steps


; void cordic_sincos(q16_t angle, q16_t *s, q16_t *c)
; in: r0 = angle, r1 = s, r2 = c
cordic_sincos PROC
        PUSH    {r4-r7, lr}
        SUB     sp, sp, #12             ;{x, y, z} on the stack
        MOV     r4, r1                  ;r4= pointer for sin
        MOV     r5, r2                  ;r5 = pointer for cos
        LDR     r7, =cordic_consts      ;r7= address of cordic_consts

        ;Step1 = reduceing angle to [-pi, pi]
        LDR     r3, [r7, #C_TWO_PI]     ;r3= 2*pi
        SDIV    r1, r0, r3              ;r1= n = angle / 2*pi
        MLS     r0, r1, r3, r0          ;r0= angle - n*2*pi
        LDR     r2, [r7, #C_PI]         ;r2 = pi
        CMP     r0, r2                  ; if angle > pi
        IT      GT
        SUBGT   r0, r0, r3              ;    angle -= 2pi
        CMN     r0, r2                  ; if angle < -pi
        IT      LT
        ADDLT   r0, r0, r3              ;    angle += 2pi

        ;Step2 = fold into [-pi/2, pi/2], as CORDIC only works for that
		;r6 = 1 if result must be negated
        ; sin(a - pi) = -sin(a), cos(a - pi) = -cos(a)
        MOVS    r6, #0                  ; r6 = 0 -> no negation needed
        LDR     r1, [r7, #C_HALF_PI]    ; r1 = pi/2
        CMP     r0, r1                  ; if angle > pi/2
        ITT     GT
        SUBGT   r0, r0, r2              ;    angle -= pi
        MOVGT   r6, #1                  ;    negate later
        CMN     r0, r1                  ; if angle < -pi/2
        ITT     LT
        ADDLT   r0, r0, r2              ;    angle += pi
        MOVLT   r6, #1                  ;    negate later

        ;Step3 = start CORDIC: x = 1/K, y = 0, z = angle
        LDR     r1, [r7, #C_INV_K]      ; r1 = 1/K = 0.6073
        MOVS    r2, #0
        STR     r1, [sp, #0]            ; x = 1/K
        STR     r2, [sp, #4]            ; y = 0
        STR     r0, [sp, #8]            ; z = angle
        MOV     r0, sp                  ; r0 = address of {x, y, z}
        MOVS    r1, #MODE_CIRC          ; r1 = circular
        MOVS    r2, #OP_ROT             ; r2 = rotation
        MOVS    r3, #N_CIRC             ; r3 = 16 steps
        BL      cordic_core             ; run the loop
        LDR     r0, [sp, #0]            ; r0 = x = cos
        LDR     r1, [sp, #4]            ; r1 = y = sin
		
		;step 4: fix sign and store
        CMP     r6, #0                  
        ITT     NE
        RSBNE   r0, r0, #0              ;    cos = -cos
        RSBNE   r1, r1, #0              ;    sin = -sin
        CBZ     r4, sc_no_s             ; if sin pointer is NULL, skip
        STR     r1, [r4]                ; *s = si
sc_no_s
        CBZ     r5, sc_no_c             ; skip if cos pointer is NULL
        STR     r0, [r5]
sc_no_c
        ADD     sp, sp, #12				;free {x,y,z}
        POP     {r4-r7, pc}
        ENDP
;till here we get sin and cos values, but only in the memory, we need to fetch it back in a register r0 (next step)


; cordic_sin(angle) or cordic_cos(angle)
;in: r0 = angle  and out: r0 = result
cordic_sin PROC
        PUSH    {r0, lr}                ; [sp] = slot for the result
        MOV     r1, sp                  ; r1 = sp, sin goes to the slot
        MOVS    r2, #0                  ; r2 = 0, cos not needed
        BL      cordic_sincos
        POP     {r0, pc}                ; r0 = sin
        ENDP

cordic_cos PROC
        PUSH    {r0, lr}
        MOVS    r1, #0                  ; r1 = 0, sin not needed
        MOV     r2, sp                  ; r2 = sp, cos goes to the slot
        BL      cordic_sincos
        POP     {r0, pc}                ; r0 = cos
        ENDP


; cordic_tan(angle) = sin / cos    
; in: r0 = angle   out: r0 = tan
cordic_tan PROC
        PUSH    {r4, lr}
        SUB     sp, sp, #8
        ADD     r1, sp, #0              ; r1 = address for sin
        ADD     r2, sp, #4              ; r2 = address for cos
        BL      cordic_sincos
        LDR     r0, [sp, #0]            ; r0 = sin
        LDR     r1, [sp, #4]            ; r1 = cos
        ADD     sp, sp, #8
        BL      cordic_div              ; r0 = sin / cos
        POP     {r4, pc}
        ENDP


;cordic_atan2(y, x)  
; in: r0 = y, r1 = x   out: r0 = angle
cordic_atan2 PROC
        PUSH    {r4-r7, lr}
        SUB     sp, sp, #12
        MOVS    r6, #0                  ; r6 = correction (0 or +-pi)
        ORRS    r2, r0, r1              ; r2 = y | x, zero only if both are 0
        BEQ     at_done                 ; atan2(0, 0) = 0
        CMP     r1, #0
        BGE     at_xpos
        LDR     r7, =cordic_consts
        LDR     r6, [r7, #C_PI]         ; r6 = pi
        CMP     r0, #0
        IT      LT
        RSBLT   r6, r6, #0              ; r6 = -pi if y < 0
        RSB     r0, r0, #0              ; r0 = -y
        RSB     r1, r1, #0              ; r1 = -x
at_xpos
        STR     r1, [sp, #0]            ; x
        STR     r0, [sp, #4]            ; y
        MOVS    r2, #0
        STR     r2, [sp, #8]            ; z = 0
        MOV     r0, sp
        MOVS    r1, #MODE_CIRC
        MOVS    r2, #OP_VEC
        MOVS    r3, #N_CIRC
        BL      cordic_core
        LDR     r2, [sp, #8]            ; r2 = z = atan(y/x)
at_done
        ADD     r0, r2, r6              ; r0 = z + correction
        ADD     sp, sp, #12
        POP     {r4-r7, pc}
        ENDP


; q16_t cordic_magnitude(q16_t x, q16_t y) = sqrt(x^2 + y^2)
; in: r0 = x, r1 = y   out: r0 = magnitude
; Vectoring leaves x = K * magnitude, so multiply by 1/K at the end.
cordic_magnitude PROC
        PUSH    {r4, lr}
        SUB     sp, sp, #16
        CMP     r0, #0
        IT      LT
        RSBLT   r0, r0, #0              ; r0 = |x|
        CMP     r1, #0
        IT      LT
        RSBLT   r1, r1, #0              ; r1 = |y|
        STR     r0, [sp, #0]
        STR     r1, [sp, #4]
        MOVS    r2, #0
        STR     r2, [sp, #8]
        MOV     r0, sp
        MOVS    r1, #MODE_CIRC
        MOVS    r2, #OP_VEC
        MOVS    r3, #N_CIRC
        BL      cordic_core

        LDR     r0, [sp, #0]            ; r0 = K * magnitude
        LDR     r4, =cordic_consts
        LDR     r1, [r4, #C_INV_K]      ; r1 = 1/K
        SMULL   r2, r3, r0, r1          ; r3:r2 = x * (1/K), 64-bit
        LSRS    r0, r2, #16
        ORR     r0, r0, r3, LSL #16     ; r0 = magnitude (Q16.16)
        ADD     sp, sp, #16
        POP     {r4, pc}
        ENDP
			
; q16_t cordic_mul(q16_t a, q16_t b)
; in: r0 = a, r1 = b  and  out: r0 = a * b
cordic_mul PROC
        PUSH    {r4-r7, lr}
        SUB     sp, sp, #12
        EOR     r7, r0, r1              ; r7 = a XOR b: its sign = result's sign
        EOR     r2, r0, r0, ASR #31     ; |a| without branch:
        SUB     r0, r2, r0, ASR #31     ;   r0 = (a ^ sign) - sign
        EOR     r2, r1, r1, ASR #31
        SUB     r1, r2, r1, ASR #31     ; r1 = |b|
        CMP     r0, #0                  ; if a == 0 or b == 0
        IT      NE
        CMPNE   r1, #0
        BNE     mu_nonzero
        MOVS    r0, #0                  ;    result = 0
        B       mu_exit
mu_nonzero
        ; scale a so its top bit is bit 28 (big -> more precision)
        CLZ     r4, r0                  ; r4 = number of leading zeros of a
        SUBS    r4, r4, #3              ; r4 = shift needed (+ left, - right)
        BMI     mu_a_right
        LSLS    r0, r0, r4              ; a <<= r4
        B       mu_a_done
mu_a_right
        RSBS    r2, r4, #0
        LSRS    r0, r0, r2              ; a >>= -r4
mu_a_done
        ; scale b into [0.5, 1) (top bit = bit 15)
        CLZ     r5, r1                  ; r5 = leading zeros of b
        RSBS    r5, r5, #16             ; r5 = shift needed (+ right, - left)
        BMI     mu_b_left
        LSRS    r1, r1, r5              ; b >>= r5
        B       mu_b_done
mu_b_left
        RSBS    r2, r5, #0
        LSLS    r1, r1, r2              ; b <<= -r5
mu_b_done
        STR     r0, [sp, #0]            ; x = scaled a
        MOVS    r2, #0
        STR     r2, [sp, #4]            ; y = 0
        STR     r1, [sp, #8]            ; z = scaled b
        MOV     r0, sp
        MOVS    r1, #MODE_LIN           ; linear
        MOVS    r2, #OP_ROT             ; rotation
        MOVS    r3, #N_CIRC
        BL      cordic_core
        LDR     r0, [sp, #4]            ; r0 = y = scaled a*b
        SUBS    r1, r5, r4              ; r1 = shift to undo both scalings
        BL      scale_sat               ; r0 = r0 * 2^r1 (saturates if too big)
        CMP     r7, #0                  ; result should be negative?
        IT      LT
        RSBLT   r0, r0, #0              ;    r0 = -r0
mu_exit
        ADD     sp, sp, #12
        POP     {r4-r7, pc}
        ENDP
			
;q16_t cordic_div(q16_t a, q16_t b)
;in: r0 = a, r1 = b  and  out: r0 = a / b
cordic_div PROC
        PUSH    {r4-r7, lr}
        SUB     sp, sp, #12
        EOR     r7, r0, r1              ; r7 sign = result's sign
        EOR     r2, r0, r0, ASR #31
        SUB     r0, r2, r0, ASR #31     ; r0 = |a|
        EOR     r2, r1, r1, ASR #31
        SUB     r1, r2, r1, ASR #31     ; r1 = |b|
        CBNZ    r1, dv_b_ok             ; b != 0 -> continue
        MVN     r0, #0x80000000         ; b == 0 -> r0 = max (0x7FFFFFFF)
        B       dv_sign
dv_b_ok
        CBNZ    r0, dv_a_ok             ; a != 0 -> continue
        B       dv_exit                 ; a == 0 -> result 0
dv_a_ok
        CLZ     r4, r0                  ; scale a: top bit -> bit 28
        SUBS    r4, r4, #3              ; r4 = shift for a
        BMI     dv_a_right
        LSLS    r0, r0, r4
        B       dv_a_done
dv_a_right
        RSBS    r2, r4, #0
        LSRS    r0, r0, r2
dv_a_done
        CLZ     r5, r1                  ; scale b: top bit -> bit 28
        SUBS    r5, r5, #3              ; r5 = shift for b
        BMI     dv_b_right
        LSLS    r1, r1, r5
        B       dv_b_done
dv_b_right
        RSBS    r2, r5, #0
        LSRS    r1, r1, r2
dv_b_done
        STR     r1, [sp, #0]            ; x = scaled b
        STR     r0, [sp, #4]            ; y = scaled a
        MOVS    r2, #0
        STR     r2, [sp, #8]            ; z = 0
        MOV     r0, sp
        MOVS    r1, #MODE_LIN           ; linear
        MOVS    r2, #OP_VEC             ; vectoring: drive y -> 0
        MOVS    r3, #N_CIRC
        BL      cordic_core
        LDR     r0, [sp, #8]            ; r0 = z = scaled a/b
        SUBS    r1, r5, r4              ; r1 = shift to undo scaling
        BL      scale_sat               ; r0 = r0 * 2^r1, saturated
dv_sign
        CMP     r7, #0                  ; result negative?
        IT      LT
        RSBLT   r0, r0, #0              ;    r0 = -r0
dv_exit
        ADD     sp, sp, #12
        POP     {r4-r7, pc}
        ENDP

; r0 = r0 * 2^r1 (r0 >= 0). Left shift saturates, right shift rounds.
scale_sat PROC
        CMP     r1, #0
        BEQ     ss_done
        BLT     ss_right
        CLZ     r2, r0                  ; r2 = leading zeros of r0
        CMP     r2, r1
        BLE     ss_sat                  ; overflow if shift >= r2
        LSLS    r0, r0, r1              ; r0 = r0 << r1
        BX      lr
ss_sat
        MVN     r0, #0x80000000         ; r0 = max value
        BX      lr
ss_right
        RSBS    r1, r1, #0              ; r1 = right shift amount
        SUBS    r2, r1, #1
        MOVS    r3, #1
        LSLS    r3, r3, r2              ; r3 = half of the last kept bit (rounding)
        ADDS    r0, r0, r3
        LSRS    r0, r0, r1              ; r0 = rounded result
ss_done
        BX      lr
        ENDP

        ALIGN   4
        LTORG
        END
