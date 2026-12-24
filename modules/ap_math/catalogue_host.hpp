#pragma once
// Bounded HOST scaffolding, not ArduPilot's native dependency/build configuration.
// Selected mathematical bodies are copied verbatim into the generated includes.
#include <cmath>
#include <cfloat>
#include <cstdint>
#include <cstdlib>
#include <stdexcept>
#include <type_traits>
using std::isnan;
using std::isgreaterequal;
class AP_Float;
using postype_t = float; // Explicit host specialization, pending review.
#define AP_MATH_ALLOW_DOUBLE_FUNCTIONS 1
#define AP_INTERNALERROR_ENABLED 0
#define INTERNAL_ERROR(...) throw std::runtime_error("ArduPilot internal-error path reached in bounded host")
#define __AP_LINE__ __LINE__
#define constrain_float(amt, low, high) constrain_value_line(float(amt), float(low), float(high), uint32_t(__AP_LINE__))
#include "catalogue_constants.inc"
#include "catalogue_helpers.inc"

template <typename T> struct Vector2 {
    T x = 0, y = 0;
    constexpr Vector2() = default;
    constexpr Vector2(T a, T b) : x(a), y(b) {}
    T length_squared() const;
    T length() const;
    bool limit_length(T maximum);
    T operator*(const Vector2<T>& other) const;
    Vector2<T> operator*(T scale) const;
    Vector2<T> operator/(T scale) const;
    Vector2<T> operator+(const Vector2<T>& other) const;
    Vector2<T> operator-(const Vector2<T>& other) const;
    Vector2<T>& operator+=(const Vector2<T>& other);
    Vector2<T> normalized() const;
    bool is_zero() const;
    T dot(const Vector2<T>& other) const { return *this * other; }
};
using Vector2f = Vector2<float>;
#include "catalogue_vectors.inc"

template <typename T> struct Vector3 {
    T x = 0, y = 0, z = 0;
    Vector3() = default;
    Vector3(T a, T b, T c) : x(a), y(b), z(c) {}
    Vector2<T> xy() const { return {x, y}; }
    T& operator[](unsigned i) {
        if (i == 0) return x;
        if (i == 1) return y;
        if (i == 2) return z;
        throw std::out_of_range("Vector3 index");
    }
    const T& operator[](unsigned i) const {
        if (i == 0) return x;
        if (i == 1) return y;
        if (i == 2) return z;
        throw std::out_of_range("Vector3 index");
    }
};
using Vector3f = Vector3<float>;
using Vector3d = Vector3<double>;
#include "catalogue_functions.inc"
