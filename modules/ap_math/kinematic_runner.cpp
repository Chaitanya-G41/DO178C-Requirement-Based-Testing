#include <cmath>
#include <cfloat>
#include <cerrno>
#include <cstdlib>
#include <iomanip>
#include <iostream>
#include <string>
#include <type_traits>
class AP_Float; // Only named in a discarded template trait for float inputs.
using std::isgreaterequal;
#include "kinematic_source.inc"

int main(int argc, char **argv) {
    if (argc != 7 || std::string(argv[1]) != "kinematic") return 2;
    float values[5];
    for (unsigned i = 0; i < 5; ++i) {
        char *end = nullptr;
        errno = 0;
        values[i] = std::strtof(argv[i+2], &end);
        if (errno || !end || *end || end == argv[i+2] || !std::isfinite(values[i])) return 2;
    }
    const float value = kinematic_limit(values[0], values[1], values[2], values[3], values[4]);
    if (!std::isfinite(value)) return 3;
    std::cout << "{\"result\":" << std::setprecision(9) << value << "}\n";
}
