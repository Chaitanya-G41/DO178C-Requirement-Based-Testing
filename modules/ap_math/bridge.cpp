#include "vector_adapter.hpp"
#include "distance_source.inc"

// Stable scalar C ABI for the Ada experiment. Bounds/units belong to the review.
extern "C" float apmath_horizontal_distance(float ox, float oy, float dx, float dy) {
    return get_horizontal_distance(Vector2<float>{ox, oy}, Vector2<float>{dx, dy});
}
