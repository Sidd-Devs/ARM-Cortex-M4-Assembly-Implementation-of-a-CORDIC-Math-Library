// cordic.h - CORDIC library, Q16.16 fixed point, all the angles are in radians
#ifndef CORDIC_H
#define CORDIC_H

#include <stdint.h>

typedef int32_t q16_t;

#define Q16_FRAC_BITS   16
#define Q16_ONE         (1 << Q16_FRAC_BITS)
#define FLOAT_TO_Q16(f) ((q16_t)((f) * 65536.0f + ((f) >= 0 ? 0.5f : -0.5f)))
#define Q16_TO_FLOAT(q) ((float)(q) / 65536.0f)

#define CORDIC_N_ITER   16

typedef enum {
    CORDIC_CIRCULAR = 1,
    CORDIC_LINEAR   = 0
} cordic_mode_t;

typedef enum {
    CORDIC_ROTATION  = 0,   /* drive z -> 0 */
    CORDIC_VECTORING = 1    /* drive y -> 0 */
} cordic_op_t;

typedef struct {
    q16_t x;
    q16_t y;
    q16_t z;
} cordic_vec_t;

/* same order as cordic_consts in cordic_tables.s */
typedef struct {
    q16_t inv_k;        /* 1/K = 0.6073 */
    q16_t pi;
    q16_t half_pi;
    q16_t two_pi;
} cordic_const_t;

extern const q16_t          cordic_atan_tab[CORDIC_N_ITER];
extern const q16_t          cordic_lin_tab[CORDIC_N_ITER];
extern const cordic_const_t cordic_consts;

void cordic_core(cordic_vec_t *v, cordic_mode_t mode, cordic_op_t op, uint32_t iters);

q16_t cordic_sin(q16_t angle);
q16_t cordic_cos(q16_t angle);
void  cordic_sincos(q16_t angle, q16_t *s, q16_t *c);
q16_t cordic_tan(q16_t angle);
q16_t cordic_atan2(q16_t y, q16_t x);
q16_t cordic_magnitude(q16_t x, q16_t y);
q16_t cordic_mul(q16_t a, q16_t b);
q16_t cordic_div(q16_t a, q16_t b);

#endif /* CORDIC_H */
