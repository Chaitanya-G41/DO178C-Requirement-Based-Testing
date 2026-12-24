#pragma once
#include <cmath>

// Bounded host dependency substitute. This is not ArduPilot's Vector2 class.
// It permits execution of the exact get_horizontal_distance function body.
template<typename T> struct Vector2 {
    T x, y;
    Vector2 operator-(const Vector2 &other) const { return {x-other.x, y-other.y}; }
    float length() const { return std::sqrt(x*x+y*y); }
};
