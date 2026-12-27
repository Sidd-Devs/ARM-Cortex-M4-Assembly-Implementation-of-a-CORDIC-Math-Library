/* retarget.c - printf output goes to the ITM (Debug printf Viewer) */
#include <stdio.h>
#include "RTE_Components.h"
#include CMSIS_device_header

int fputc(int ch, FILE *f)
{
    (void)f;
    ITM_SendChar((uint32_t)ch);
    return ch;
}
