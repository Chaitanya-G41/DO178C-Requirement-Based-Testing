#include "catalogue_host.hpp"
#include <cerrno>
#include <iomanip>
#include <iostream>
#include <string>
#include <vector>

class Arguments {
    int count;
    char** values;
public:
    Arguments(int argc, char** argv) : count(argc - 2), values(argv + 2) {}
    void size(int required) const {
        if (count != required) throw std::invalid_argument("Wrong input dimension/count");
    }
    double number(int i) const {
        if (i < 0 || i >= count) throw std::out_of_range("Argument index");
        char* end = nullptr;
        errno = 0;
        double result = std::strtod(values[i], &end);
        if (errno || end == values[i] || !end || *end || !std::isfinite(result))
            throw std::invalid_argument("Expected a complete finite numeric argument");
        return result;
    }
    float single(int i) const {
        const double value = number(i);
        const float result = static_cast<float>(value);
        if (!std::isfinite(result)) throw std::out_of_range("float32 overflow");
        return result;
    }
    bool flag(int i) const {
        const double value = number(i);
        if (value != 0 && value != 1) throw std::invalid_argument("Boolean argument must be 0 or 1");
        return value == 1;
    }
    Vector2f vec2(int i) const { return {single(i), single(i+1)}; }
    Vector3f vec3(int i) const { return {single(i), single(i+1), single(i+2)}; }
    Vector3d double3(int i) const { return {number(i), number(i+1), number(i+2)}; }
};

void numeric(double value) {
    if (!std::isfinite(value)) throw std::runtime_error("Non-finite output");
    std::cout << std::setprecision(17) << value;
}
void vector_value(const Vector2f& value) {
    std::cout << '['; numeric(value.x); std::cout << ','; numeric(value.y); std::cout << ']';
}
void vector_value(const Vector3d& value) {
    std::cout << '['; numeric(value.x); std::cout << ','; numeric(value.y); std::cout << ','; numeric(value.z); std::cout << ']';
}
void result(double value) { std::cout << "{\"result\":"; numeric(value); std::cout << '}'; }
void result(bool value) { std::cout << "{\"result\":" << (value ? "true" : "false") << '}'; }

int main(int argc, char** argv) {
    if (argc < 2) return 2;
    try {
        Arguments a(argc, argv);
        const std::string entry(argv[1]);
        if (entry == "distance" || entry == "bearing_rad" || entry == "bearing_cd") {
            a.size(4);
            const auto origin = a.vec2(0), destination = a.vec2(2);
            result(entry == "distance" ? get_horizontal_distance(origin, destination) :
                   entry == "bearing_rad" ? get_bearing_rad(origin, destination) : get_bearing_cd(origin, destination));
        } else if (entry == "llh_to_ecef" || entry == "ecef_to_llh") {
            a.size(3);
            Vector3d value;
            if (entry == "llh_to_ecef") wgsllh2ecef(a.double3(0), value);
            else wgsecef2llh(a.double3(0), value);
            std::cout << "{\"result\":"; vector_value(value); std::cout << '}';
        } else if (entry == "check_lat" || entry == "check_lng") {
            a.size(1);
            result(entry == "check_lat" ? check_lat(a.single(0)) : check_lng(a.single(0)));
        } else if (entry == "shape_accel") {
            a.size(4);
            float accel = a.single(0);
            shape_accel(a.single(1), accel, a.single(2), a.single(3));
            std::cout << "{\"accel_after\":"; numeric(accel);
            std::cout << ",\"accel_delta_norm\":"; numeric(std::fabs(double(accel) - double(a.single(0)))); std::cout << '}';
        } else if (entry == "shape_accel_xy") {
            a.size(6);
            auto accel = a.vec2(0);
            shape_accel_xy(a.vec2(2), accel, a.single(4), a.single(5));
            std::cout << "{\"accel_after\":"; vector_value(accel);
            const auto before = a.vec2(0);
            std::cout << ",\"accel_delta_norm\":"; numeric(std::hypot(double(accel.x) - before.x, double(accel.y) - before.y)); std::cout << '}';
        } else if (entry == "shape_vel_accel") {
            a.size(9);
            float accel = a.single(3);
            shape_vel_accel(a.single(0), a.single(1), a.single(2), accel,
                            a.single(4), a.single(5), a.single(6), a.single(7), a.flag(8));
            result(accel);
        } else if (entry == "shape_vel_accel_xy") {
            a.size(12);
            auto accel = a.vec2(6);
            shape_vel_accel_xy(a.vec2(0), a.vec2(2), a.vec2(4), accel,
                               a.single(8), a.single(9), a.single(10), a.flag(11));
            std::cout << "{\"result\":"; vector_value(accel); std::cout << '}';
        } else if (entry == "shape_angle_vel_accel") {
            a.size(12);
            float accel = a.single(5);
            shape_angle_vel_accel(a.single(0), a.single(1), a.single(2), a.single(3), a.single(4), accel,
                                 a.single(6), a.single(7), a.single(8), a.single(9), a.single(10), a.flag(11));
            result(accel);
        } else if (entry == "limit_accel_xy" || entry == "limit_accel_corner_xy") {
            a.size(5);
            auto accel = a.vec2(2);
            const bool changed = entry == "limit_accel_xy" ? limit_accel_xy(a.vec2(0), accel, a.single(4)) :
                                                           limit_accel_corner_xy(a.vec2(0), accel, a.single(4));
            std::cout << "{\"result\":{\"accel\":"; vector_value(accel);
            std::cout << ",\"return\":" << (changed ? "true" : "false") << "}}";
        } else if (entry == "sqrt_controller") {
            a.size(4);
            result(sqrt_controller(a.single(0), a.single(1), a.single(2), a.single(3)));
        } else if (entry == "kinematic_vector") {
            a.size(6);
            result(kinematic_limit(a.vec3(0), a.single(3), a.single(4), a.single(5)));
        } else if (entry == "roll_pitch") {
            a.size(4);
            float roll = 0, pitch = 0;
            rc_input_to_roll_pitch_rad(a.single(0), a.single(1), a.single(2), a.single(3), roll, pitch);
            std::cout << "{\"result\":{\"roll_out_rad\":"; numeric(roll);
            std::cout << ",\"pitch_out_rad\":"; numeric(pitch); std::cout << "}}";
        } else {
            throw std::invalid_argument("Unknown entry");
        }
        std::cout << '\n';
        return 0;
    } catch (const std::exception& error) {
        std::cerr << error.what() << '\n';
        return 2;
    }
}
