/*
 * sensor_interface.h -- Virtual sensor interface contract, v1.0.0
 * Declarations only (no implementation). Mirrors docs/interface_spec.md.
 * Units: voltage = V, current = mA, temperature = degC.
 */
#ifndef SENSOR_INTERFACE_H
#define SENSOR_INTERFACE_H

#include <stdint.h>
#include <stdbool.h>

#define SENSOR_INTERFACE_VERSION "1.0.0"
#define SENSOR_ID_LEN         12   /* "SAMPLE-0001" + NUL            */
#define SENSOR_TIMESTAMP_LEN  21   /* "2026-01-01T08:00:00Z" + NUL   */

typedef enum { SENSOR_VOLTAGE = 0, SENSOR_CURRENT = 1, SENSOR_TEMPERATURE = 2 } sensor_kind_t;
typedef enum { STATUS_OPEN = 0, STATUS_PENDING = 1, STATUS_CLOSED = 2 } reading_status_t;

typedef enum {
    SENSOR_OK                = 0,
    SENSOR_ERR_EMPTY_INPUT   = -1,  /* no readings supplied          */
    SENSOR_ERR_MISSING_FIELD = -2,  /* required field absent/empty   */
    SENSOR_ERR_BAD_ID        = -3,
    SENSOR_ERR_BAD_TIMESTAMP = -4,
    SENSOR_ERR_UNKNOWN_SENSOR= -5,
    SENSOR_ERR_BAD_NUMBER    = -6,  /* NaN / Inf / not numeric       */
    SENSOR_ERR_OUT_OF_RANGE  = -7,
    SENSOR_ERR_BAD_STATUS    = -8,
    SENSOR_ERR_DUPLICATE_ID  = -9
} sensor_err_t;

typedef struct {
    sensor_kind_t kind;
    const char   *name;   /* "voltage" | "current" | "temperature" */
    const char   *unit;   /* "V" | "mA" | "degC"                   */
    float         min;    /* inclusive                              */
    float         max;    /* inclusive                              */
} sensor_descriptor_t;

typedef struct {
    char             sample_id[SENSOR_ID_LEN];
    char             timestamp[SENSOR_TIMESTAMP_LEN];
    sensor_kind_t    kind;
    float            value;       /* unit given by descriptor */
    float            threshold;   /* same unit as value       */
    reading_status_t status;
} sensor_reading_t;

/* Descriptor lookup; returns NULL for an unknown kind. */
const sensor_descriptor_t *sensor_describe(sensor_kind_t kind);

/* Validate one reading against the contract. Never modifies *r (no clamping). */
sensor_err_t sensor_validate(const sensor_reading_t *r);

/* Fetch one reading from the (virtual) sensor. */
sensor_err_t sensor_read(sensor_kind_t kind, sensor_reading_t *out);

/* Derived flag: true only when value is strictly greater than threshold. */
static inline bool sensor_threshold_exceeded(const sensor_reading_t *r)
{
    return r->value > r->threshold;
}

#endif /* SENSOR_INTERFACE_H */
