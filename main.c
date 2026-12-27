/*
  main.c - test bench for the CORDIC library
  T1 test cases, T2 accuracy, T3 iterations, T4 speed, then the demo loop.
*/
#include <stdio.h>
#include <math.h>
#include "RTE_Components.h"
#include CMSIS_device_header
#include "cordic.h"
#define PI        3.14159265358979323846
#define DEG(d)    ((d) * PI / 180.0)
#define Q16_MAX   (2147483647.0 / 65536.0)     // largest Q16.16 value
#define N_BENCH   64

static double   worst_error;
static uint32_t overhead;                      // cycles taken by the timer read 
//to_q16: double -> Q16.16 (rounded), to_dbl: Q16.16 -> double
static q16_t  to_q16(double v) { return (q16_t)floor(v * 65536.0 + 0.5); }
static double to_dbl(q16_t q)  { return q / 65536.0; }
// error_of: error of a result; absolute, or relative when |ref| > 1 
static double error_of(double got, double ref)
{
    double e = fabs(got - ref);
    return fabs(ref) > 1.0 ? e / fabs(ref) : e;
}
//count keeps the largest error seen in all tests 
static void count(double err)
{
    if (err > worst_error) worst_error = err;
}
// now reads the SysTick timer where since means cycles passed since t0 (SysTick counts down once per clock)
static uint32_t now(void)            { return SysTick->VAL; }
static uint32_t since(uint32_t t0)   { return ((t0 - SysTick->VAL) & 0xFFFFFF) - overhead; }
// random_in: pseudo-random number in [lo, hi) (LCG with a fixed seed, same as in cordic_model.py)
static uint32_t seed = 12345;
static double random_in(double lo, double hi)
{
    seed = seed * 1664525u + 1013904223u;
    return lo + (hi - lo) * (seed >> 8) / 16777216.0;
}


// T1: test cases - each entry is {function, input a, input b}
typedef enum { SIN, COS, TAN, ATAN2, MAG, MUL, DIV } func_t;
typedef struct { func_t f; double a, b; } test_t;

static const char *func_name[] = { "sin", "cos", "tan", "atan2", "mag", "mul", "div" };

static const test_t tests[] = {
    //angles in degrees 
    {SIN, 0, 0}, {SIN, 30, 0}, {SIN, 45, 0}, {SIN, 90, 0}, {SIN, -150, 0}, {SIN, 750, 0},
    {COS, 0, 0}, {COS, 60, 0}, {COS, 200, 0},
    {TAN, 30, 0}, {TAN, 45, 0}, {TAN, -60, 0}, {TAN, 80, 0}, {TAN, 135, 0},
    //atan2(y, x) 
    {ATAN2, 1, 1}, {ATAN2, 1, -1}, {ATAN2, -1, -1}, {ATAN2, -1, 1},
    {ATAN2, 0, -1}, {ATAN2, 1, 0}, {ATAN2, -1, 0}, {ATAN2, 300, -400}, {ATAN2, 0.01, 0.02},
    {MAG, 3, 4}, {MAG, -3, -4}, {MAG, 1, 0}, {MAG, 100, 200}, {MAG, 5000, 12000}, {MAG, 0.01, 0.01},
    //last cases of mul and div should saturate 
    {MUL, 1.5, 1.25}, {MUL, -2.5, 4}, {MUL, 0.001, 1000}, {MUL, 100, 100}, {MUL, -0.5, -0.5},
    {MUL, 3, 0}, {MUL, 181, 181}, {MUL, 200, 200}, {MUL, -200, 200},
    {DIV, 3, 4}, {DIV, 1, 3}, {DIV, -10, 4}, {DIV, 1000, 0.5}, {DIV, 5, -0.001},
    {DIV, 22, 7}, {DIV, 1, 0}, {DIV, -1, 0},
};

// run calls the CORDIC function for one test case 
static q16_t run(func_t f, q16_t a, q16_t b)
{
    switch (f) {
    case SIN:   return cordic_sin(a);
    case COS:   return cordic_cos(a);
    case TAN:   return cordic_tan(a);
    case ATAN2: return cordic_atan2(a, b);
    case MAG:   return cordic_magnitude(a, b);
    case MUL:   return cordic_mul(a, b);
    default:    return cordic_div(a, b);
    }
}

//reference: correct answer from math.h, clamped to the Q16.16 range 
static double reference(func_t f, double a, double b)
{
    double r;
    switch (f) {
    case SIN:   r = sin(a); break;
    case COS:   r = cos(a); break;
    case TAN:   r = tan(a); break;
    case ATAN2: r = atan2(a, b); break;
    case MAG:   r = sqrt(a * a + b * b); break;
    case MUL:   r = a * b; break;
    default:    r = (b == 0.0) ? (a < 0 ? -1e9 : 1e9) : a / b; break;
    }
    return r > Q16_MAX ? Q16_MAX : (r < -Q16_MAX ? -Q16_MAX : r);
}

//t1_test_cases: runs every case in tests[], prints result, reference,error and PASS/FAIL (PASS if error < 0.001)
static void t1_test_cases(void)
{
    unsigned i;
    printf("\n=== T1: test cases ===\n");
    for (i = 0; i < sizeof tests / sizeof tests[0]; i++) {
        const test_t *t = &tests[i];
        int    angle = (t->f <= TAN);
        q16_t  qa = to_q16(angle ? DEG(t->a) : t->a), qb = to_q16(t->b);
        double got = to_dbl(run(t->f, qa, qb));
        double ref = reference(t->f, to_dbl(qa), to_dbl(qb));
        double err = error_of(got, ref);
        char   name[32];

        if (angle) sprintf(name, "%s(%g)", func_name[t->f], t->a);
        else       sprintf(name, "%s(%g,%g)", func_name[t->f], t->a, t->b);
        count(err);
        printf("%-18s got %13.6f  ref %13.6f  err %.6f  %s\n",
               name, got, ref, err, err < 1e-3 ? "PASS" : "FAIL");
    }
}

// T2: accuracy sweeps - stat_t holds the error statistics of one function
typedef struct { const char *name; int n; double max, sum; } stat_t;

//add: adds the error of one result to the statistics
static void add(stat_t *s, double got, double ref)
{
    double e = error_of(got, ref);
    s->n++; s->sum += e;
    if (e > s->max) s->max = e;
}

//report: prints max and mean error of one function and PASS/FAIL
static void report(const stat_t *s, double limit)
{
    int ok = s->max <= limit;
    count(s->max);
    printf("%-13s %5d inputs   max %.6f   mean %.6f   %s\n",
           s->name, s->n, s->max, s->sum / s->n, ok ? "PASS" : "FAIL");
    printf("CSV,STAT,%s,%d,%.8f,%.8f\n", s->name, s->n, s->max, s->sum / s->n);
}

/* t2_accuracy tests each function over many inputs
   sin/cos every 1 deg, tan -80..80 deg, atan2/magnitude 72 angles x 4 sizes,
   mul/div 500 random pairs */
static void t2_accuracy(void)
{
    stat_t st[7] = { {"sin", 0, 0, 0}, {"cos", 0, 0, 0}, {"tan", 0, 0, 0}, {"atan2", 0, 0, 0},
                     {"magnitude", 0, 0, 0}, {"mul", 0, 0, 0}, {"div", 0, 0, 0} };
    static const double radius[] = { 0.1, 1, 100, 10000 };
    int d, i, r;
    q16_t s, c, a, b, x, y;

    printf("\n=== T2: accuracy sweeps ===\n");
    for (d = -360; d <= 360; d++) {
        a = to_q16(DEG(d));
        cordic_sincos(a, &s, &c);
        add(&st[0], to_dbl(s), sin(to_dbl(a)));
        add(&st[1], to_dbl(c), cos(to_dbl(a)));
        printf("CSV,SC,%d,%.8f,%.8f\n", d, to_dbl(s) - sin(to_dbl(a)), to_dbl(c) - cos(to_dbl(a)));
    }
    for (d = -80; d <= 80; d++) {
        a = to_q16(DEG(d));
        add(&st[2], to_dbl(cordic_tan(a)), tan(to_dbl(a)));
    }
    for (r = 0; r < 4; r++)
        for (d = -180; d < 180; d += 5) {
            x = to_q16(radius[r] * cos(DEG(d)));
            y = to_q16(radius[r] * sin(DEG(d)));
            add(&st[3], to_dbl(cordic_atan2(y, x)), atan2(to_dbl(y), to_dbl(x)));
            add(&st[4], to_dbl(cordic_magnitude(x, y)), sqrt(to_dbl(x) * to_dbl(x) + to_dbl(y) * to_dbl(y)));
        }
    for (i = 0; i < 500; i++) {
        a = to_q16(random_in(-150, 150));
        b = to_q16(random_in(-150, 150));
        add(&st[5], to_dbl(cordic_mul(a, b)), to_dbl(a) * to_dbl(b));
        a = to_q16(random_in(-1000, 1000));
        do { b = to_q16(random_in(-100, 100)); } while (b > -6554 && b < 6554);   /* |b| >= 0.1 */
        add(&st[6], to_dbl(cordic_div(a, b)), to_dbl(a) / to_dbl(b));
    }
    for (i = 0; i < 7; i++)
        report(&st[i], 1e-3);
}

// t3_iterations: runs cordic_core with 4..16 iterations and prints the max sin/cos error and the cycles for each
static void t3_iterations(void)
{
    int n, d;
    uint32_t t0, cycles;
    cordic_vec_t v;

    printf("\n=== T3: error and cycles vs iterations ===\n");
    for (n = 4; n <= 16; n++) {
        double worst = 0;
        for (d = 0; d <= 90; d++) {
            v.x = cordic_consts.inv_k; v.y = 0; v.z = to_q16(DEG(d));
            cordic_core(&v, CORDIC_CIRCULAR, CORDIC_ROTATION, n);
            worst = fmax(worst, fabs(to_dbl(v.y) - sin(DEG(d))));
            worst = fmax(worst, fabs(to_dbl(v.x) - cos(DEG(d))));
        }
        v.x = cordic_consts.inv_k; v.y = 0; v.z = to_q16(0.5);
        t0 = now(); cordic_core(&v, CORDIC_CIRCULAR, CORDIC_ROTATION, n); cycles = since(t0);
        printf("iterations %2d   max error %.6f   %3u cycles\n", n, worst, (unsigned)cycles);
        printf("CSV,ITER,%d,%.8f,%u\n", n, worst, (unsigned)cycles);
    }
}

//T4: speed - input arrays for the benchmark 
static q16_t ang[N_BENCH], px[N_BENCH], py[N_BENCH], pm[N_BENCH], pn[N_BENCH];
static volatile q16_t sink;

// average cycles over N_BENCH inputs
#define BENCH(name, expr) do {                                               \
        uint32_t sum = 0, t0; int k;                                         \
        for (k = 0; k < N_BENCH; k++) { t0 = now(); expr; sum += since(t0); } \
        printf("%-10s %5u cycles\n", name, (unsigned)(sum / N_BENCH));       \
        printf("CSV,PERF,%s,CORDIC,%u\n", name, (unsigned)(sum / N_BENCH));  \
    } while (0)

/* t4_speed: fills the input arrays and measures the average cycles
   of each library function */
static void t4_speed(void)
{
    q16_t s, c;
    int k;

    printf("\n=== T4: speed (average cycles per call) ===\n");
    for (k = 0; k < N_BENCH; k++) {
        double t = DEG(-180 + 360.0 * (k + 0.5) / N_BENCH);
        ang[k] = to_q16(t);
        px[k]  = to_q16((1 + k % 5) * cos(t));
        py[k]  = to_q16((1 + k % 5) * sin(t));
        pm[k]  = to_q16(random_in(-150, 150));
        pn[k]  = to_q16(random_in(1, 100));
    }
    BENCH("sin",       sink = cordic_sin(ang[k]));
    BENCH("cos",       sink = cordic_cos(ang[k]));
    BENCH("sincos",    cordic_sincos(ang[k], &s, &c));
    BENCH("tan",       sink = cordic_tan(ang[k] / 2));
    BENCH("atan2",     sink = cordic_atan2(py[k], px[k]));
    BENCH("magnitude", sink = cordic_magnitude(px[k], py[k]));
    BENCH("mul",       sink = cordic_mul(pm[k], pn[k]));
    BENCH("div",       sink = cordic_div(pm[k], pn[k]));
}

// demo watch g_wave_sin and g_wave_cos in the Logic Analyzer
volatile q16_t g_wave_sin, g_wave_cos;
//demo sweeps the angle from -pi to pi forever, so the Logic Analyzer shows a sine and a cosine wave
static void demo(void)
{
    q16_t a = -cordic_consts.pi, s, c;
    while (1) {
        cordic_sincos(a, &s, &c);
        g_wave_sin = s;
        g_wave_cos = c;
        a += 2059;                              /* 2*pi / 200 */
        if (a > cordic_consts.pi) a -= cordic_consts.two_pi;
    }
}

// main: starts SysTick, measures the timer overhead, runs T1-T4,prints the max error, then runs the demo
int main(void)
{
    uint32_t t0;

    SysTick->LOAD = 0xFFFFFF;
    SysTick->VAL  = 0;
    SysTick->CTRL = SysTick_CTRL_CLKSOURCE_Msk | SysTick_CTRL_ENABLE_Msk;
    t0 = now(); overhead = 0; overhead = since(t0);

    printf("CORDIC library - test bench\n");
    t1_test_cases();
    t2_accuracy();
    t3_iterations();
    t4_speed();

    printf("\nmax error %.6f\n", worst_error);
    demo();
}
