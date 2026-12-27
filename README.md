# CORDIC Math Library for ARM Cortex-M4

A fixed-point math library written in ARM Cortex-M4 assembly. It uses the CORDIC algorithm to compute sin, cos, tan, atan2, magnitude, multiply and divide in Q16.16 format.

The library was tested in the Keil uVision simulator and checked against a Python reference model. All 53 tests pass, and all 53 results match the model.

## Functions

All values are Q16.16 (1.0 = 65536). Angles are in radians.

| Function | Result |
|---|---|
| `cordic_sin(angle)` | sin |
| `cordic_cos(angle)` | cos |
| `cordic_sincos(angle, &s, &c)` | sin and cos in one call |
| `cordic_tan(angle)` | tan |
| `cordic_atan2(y, x)` | angle of the point (x, y) |
| `cordic_magnitude(x, y)` | sqrt(x² + y²) |
| `cordic_mul(a, b)` | a × b |
| `cordic_div(a, b)` | a / b |

Example:

```c
#include "cordic.h"

q16_t angle = FLOAT_TO_Q16(0.5236f);   /* 30 degrees */
q16_t s, c;

cordic_sincos(angle, &s, &c);
float result = Q16_TO_FLOAT(s);        /* about 0.5 */
```

## How it works

CORDIC rotates a point (x, y) in 16 fixed steps. Each step needs only shifts, additions and one table value:

```
x = x - m * d * (y >> i)
y = y +     d * (x >> i)
z = z -     d * table[i]        i = 0..15, d = +1 or -1
```

One shared loop in `cordic_core.s` is used by every function:

| Mode | Table | Rotation (z → 0) | Vectoring (y → 0) |
|---|---|---|---|
| Circular (m = 1) | atan(2⁻ⁱ) | sin, cos | atan2, magnitude |
| Linear (m = 0) | 2⁻ⁱ | multiply | divide |

tan is computed as sin / cos using the CORDIC divide.

Each function in `cordic_funcs.s` prepares its input, runs the loop and corrects the result:

- **sin, cos:** reduce the angle to [-π/2, π/2] using `SDIV` and `MLS`, then fix the sign.
- **atan2:** flip the point if x is negative, then add or subtract π.
- **magnitude:** remove the CORDIC gain with one `SMULL`.
- **multiply, divide:** scale the inputs using `CLZ` for better precision, then scale back. Results that are too large saturate.

## Results

Measured in the Keil Cortex-M4 simulator. Cycles are the average over 64 calls.

| Function | Max error | Mean error | Cycles |
|---|---|---|---|
| sin | 0.000094 | 0.000029 | 500 |
| cos | 0.000089 | 0.000028 | 500 |
| tan | 0.000303 | 0.000057 | 992 |
| atan2 | 0.000279 | 0.000029 | 458 |
| magnitude | 0.000075 | 0.000014 | 458 |
| multiply | 0.000059 | 0.000021 | 490 |
| divide | 0.000049 | 0.000015 | 489 |

`cordic_sincos` takes 485 cycles for both values together.

These errors are from the accuracy sweeps. The error is absolute, or relative when the correct value is larger than 1. The largest error in any test is 0.000418, for `atan2(0.01, 0.02)`.

More iterations give a smaller error but take more cycles:

![Error vs iterations](results/error_vs_iterations.png)

sin and cos error over ±360°:

![sin and cos error](results/sincos_error.png)

sin and cos waveforms in the Keil Logic Analyzer:

![Logic Analyzer](results/logic_analyzer.png)

## Tests

| Suite | What it checks | Result |
|---|---|---|
| T1 | 46 chosen cases, including overflow and divide by zero | 46 / 46 passed |
| T2 | Accuracy sweeps of all 7 functions over about 2,500 inputs | 7 / 7 passed |
| T3 | Error and cycles for 4 to 16 iterations | Measured |
| T4 | Average cycles per call | Measured |

A test passes if its error against `math.h` is below 0.001. The Python checker also compares every T1 and T2 result with the reference model.

The full list is in [`results/test_results.csv`](results/test_results.csv).

## Running the tests

### Requirements

- Keil uVision 5 with Arm Compiler 6
- Keil packs: `ARM::CMSIS` 6.3.0 and `ARM::Cortex_DFP` 1.2.0
- Python 3 with matplotlib (`pip install matplotlib`)

### Steps

1. Open `CORDIC_Lib.uvprojx` in Keil and build it (F7).
2. Start the debugger (Ctrl+F5).
3. Open **View > Serial Windows > Debug (printf) Viewer** and run (F5).
4. When `max error ...` appears, copy all the output into `tools/keil_output.txt`.
5. Check the output:

```
cd tools
python check_results.py keil_output.txt
```

This writes `results/test_results.csv` and the graphs. The output of a completed run is already saved in `tools/keil_output.txt`, so step 5 also works without Keil.

To see the waveforms, let the program keep running after the tests. Add `g_wave_sin` and `g_wave_cos` to the Logic Analyzer, set the display to Analog, and use Max `70000` and Min `-0x11170`.

## Files

| File | Purpose |
|---|---|
| `cordic_core.s` | CORDIC loop |
| `cordic_funcs.s` | Library functions |
| `cordic_tables.s` | Tables and constants |
| `cordic.h` | C interface |
| `main.c` | Test bench and Logic Analyzer demo |
| `retarget.c` | Sends printf output to the Keil Debug Viewer |
| `CORDIC_Lib.uvprojx`, `CORDIC_Lib.uvoptx` | Keil project and debug settings |
| `RTE/` | Cortex-M4 startup and system files |
| `tools/cordic_model.py` | Python reference model |
| `tools/check_results.py` | Checks a saved Keil output |
| `tools/plot_results.py` | Draws the graphs |
| `tools/gen_tables.py` | Generates `cordic_tables.s` |
| `results/` | Test results and graphs |

## Limitations

- Results must fit in the Q16.16 range, about ±32768. Multiply and divide saturate outside it, but the other functions do not.
- `cordic_atan2` and `cordic_magnitude` are meant for inputs between 0.1 and 10000. Smaller inputs lose accuracy.
- Cycle counts come from the simulator, not from a physical board.

## References

1. J. E. Volder, "The CORDIC Trigonometric Computing Technique", IRE Transactions on Electronic Computers, 1959.
2. J. S. Walther, "A Unified Algorithm for Elementary Functions", Spring Joint Computer Conference, 1971.
3. ARM, Cortex-M4 Devices Generic User Guide (DUI 0553).

## Author

Siddhant Deore, IIIT Bangalore

Course project for Advanced ARM Architectures.